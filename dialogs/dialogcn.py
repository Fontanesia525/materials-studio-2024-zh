"""Offline Chinese companion for Materials Studio. Python 3.10+, tkinter, Windows."""
from __future__ import annotations
import argparse
import ctypes as ct
from ctypes import wintypes as wt
import json
from pathlib import Path
import queue
import re
import sys
import threading
import time
import unicodedata

ROOT = Path(__file__).resolve().parent
BASE = ROOT / 'terms_base.json'
MAIN = ROOT / 'terms.json'
MAX_LABEL = 156


def normalize(label):
    s = unicodedata.normalize('NFKC', label)
    s = re.sub(r'\(&[a-zA-Z0-9]\)', '', s)
    s = re.sub(r'(?<!&)&(?=[a-zA-Z0-9])', '', s).replace('&&', '&')
    s = s.replace('−', '-').replace('–', '-')
    s = re.sub(r'[\u200b-\u200f\ufeff]', '', s)
    return ' '.join(s.split()).strip(' \t.:…').casefold()


def load_terms():
    entries = {}
    paths = ([BASE] if BASE.exists() else []) + sorted(
        p for p in ROOT.glob('terms_*.json') if p != BASE
    ) + ([MAIN] if MAIN.exists() else [])
    for path in paths:
        data = json.loads(path.read_text(encoding='utf-8-sig'))
        if not isinstance(data, dict):
            raise ValueError(path.name + ' 应是英文和中文逐项对应的 JSON 对象。')
        for en, cn in data.items():
            if not isinstance(cn, str) or not cn.strip() or not normalize(en):
                raise ValueError(path.name + ' 中存在空白或非文字词条。')
            entries[normalize(en)] = (en.strip(), cn.strip())
    if not entries:
        raise ValueError('未找到可用的词典。请将程序与词典文件解压至同一目录。')
    return entries


def find_terms(terms, query):
    query = normalize(query)
    tokens = query.split()
    out = []
    for key, (en, cn) in terms.items():
        combined = key + ' ' + normalize(cn)
        if all(t in combined for t in tokens):
            tier = (0 if key == query else 1 if key.startswith(query) else
                    2 if query in key else 3)
            out.append((tier, key))
    return tuple(k for _, k in sorted(out))


def match(terms, label):
    key = normalize(label)
    if key in terms:
        return key
    # A unit suffix is common on numerical settings. Do not guess other labels.
    unitless = re.sub(r'\s*[\[(](?:å|angstrom|ev|mev|ev/å|ha|ry|k|gpa|mpa|ps|fs|nm|%|kcal/mol|kj/mol|cm-1)[\])]$', '', key)
    return unitless if unitless in terms else None


def allowed(name):
    # Static and Button also cover group boxes and check/radio controls.
    return bool(re.fullmatch(r'(?:windowsforms\d+\.)(?:static|button)\.app\..+|static|button',
                             name, re.IGNORECASE))


