---
name: pdms-e3d-pml-toolkit
description: PDMS / AVEVA Everything3D (E3D) 的 PML 脚本「生成 + 审查」工具箱。要写或改 .pmlfnc / .pmlobj / .pmlfrm / .pmlcmd / .pmlmac / .dat；要审查别人给的 PML、导入宏、导出脚本、建库宏，找语法错误 / 层次错误 / 属性名错误 / 坐标与单位错位；要做管口与属性导出、批量建模、梯子平台导入时使用。含可执行检查器 scripts/pml_lint.py（27 条规则，按 fnc/macro/command 三种上下文判定）、7 类文件骨架、元素合法父链与几何属性表、坑位清单、审查报告模板与两个完整案例。
agent_created: true
---

# PDMS / E3D PML 脚本工具箱

写的是 **PML2**（不是 PML1）。产出必须能放进 `PMLLIB` 搜索路径，并被 `pml rehash` 索引到。

---

## 0. 先分流：这次是「生成」还是「审查」

| 用户的话 | 走哪条流水线 | 主要产出 |
|---|---|---|
| "写一个 PML / 导出管口 / 批量建模 / 给我个宏" | **§2 生成** | 可编译的脚本 + 自检报告 + 部署话术 |
| "这段 PML 报错了 / 帮我看看这个宏 / 审查一下" | **§3 审查** | 问题清单（带定级与定位）+ 修复补丁 |
| "跑不起来，报 (47,62) / (46,80) / 538 / No current element" | **§3 审查**，从 `references/pitfalls.md` 的「症状 → 根因」倒查 | 定因 + 改法 |
| "优化 / 重构这个脚本" | **§3 审查 → §2 生成** | 审查清单 + 重写版 |

两条流水线共用：**§5 文件规则、§6 上下文对照表、§7 元素层次、§8 高频坑**。

---

## 1. 五条铁律（决定成败，先记住）

1. **上下文决定语法。** 同一句 `handle any` 在函数里合法、在宏里合法、在「命令级输入」里直接报
   `(46,80) Invalid syntax in the current context`。写之前先判上下文，见 **§6**。
2. **层次靠 `NEW` / `END` 栈，不靠变量。** 宏里没有"抓引用再切回来"这回事（`!x = !!ce` 在官方
   3000+ 宏里出现 0 次）；`END` 上弹一层就是父级切换。
3. **命名只走 `NAME /纯名`。** 宏里写 `!!ce.name = 'X'` 会被翻成 gadget 命名路径，
   报 `(46,60) Form/gadget name must begin with letter`；文件名/元素名前导 `/` 只能是**一个**。
4. **坐标参考系是 owner，不是世界。** 嵌套元素（平台→路径→点）用 `POS` 会逐层叠加而错位；
   绝对坐标一律写 `position = object POSITION('E… N… U… WRT WORLD')`。
5. **单位必须显式。** 宏首部 `UNITS mm DISTANCE/BORE`，PML 里数值带单位（`2000mm`、`90deg`），
   字符串里拼出来的裸数按 `.real() * 1mm` 补单位 —— 英制项目差 25.4 倍就是这么来的。

---

## 2. 生成流水线（6 步，逐步交付）

| 步骤 | 做什么 | 判据 / 产出 |
|---|---|---|
| ① 定上下文 | 这份代码最终跑在哪：宏文件、命令级输入、还是编译后函数？ | 落到 §6 的一行 |
| ② 找现成轮子 | 在 `%PMLLIB%` 下 Grep 同类写法（`grep -rl "NEW RLADDR"`、`PMLFILEBROWSER`、`COLLECT ALL`），抄真实调用签名，**不要凭记忆造 API** | 抄到的文件相对路径 + 关键行 |
| ③ 选骨架 | 从 `references/templates.md` 取对应骨架（函数 / 对象 / 窗体 / 命令 / 建模 / 导出 / 宏） | 文件骨架 |
| ④ 填逻辑 | 每次读可能 unset 的属性都套 `handle any … endhandle`；改库脚本加 `UNDOABLE` | 可读代码 |
| ⑤ 过检查闸 | `python scripts/pml_lint.py --context <ctx> <file>`，错误清零；再按 §3-L3/L4 人工核 | 0 error |
| ⑥ 交付话术 | 文件放哪 → `pml rehash`（必要时先删 `pml.index`）→ 命令行怎么触发 → 本脚本的**假设**（单位、方向约定、原点定义、参数含义） | 回复正文 |

