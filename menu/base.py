"""Locate a 24.1 client and verify bundled translation tables, without network access."""
from pathlib import Path
import hashlib, json, os, re, subprocess

HERE = Path(__file__).resolve().parent
BACKUP = HERE / 'backup'
HASH_MANIFEST = "7ad433fff54efd853b022a1cd10b3df56f7dcf66357cd6138b6f228bfe4a2208"
HASH_DICTIONARY = "4ef5bd905415862389fe58c566d5956a72d38dcc7bb1ace72391dab329a50c17"
MAIN = {
    "File":"文件", "Edit":"编辑", "View":"视图", "Modify":"修改", "Build":"构建",
    "Tools":"工具", "Statistics":"统计", "Modules":"模块", "Window":"窗口", "Help":"帮助",
    "Toolbars":"工具栏", "Explorers":"浏览器", "Build Polymers":"构建聚合物",
    "Build Nanostructure":"构建纳米结构", "Crystals":"晶体", "Surfaces":"表面", "Symmetry":"对称性",
    "Build Mesostructure":"构建介观结构", "Build Transport Device":"构建输运器件",
    "Visibility":"可见性", "Modify &Element":"更改元素", "Modify &Bond Type":"更改键类型",
    "Modify &Hybridization":"更改杂化方式", "Recent Files":"最近文件", "Recent Projects":"最近项目",
    "Scriptin&g":"脚本", "New":"新建", "Insert":"插入", "Coarse Graining":"粗粒化",
    "Quantum Mechanics":"量子力学", "Utilities":"实用工具", "Analyses":"分析",
    "Initial Analysis":"初步分析", "Data Reduction":"数据降维", "Cluster Analysis":"聚类分析",
    "Cluster Validation":"聚类验证", "Model Building":"模型构建", "Font Size":"字号",
    "Columns":"列", "Atom Volumes && Surfaces":"原子体积与表面"
}
TAG = re.compile(rb'<!--.*?-->|<(?:ITEM|TOOLBAR|POPUP)\b(?:[^">]|"[^"]*")*>', re.S)
def digest(data):
    return hashlib.sha256(data).hexdigest()

def resources():
    data1 = (HERE/'original.json').read_bytes().replace(b'\r\n', b'\n')
    data2 = (HERE/'dictionary.tsv').read_bytes().replace(b'\r\n', b'\n')
    if digest(data1)!=HASH_MANIFEST or digest(data2)!=HASH_DICTIONARY:
        raise ValueError("清单或词表与本版不一致，请使用未改动的文件。")
    files = json.loads(data1)
    labels = dict(line.split('\t') for line in data2.decode('utf-8-sig').splitlines()[1:])
    if len(files)!=87 or len(labels)!=518:
        raise ValueError("清单或词表数量不符。")
    return files, labels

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


def locations():
    """Yield local installation folders from both registry views, then common defaults."""
    import winreg
    uninstall = r"SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall"
    for hive in (winreg.HKEY_LOCAL_MACHINE,winreg.HKEY_CURRENT_USER):
        for view in (winreg.KEY_WOW64_32KEY,winreg.KEY_WOW64_64KEY):
            try:
                with winreg.OpenKey(hive,uninstall,0,winreg.KEY_READ|view) as root:
                    for index in range(winreg.QueryInfoKey(root)[0]):
                        try:
                            with winreg.OpenKey(root,winreg.EnumKey(root,index)) as item:
                                name=winreg.QueryValueEx(item,"DisplayName")[0]
                                if isinstance(name,str) and re.fullmatch(r"(?:BIOVIA )?Materials Studio (?:2024|24\.1)(?: \(x64\))?",name,re.I):
                                    loc=winreg.QueryValueEx(item,"InstallLocation")[0]
                                    if isinstance(loc,str) and loc.strip(): yield Path(os.path.expandvars(loc.strip().strip('"')))
                        except OSError:
                            continue
            except OSError:
                continue
    for key in ("ProgramFiles","ProgramFiles(x86)","ProgramW6432"):
        if os.environ.get(key):
            for folder in ("BIOVIA","Accelrys","Dassault Systemes",""):
                yield Path(os.environ[key])/folder

def discover(root=None):
    if os.name!='nt':
        raise ValueError("本程序适用于 Windows 上的 Materials Studio 24.1。")
    override=root or os.environ.get("MS2024_HOME")
    paths=[Path(override.strip().strip('"'))] if override else locations()
    valid=set()
    for location in paths:
        if str(location).startswith("\\\\"):
            continue
        for path in (location,location/"Materials Studio 24.1"):
            if (path/"bin"/"MatStudio.exe").is_file() and (path/"share"/"Commands").is_dir():
                valid.add(path.resolve())
    if len(valid)!=1:
        reason="未找到客户端" if not valid else "检测到多个客户端"
        raise ValueError(reason+"，请用 --root 或 MS2024_HOME 指定同时含 bin 与 share 的本地客户端目录。")
    return valid.pop()
