"""Display texts only. Short Chinese captions, descriptive bilingual tooltips."""
import re
import base

# A name followed by a description denotes a product or a file type.
# No invented expansions of product names or filename extensions.
MODULES = {
    "Adsorption Locator": ("吸附位点搜索", "Adsorption site search"),
    "Amorphous Cell": ("非晶胞构建", "Amorphous cell construction"),
    "Analog Builder": ("类似物构建", "Molecular analog construction"),
    "Blends": ("共混相容性", "Blend miscibility"),
    "Cantera": ("反应动力学", "Chemical kinetics"),
    "CASTEP": ("平面波第一性原理", "Cambridge Serial Total Energy Package"),
    "Conformers": ("构象搜索", "Conformational search"),
    "CCDC": ("剑桥晶体数据中心", "Cambridge Crystallographic Data Centre"),
    "ConQuest": ("晶体数据库检索", "Crystal structure database search"),
    "DFTB+": ("密度泛函紧束缚", "Density Functional Tight Binding"),
    "DMol3": ("数值原子轨道密度泛函", "Numerical atomic-orbital density functional theory"),
    "Forcite": ("经典力场模拟", "Classical forcefield simulation"),
    "Gaussian": ("量子化学计算", "Quantum chemistry calculations"),
    "GULP": ("通用晶格模拟", "General Utility Lattice Program"),
    "Kinetix": ("动力学蒙特卡洛", "Kinetic Monte Carlo"),
    "Mesocite": ("介观粒子模拟", "Particle-based mesoscale simulation"),
    "MesoDyn": ("介观动力学", "Mesoscale dynamics"),
    "Morphology": ("晶体形貌预测", "Crystal morphology prediction"),
    "ONETEP": ("线性标度密度泛函", "Order-N Electronic Total Energy Package"),
    "Polymorph": ("多晶型预测", "Crystal polymorph prediction"),
    "QMERA": ("量子力学与分子力学耦合", "Hybrid Quantum Mechanics / Molecular Mechanics"),
    "Reflex": ("粉末衍射分析", "Powder diffraction analysis"),
    "Sorption": ("吸附模拟", "Sorption simulation"),
    "Synthia": ("聚合物性质预测", "Polymer property prediction"),
    "VAMP": ("半经验量子化学", "Vectorized AMPAC / semiempirical quantum chemistry"),
    "Pipeline Pilot": ("流程平台", "Scientific workflow platform"),
    "MS Martini 3": ("粗粒化力场", "Materials Studio Martini 3 coarse-grained force field"),
}
GLOSSARY = {
    **MODULES,
    "3D": ("三维", "Three-dimensional"),
    "URL": ("统一资源定位符", "Uniform Resource Locator"),
    "HTML": ("超文本标记语言", "HyperText Markup Language"),
    "ID": ("标识符", "Identifier"),
    "FTP": ("文件传输协议", "File Transfer Protocol"),
    "MS": ("材料模拟软件", "Materials Studio"),
    "BIOVIA": ("达索系统旗下品牌", "Dassault Systèmes brand"),
    "Perl": ("脚本语言", "Scripting language"),
    "QSAR": ("定量构效关系", "Quantitative Structure–Activity Relationship"),
    "QPA": ("定量物相分析", "Quantitative Phase Analysis"),
    "PES": ("势能面", "Potential Energy Surface"),
    "EAM": ("嵌入原子法", "Embedded Atom Method"),
    "OFF": ("力场文件 .off", "Forcefield file"),
    "XSD": ("结构文档 .xsd", "Materials Studio structure document"),
    "XTD": ("轨迹文档 .xtd", "Materials Studio trajectory document"),
    "DACF": ("偶极自相关函数", "Dipole Autocorrelation Function"),
    "LST": ("线性同步转变", "Linear Synchronous Transit"),
    "H-bond": ("氢键", "Hydrogen bond"),
    "P1": ("一号空间群，仅保留平移对称性", "Space group No. 1"),
    "sp": ("直线形杂化", "Linear hybridization"),
    "sp2": ("平面三角形杂化", "Trigonal planar hybridization"),
    "sp3": ("四面体杂化", "Tetrahedral hybridization"),
}
POPUPS = {
    **base.MAIN, "Actions":"操作", "Materials Studio Scripts":"材料模拟脚本",
    "DFTB+ Parameterization":"DFTB+ 密度泛函紧束缚参数化",
    "MS Martini 3 Tools":"MS Martini 3 粗粒化工具",
    "Permittivity Spectrum":"介电常数谱", "Data Reduction":"数据降维",
    **{k:k+"（"+cn+"）" for k,(cn,en) in MODULES.items() if k not in (
        'DMol3','Analog Builder','ConQuest','Pipeline Pilot','MS Martini 3')},
    "DMol&3":"DMol&3（数值原子轨道密度泛函）",
}
# These popup names are programmatic keys in toolbar or context-menu hosts.
TECH = re.compile(r'(?:[Nn]one|popup\w+|\w+Popup|SBContainer\.\w+Ctrl|SM\w+\.(?:AC)?Extension|SortBy|ScriptJob|QSARJob)\Z')
MNEM = re.compile(r'&([A-Za-z0-9])')
def mnemonic(s):
    return tuple(x.upper() for x in MNEM.findall(s.replace("&&","")))

