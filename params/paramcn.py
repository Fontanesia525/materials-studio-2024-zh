"""Materials Studio 24.1 参数说明汉化。仅处理经过校验的 XML 说明文字。"""
from pathlib import Path
from contextlib import ExitStack
from xml.sax.saxutils import escape
import xml.etree.ElementTree as ET
import ctypes, argparse, os, sys, hashlib, json, re, subprocess, stat

HERE = Path(__file__).resolve().parent
FILES_SHA = '0f4a4238789c21806f273a79a3c259060a51c8e02f3b79c29103d2d826d30538'
WORDS_SHA = '9e75bb17289b11aacd69409277d5895612e3b5e9377112488112f682212ee780'

def sha(raw):
    return hashlib.sha256(raw).hexdigest()

def data(name, expected):
    raw=(HERE/name).read_bytes().replace(b'\r\n', b'\n')
    if sha(raw)!=expected:
        raise ValueError('校验未通过，请重新获取完整压缩包。文件 '+name)
    return json.loads(raw)

def verify_path(path, file=False):
    try:
        s=path.lstat()
    except FileNotFoundError:
        if file: raise
        return
    if stat.S_ISLNK(s.st_mode) or getattr(s,'st_file_attributes',0)&0x400:
        raise ValueError('拒绝处理链接或重解析点 '+str(path))
    if file and (not stat.S_ISREG(s.st_mode) or s.st_nlink!=1):
        raise ValueError('文件缺失或存在多重链接 '+str(path))

def field(node):
    if node.tag in ('DESC','DESCRIPTION') and len(node)==0 and node.text:
        return 'text',node.text
    if node.tag=='EXTENSION' and 'DESC' in node.attrib:
        return 'attr',node.attrib['DESC']
    return '', ''

# 处理注释之外的说明原文。逐节点复核会排除其他属性、标签、控件 ID 的任何变化。
PATTERN=re.compile(
    rb'<!--.*?-->|<!\[CDATA\[.*?\]\]>|<\?[^>]*\?>|'
    rb'<(?P<tag>DESC|DESCRIPTION)\s*>(?P<text>.*?)</(?P=tag)\s*>|'
    rb'<EXTENSION\b[^>]*?\sDESC\s*=\s*"(?P<attr>[^"]*)"',re.S)

def render(raw,words,seen):
    tree=ET.fromstring(raw)
    fields=[(node,*field(node)) for node in tree.iter() if field(node)[0]]
    todo=iter(fields)
    count=0
    def swap(m):
        nonlocal count
        kind='text' if m['text'] is not None else 'attr' if m['attr'] is not None else ''
        if not kind or not m[kind]:return m[0]
        node,expected,old=next(todo)
        if kind!=expected:raise ValueError('说明字段顺序异常')
        key=sha(' '.join(old.split()).encode('utf8'))
        if key not in words:return m[0]
        seen.add(key)
        count+=1
        prefix=words[key]+'  /  '
        if kind=='text':node.text=prefix+old
        else:node.set('DESC',prefix+old)
        i=m.start(kind)-m.start()
        escaped=escape(prefix,{'"':'&quot;'}).encode('ascii','xmlcharrefreplace')
        return m[0][:i]+escaped+m[0][i:]
    output=PATTERN.sub(swap,raw)
    if next(todo,None) is not None or ET.tostring(tree)!=ET.tostring(ET.fromstring(output)):
        raise ValueError('XML 逐节点复核未通过')
    return output,count

def prepare(root,backup):
    baseline=data('hashes.json',FILES_SHA)
    words=data('translations.json',WORDS_SHA)
    if len(baseline)!=339:raise ValueError('清单不完整')
    root=Path(root).absolute()
    folder=root/'share'/'Components'
    backup=Path(backup).absolute()
    for d in [root,root/'share',folder,folder/'State',backup,backup/'State']:
        verify_path(d)
    if not folder.is_dir():raise ValueError('未找到客户端 share/Components，请检查安装目录')
    if backup.resolve().is_relative_to(root.resolve()):
        raise ValueError('请将备份目录放在安装目录之外')
    saved=backup.exists()
    if saved:
        names={p.relative_to(backup).as_posix() for p in backup.rglob('*') if p.is_file()}
        if names and names!=set(baseline):raise ValueError('备份目录内容不完整或已有其他文件，请使用新的专用目录或完整的原备份')
        saved=bool(names)
    plan={}
    seen=set()
    total=0
    for name,digest in baseline.items():
        path=folder/name
        verify_path(path,True)
        live=path.read_bytes()
        if saved:
            src=backup/name
            verify_path(src,True)
            original=src.read_bytes()
        else:
            original=live
        if sha(original)!=digest:
            raise ValueError(('原始备份校验失败，未更改任何文件。' if saved else '与 24.1 原版不一致，请核对版本或指定已保存的备份。')+name)
        cn,n=render(original,words,seen)
        total+=n
        if live not in (original,cn):
            raise ValueError('发现未知改动，已停止，未覆盖 '+name)
        plan[name]=(live,original,cn)
    if seen!=set(words):raise ValueError('词典与本版本不一致')
    return folder,backup,plan,total,saved