class Reader:
    """Inspect only visible Static/Button children in the foreground MatStudio process."""
    def __init__(self, terms):
        self.terms = terms
        user = ct.WinDLL('user32', use_last_error=True)
        kernel = ct.WinDLL('kernel32', use_last_error=True)
        self.enum_cb = ct.WINFUNCTYPE(wt.BOOL, wt.HWND, wt.LPARAM)

        def func(lib, symbol, argtypes, restype=wt.BOOL):
            fn = getattr(lib, symbol)
            fn.argtypes = argtypes
            fn.restype = restype
            return fn

        self.active = func(user, 'GetForegroundWindow', [], wt.HWND)
        self.pid = func(user, 'GetWindowThreadProcessId', [wt.HWND, ct.POINTER(wt.DWORD)], wt.DWORD)
        self.open = func(kernel, 'OpenProcess', [wt.DWORD, wt.BOOL, wt.DWORD], wt.HANDLE)
        self.path = func(kernel, 'QueryFullProcessImageNameW',
                         [wt.HANDLE, wt.DWORD, wt.LPWSTR, ct.POINTER(wt.DWORD)])
        self.close = func(kernel, 'CloseHandle', [wt.HANDLE])
        self.enum = func(user, 'EnumChildWindows', [wt.HWND, self.enum_cb, wt.LPARAM])
        self.visible = func(user, 'IsWindowVisible', [wt.HWND])
        self.cls = func(user, 'GetClassNameW', [wt.HWND, wt.LPWSTR, ct.c_int], ct.c_int)
        self.get = func(user, 'SendMessageTimeoutW',
                        [wt.HWND, wt.UINT, wt.WPARAM, wt.LPARAM, wt.UINT, wt.UINT,
                         ct.POINTER(ct.c_size_t)], ct.c_ssize_t)

    def process(self, hwnd):
        pid = wt.DWORD(0)
        if hwnd:
            self.pid(hwnd, ct.byref(pid))
        return pid.value

    def is_ms(self, pid):
        # Query only the foreground process's executable name. No command line or title.
        h = self.open(0x1000, False, pid) if pid else None
        if not h:
            return False
        try:
            path = ct.create_unicode_buffer(32768)
            n = wt.DWORD(len(path))
            return bool(self.path(h, 0, path, ct.byref(n)) and
                        Path(path.value).resolve().name.casefold() == 'matstudio.exe')
        finally:
            self.close(h)

    def scan(self, paused):
        hwnd = self.active()
        pid = self.process(hwnd)
        if not self.is_ms(pid):
            return None
        found = {}
        end = time.monotonic() + 0.35

        @self.enum_cb
        def visit(child, unused):
            if paused.is_set() or time.monotonic() > end or hwnd != self.active():
                return False
            if self.process(child) != pid or not self.visible(child):
                return True
            name = ct.create_unicode_buffer(128)
            if not self.cls(child, name, len(name)) or not allowed(name.value):
                return True
            # WM_GETTEXT, short timeout, abort if hung or target vanishes.
            label = ct.create_unicode_buffer(MAX_LABEL + 2)
            size = ct.c_size_t()
            if self.get(child, 0x000D, len(label), ct.addressof(label), 0x23, 42, ct.byref(size)):
                if 0 < size.value <= MAX_LABEL:
                    key = match(self.terms, label.value)
                    if key:
                        found[key] = None
            return True

        self.enum(hwnd, visit, 0)
        if paused.is_set() or hwnd != self.active() or self.process(hwnd) != pid:
            return None
        return tuple(found)


