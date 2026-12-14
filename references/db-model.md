# 数据模型：元素层次、几何与属性

写给"要建对模型"的人。层次与属性是**死规定**，写错不报错、几何静默丢失。

## 1. 元素合法父链（DMRM 5.05 原文，E3D 2.1）

| 元素 | Legal Owners | 子元素 | DMRM 页 |
|---|---|---|---|
| `EQUIPMENT` | ZONE | SUBEQUIPMENT / 基本体 / NOZZLE | 5.05.147 |
| `SUBEQUIPMENT` | EQUIPMENT / SUBEQUIPMENT | 同上 | — |
| `NOZZLE` | EQUIPMENT / SUBEQUIPMENT | — | 5.05.176 |
| `STRUCTURE` | ZONE / SITE / SUPPORT / RESTRAINT | PLTFRM / HANDRA / RLADDR / 基本体 | 5.05.527 |
| `PLTFRM` | **仅 STRUCTURE** | RPATH / PLFEAT / HANDRA / PLTGRD / DDSE / EXTFRM / INTFRM | 5.05.049 |
| `PLFEAT` | **仅 PLTFRM** / PLTFRM·PLFEAT | PLOPEN / RPATH | 5.05.047 |
| `PLOPEN` | PLFEAT / OPENFE / RPATH | RPATH | 5.05.048 |
| `HANDRA` | PLTFRM / STRUCTURE / STRFLT / STRLNG / FRMWORK / DETGRP / SBFRAMEWORK | RPATH / POSTSE / RAILSE / HRPNSE | 5.05.028 |
| `RLADDR` | STRUCTURE / FRMWORK / SBFRAMEWORK | RPATH / RLCAGE | 5.05.322 |
| `RLCAGE` | **仅 RLADDR** | RLGATE / CAGSEG | 5.05.323 |
| `RLGATE` | **仅 RLCAGE** | — | 5.05.058 |
| `STRFLT`（斜梯） | STRUCTURE / FRMWORK / SBFRAMEWORK / STRTWR / STRWELL | RPATH / HANDRA | 5.05.471 |
| `RPATH` | PLTFRM / PLFEAT / PLOPEN / HANDRA / RLADDR / STRUCTURE | POINTR | 5.05.136 |
| 基本体 `CYLI/BOX/DISH/CONE/EXTR/REVO/TORUS/SNOUT/PYRAMID` | EQUIPMENT / SUBEQUIPMENT / **STRUCTURE** | LOOP（EXTR/REVO） | 5.05.4xx |
| 负基本体 `NCYL/NBOX/NDIS/NCON/NPYR/NSLC/NSNO/NCTO/NRTO/NXTR/NREV` | 同上（作用域 = 所在那一层） | — | — |

三条最常踩的：

1. **`STRUCTURE` 不能挂 `EQUIPMENT` / `WORLD` 下** —— 设备与梯子平台必须各是一个层级，同挂一个 ZONE。
   父级非法时 PDMS **不校验**（照样建出来），但规则拿不到合法 owner → "元素在、几何空"。
2. **`PLTFRM` 只能挂 `STRUCTURE`**；`RLADDR` 只能挂结构类；`RLCAGE` 只能挂 `RLADDR`。
3. `STRUCTURE` 可同时拥有**全部基本体**（DMRM 5.05.527 明文：结构可用与 Equipment 相同的基本体集做简单级建模）。

## 2. 基本体的轴与原点（写坐标前必须先定）

| 类型 | 局部轴 / 原点 | `POS`（命令）指 | 属性 |
|---|---|---|---|
| `CYLI` 圆柱 | 轴 = **局部 Z**；原点 = 底面圆心 | **几何中心** | `diameter` `height` `position` `orientation` |
| `BOX` 盒 | 轴 = 局部 Z | **几何中心**（部分模板按"第一个角点"，需现场校准） | `xlen` `ylen` `zlen` |
| `CONE` 锥 | 轴 = 局部 Z | 几何中心 | `dbottom` `dtop` `height` |
| `DISH` 封头 | 轴 = 局部 Z；原点 = **基圆中心** | 同原点 | `diameter` `height` `radius` |
| `EXTRUSION` 挤出 | 向局部 **+Z** 挤出 `height` | **轮廓所在基准面** | `height` + 子 `LOOP`→`VERT` |
| `REVOLUTION` 回转 | 回转轴 = **局部 X** | 未逐项实证 | `angle`（±360） + 子 `LOOP`→`VERT` |
| `PYRAMID` 棱台 | 轴 = 局部 Z | 语义未明（底面中心 or 半高），用前实测 | `xbottom` `ybottom` `xtop` `ytop` `xoffset` `yoffset` `height` |