第 ⑥ 步必须写清**假设**：BOX 定位原点是角点还是中心、封头高是否含直边、方位角 0° 指哪 —— 这三个是
最常见的"代码没错、结果不对"。

---

## 3. 审查流水线（4 层，逐层收敛）

### L1 机械层（先跑脚本，30 秒）

```bash
# 路径相对本技能目录
python scripts/pml_lint.py --context macro   path/to/x.pmlmac   # 上下文: fnc | macro | command
python scripts/pml_lint.py --json --context fnc a.pmlfnc b.pmlobj
python scripts/pml_lint.py --list-rules                          # 规则码表
python scripts/pml_lint.py --strict examples/*.pmlfnc            # warning 也算失败
```

退出码 `0` = 无 error；`1` = 有 error；`2` = 用法错误 / 文件不存在。规则码见 §4。

### L2 上下文 / 语法层（脚本查不出，必须人看）

- 这份文件被谁执行？`Line: … of Macro` / `of Command/Form Input` 决定合法性表（§6）。
- `define…endxxx`、`setup form…exit`、`frame…exit` 是否闭合（脚本已覆盖，人再扫一遍 `exit`）。
- 字符串定界：含逗号/引号一律 `|…|`；`$!var` 在命令行位是"执行"，在 `|…|` 里才是插值。

### L3 数据层（元素层次 + 属性名）

- 每个 `NEW <TYPE>` 的父元素在该类型的 **Legal Owners** 里吗？（§7 / `references/db-model.md`）
  父级非法时 **PDMS 不报错**，照样建出来 → 表现为"元素在、几何空"。
- 属性名逐字对齐 DMRM：`thickn` 不是 `thickness`、`lPitch` 不是 `pitch`、`headroom` vs `exHeight` 别写反。
- 负基本体（`NCYL/NBOX/…`）是否被限制在自己的 `SUBEQUIPMENT` 里（否则会把兄弟构件一起挖掉）。

### L4 几何 / 坐标 / 单位层（错得最隐蔽）

- 把宏里所有基本体的 **Z 区间列成"低→高"表**，检查：① 分段构件首尾相接、Σ段高 = 本体起始标高；
  ② 没有哪一段跨进别的构件区间。**3D 视图看着正常 ≠ 导出正常**（等径共面会把穿模藏住）。
- `POS` 的参考点按类型定：`CYLI/BOX/CONE` = 几何中心；`EXTRUSION` = 轮廓基准面；
  `RLADDR.position` = 主梯梁顶；`PLTFRM.position` = 板面。写错就是"整体偏半个高度"。
- 方向字符串必须右手系（世界系 `E × N = U`），给两轴即可；别把"上方向"写进 `Z`（管口 Z = 径向朝外）。

### 定级与报告

| 级别 | 含义 | 例子 |
|---|---|---|
| **P0 阻断** | 跑起来就中断 / 建错位置，必须改 | 裸 `VAR`、`//` 双斜杠、命令级输入里写 `ONERROR`、父级非法 |
| **P1 功能错** | 能跑，结果是错的 | footRoom 当底延距、方向反了、单位混、属性名写错被静默忽略 |
| **P2 隐患** | 现在对，换项目/换数据就崩 | 属性读取没有 `handle`、硬编码单位、CSV 无 BOM |
| **P3 规范** | 风格/可维护性 | 缺文件头、命名不统一、魔术数字 |

报告格式（固定四段，`references/review-playbook.md` 有完整模板与示例）：
`结论一句` → `问题清单表（级别|定位|现象|根因|改法）` → `已核对无问题的项` → `修复补丁`

> 审查铁律：**先复现再定因**。没有报错原文/截图就不要猜结论；每条结论都要落到
> "哪个文件的哪一行、哪条语义、哪份文档/源码依据"。

---

## 4. 检查器规则码

