"""Offline, version-pinned UI localization for the verified Materials Studio 24.1 installation."""
from pathlib import Path
import sys
HERE = Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
import argparse, ctypes, json, os, re, stat, tempfile
from collections import Counter
from contextlib import ExitStack
import xml.etree.ElementTree as ET
from xml.sax.saxutils import escape
import base, terms

STATUS_SHA = "6774b160b164491fad5cb5242d58262d5da6055f881f06944dd0bab9a885b4b1"
ATTR = re.compile(rb'(\s(TEXT|TOOLTIP|STATUS|TITLE|NAME)\s*=\s*")([^"]*)(")')
ALLOWED={"ITEM":{"TEXT","TOOLTIP","STATUS"},"TOOLBAR":{"TITLE"},"POPUP":{"NAME"}}
HAN=re.compile(r'[\u3400-\u9fff]')
NAMES={"restore":"英文原版","apply":"全菜单中文版"}

def verify_pair(before, after):
    """Independent structural check on the renderer. Compare all non-display fields."""
    a,b=ET.fromstring(before),ET.fromstring(after)
    for old,new in zip(a.iter(),b.iter(),strict=True):
        if (old.tag,len(old),old.text,old.tail,list(old.attrib)) != (new.tag,len(new),new.text,new.tail,list(new.attrib)):
            raise ValueError("节点结构不同 "+old.tag)
        for k,v in old.attrib.items():
            u=new.attrib[k]
            if u!=v and k not in ALLOWED.get(old.tag,set()):
                raise ValueError("非显示属性被修改 "+old.tag+"."+k)
            if old.tag=="POPUP" and k=="NAME" and u!=terms.popup(v):
                raise ValueError("分组名不一致 "+v)
            if old.tag=="ITEM" and k=="TEXT" and terms.mnemonic(v)!=terms.mnemonic(u):
                raise ValueError("访问键已变化 "+v)
            if (old.tag=="ITEM" and k in ALLOWED["ITEM"]) or (old.tag=="TOOLBAR" and k=="TITLE"):
                if v==u or not HAN.search(u):
                    raise ValueError("未汉化 "+old.tag+"."+k+" "+v)

def render(raw, labels, status, seen, stats):
    original=ET.fromstring(raw)
    owner=next((n.attrib['TEXT'] for n in original.iter("ITEM") if n.attrib.get("CATEGORY")=="Module"),None)
    nodes=iter(n for n in original.iter() if n.tag in ALLOWED)
    def change_tag(match):
        text=match[0]
        if text.startswith(b"<!--"):return text
        node=next(nodes)
        if not re.match(rb'<'+node.tag.encode('ascii')+rb'\s',text):
            raise ValueError("命令节点识别失败")
        a=node.attrib
        if node.tag=="ITEM":
            label=terms.caption(a["TEXT"],labels)
            tip=terms.tooltip(a,label,owner)
            key=base.digest(a["STATUS"].encode("utf-8"))
            edits={"TEXT":label,"TOOLTIP":tip,"STATUS":status[key]}
            seen.add(key)
            if ' | ' in tip:stats['bilingual']+=1
            if terms.mnemonic(a['TEXT']):stats["item_keys"]+=1
            if a.get("ACCELERATOR"):stats['accelerators']+=1
        elif node.tag=="TOOLBAR":
            edits={"TITLE":terms.caption(a["TITLE"],labels)}
        else:
            key=a["NAME"]
            if key not in terms.POPUPS:
                if terms.popup(key)!=key:raise ValueError(key)
                stats['internal']+=1
                return text
            edits={"NAME":terms.popup(key)}
            if terms.mnemonic(key):stats["popup_keys"]+=1
        stats[node.tag]+=1
        node.attrib.update(edits)
        def sub(m):
            key=m[2].decode('ascii')
            if key not in edits:return m[0]
            value=escape(edits[key],{'"':'&quot;'}).encode('ascii','xmlcharrefreplace')
            return m[1]+value+m[4]
        return ATTR.sub(sub,text)
    out=base.TAG.sub(change_tag,raw)
    if next(nodes,None) is not None or ET.tostring(original)!=ET.tostring(ET.fromstring(out)):
        raise ValueError("输出 XML 未通过逐节点复核")
    verify_pair(raw,out)
    return out