class App:
    def __init__(self, root, terms, test=False):
        import tkinter as tk
        from tkinter import ttk
        self.root, self.terms = root, terms
        self.test = test
        self.stop, self.paused = threading.Event(), threading.Event()
        self.work = queue.Queue(maxsize=1)
        self.keys = ()
        self.mode = 'wait'
        self.full = tuple(sorted(terms))
        self.query = tk.StringVar()
        self.auto = tk.BooleanVar(value=True)
        self.pin = tk.BooleanVar(value=True)
        self.show_all = tk.BooleanVar(value=False)
        self.status = tk.StringVar()

        self.items = ()
        self.fg, self.accent, self.paper = '#16364A', '#006D68', '#F4F8FA'
        root.title('MS 2024  ·  对话框中文助手')
        root.configure(background=self.paper)
        if not test:
            root.attributes('-topmost', True)
        self.scale = max(1, root.winfo_fpixels('1i') / 96)
        px = lambda n: int(n*self.scale)
        area = wt.RECT()
        if not ct.windll.user32.SystemParametersInfoW(48, 0, ct.byref(area), 0):
            area.right = root.winfo_screenwidth()
            area.bottom = root.winfo_screenheight()
        width = min(px(462), area.right - area.left - 24)
        height = min(px(555), area.bottom - area.top - 64)
        root.geometry(f'{width}x{height}+{max(0,area.right-width-20)}+{max(0,area.top+36)}')
        root.minsize(min(width, px(330)), min(height, px(405)))
        root.columnconfigure(0, weight=1)
        root.rowconfigure(4, weight=1)
        font = 'Microsoft YaHei UI'
        st = ttk.Style()
        st.theme_use('clam')
        st.configure('.', font=(font, 10), background=self.paper, foreground=self.fg)
        st.configure('TCheckbutton', background=self.paper, foreground=self.fg, padding=1)
        st.configure('TEntry', fieldbackground='white', padding=5, insertcolor=self.fg)
        st.configure('TButton', background='#E3EDEF', foreground=self.fg, padding=(6,4))
        st.configure('Treeview', background='#FFFFFF', fieldbackground='#FFFFFF',
                     rowheight=px(29), borderwidth=0, foreground=self.fg)
        st.configure('Treeview.Heading', background='#D6E8EB', foreground=self.fg,
                     font=(font, 9, 'bold'), padding=(4,5))
        st.map('Treeview', background=[('selected', self.accent)],
               foreground=[('selected', 'white')])
        bar = tk.Frame(root, background=self.fg)
        bar.grid(row=0,column=0,sticky='ew')
        tk.Label(bar, text='对话框中文助手', font=(font, 13,'bold'), bg=self.fg,
                 fg='white').pack(side='left', padx=12,pady=8)
        tk.Label(bar, text='MS 2024   /   离线', bg=self.fg, fg='#AFDFD8',
                 font=(font,9)).pack(side='right', padx=12)
        options = ttk.Frame(root)
        options.grid(row=1, column=0, sticky='ew', padx=12, pady=(8,3))
        for name, var, cb in [('跟随窗口', self.auto, self.toggle),
                              ('全部词条', self.show_all, self.refresh),
                              ('置顶', self.pin, lambda: root.attributes('-topmost', self.pin.get()))]:
            ttk.Checkbutton(options, text=name, variable=var, command=cb).pack(side='left',padx=(0,9))
        inputbar = ttk.Frame(root)
        inputbar.grid(row=2,column=0,sticky='ew',padx=12,pady=4)
        inputbar.columnconfigure(0,weight=1)
        self.entry = ttk.Entry(inputbar, textvariable=self.query, font=(font,10))
        self.entry.grid(row=0,column=0,sticky='ew')
        ttk.Button(inputbar, text='清空', width=5, command=self.clear).grid(row=0,column=1,padx=(6,0))
        self.info = ttk.Label(root, textvariable=self.status, font=(font,9), foreground=self.accent,
                              wraplength=width-32, justify='left')
        self.info.grid(row=3,column=0,sticky='ew',padx=13,pady=(2,5))
        f = ttk.Frame(root)
        f.grid(row=4,column=0,sticky='nsew',padx=12,pady=2)
        f.columnconfigure(0, weight=1)
        f.rowconfigure(0, weight=1)
        self.list = ttk.Treeview(f, show='headings',columns=('en','cn'),selectmode='browse',height=4)
        for col, text in [('en','英文标签'), ('cn','中文释义')]:
            self.list.heading(col,text=text,anchor='w')
            self.list.column(col, width=(width-55)//2, minwidth=56, stretch=True)
        scroll = ttk.Scrollbar(f,orient='vertical',command=self.list.yview)
        self.list.configure(yscrollcommand=scroll.set)
        self.list.grid(row=0,column=0,sticky='nsew')
        scroll.grid(row=0,column=1,sticky='ns')
        self.list.tag_configure('odd',background='#EDF4F6')
        self.list.bind('<<TreeviewSelect>>',self.detail)
        self.bottom = tk.Text(root,font=(font,10),bg='#E2F1EF',fg=self.fg,wrap='word',height=4,
                              relief='flat',padx=8,pady=5,highlightthickness=0,width=20,
                              state='disabled',cursor='xterm')
        self.bottom.grid(row=5,column=0,sticky='ew',padx=12,pady=(5,10))
        self.query.trace_add('write',lambda *_: self.refresh())
        root.bind('<Control-f>', self.focus)
        root.bind('<Escape>', self.clear)
        root.bind('<Configure>', self.resize)
        root.protocol('WM_DELETE_WINDOW', self.quit)
        self.refresh()
        if not test:
            threading.Thread(target=self.worker, daemon=True).start()
            root.after(200,self.poll)

    def resize(self, event):
        if event.widget == self.root:
            self.info.configure(wraplength=max(80,event.width-32))

    def worker(self):
        try:
            reader = Reader(self.terms)
            while not self.stop.is_set():
                if not self.paused.is_set():
                    r = reader.scan(self.paused)
                    if not self.paused.is_set() and self.work.empty():
                        self.work.put_nowait(r)
                if self.stop.wait(1.25):
                    break
        except Exception:
            if self.work.empty():
                self.work.put_nowait('unavailable')

    def poll(self):
        try:
            r = self.work.get_nowait()
            if self.auto.get():
                mode = 'unavailable' if r=='unavailable' else 'wait' if r is None else 'active'
                keys = r if mode=='active' else self.keys
                if keys != self.keys or self.mode != mode:
                    self.mode, self.keys = mode, keys
                    if not self.query.get() and not self.show_all.get():
                        self.refresh()
        except queue.Empty:
            pass
        self.root.after(200, self.poll)

    def toggle(self):
        if self.auto.get():
            self.paused.clear()
            self.mode='wait'
        else:
            self.paused.set()
            self.mode='paused'
        self.refresh()

    def focus(self, _=None):
        self.entry.focus_set()
        self.entry.selection_range(0,'end')
        return 'break'

    def clear(self, _=None):
        self.show_all.set(False)
        self.query.set('')
        return self.focus()

    def detail(self, _=None):
        selected = self.list.selection()
        if selected and int(selected[0]) < len(self.items):
            en, cn = self.terms[self.items[int(selected[0])]]
            s = en + '\n' + cn
        elif self.query.get().strip():
            s = '没有符合的词条。请尝试较短的英文或中文关键词。'
        else:
            s = '在 MS 中打开对话框即可尝试跟读。\n若控件没有公开文字，可按 Ctrl+F 搜索。按 Esc 返回跟读。'
        self.bottom.configure(state='normal')
        self.bottom.delete('1.0','end')
        self.bottom.insert('1.0',s)
        self.bottom.configure(state='disabled')

    def refresh(self):
        query = self.query.get().strip()
        if query:
            keys = find_terms(self.terms,query)
            msg = f'检索到 {len(keys)} 条  ·  Esc 返回跟读'
        elif self.show_all.get():
            keys = self.full
            msg = f'本地词典共 {len(keys)} 条  ·  Ctrl+F 搜索中英文或缩写'
        else:
            keys = self.keys
            msg = {'wait': '等待 MS 窗口' + ('，保留上次匹配' if keys else '  ·  可直接输入中英文或缩写'),
                   'active': f'当前窗口匹配 {len(keys)} 条  ·  Ctrl+F 检索词典',
                   'paused': '已暂停跟读  ·  仍可检索完整词典',
                   'unavailable': '跟读暂不可用，仍可输入关键词检索'}[self.mode]
        self.status.set(msg)
        if keys!=self.items:
            self.items=keys
            children=self.list.get_children()
            if children:
                self.list.delete(*children)
            for i,k in enumerate(keys):
                self.list.insert('', 'end', iid=str(i), values=self.terms[k],
                                 tags=('odd',) if i%2 else ())
            if keys:
                self.list.selection_set('0')
                self.list.focus('0')
                self.list.yview_moveto(0)
        self.detail()

    def quit(self):
        self.paused.set()
        self.stop.set()
        self.root.destroy()


def self_test(terms):
    assert not allowed('Edit') and not allowed('WindowsForms10.EDIT.app.0.a')
    assert not allowed('SysListView32') and not allowed('RichEdit20W')
    assert allowed('WindowsForms10.STATIC.app.0.abc_r5_ad1')
    assert allowed('Static') and allowed('Button')
    assert match(terms, '&Cancel...') == 'cancel'
    assert match(terms, 'Temperature (K):') == ('temperature (k)' if 'temperature (k)' in terms else 'temperature')
    assert match({'temperature': True}, 'Temperature (K):') == 'temperature'
    assert match(terms, '前缀 Temperature 927') is None
    assert 'dft' in find_terms(terms, 'DFT')
    reader = Reader(terms)
    assert not reader.is_ms(0) and not reader.is_ms(__import__('os').getpid())
    import tkinter as tk
    root = tk.Tk()
    root.withdraw()
    app = App(root,terms,test=True)
    app.query.set('DFT')
    assert len(app.list.get_children()) >= 1
    app.clear()
    app.show_all.set(True)
    app.refresh()
    assert len(app.list.get_children()) == len(terms)
    app.auto.set(False)
    app.toggle()
    assert app.paused.is_set()
    root.update_idletasks()
    app.quit()
    print(f'自检通过，已载入 {len(terms)} 个去重词条。没有读取 MS 或其他程序的窗口文字。')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--self-test',action='store_true')
    args = parser.parse_args()
    if sys.platform!='win32':
        raise SystemExit('此助手需要 Windows。')
    terms = load_terms()
    if args.self_test:
        self_test(terms)
        return
    try:
        ct.windll.user32.SetProcessDPIAware()
    except AttributeError:
        pass
    import tkinter as tk
    root = tk.Tk()
    App(root, terms)
    root.mainloop()


if __name__=='__main__':
    main()