| 码 | 级别 | 检查内容 |
|---|---|---|
| PML001 | E | `define/endxxx`、`if/endif`、`do/enddo`、`handle/endhandle`、form `exit` 不配对 |
| PML002 | E | `()` / `[]` 不平衡 |
| PML003 | E | `\|…\|` 定界符奇数（未闭合） |
| PML004 | E | 单行 `'…'` / `"…"` 引号未闭合 |
| PML005 | E | `skip` / `break` 出现在 `do` 循环之外 |
| PML006 | W | `elseif` 缺 `then` |
| PML007 | W | 同一符号重复 `define` |
| PML010 | E | 扩展名含大写（官方要求全小写） |
| PML011 | W | 扩展名不在允许集合 |
| PML012 | W | 缺文件头注释块（`-- File:`） |
| PML013 | I | 文件名与内部主符号不一致 |
| PML020 | **E** | 出现 `//`（路径/名字双斜杠，必崩并中断宏） |
| PML021 | **E** | `NEW` / `END` 栈不平衡（差值 >1 或中途变负） |
| PML022 | E | 基本体（CYLI/BOX/CONE/DISH/EXTR/SNOUT/TORUS/PYRAMID/REVO）带独立 `NAME` 行 |
| PML023 | **E** | 裸 `VAR !x`（缺类型 → `(47,62) Incomplete command line`） |
| PML024 | E | 宏里用 `.name =` 给元素命名（应用 `NAME /纯名`） |
| PML025 | E | 宏里抓 CE（`= !!ce` / `!!ce =`） |
| PML026 | E | `INPUT BEGIN` 无对应 `INPUT END` |
| PML027 | E | 有 `NEW` 但缺 `UNITS` 声明 |
| PML028 | W | 有 `NEW` 但缺 `$S-`（同义词未关，缩写行为不受控） |
| PML029 | W | `ONERROR GOLABEL` 之后没有 `ONERROR RETURN` 复位 |
| PML030 | **E** | 命令级输入上下文里出现 `ONERROR/GOLABEL/LABEL/handle/write/多行 if` |
| PML040 | W | 长度类属性赋裸数字（`.height = 1000` 无单位） |
| PML041 | I | 宏里 `POS` 未带 `WRT`（嵌套元素会逐层叠加） |
| PML042 | W | 宏里调用 `!!alert.*` / `object XXX()` 等 PML2 对象 |
| PML044 | W | CSV 拼接用 `'…'` 定界且含逗号（应改 `\|…\|`） |

脚本只做**结构与词法**判定；语义、层次、几何仍按 L2–L4 人工核。

`--context` 的自动判定（`auto`，默认）：`.pmlmac`/`.dat` 里有 `INPUT BEGIN` 或 `ONERROR` → `macro`，
否则 → `command`（导入宏的典型形态）；有 `define function/method/object`、`setup form`、`setup command`
→ `fnc`。判错会误报，拿不准就显式指定。

---

## 5. 文件类型 / 放置 / 命名（硬规则）