def safe_path(p, file=False):
    if p.is_symlink() or (p.exists() and getattr(p.lstat(), "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT):
        raise ValueError('拒绝操作链接 '+str(p))
    if file and (not p.is_file() or p.stat().st_nlink!=1):
        raise ValueError("文件缺失或存在多重链接 "+str(p))

def prepare(commands, original):
    files,labels=base.resources()
    data=(HERE/"status.json").read_bytes().replace(b'\r\n', b'\n')
    if base.digest(data)!=STATUS_SHA:raise ValueError("状态栏译文文件与本版不符")
    status=json.loads(data.decode("utf-8-sig"))
    if len(status)!=583:raise ValueError("状态栏译文数量不符")
    for root in commands,original:
        safe_path(root)
        if set(p.name for p in root.glob("*.xml"))!=set(files):
            raise ValueError("文件列表不符合 24.1 基线，已停止 "+str(root))
    seen=set()
    stats=Counter()
    plan={}
    possibilities=set(NAMES)
    for filename,sha in files.items():
        src,live=original/filename,commands/filename
        safe_path(src,True);safe_path(live,True)
        raw=src.read_bytes()
        current=live.read_bytes()
        if base.digest(raw)!=sha:
            raise ValueError("英文原件校验失败 "+filename)
        versions={'restore':raw,'apply':render(raw,labels,status,seen,stats)}
        matches={v for v,b in versions.items() if current==b}
        if not matches:raise ValueError("发现其他改动，不会覆盖 "+filename)
        possibilities&=matches
        plan[filename]=(current,versions)
        if current!=raw:stats["nonenglish"]+=1
        if current!=versions["apply"]:stats['pending']+=1
    if set(status)!=seen or (stats['ITEM'],stats['TOOLBAR'],stats['POPUP'],stats['internal'])!=(749,55,218,94):
        raise ValueError("覆盖范围校验失败")
    if len(set(map(terms.popup,terms.POPUPS)))!=len(terms.POPUPS):
        raise ValueError("菜单分组名称发生冲突")
    stats['status']=len(seen)
    state="、".join(NAMES[v] for v in sorted(possibilities)) or '已知版本混合状态'
    return plan,stats,state

def original_backup(directory,plan):
    """Build the complete English backup before opening any target file for writing."""
    safe_path(directory)
    if directory.exists():
        raise ValueError("备份目录已存在，拒绝覆盖。")
    # Sibling folder allows an atomic rename on local Windows filesystems.
    temp = Path(tempfile.mkdtemp(prefix='.backup-staging-',dir=directory.parent))
    for name, (current, versions) in plan.items():
        if current != versions['restore']:
            raise ValueError("首次使用必须为英文原版。")
        target=temp/name
        with target.open('xb') as f:
            f.write(current)
            f.flush()
            os.fsync(f.fileno())
        safe_path(target,True)
        if target.read_bytes()!=current:
            raise OSError("备份写入校验失败 "+name)
    temp.rename(directory)

def acquire(path):
    """Open the existing file exclusively. No temp files in the installation directory.."""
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
        raise OSError(err,'无法独占资源，请关闭客户端或检查文件权限后重试 '+str(path)+' '+ctypes.FormatError(err))
    try:
        fd=msvcrt.open_osfhandle(handle,os.O_RDWR|os.O_BINARY)
    except BaseException:
        dll.CloseHandle(wintypes.HANDLE(handle))
        raise
    return os.fdopen(fd,"r+b",buffering=0)

def reread(f):
    f.seek(0)
    return f.read()

def save(f,content):
    f.seek(0)
    if f.write(content)!=len(content):raise OSError("文件写入不完整")
    f.truncate(len(content));f.flush();os.fsync(f.fileno())
    if reread(f)!=content:raise OSError("写后逐字节复查失败")

def perform(commands,backup,plan,mode,writer=save):
    pending=[n for n,(before,options) in plan.items() if before!=options[mode]]
    if not pending:
        print("已处于所选状态，无需写入。")
        return 0
    if base.running():
        raise ValueError("请先保存工作，退出所有 Materials Studio 窗口后再试。")
    if not backup.exists():
        original_backup(backup,plan)
    if prepare(commands,backup)[0]!=plan:
        raise ValueError("文件在备份过程中发生变化，已停止。")
    print("已验证本机英文备份",backup,flush=True)
    with ExitStack() as stack:
        locked={}
        for n in plan:
            path=commands/n
            safe_path(path,True)
            f=stack.enter_context(acquire(path))
            locked[n]=f
            if os.fstat(f.fileno()).st_nlink!=1 or reread(f)!=plan[n][0]:
                raise ValueError("资源在备份后发生变化，已停止 "+n)
        if base.running():
            raise ValueError("检测到客户端已启动，未修改文件。")
        journal=[]
        try:
            for n in pending:
                journal.append(n)
                writer(locked[n],plan[n][1][mode])
            for n,f in locked.items():
                if reread(f)!=plan[n][1][mode]:raise OSError('最终复查失败 '+n)
        except BaseException:
            failed=[]
            for n in reversed(journal):
                try:save(locked[n],plan[n][0])
                except BaseException:failed.append(n)
            if failed:
                raise OSError("部分文件未能自动恢复，请从 "+str(backup)+" 恢复 "+", ".join(failed))
            print("写入中断，已回滚并复核已写文件。")
            raise
    return len(pending)

def run(mode='check',root=None):
    if mode not in ('check','apply','restore'):raise ValueError('未知操作')
    client=base.discover(root)
    commands=client/'share'/'Commands'
    safe_path(client/'share')
    safe_path(commands)
    backup=base.BACKUP
    safe_path(backup)
    if backup==commands or commands.is_relative_to(backup) or backup.is_relative_to(commands):
        raise ValueError("请把工具放到安装目录之外。")
    print("客户端目录",client)
    if not backup.exists():
        print("首次安装仅接受完整的 24.1 英文原版。若之前已汉化，请先用对应工具还原。")
    plan,s,state=prepare(commands,backup if backup.exists() else commands)
    print('已核对 87 个命令 XML。当前为'+state+'，其中 %d 个文件与英文原件不同。'%s['nonenglish'])
    print('新版含 %d 项中文命令、悬停提示和状态说明，覆盖 %d 个不同状态说明。'%(s['ITEM'],s['status']))
    print('共 %d 处工具栏标题、%d 处菜单分组、%d 条双语释义，保留 %d 处内部分组名。'%(s['TOOLBAR'],s['POPUP'],s['bilingual'],s['internal']))
    print('快捷键 %d 处、命令与菜单访问键 %d 处均通过复核。'%(s['accelerators'],s['item_keys']+s['popup_keys']))
    if mode=='check':return s
    count=perform(commands,backup,plan,mode)
    if count:print('已写入并复核 %d 个文件。目标为%s。'%(count,NAMES[mode]))
    return s

def main():
    parser=argparse.ArgumentParser(description="Materials Studio 24.1 非官方中文菜单")
    parser.add_argument('mode',nargs='?',default='check',choices=['check','apply','restore'])
    parser.add_argument('--root',help='含 bin 与 share 的 Materials Studio 24.1 客户端安装目录')
    args=parser.parse_args()
    run(args.mode,args.root)

if __name__=='__main__':
    try:main()
    except (Exception,KeyboardInterrupt) as e:
        print("已停止。",e)
        sys.exit(1)