def snapshot(backup,plan):
    verify_path(backup)
    backup.mkdir(parents=True,exist_ok=True)
    verify_path(backup/'State')
    (backup/'State').mkdir(exist_ok=True)
    for name,(_,original,_) in plan.items():
        f=backup/name
        with f.open('xb') as h:
            h.write(original)
            h.flush()
            os.fsync(h.fileno())
    for name,(_,original,_) in plan.items():
        verify_path(backup/name,True)
        if (backup/name).read_bytes()!=original:raise OSError('备份校验失败 '+name)

def lock(path):
    from ctypes import wintypes
    import msvcrt
    dll=ctypes.WinDLL('kernel32',use_last_error=True)
    create=dll.CreateFileW
    create.argtypes=[wintypes.LPCWSTR,wintypes.DWORD,wintypes.DWORD,wintypes.LPVOID,
                     wintypes.DWORD,wintypes.DWORD,wintypes.HANDLE]
    create.restype=wintypes.HANDLE
    handle=create(str(path),0xC0000000,0,None,3,0x00200000,None)
    if handle==ctypes.c_void_p(-1).value:
        err=ctypes.get_last_error()
        raise OSError(err,'无法独占资源，请关闭客户端或检查写权限 '+str(path)+' '+ctypes.FormatError(err))
    try:
        fd=msvcrt.open_osfhandle(handle,os.O_RDWR|os.O_BINARY)
    except BaseException:
        dll.CloseHandle(wintypes.HANDLE(handle))
        raise
    return os.fdopen(fd,'r+b',buffering=0)

def readback(f):
    f.seek(0)
    return f.read()

def writebytes(f,content):
    f.seek(0)
    if f.write(content)!=len(content):raise OSError('写入长度不符')
    f.truncate(len(content))
    f.flush()
    os.fsync(f.fileno())
    if readback(f)!=content:raise OSError('写入校验失败')

def running():
    # Windows may start the registered project handler under its DOS short name.
    exe = Path(os.environ['SystemRoot']) / 'System32' / 'tasklist.exe'
    for name in ('MatStudio.exe', 'MATSTU~1.EXE'):
        lines = subprocess.check_output(
            [str(exe), '/FI', 'IMAGENAME eq ' + name, '/FO', 'CSV', '/NH'],
            timeout=20, creationflags=subprocess.CREATE_NO_WINDOW)
        if name.lower().encode('ascii') in lines.lower():
            return True
    return False


def run(mode,root,backup,writer=writebytes):
    folder,backup,plan,total,saved=prepare(root,backup)
    changed=sum(en!=cn for _,en,cn in plan.values())
    active=sum(now!=en for now,en,cn in plan.values())
    print(f'已核对 {len(plan)} 个原文件。可汉化 {changed} 个文件中的 {total} 处说明，当前已汉化 {active} 个文件。')
    if mode=='check':return
    if mode not in ('restore','apply'):raise ValueError('未知操作')
    target=1 if mode=='restore' else 2
    names=[name for name,versions in plan.items() if versions[0]!=versions[target]]
    if not names:
        print('已是目标状态，无需写入。')
        return
    if os.name!='nt' or running():raise RuntimeError('需要在 Windows 上完全退出 Materials Studio 后再操作。')
    if not saved:
        if mode!='apply':raise ValueError('还原需要完整原版备份')
        snapshot(backup,plan)
    print('原版备份已校验，保存在 '+str(backup))
    with ExitStack() as stack:
        handles={name:stack.enter_context(lock(folder/name)) for name in names}
        for name,h in handles.items():
            if readback(h)!=plan[name][0]:raise ValueError('准备期间文件发生更改，未写入 '+name)
        if running():raise ValueError('检测到客户端启动，未写入')
        journal=[]
        try:
            for name,h in handles.items():
                journal.append(name)
                writer(h,plan[name][target])
            for name,h in handles.items():
                if readback(h)!=plan[name][target]:raise OSError('最终校验失败 '+name)
        except BaseException:
            failures=[]
            for name in reversed(journal):
                try:writebytes(handles[name],plan[name][0])
                except BaseException:failures.append(name)
            if failures:raise OSError('无法自动回滚以下文件，请从原备份恢复 '+', '.join(failures))
            print('写入中断，已回滚并复核。')
            raise
    print(f'已写入并复核 {len(names)} 个文件。')

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('mode',choices=('check','apply','restore'),default='check',nargs='?')
    parser.add_argument('--root',default=os.environ.get('MS2024_HOME'),help='Materials Studio 24.1 客户端目录')
    parser.add_argument('--backup',default=HERE/'backup',type=Path,help='英文原版备份目录')
    args=parser.parse_args()
    if not args.root:parser.error('请设置 MS2024_HOME 或用 --root 指定客户端根目录。')
    run(args.mode,args.root,args.backup)

if __name__=='__main__':
    try:main()
    except (Exception,KeyboardInterrupt) as exc:
        print('已停止。',exc)
        sys.exit(1)
