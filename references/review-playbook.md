# 审查手册：怎么审、怎么定级、怎么报告

## 1. 审查的四层（自上而下，逐层收敛）

```
L1 机械  → 跑 pml_lint.py：块配对、定界符、宏栈、上下文非法语句、裸 VAR、双斜杠
L2 上下文→ 这份代码跑在哪？该上下文允许什么？（SKILL.md §6）
L3 数据  → 每个 NEW 的父链合法？属性名逐字对？负基本体作用域？
L4 几何  → 坐标参考系/参考点、方向右手系、单位、Z 区间是否重叠
```

L1 脚本化，L2–L4 人脑化。**不要跳层**：L1 有 error 时先修完再看 L3，
否则报错位置会被语法错误带偏。

## 2. L2 检查表

- [ ] 报错回显的 `Line:` 是 `of Macro` 还是 `of Command/Form Input`？
- [ ] 命令级输入里有没有 `ONERROR / GOLABEL / LABEL / handle / write / 块状 if`？
- [ ] 宏文件有没有 `$S-`、`UNITS mm`、`INPUT BEGIN/END` 配对、`ONERROR RETURN` 复位？
- [ ] `handle` 是否都是**尾随**形式（紧跟可能失败的语句）？
- [ ] 变量：宏里有没有 `!x = !!ce` / `VAR` 裸声明 / `object XXX()`？
- [ ] 字符串定界：CSV 行是否 `|…|`？

## 3. L3 检查表

- [ ] 逐个 `NEW <TYPE>` 核父链（`db-model.md` §1），特别是 `STRUCTURE` / `PLTFRM` / `RLCAGE`。
- [ ] 顶层元素都有 `END` 吗（`NEW` − `END` = 0 或 1）？
- [ ] 基本体有没有写 `NAME`（重名会中断整个宏）？
- [ ] 属性名逐字对 DMRM：`thickn`（不是 thickness）、`lPitch`、`headroom` vs `exHeight`、
      `hgSide` 只接受 NONE/LEFT/RIGHT。
- [ ] 负基本体是否独占 `SUBEQUIPMENT`？

## 4. L4 检查表（错得最隐蔽）

- [ ] **把基本体的 Z 区间列成表**（名称 / 低 / 高 / 来源行），检查首尾相接、无越界。
- [ ] `POS` 参考点：`CYLI/BOX/CONE` = 几何中心；`EXTRUSION` = 基准面；`RLADDR.position` = 梯梁顶；
      `PLTFRM.position` = 板面。
- [ ] 参考系：嵌套元素是否误用 `POS`（应为 `WRT WORLD`）？
- [ ] 方向：是否给了两轴且成右手系？管口 Z 是否径向外？
- [ ] 单位：数值是否带单位 / 宏是否 `UNITS mm` / 字符串裸数是否 `* 1mm`？
- [ ] 薄壁件是否正负成对？分段构件的基准是否 Σ段高？

## 5. 定级

| 级别 | 判定 | 典型 |
|---|---|---|
| **P0 阻断** | 执行必中断，或建到错误层级导致后续全错 | 裸 `VAR`、`//`、基本体 `NAME`、命令级写 `ONERROR`、顶层漏 `END`、父链非法 |
| **P1 功能错** | 能跑，结果错 | 位置/高度公式反了、方向指向错、属性语义用错、单位错 25.4 倍、属性名拼错被静默忽略 |
| **P2 隐患** | 当前数据下正常，换数据就崩 | 空数组取 `[1]`、属性读取无 `handle`、硬编码单位、CSV 无 BOM、缺 `closeFlag` |
| **P3 规范** | 可维护性 | 缺文件头、命名不统一、魔术数字、重复代码 |

只报**你能给出改法**的问题。拿不准的写"需现场确认"并给出确认方法（建一个反查 `(position)` 等），
不要写成结论。

## 6. 报告模板

```markdown
## 结论
<一句话：能跑/不能跑；主要风险是什么；建议改几处>

## 问题清单
| 级别 | 定位（符号 / 行） | 现象 | 根因 | 改法 |
|---|---|---|---|---|
| P0 | `!!AccCreateRungLadder` | 宏在中途中断 | `NEW EQUIPMENT /A//B` 触发 538 DGETF | 名字去掉多余 `/` |
| P1 | 同上 | 梯子沉到地面以下 | `position` 写成梯底标高 | `position.U = Upper`，`height = Upper − Lower` |

## 已核对、无问题的项
- 块配对 / 定界符（pml_lint 0 error）
- 元素父链（EQUIPMENT→ZONE，PLTFRM→STRUCTURE 均合法）
- 单位（全部带 mm，宏首部有 UNITS）

## 修复补丁
```diff
- !elem.position = object POSITION('E' & !e & ' N' & !n & ' U' & !u & ' WRT WORLD')
+ !elem.position = object POSITION('E' & !e & ' N' & !n & ' U' & !upper & ' WRT WORLD')
```