def keycap(old, new):
    hotkey = mnemonic(old)
    if hotkey and not mnemonic(new):
        new += "".join("(&"+key+")" for key in hotkey)
    if mnemonic(new)!=hotkey:
        raise ValueError("访问键不匹配 "+old)
    return new

def popup(old):
    if old in POPUPS:
        return keycap(old, POPUPS[old])
    if TECH.fullmatch(old):
        return old
    raise ValueError("未识别分组 "+old)

OVERRIDES = {
    **{k:k+"（"+cn+"）" for k,(cn,en) in MODULES.items()},
    "3D Atomistic Document":"三维原子结构文档",
    "3D Atomistic Collection Document":"三维原子结构集合文档",
    "Extract To Atomistic Documents":"提取为原子结构文档",
    "HTML Document":"HTML 网页文档",
    "HTML Formatting":"HTML 网页格式",
    "HTML &Formatting":"HTML 网页格式",
    "HTML Tables":"HTML 网页表格",
    "HTML Ta&bles":"HTML 网页表格",
    "Import URL...":"从 URL 网址导入",
    "Job Id":"作业 ID（编号）",
    "About Materials Studio":"关于 Materials Studio",
    "Materials Studio Home &Page":"Materials Studio 主页",
    "BIOVIA on the Web":"BIOVIA 官网",
    "BIOVIA Support":"BIOVIA 技术支持",
    "BIOVIA Community":"BIOVIA 用户社区",
    "Select Symmetry Images":"选择对称等价像",
    "QSAR Models":"QSAR 定量构效关系模型",
    "QSAR Job...":"QSAR 定量构效关系作业",
    "Powder QPA":"QPA 粉末定量物相分析",
    "MS Martini 3 Forcefield Generator":"MS Martini 3 生成粗粒化力场",
    "MS Martini 3 Merge Forcefield Files":"MS Martini 3 合并力场文件",
    "MS Martini 3 Coarse Grainer":"MS Martini 3 粗粒化建模",
    "DFTB+ Generate Electronic Parameters":"DFTB+ 生成电子参数",
    "DFTB+ Electronic Evaluation":"DFTB+ 电子参数评估",
    "DFTB+ Final Evaluation":"DFTB+ 最终评估",
    "DFTB+ Merge Parameters":"DFTB+ 合并参数",
    "DMol3 PES Scan":"DMol3 势能面扫描（PES）",
    "Multiple Trajectory DACF":"多轨迹偶极自相关函数（DACF）",
    "Convert EAM to OFF":"将 EAM 嵌入原子势转为 OFF 力场",
    "ConQuest Search":"ConQuest 晶体结构检索",
    "Pipeline Pilot Protocols":"Pipeline Pilot 工作流程",
    "Make P1":"转为 P1 空间群",
    "Arrange spins":"设置非共线自旋",
    "Reaction Preview":"反应路径预览（LST）",
    "sp (Linear)":"sp 杂化（直线形）",
    "sp&2 (Trigonal)":"sp&2 杂化（平面三角形）",
    "sp&3 (Tetrahedral)":"sp&3 杂化（四面体）",
    "Align Horizontal":"水平对齐",
    "Align Vertical":"垂直对齐",
    "Chart Selection Mode":"图表选择模式",
    "Chart Zoom Mode":"图表缩放模式",
    "Chart Translation Mode":"图表平移模式",
    "Chart Marker Mode":"图表标记模式",
    "Align With View YZ Plane":"与视图 YZ 平面对齐",
    "Insert Mode":"插入模式",
    "Rock":"绕 Y 轴摆动",
    "Roll":"绕 X 轴旋转",
    "Rock && Roll":"摆动与旋转",
    "Rock & Roll":"摆动与旋转",
    "Charges":"分配电荷",
    "Supercell":"构建超胞",
    "Convert To Kekule":"转为凯库勒式",
    "Unique Bond Lengths and Angles":"不等价键长与键角",
    "Study Table Document":"研究表文档",
    "Powder Crystallinity":"粉末结晶度分析",
    "Build Vacuum Slab...":"构建真空层",
    "Periodic Range":"周期显示范围",
    "Undo":"撤销", "Redo":"重做",
    **{str(i)+' '+en:str(i)+' '+cn for i in range(1,10) for en,cn in (
        ("File","文件"),("Project","项目"),("Window","窗口"))},
    **{"&Variable"+str(i):"自选元素 "+str(i) for i in (1,2,3)},
}
def caption(old, labels):
    translated=OVERRIDES.get(old) or labels[old]
    return keycap(old,translated)+("…" if old.endswith("...") else "")