| 扩展名 | 用途 | 放置（`%PMLLIB%\` 下） |
|---|---|---|
| `.pmlfnc` | 函数 / 过程 | `<module>\functions\` 或 `userfunctions\` |
| `.pmlobj` | 用户对象类型 | `<module>\objects\` |
| `.pmlfrm` | 窗体 | `<module>\forms\` |
| `.pmlcmd` | 命令（挂 UI） | `<module>\commands\` |
| `.pmlmac` | 宏（交互 / 建库 / INPUT 数据块） | `<module>\data\` 或同模块目录 |
| `.dat` | 数据文件（常与宏同构） | 随模块目录 |

- **扩展名必须全小写**；文件必须在 `PMLLIB` 搜索路径内；改完 **`pml rehash`**（不生效时先删 `pml.index`）。
  自建目录放到搜索路径**第一项**，否则会被官方同名文件覆盖。
- 命名：局部变量 `!lowerCamel`；全局/函数/窗体/命令 `!!lowerCamel`；对象成员 `.lowerCamel`；
  用户对象类型 `UPPERCASE`；文件名全小写、与内部主符号同名（`splnumedit.pmlfrm` ↔ `!!splNumEdit`）。
- 函数名前缀按模块：`spl*` spooler、`iso*` isometric、`adm*` admin、`cat*` paragon、`asl*` SLH。
- 文件头注释块照官方格式（File / Type / Group / Keyword / Module / Author / Created / Description /
  Function Type / Arguments / Return），模板见 `references/templates.md`。

---

## 6. 三种上下文允许什么（★ 最容易踩）

| | **A. 宏文件**（`.pmlmac` / `.dat`，被 `$M` 或 INPUT 执行） | **B. 命令级输入**（Command/Form Input，逐行求值；"导入宏"常见） | **C. 编译后函数**（`.pmlfnc` / 方法体） |
|---|---|---|---|
| `NEW` / `POS` / `ORI` / `DESC` / `END` / `NAME /x` / `RULE REXE` | ✅ | ✅ | ✅ |
| `$S-` / `$S+` / `UNITS mm …` | ✅ | ✅ | 少见 |
| `ONERROR` / `GOLABEL` / `LABEL` / `handle…endhandle` / `write` / 多行 `if…endif` | ✅ | ❌ **全部非法** | ✅ |
| `VAR !x <类型>` | 可省（**要写就必须带类型**） | 可省（建议只声明一次） | 可省 |
| `!x = …` 变量赋值 | ❌（唯一例外：数组元素 `!a[1] = 值`，且声明放在 `$S-` 之前） | ✅ | ✅ |
| `object POSITION/ORIENTATION/DIRECTION(...)` | ❌ | ✅ | ✅ |
| `!!alert.*` / 方法调用 / 自定义对象 | ❌ | ✅ | ✅ |
| `INPUT BEGIN … INPUT END` | ✅（区内只放命令，区内**禁** PML2 变量与对象） | — | ✅ |
| 定位建议 | 栈式 NEW/END；坐标一律 `WRT WORLD` | 零容错语句，不依赖需 `pml load object` 的库对象 | 常规 PML2，可 `!!ce = !ref` 切层 |

判断口诀：**看报错的 `Line:` 字段** —— `of Macro` → A；`of Command/Form Input` → B；
`In line N of <函数名>` / 直接无 `Line:` → C。

---

## 7. 元素层次速查（合法父链，DMRM 死规定）

| 元素 | 合法父 | 备注 |
|---|---|---|
| `EQUIPMENT` / `SUBEQUIPMENT` | ZONE（SUBEQUIPMENT 另可挂 EQUIPMENT/SUBEQUIPMENT） | 设备挂在 ZONE 下 |
| `STRUCTURE` | ZONE / SITE / SUPPORT / RESTRAINT | **不能挂 EQUIPMENT 下**，也不能直接挂 WORLD |
| `PLTFRM` | **仅 STRUCTURE** | 子：RPATH / PLFEAT / HANDRA / PLTGRD / DDSE |
| `HANDRA` | PLTFRM / STRUCTURE / STRFLT / STRLNG / FRMWORK / DETGRP / SBFRAMEWORK | 子：RPATH / POSTSE / RAILSE |
| `RLADDR` | STRUCTURE / FRMWORK / SBFRAMEWORK | 子：RLCAGE / RPATH |
| `RLCAGE` | **仅 RLADDR** | 子：RLGATE |
| `RLGATE` | **仅 RLCAGE** | `hgSide` 只接受 NONE/LEFT/RIGHT |
| `PLFEAT` / `PLOPEN` | 仅 PLTFRM / PLTFRM·PLFEAT | 平台开孔，PLTGRD 内边界来源 |
| `RPATH` | PLTFRM / PLFEAT / PLOPEN / HANDRA / RLADDR / STRUCTURE | 子：POINTR |
| 基本体（CYLI/BOX/DISH/…） | EQUIPMENT / SUBEQUIPMENT / STRUCTURE | 负基本体 `NCYL/NBOX/…` 同级镜像 |

⇒ **设备与梯子平台不能互为父子**：`ZONE → EQUIPMENT`、`ZONE → STRUCTURE → PLTFRM/HANDRA/RLADDR`。
两者可同属一个 ZONE，写在同一份宏里靠 `END` 收口即可（不需要变量、不需要切 CE）。

完整属性表、几何定义（DISH/REVO/EXTRUSION 的轴与原点）、单位与格式见 `references/db-model.md`。

---

## 8. 高频坑 TOP 15（详版见 `references/pitfalls.md`）

| # | 坑 | 症状 | 正解 |
|---|---|---|---|
| 1 | `NEW TYPE /名` 里出现 `//` | `Unhandled Database error 538 from DGETF`，宏中断，后续元素全丢 | 名字里只能有一个前导 `/`；交付前 `grep -n "//"` |
| 2 | 裸 `VAR !x` | `(47,62) CP: Incomplete command line`，行尾回显 `^^` | 宏里一条 `VAR` 都不写；要写就带类型 |
| 3 | 命令级输入里写 `ONERROR` | `(46,80) Invalid syntax in the current context` | 导入宏写成零容错语句（§6-B） |
| 4 | `!!ce.name = 'X'` 命名 | `(46,60) Form/gadget name must begin with letter` | `NAME /纯名` |
| 5 | 顶层元素漏 `END` | 后续 `NEW` 挂到非法父下（如 RLADDR 挂进 HANDRA） | `NEW` − `END` 只允许 0 或 1（1 = 根元素留给 PDMS 收口） |
| 6 | 把 `handle` 写成**前置块** | 块内语句静默不执行；失败也不被捕获 | `handle` 必须是失败语句的**下一条**（尾随形式） |
| 7 | 负基本体与正基本体同层 | 兄弟构件被整个挖空 | 负基本体放进自己的 `SUBEQUIPMENT` |
| 8 | 薄壁件输出成实心整径体 | 高度区间重叠 → 吞掉邻件、共面闪面 | 正基本体 + 负基本体成对，同 POS/ORI/HEIG |
| 9 | 分段构件定位取"第一段"而非 Σ段高 | 本体整体下沉，第二段起穿模 | 本体基准 = Σ各段高度；修正量 `lift = max(0, stackTop − bodyRefZ)` |
| 10 | 属性名写错 | 该行**静默**中断或忽略 | 逐字对齐 DMRM；拿不准先 `grep` 同类型官方表单 |
| 11 | 属性未设置就读取 | 抛错打断整轮循环 | `handle any … endhandle` 兜底或 `.unset()` 先判 |
| 12 | 字符串含逗号用 `' '` 拼 CSV | 列错位、Excel 打开乱列 | 用 `\|…\|`；中文 CSV 加 `\uFEFF` BOM |
| 13 | 改库不加 `UNDOABLE` | 出错无法一键撤销 | `object UNDOABLE()` + `.description()` + `.add()`，结尾提示 `savework` |
| 14 | 方向串不成右手系 | 不建 / 建歪 | 给两轴：`'Z IS E AND Y IS U'`；管口 Z = 径向朝外 |
| 15 | 层次/单位假设没写进交付说明 | 用户按错前提使用，结果差一个量级 | 交付必须列"假设"清单（§2-⑥） |