**结论：叠罗汉式摆放零件，`POS` 一律写中点 `底 + h/2`；只有挤出板件写"底/基准面"。**

### 2.1 DISH（封头）—— 三个几何量，没有第四个

| 属性 | 含义 |
|---|---|
| `diameter` | 基圆直径（与筒体对接的圆；EHA 取内径 Di、EHB 取外径 Do） |
| `height` | 基圆面 → 顶点的**曲面高**（2:1 椭圆 = diameter/4；**不含直边段**） |
| `radius` | **折边半径（corner radius）**：`= 0` → 球冠；`> 0` → 椭圆封头 |

- 官方原文（CSRM 7.08.17）："If PRAD=0 a spherical section dish is drawn, if PRAD>0 an ellipsoidal section dish is drawn."
- **"椭圆封头"不是独立元素类型，就是 DISH** —— 不要造自定义元素。
- 原点 = 基圆中心；局部 Z = 底面法线，指向拱出侧；P1 = 顶点。
- **DISH 不含直边段**：补直边段 = 再建一段同直径 `CYLI`，`position` 相同、`orientation` 取反向、`height` = 直边高。
  这比"算偏移量再定位"稳得多（同轴叠加通用技巧）。
- DISH 表达不了的轮廓（带折边的锥形封头等）用 `REVO`。

### 2.2 方向字符串

必须给**两个轴**且成右手系（世界系 `E × N = U`）：

| 目标 | 写法 |
|---|---|
| 竖放（轴向朝上） | `object ORIENTATION('Z IS U')` 或 `'X IS E AND Y IS N'` |
| 轴向朝东 | `'Z IS E AND Y IS U'` |
| 轴向朝西 | `'Z IS W AND Y IS U'` |
| 轴向朝北 | `'Y is D and Z is N'`（官方宏真实写法） |
| 任意方位角（命令形式） | `ORI Y is E 50 N and Z is U`（`<起始轴> <角度> <终止轴>`，正交，角度规约 0–90° 四象限） |

**管口的 Z 轴 = 接管轴向、指向设备外**（不是"上方向"）。写 `Z IS U` 会让所有侧口变竖直。

### 2.3 坐标参考系

- `POS E … N … U …` 的参考系是 **owner**，不是世界。设备宏能直接用是因为 ZONE 坐标系 = 世界。
- 嵌套元素（`PLTFRM → RPATH → POINTR`、`HANDRA → RPATH → POINTR`）用 `POS` 会**逐层叠加** → 整体错位。
- PMLLIB 全库 `POS … WRT` 命中 0 处：**绝对坐标只存在于 PML2 表达式**
  `!!ce.position = object POSITION('E… N… U… WRT WORLD')`。

## 3. 原生 Access 元素属性表（DMRM 逐页 + PMLLIB 源码实证）

| 元素 | 属性 | 备注 |
|---|---|---|
| `PLTFRM` | `thickn` `headroom` `closeFlag` | `closeFlag` = 边界闭环；两种平台形态都 true |
| `HANDRA` | `railHeight`（**数组**） `postSpacing` `closeFlag` | `railHeight` 一个数组元素 = 一道横杆；**不给 = 零横杆**；`[1]` 是最高的扶手 |
| `RLADDR` | `height` `width` `lPitch` `rungSpacing` `footRoom` `headroom` `exHeight` `exWidth` `exDistance` `extDirection` `ldrDirection` `obsWidth` `obsDepth` | `lPitch` 是 ANGLE（写 `90deg`）；`extDirection` 取值 `'FRONT'/'LEFT'/'RIGHT'`；`footRoom` 是**水平**脚部净空 |
| `RLCAGE` | `width` `depth` `hoopSpacing` | 合法父仅 `RLADDR` |
| `RLGATE` | `hgSide` | 仅 `NONE/LEFT/RIGHT`（`FRONT` 非法） |
| `RPATH` | 无属性，靠子 `POINTR` | `POINTR` 有 `position` / `sequence` |

