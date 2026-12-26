"""Offline MS 24.1 Chinese localization. Only the two version-checked XML sets are writable."""
import argparse,os,sys,threading,subprocess,queue
from pathlib import Path
BASE=Path(__file__).resolve().parent
sys.path.insert(0,str(BASE/'menu'))
sys.path.insert(0,str(BASE/'params'))
import full,base,paramcn
MENU=base.BACKUP
PARAM=paramcn.HERE/'backup'

def perform(action,folder=None):
    root=base.discover(folder)
    print('客户端',root,flush=True)
    commands=root/'share'/'Commands'
    full.safe_path(root/'share')
    full.safe_path(commands)
    if BASE.is_relative_to(root):
        raise ValueError('请把整套工具移到 Materials Studio 安装目录之外。')
    checkpoint=MENU if MENU.exists() else commands
    ms,stats,state=full.prepare(commands,checkpoint)
    print(f'菜单资源已核验。{state}，{stats["ITEM"]} 项命令、{stats["TOOLBAR"]} 处工具栏标题、{stats["POPUP"]} 处菜单分组。',flush=True)
    _,_,ps,total,saved=paramcn.prepare(root,PARAM)
    used=sum(now!=original for now,original,target in ps.values())
    supported=sum(original!=target for now,original,target in ps.values())
    print(f'参数文件已核验。{total} 处说明，已写入中文的文件数为 {used} / {supported}。',flush=True)
    if action=='check':return
    if action not in ('apply','restore'):raise ValueError('不支持的操作')
    if base.running():raise RuntimeError('请保存工作，完全退出 Materials Studio 后再操作。')
    before=next((key for key in ('restore','apply') if all(now==opt[key] for now,opt in ms.values())),None)
    if before is None:
        raise ValueError('原版和中文菜单混用，请先用 menu/full.py restore 还原原版菜单。')
    if action=='apply':
        if not MENU.exists():full.original_backup(MENU,ms)
        if not saved:paramcn.snapshot(PARAM,ps)
        full.prepare(commands,MENU)
        paramcn.prepare(root,PARAM)
        print('两组英文原件均已备份并复核。请保留本工具目录。',flush=True)
    full.run(action,str(root))
    try:
        paramcn.run(action,root,PARAM)
    except BaseException:
        if before!=action:
            print('参数阶段未完成，正在将菜单恢复至本次操作前的状态。',flush=True)
            full.run(before,str(root))
        raise
    print(('已应用简体中文，请重新启动 Materials Studio。' if action=='apply' else '英文原版已还原。'),flush=True)