---

## 9. 资源索引

| 文件 | 内容 |
|---|---|
| `references/templates.md` | 9 类可直接改的骨架：函数 / 对象 / 窗体（旧式 + layout）/ 命令 / 建模 / 导出 / INPUT 宏 / 命令级宏 |
| `references/language.md` | PML2 语法速查：类型、控制流、字符串、单位、文件 IO、对话框、DB 访问 |
| `references/db-model.md` | 元素层次与属性表、基本体几何（DISH/REVO/EXTRUSION/CONE）、单位与格式化、官方文档章节号 |
| `references/macro-authoring.md` | 宏与 INPUT 块写法、命名/坐标/栈规则、SLH 布局模式属性清单、导出端补偿算法 |
| `references/pitfalls.md` | 坑位全清单，按「症状 → 根因 → 依据 → 改法」组织，报错码索引 |
| `references/review-playbook.md` | 审查方法论、四层检查表、报告模板、两个完整案例（含定因过程） |
| `scripts/pml_lint.py` | 结构/上下文检查器（§4 规则码），支持 `--context`、`--json`、`--list-rules` |
| `scripts/pml_scaffold.py` | 生成骨架文件：`--type fnc\|obj\|frm\|cmd\|mac\|cmdm` `--name` `--module` |
| `examples/ExportNozzlePositions.pmlfnc` | 导出管口到 CSV（文件浏览器 + COLLECT + 单位格式化 + BOM） |
| `examples/CreateHorizontalVessel.pmlfnc` | 卧式容器：EQUI + CYLI + DISH×2 + NOZZ + 鞍座 |
| `examples/CreateEllipsoidalHead.pmlfnc` | 椭圆封头：DISH + 可选直边段 CYLI + 方向映射 |
| `examples/native-access.pmlmac` | 命令级宏：设备 + 结构同级、栈式 NEW/END、平台/护栏/直梯/护笼 |
| `examples/ImportAccessData.pmlfnc` | **审查案例**（保留缺陷）：CSV 批量导入梯子/平台/护栏，结论见 review-playbook 案例 2 |
| `examples/AccessImport_sample.csv` | 上者的 32 列数据样例（直梯/平台/护栏/斜梯段） |

---

## 10. 交付前最后一屏（照着念一遍）

1. 扩展名全小写、文件名与主符号一致、文件头完整。
2. `pml_lint.py` 无 error。
3. 每个 `handle` 都是尾随形式；`skip` 都在循环里。
4. `NEW` / `END` 平衡（差值 0 或 1）；无 `//`；无裸 `VAR`；无 `.name =`。
5. 改库脚本有 `UNDOABLE`，并提醒 `savework`。
6. 回复里写清：放哪个目录、`pml rehash`、怎么触发、有哪些假设。
