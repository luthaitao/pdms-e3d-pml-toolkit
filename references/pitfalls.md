# 坑位清单（按「症状」倒查）

审查时拿到报错原文，先在本页症状索引定位，再看依据与改法。编号仅供引用，不表示优先级。

## 0. 报错码 → 含义 → 首查项

| 报错 | 含义 | 首查 |
|---|---|---|
| `(47,62) CP: Incomplete command line`（行尾 `^^`） | 命令不完整：**裸 `VAR !x`** 最常见 | 删掉所有 `VAR`，或补类型 |
| `(46,80) PML: Invalid syntax in the current context` + `Line: … of Command/Form Input` | 命令级输入里写了宏级语句 | 删 `ONERROR/LABEL/handle/write/块状 if` |
| `(46,60) FORM/GADGET name must begin with letter` | 用 `!!ce.name = 'X'` 命名（被翻成 `NAME X`） | 改 `NAME /纯名` |
| `Unhandled Database error 538 from DGETF` | 名字里有 `//`，按路径解析失败 | grep `//` |
| `Unhandled Database error 0 from db_cxx_get_name_table` | 基本体写了 `NAME`，重名/索引异常 | 删基本体的 `NAME` 行 |
| `No current element` / CE 退回 `%ZONE` | 上一条命令把 CE 弄丢了（上面几种错误的后遗症） | 先修首错，再核 `NEW/END` |
| `(41,8)` | 当前层次不允许建该类型 | 查 `db-model.md` §1 合法父链 |
| `(41,12)` | 名字已被占用 | 换名或包 `handle` |
| `(2,502)` | DACS 错误 | 照官方 `genprimitives` 分支处理 |
| `(41,319)` / `(41,384)` | 读文件 EOF / 行过长 | 读循环里 `break` / `skip` |
| 属性名写错无报错但几何不对 | 属性被静默忽略 | 逐字对 DMRM，见 `db-model.md` §3 |

## 1. 语法 / 上下文

**1.1 同一段代码换个地方就报语法错**
- 根因：上下文不同。命令级输入不支持宏级错误处理（官方 SOFTCG 11.11.3：`onerror` 是"放弃当前 macro
  或 function"，命令级输入没有可放弃的 macro）。
- 改法：见 `SKILL.md` §6 对照表。导入宏写成**零容错语句**：不写 `ONERROR/handle/write/if`，
  也不依赖需要 `pml load object` 的库对象链路（错误处理被禁后，长链路＝不可控失败点）。

**1.2 `handle` 写了但语句没执行 / 错误没被吃掉**
- 根因：`handle` 是**延迟**语义，必须是失败语句的**下一条**。写成前置块时，没有未决错误 → 整块跳过。
- 改法：尾随形式；`try/ignore` 用空块 `handle any` + `endhandle`。

**1.3 `INPUT BEGIN` 里放了 PML2**
- 官方宏（`SMLdataMarine.pmlmac` 的 INPUT 22–14048、`designcheckerrules.pmlmac` 的 19–6812）INPUT 区内
  **0 处 `VAR`、0 处 `object`**；唯一的 `var !units units` 在 `INPUT BEGIN` **之前**。
- 定论：INPUT 区内只写命令；需要变量/对象/方法的段落移到 `INPUT BEGIN` 之前。
- ⚠ 注意：`(47,62) … Command: VAR !vZone` 的真因是**裸 VAR**，不要一律归因为"INPUT 不支持 PML2"。

**1.4 `skip` 不生效 / 从 handle 块"跳出去"失败**
- `skip` 是 `do` 循环的 continue 语义，只能出现在循环里。要跳过本轮 →
  在 `handle` 里置标志位，出了 `handle` 再 `if (!ok) skip endif`。

**1.5 字符串/CSV 列错位**
- 含逗号/引号必须 `|…|`；中文 CSV 加 `\uFEFF` BOM；数值统一 `.string('D2')`。

## 2. 命名 / 层次

**2.1 宏执行到一半就断，后续元素全没建**
- 首查 `//`（538 DGETF）与基本体 `NAME`（name_table 错误）。这两类错误都会让**整个宏中断**，
  且 CE 退回 `%ZONE` —— 现场看起来像"只建了前面几个"。

**2.2 元素建出来了，但挂错父级**
- 根因：顶层元素漏 `END`，或 `NEW TYPE /名` 被当成绝对路径（建到 WORLD 根）。
- 判据：`NEW` − `END` 应为 0（根元素留收口时可 1）。
- 反例：`NEW PLTFRM` → `!vPf = !!ce` → `NEW RPATH` → `!!ce = !vPf` → 再建 `HANDRA`。
  命令级输入里第一行变量赋值就中断了；正确做法靠 `END` 上弹。

**2.3 "元素在、几何空"**
- 根因：父链非法（DMRM 不校验，`NEW` 照样成功），SLH 规则拿不到合法 owner。
- 高发：梯子平台塞进设备 `SUBEQUIPMENT`；`NEW STRUCTURE /名` 挂到 WORLD 根。
- 改法：`ZONE → EQUIPMENT` 与 `ZONE → STRUCTURE → PLTFRM/HANDRA/RLADDR` 两条分支。

## 3. 几何 / 坐标