TIP_OVERRIDES = {
    "Open Recent File":"打开最近使用的文件",
    "Open Recent Project":"打开最近使用的项目",
    "Activate Window":"切换到此窗口",
    "Close All Windows":"关闭所有窗口",
    "BIOVIA Online Support":"访问 BIOVIA 在线技术支持",
    "Insert Number of Pages":"插入总页数",
    "Insert Document Title":"插入文档标题",
    "Sorts by date created":"按创建日期排序",
    "Sorts by name":"按名称排序",
    "Insert/Overwrite":"切换插入与改写模式",
    "Insert Column Left":"在左侧插入列",
    "Insert Column Right":"在右侧插入列",
    "Insert Row Above":"在上方插入行",
    "Insert Row Below":"在下方插入行",
    "Insert Sheet Left":"在左侧插入工作表",
    "Insert Sheet Right":"在右侧插入工作表",
    "Lock Columns":"锁定列", "Unlock Columns":"解锁列",
    "Step Detail View Backward":"在详情视图中后退一步",
    "Step Detail View Forward":"在详情视图中前进一步",
    "Commit Edit To Study Table":"将修改提交到研究表",
    "Largest Font":"最大字号", "Larger Font":"较大字号",
    "Medium Font":"中等字号", "Smaller Font":"较小字号", "Smallest Font":"最小字号",
    "Align With View X Axis":"与视图 X 轴对齐",
    "Align With View Y Axis":"与视图 Y 轴对齐",
    "Align With View Z Axis":"与视图 Z 轴对齐",
    "Align With View XY Plane":"与视图 XY 平面对齐",
    "Align With View ZX Plane":"与视图 ZX 平面对齐",
    "Scripting Toolbar":"显示或隐藏脚本工具栏",
    "Construct an amorphous cell":"用旧版工具构建非晶胞",
    "Animation Mode":"设置动画模式", "Amimation Options":"设置动画选项",
    "Amimation Defaults":"恢复动画默认设置", "Loop at end to start":"播放至末帧后从头开始",
    "Reverse at end of animation":"播放至末帧后反向播放",
    "Stop at end":"播放至末帧时停止",
    "Manage document library and custom user actions":"管理文档库和自定义操作",
    "Element default properties":"查看元素的默认属性",
    "Trajectory Analysis":"轨迹分析",
    "Upload Files to Server via  FTP":"通过 FTP 上传文件至服务器",
    "Assign Motion Groups":"分配运动组",
    "Review Electronic Configuration":"查看电子排布",
    "Find Equivalent Atoms in two 3d Model documents":"查找两个三维模型中的等价原子",
    "Extract To XSD":"提取为三维原子结构文档",
    "Create top and bottom electrodes":"创建上下电极",
    "Filter Selection":"按选中项筛选",
    "Filter Inverse Selection":"按未选中项筛选",
    "Calculate Models":"计算模型",
    "Analyzes vibrational modes of 3d structures":"分析三维结构的振动模式",
    "Edit 3d model sets":"编辑三维模型的集合",
    "Find patterns in 3d model":"查找三维模型中的结构模式",
    "Create Restraints":"创建限制势",
    "Edit Fixed Atom Constraints":"编辑固定原子约束",
    "Modify constraints":"修改约束条件",
    "Element used to sketch":"选择绘制元素",
    "Variable":"选择自定义元素",
    "Measure/Change Distance":"测量或修改距离",
    "Measure/Change Angle":"测量或修改键角",
    "Measure/Change Torsion":"测量或修改二面角",
    "Create Centroid":"创建几何中心",
    "Create Best Fit Line":"创建最佳拟合直线",
    "Create Best Fit Plane":"创建最佳拟合平面",
    "Create Principal Axes":"创建主轴",
    "Create and remove vectors":"创建或移除矢量",
    "Volume Visualization Toolbar":"显示或隐藏体数据可视化工具栏",
    "Fit Slices":"拟合切片",
}
SPECIAL = {
    "Import URL...":("URL",), "Job Id":("ID",), "File Transfer":("FTP",),
    "Perl Script Document":("Perl",), "Pipeline Pilot Protocols":("Pipeline Pilot",),
    "Powder QPA":("QPA",), "Statistics of H-Bonds":("H-bond",),
    "DMol3 PES Scan":("PES","DMol3"), "Multiple Trajectory DACF":("DACF","XTD"),
    "Convert EAM to OFF":("EAM","OFF"), "Permittivity Loss Spectrum":("DACF","XTD"),
    "Polymorph Prediction":("Polymorph",), "Boltzmann Inversion":("XTD",),
    "Reaction Preview":("LST",), "sp (Linear)":("sp",), "sp&2 (Trigonal)":("sp2",),
    "sp&3 (Tetrahedral)":("sp3",), "Make P1":("P1",), "Arrange spins":("P1",),
    "Extract To Atomistic Documents":("XSD",), "Create Bead Mapping":("XSD",),
    "ConQuest Search":("ConQuest",), "MS Martini 3 Forcefield Generator":("MS Martini 3","XSD"),
    "MS Martini 3 Coarse Grainer":("MS Martini 3","XSD"),
}
def tooltip(a, label, owner):
    old, tip = a['TEXT'], a['TOOLTIP']
    plain=re.sub(r'\(&\w\)', '', label).replace('&','').rstrip('…')
    lead=TIP_OVERRIDES.get(tip,plain)
    if tip.startswith('New ') and old.endswith('Document'):
        lead='新建'+plain
    if tip.startswith('Toggle ') and not old.startswith('Toggle '):
        lead="显示或隐藏"+(" " if plain[0].isascii() else "")+plain+("工具栏" if tip.endswith(" Toolbar") else "")
    if tip.startswith('3D Viewer '):
        lead="三维视图 · "+plain
    if tip in ('Run script', 'Run user script'):
        lead='运行脚本 · '+plain
    if old=="Best Fit" and tip=="Create Slices":
        lead="创建最佳拟合切片"
    if old.startswith("Parallel to "):
        lead=("创建切片，" if tip.startswith("Create") else "对齐切片，")+plain
    keys=list(SPECIAL.get(old,()))
    if old in MODULES:
        keys=[old]
        lead="模块工具" if a.get("CATEGORY")=="Module" else "打开工具"
    elif old.startswith(('DFTB+ ','MS Martini 3 ','QSAR ','BIOVIA ','HTML ')):
        if not keys:
            keys=["MS Martini 3" if old.startswith("MS Martini 3") else old.split()[0]]
    elif old.startswith("3D ") or "3d " in tip.lower():
        keys=["3D"]
    elif owner and (old in ('Calculation','Analysis','Save Settings...') or owner in a['STATUS']):
        keys=[owner]
    if not keys:
        return lead
    if old.startswith("MS Martini"):
        lead=plain.removeprefix("MS Martini 3 ")
        keys=["MS Martini 3"]
    if old=="DMol3 PES Scan":
        lead="DMol3 势能面扫描"
        keys=["PES"]
    if old=="Multiple Trajectory DACF":
        lead="多轨迹平均"
        keys=["DACF"]
    if old=="Permittivity Loss Spectrum":
        lead="拟合介电损耗谱"
        keys=["DACF"]
    if old=="Convert EAM to OFF":
        lead="转换力场格式"
    parts=[lead]
    for key in keys:
        short, longname=GLOSSARY[key]
        parts.append(key+' · '+longname+'（'+short+'）')
    return ' | '.join(parts)