### 3.1 RLADDR 几何模型（竖梯 `lPitch = 90°`）

记 `P = position`（**主梯梁顶**，不是梯底）：

| 构件 | 区间 |
|---|---|
| 主梯梁 | `[P − height, P]` |
| 延伸段 `exHeight` | `[P, P + exHeight]`（FRONT 出口带喇叭口） |
| 踏棍 | `int(height/rungSpacing)` 根，自 `P` 向下排 |
| 护笼 | 笼顶 = `P`，第一环在 `P − headroom`，间距 `hoopSpacing` |

```
position.U = Upper            上层平台面（爬出位置）
height     = Upper − Lower    底 = 下层平台面，齐平，不要加"底延距"
footRoom   = 0                只水平外移护笼，不影响梯梁底
headroom   = 1210             第 1 护笼环距上层标高
exHeight   = 1350             梯梁超出上层标高
```

- **`ldrDirection` 必须指向设备壁**（= 梯子方位角 + 180°），否则护笼朝里拱、埋进罐壁。
  同一方向也要写进 `ORI Y is …`（规则读属性，元素自身 ORI 与它同源才不会自相矛盾）。
- `footRoom` 与 `RLADDR.height` 无关；把它当"底部延伸"会让整梯下移一个 `height`。

### 3.2 平台边界：整圆 vs 扇区（SCRM 3.3.61 PLATFORMGRID）

| 形态 | 外边界 RPATH | 内边界 |
|---|---|---|
| 整圆（角跨 ≥359.5°） | 仅外圈闭环 | **PLFEAT > PLOPEN > RPATH**（内圈）；不写内边界会把设备顶面也铺成格栅 |
| 扇区 / 矩形 | 外弧 + 内弧（或矩形四边）闭环 | 不写（PLOPEN 与内弧重合会成零宽环，栅格无法处理） |

`closeFlag = TRUE` 且"首末点已重合"= 零长度边 → 规则执行期报错。二选一：
**首末点重合 + `closeFlag` 缺省 FALSE**，或 **不重复末点 + `closeFlag` TRUE**。

## 4. 负基本体（挖空）

- 清单（与正基本体一一对应）：
  `NBOX NCYL NSLC NSNO NDIS NCON NPYR NCTO NRTO NXTR NREV`
- **是独立元素类型**，不是属性开关；**属性名与对应正基本体完全相同**
  （官方 `NEW NPYR` 后直接写 `XBOTTOM/YBOTTOM/XTOP/YTOP/XOFF/YOFF/HEIGHT`）。
- 作用域 = **它所属的那一层**（`SUBEQUIPMENT`）。薄壁件（裙座、筒体、锥壳）必须
  **正基本体 + 负基本体成对、同 POS / 同 ORI / 同 HEIG**，且负体所在的层里不要放别的构件。
- 判据：审查导出宏时，看有没有"外径 == 筒体外径的实心筒"，且其 Z 区间落进设备本体高度范围。
  单件时顶面贴着封头、重叠被藏在里面看不出；分段后各段高度累加把顶面顶进筒体，穿模就暴露了。

## 5. 单位与格式化

```pml
!v = 1000mm                        -- 带单位的数值
!v.units().isImperial()            -- 英制判断（IN FINC FT YD）
object COMUNITS().getCurrentUnitsByPtype('BORE')
!v.string('D2')                    -- 2 位小数
!v.string(!format)                 -- FORMAT 对象（带单位与精度）
```