def gui():
    from tkinter import Tk,Label,Button,Frame,Entry,Text,StringVar,END,DISABLED,NORMAL,filedialog,messagebox
    win=Tk()
    win.title('MS 2024  ·  简体中文工具')
    win.configure(bg='#f0f4f7');win.minsize(660,510)
    win.option_add('*Font',('Microsoft YaHei UI',10))
    band=Frame(win,bg='#12324b');band.pack(fill='x')
    Label(band,text='Materials Studio 2024  |  简体中文',font=('Microsoft YaHei UI',17,'bold'),bg='#12324b',fg='white').pack(anchor='w',padx=25,pady=(17,4))
    Label(band,text='非官方工具   /   Windows  ·  24.1   /   离线使用',bg='#12324b',fg='#b1e3dc').pack(anchor='w',padx=26,pady=(0,16))
    holder=Frame(win,bg='#f0f4f7');holder.pack(fill='both',expand=True,padx=26,pady=16)
    def label(t):Label(holder,bg='#f0f4f7',fg='#25435b',text=t).pack(anchor='w',pady=3)
    label('客户端安装目录（应含 bin 和 share 两个子目录）')
    loc=StringVar(); line=Frame(holder,bg='#f0f4f7');line.pack(fill='x',pady=(4,10))
    e=Entry(line,textvariable=loc,relief='solid',bd=1,fg='#15344a',width=50);e.pack(side='left',expand=True,fill='both')
    def pick():
        d=filedialog.askdirectory(title='选择 Materials Studio 24.1 客户端目录')
        if d:loc.set(d)
    buttons=[]
    def btn(where,caption,callback,bg='#dce6ed',fg='#15344a'):
        b=Button(where,text=caption,command=callback,relief='flat',bg=bg,fg=fg,activebackground='#a8d9d3',cursor='hand2',padx=12,pady=5)
        b.pack(side='left',padx=(0,8));buttons.append(b)
    btn(line,'浏览…',pick)
    label('写入前请保存项目并退出所有 MS 窗口。安装会自动备份英文原件。')
    row=Frame(holder,bg='#f0f4f7');row.pack(fill='x',pady=8)
    feed=Text(holder,height=10,width=67,bg='white',fg='#15344a',wrap='word',relief='flat',padx=12,pady=9,state=DISABLED)
    feed.pack(fill='both',expand=True,pady=(0,8))
    def append(line,reset=False):
        feed.config(state=NORMAL)
        if reset:feed.delete('1.0',END)
        feed.insert(END,line+'\n');feed.see(END);feed.config(state=DISABLED)
    todo=queue.Queue();busy=[False]
    def toggle(value):
        busy[0]=value
        for item in buttons+[e]:item.config(state=DISABLED if value else NORMAL)
    def poll():
        try:
            while True:
                line=todo.get_nowait()
                if isinstance(line,int):
                    toggle(False)
                    if line:append('本次操作未完成，请查看上面的原因。')
                    return
                append(line)
        except queue.Empty:win.after(90,poll)
    def job(mode):
        target=loc.get().strip().strip('"')
        if not target:return pick()
        if mode!='check':
            caption='安装中文' if mode=='apply' else '还原英文'
            if not messagebox.askokcancel(caption,'目标目录\n'+target+'\n\n确认已保存项目并退出软件，继续'+caption+'？'):return
        toggle(True);append('正在检查版本和资源，请稍候…',True)
        def execute():
            try:
                args=[sys.executable,'-I','-B','-X','utf8',str(Path(__file__).resolve()),mode,'--root',target]
                with subprocess.Popen(args,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,encoding='utf8',errors='replace',creationflags=subprocess.CREATE_NO_WINDOW) as p:
                    for line in p.stdout:todo.put(line.rstrip())
                    todo.put(p.wait())
            except Exception as exc:todo.put(str(exc));todo.put(1)
        threading.Thread(target=execute,daemon=False).start();win.after(80,poll)
    btn(row,'检查版本',lambda:job('check'))
    btn(row,'备份并安装中文',lambda:job('apply'),'#00786f','white')
    btn(row,'还原英文',lambda:job('restore'))
    def helper():
        p=Path(sys.executable).with_name('pythonw.exe')
        subprocess.Popen([str(p if p.exists() else sys.executable),'-I','-B','-X','utf8',str(BASE/'dialogs/dialogcn.py')],creationflags=subprocess.CREATE_NO_WINDOW)
    bottom=Frame(holder,bg='#f0f4f7');bottom.pack(fill='x')
    btn(bottom,'双语术语速查 ↗',lambda:os.startfile(str(BASE/'MS2024_zh.html')))
    btn(bottom,'对话框中文助手',helper)
    try:loc.set(str(base.discover()));append('已找到 24.1 客户端。点击“检查版本”可只读验证资源。')
    except ValueError as exc:append(str(exc))
    append('重启 MS 后，选择“文件 → 打开项目”载入 .stp，再从项目树打开 .xsd。')
    append('请保留 menu/backup 和 params/backup 两个文件夹，以便还原。')
    def leave():
        if busy[0]:messagebox.showinfo('正在处理','请等待操作结束再关闭。')
        else:win.destroy()
    win.protocol('WM_DELETE_WINDOW',leave);win.mainloop()

if __name__=='__main__':
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('action',nargs='?',choices=['gui','apply','restore','check'],default='gui')
    ap.add_argument('--root',help='Materials Studio 24.1 client directory')
    args=ap.parse_args()
    try:
        if args.action=='gui':gui()
        else:perform(args.action,args.root)
    except (Exception,KeyboardInterrupt) as exc:
        print('已停止。',exc,flush=True)
        sys.exit(1)