## 未覆盖 / 需现场确认
- `E WRT WORLD` 作为 offset 方向常量是否被本版本接受（建议先在小模型试一条）
```

## 7. 案例 1：直梯位置连错三轮（症状 → 假设 → 证伪 → 定论）

| 轮次 | 症状 | 当时的假设 | 为什么错 | 定论 |
|---|---|---|---|---|
| 1 | 梯子全叠在设备中心轴上，但标高对 | "ORI 没写" | `ORI` 不参与布局计算 | 水平朝向来自属性 **`ldrDirection`**；未设 ⇒ E/N 退化到轴心，U 仍生效 → "位置在中心、标高却对"的误导性症状 |
| 2 | 补了 `ldrDirection`，护笼朝设备里拱 | "方向写对了" | 符号反了 | `ldrDirection` 必须**指向设备壁**（方位角 +180°）：向内 ⇒ 护笼朝外拱；向外 ⇒ 护笼埋进设备 |
| 3 | 高度位置还是不对，梯子悬空/穿地 | "`position` 是梯底，向上生成" | 截图看起来"跨层"是整梯下移一个 `height` 的假象 | 源码三处互证 `position` = **主梯梁顶**：`topPos = mPosition`、踏棍自 `mPosition` 向下排、`mPosition.up = topElev` |
| 4 | 落位对了，但梯梁底探出下层平台约 300mm | "加个底延距补脚部空间" | 底只由 `height` 决定，没有"脚部净空"会替你收回 | `height = Upper − Lower`，**不加任何底延距**；`footRoom` 是**水平**净空，只外移护笼 |

可复用的方法：
1. 位置型属性的语义用**源码里"谁减谁"**定性，不要用截图或属性名反推。
2. 先画区间（`[P−height, P]`、`[P, P+exHeight]`），再对公式。
3. 属性名字面意思不可信（`footRoom` ≠ 梯子下面的空间）。

## 8. 案例 2：`examples/ImportAccessData.pmlfnc` 的审查结论

该文件是"读 CSV → 建直梯/平台/护栏"的真实脚本。L1 全通过（`pml_lint` 0 error），
问题全在 L3/L4 —— 正好说明**脚本能过不代表功能对**：

| 级别 | 定位 | 现象 | 根因 | 改法 |
|---|---|---|---|---|
| P1 | `!!AccCreateRungLadder` | 给了护笼尺寸反而不建护笼，没给反而建 | `if (!hasCage) then` 条件取反（`hasCage` 为真时跳过建笼） | 改 `if (!hasCage.not()) then`，或把标志改名为 `noCage` |
| P1 | 同上 | 梯子整体沉到地坪以下 | CSV 的 U 是梯底标高，代码直接当 `position`（= 梯梁顶）用 | `position.U = 梯底U + height`；或在 CSV 约定列写明"position=梯梁顶" |
| P1 | 同上 | 梯子在设备中心轴上 | 只设 `orientation`，未设 `ldrDirection` | `!elem.ldrDirection = <指向壁的方向>`，且 `ORI Y` 用同一方向 |
| P1 | 同上 | 护笼离设备壁飘 / 埋进壁 | 把"底部净空"列映射到 `footRoom`（水平净空） | `footRoom = 0mm`，底部净空另作它用 |
| P2 | `!!AccCreateHandrail` | 护栏高度列为空时整条导入中断 | `if (!rails.size().gt(1))` 在 size=0 时仍访问 `!rails[1]` | 先判 `size().gt(0)`，再判是否需要反序 |
| P2 | `!!AccCreatePlatform` | 甲板边界可能不闭合 | 未设 `closeFlag` | 显式 `!elem.closeFlag = true` |
| P2 | `!!AccCreateRungLadder` | 护笼环按默认尺寸生成 | 未设 `obsWidth/obsDepth`（规则读 RLADDR 上的 obs*） | 与 `RLCAGE.width/depth` 同值写入 |
| P3 | 全文件 | 文件头"参考出处"引用的是本地源码路径 | 交付物不该带个人路径 | 改成相对 `%PMLLIB%` 的模块路径 |

**该案例的教学价值**：7 个问题里没有一个是语法错。审查若只跑检查器、只看能不能执行，
这 7 条会全部漏掉——所以 L3/L4 必须做，尤其是"位置型属性的语义"和"数据列的业务含义"。

## 9. 没有 E3D 环境时怎么"确认"

1. `pml_lint.py --context <ctx>` 卡住结构与上下文类问题。
2. 到 `%PMLLIB%` 里 Grep 同类官方写法：`grep -rl "NEW RLADDR"`、`grep -rn "railHeight"`，
   抄真实调用签名（**这是最可靠的一手证据**）。
3. 官方文档查章节号（`db-model.md` §6）：属性的**含义**以 DMRM 属性名 + 图为依据，
   位置型属性以源码"谁减谁"为依据。
4. 数据自洽性：把坐标/高度列成表，检查首尾相接、Σ 与总量一致、方向与位置同象限。
5. 让用户在 GUI 里建一个同类元素，读回 `(position)` 校准（BOX 原点、PYRAMID 原点这类没有文档定论的）。