- `1000` 与 `1000mm` 不是一回事；字符串里拼出来的裸数一律 `.real() * 1mm` 补单位。
- 导出前用 `.string('D2')` 固定小数位，避免英制项目差 25.4 倍。
- 宏首部 `UNITS mm DISTANCE` / `UNITS mm BORE` 让宏内数值不受 session 单位影响 —— **建库宏必写**。

## 6. 官方文档索引（按编号找章节）

文档根：`<E3D 安装目录>\…\WebHelp\`

| 想查什么 | 位置 |
|---|---|
| 基本体全表（Box/Cylinder/Dish/Nozzle/Pyramid/Snout/Torus） | `EUG\EUG4.04.06.html` |
| 管口 / 改管口 | `EUG\EUG4.04.07.html` / `EUG5.05.3.html` |
| BOX / CYLINDER / DISH 属性与原点定义 | `DMRM\DMRM5.05.417 / 420 / 421.html` |
| REVOLUTION / LOOP / VERTEX | `DMRM\DMRM5.05.437 / 426 / 442.html` |
| 平台 / 格栅 / 开孔 / 栏杆 / 直梯 / 护笼 | `DMRM\DMRM5.05.049 / 050 / 047-048 / 028 / 322 / 323.html` |
| 封头 PRAD 语义（球冠 vs 椭圆） | `CSRM\CSRM7.08.17.html` |
| 文件扩展名规则 / 存储与 rehash | `SOFTCG\SOFTCG4.04.08 / 4.04.09.html` |
| 表达式、单位、优先级 | `SOFTCG\SOFTCG5.05.*.html` |
| IF / DO / break / skip / goto | `SOFTCG\SOFTCG6.06.*.html` |
| 数组 | `SOFTCG\SOFTCG7.07.*.html` |
| 宏 / INPUT 块 | `SOFTCG\SOFTCG8.08.*.html` |
| 读写 DB 元素属性 | `SOFTCG\SOFTCG9.09.05/06.html` |
| 错误处理（handle 延迟语义） | `SOFTCG\SOFTCG11.11.*.html` |
| 文件对象 IO | `SOFTCG\SOFTCG12.12.*.html` |
| 窗体 / 布局 / gadget / Alert | `SOFTCG\SOFTCG14.14 / 18.19 / 21.22 / 22.23.html` |
| Command 对象 | `SOFTCG\SOFTCG28.17.html` |

定位 DMRM 单页的小技巧：按页面 `<title>` 精确搜元素名
（`grep -rl "<title>Handrail Element (HANDRA)</title>"`），直接搜元素名会命中大量交叉引用页。

## 7. 抄官方表单写建库代码（相对 `%PMLLIB%`）

| 要建什么 | 打开哪个文件 |
|---|---|
| `EQUIPMENT` | `design\forms\equcreatestd.pmlfrm`（`NEW EQUI` + `UNDOABLE` + 命名） |
| 通用基本体 | `design\forms\genprimitives.pmlfrm`（`createPrimitive()` / `createCylinder()` / `createDish()`） |
| `CYLI` / `BOX` 块式写法 | `design\forms\equimportmanager.pmlfrm`（`NEW CYLI … END` + `ORIENTATION`） |
| `NOZZLE` | `design\forms\equnozzle.pmlfrm`（`createNozz()` / `pickProcess()`） |
| `EXTRUSION` | `design\forms\dbeextrusion.pmlfrm` |
| SITE / ZONE 宏 | `isometricadp\data\Hvac_Design.dat`（真实建库宏，含 POS / ORI） |
| 文件浏览器 / 导出 Excel / 搜索路径 | `common\functions\filebrowser.pmlfnc`、`exportToExcel.pmlfnc`、`searchpaths.pmlfnc` |
| 单位判断 / 四舍五入 | `common\functions\isimperiallength.pmlfnc`、`stringroundupvalue.pmlfnc` |
| 窗体全套（构造/OK/存读默认值） | `spooler\forms\splnumedit.pmlfrm` |
| 新式布局窗 | `design\forms\queryposition.pmlfrm` |
| SLH 梯子栏杆 | `slh\objects\asloladder.pmlobj`、`aslohandrail.pmlobj`、`aslohandrailrpath.pmlobj` |