**3.1 模型整体偏半个高度 / 整体错位**
- `POS` 参考点记错：`CYLI/BOX/CONE` 是**几何中心**，`EXTRUSION` 是**基准面**（`macro-authoring.md` §5）。
- 嵌套元素用 `POS` 逐层叠加 → 绝对坐标必须 `object POSITION('… WRT WORLD')`。

**3.2 侧向管口全变成竖直**
- 管口 Z 轴 = 接管轴向、指向设备外。写成 `Z IS U` 就全竖起来了。
- 官方样例：`NEW NOZZLE /VENT_OUT / POS E 0 S 500 U 1600 / ORI Y is U and Z is S`（南侧、Z 朝南）。

**3.3 卧放设备的方向反了**
- `CYLINDER` 与 `DISH` 的轴 = 局部 Z，默认即"竖放"；卧放必须显式给 `orientation`，
  且两轴要成右手系（世界系 `E × N = U`）。

**3.4 封头形状不对 / 高了一个直边段**
- "椭圆封头"由 `DISH.radius > 0` 实现，`radius = 0` 退化为球冠；`height` 只是**曲面高**，
  **不含直边段**；直边段要另建同直径 `CYLI`（position 相同、orientation 反向）。

**3.5 构件互相吞掉 / 共面闪面**
- 基本体都是实心体。薄壁件要正负基本体成对；负体必须独占一个 `SUBEQUIPMENT`。

**3.6 "分段以后才出问题"**
- 分段构件各自定位点时，本体基准要取 **Σ各段高度**，不是第一段。补偿算法见 `macro-authoring.md` §7。
- 审查手法：把所有基本体的 Z 区间列成"低→高"表，检查首尾相接与越界。**3D 看着正常 ≠ 导出正常**。

**3.7 直梯：标高对、位置退化 / 护笼埋进设备 / 梯梁探出平台**
- 三个独立原因，按顺序查：
  1. **水平朝向 = `ldrDirection` 属性**，不是 `ORI` 命令；未设 ⇒ 退化到设备中心轴（标高仍对，极具误导性）。
  2. **`ldrDirection` 必须指向设备壁**（方位角 +180°）：向内 ⇒ 护笼朝外拱 ✓；向外 ⇒ 护笼朝里拱 ✗。
  3. **`position` = 主梯梁顶**（不是梯底），`height = Upper − Lower`，**不要加"底延距"**。
- `footRoom` 是**水平**脚部净空，只外移护笼，与梯梁底无关；当"底延距"用会让整梯下移一个 `height`。
- 源码里 `asloladder.pmlobj` 有一处带 `footRoom` 的 bottomPos/topPos 计算长得极像，但在 `$()` 注释块内
  是**死代码** —— 人肉复核时先确认所在块。
- 教训：位置型属性的语义以"谁减谁"定性（`topPos = mPosition` 一句即够），不要拿运行时截图反推，
  也不要按属性名字面猜（`footRoom` ≠ 梯子下面的空间）。

**3.8 栏杆一根横杆都没有**
- `HANDRA.railHeight` 是数组，一个元素 = 一道横杆；未设 = 空数组 = 零横杆。`[1]` 是最高的。

**3.9 平台把设备顶面也铺成格栅**
- 整圆平台必须有内边界（`PLFEAT > PLOPEN > RPATH`）；扇区平台不写内边界。
- `closeFlag = TRUE` 且首末点重合 = 零长度边 → 规则报错。二选一：
  首末点重合 + `closeFlag` 默认 FALSE，或不重复末点 + `closeFlag` TRUE。

## 4. 文件 / 单位 / IO

**4.1 导出的数值差 25.4 倍 / 差 1000 倍**
- 裸数没补单位；或宏没写 `UNITS mm`。字符串拼出来的数一律 `.real() * 1mm`。

**4.2 Excel 打开中文乱码 / 只有一列**
- 缺 BOM；或 CSV 用 `'…'` 定界被逗号拆散。

**4.3 文件没生成 / 打不开**
- `open('OVERWRITE')` 没跟 `handle` 就往下走；或忘了 `close()`。
- 文件浏览器返回空串 = 用户取消，必须立即 `return`。

**4.4 改完不生效**
- 新增/改动后没有 `pml rehash`；顽固时先删 `pml.index` 再 rehash。
- 文件不在 `PMLLIB` 搜索路径内（自建目录应是路径第一项）。

## 5. 改库安全

**5.1 用户不敢点确定 / 出错无法回退**
- 所有改库脚本加 `object UNDOABLE()` + `.description()` + `.add()`，结尾提示 `savework`。

**5.2 脚本把库改坏了怎么救**
- 先 `undo`（UNDOABLE 覆盖整批）；不行再 `savework` 前后对比、或从备份 MDB 恢复。
  交付时必须写明"执行前先备份 / 先在小模型上跑"。

## 6. 审查时最容易误判的三件事

1. **"3D 里看着对" ≠ 数据对**：等径共面、布尔裁剪会把穿模藏住，必须在数据层核 Z 区间。
2. **"没有报错" ≠ 语法对**：`NEW` 不校验 DMRM，属性名写错也只静默忽略。
3. **"报错在这一行" ≠ 根因在这一行**：`handle` 延迟语义下，真正的失败往往在上一行；
   CE 丢失类错误更要往上找第一条错误。
