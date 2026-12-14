# 宏与输入数据编写规范（`.pmlmac` / `.dat` / 导入宏）

程序化拼宏（C# / Python 生成字符串）最容易踩的都在这里。**每条都有实测依据。**

## 0. 先选形态

| 形态 | 谁执行 | 特征 | 该不该写错误处理 |
|---|---|---|---|
| **宏文件** | `$M file` / INPUT 执行 | 有 `INPUT BEGIN … INPUT END`、`$S-`、`UNITS` | ✅ `ONERROR GOLABEL` + 尾段 `handle` |
| **命令级宏**（导入宏） | 被喂给 Command/Form Input，逐行求值 | 直接一串 `NEW …`；无 INPUT 块 | ❌ **一条都不写**（写了 `(46,80)` 直接挂） |
| **PML 函数** | `!!func()` | `.pmlfnc` 里 `define function` | ✅ `handle` / `!!alert` |

判据看报错回显的 `Line:` 字段：`of Macro` → 宏文件；`of Command/Form Input` → 命令级。

---

## 1. 宏骨架：五件事缺一不可

```pml
$S-                        -- 1) 同义词转换 OFF
ONERROR GOLABEL /ERR0      -- 2) 出错跳转
UNITS mm DISTANCE          -- 3) 单位锁定（DISTANCE 与 BORE 都要）
UNITS mm BORE

INPUT BEGIN                -- 4) 与 INPUT END 必须配对
  ...
INPUT END

LABEL /ERR0                -- 5) 尾段：复位 + 兜底
ONERROR RETURN
handle ANY
  $S+
  RETURN ERROR
endhandle
$S+
```

漏项后果：

| 漏项 | 后果 |
|---|---|
| `INPUT END` | 宏只执行一半，或解析直接失败 |
| `UNITS mm` | 外部导出的 mm 数值按 session 单位解释（按 m 就放大 1000 倍） |
| `ONERROR GOLABEL` | 任一句失败即留下半截模型，无提示 |
| `ONERROR RETURN` 复位 | INPUT 本体出错会跳回标签，**死循环** |
| `$S-` | 同义词转换开着，缩写行为不可控（但 `POS/ORI/DESC` 这类缩写本身不受影响） |

## 2. 命名：只有一个前导斜杠

```pml
NEW EQUIPMENT /V_123              -- ✅ 名字 = V_123
NEW NOZZLE /V_123/V1              -- ✅ 多级绝对路径
NEW SUBEQUIPMENT /V_123_Part_1    -- ✅ 官方写法：设备名_后缀
NEW EQUIPMENT //V_123             -- ❌ Unhandled Database error 538 from DGETF
```

- `//` = "自 WORLD 起的绝对路径、首段为空" → 解析失败 → **宏当场中断**，报错时 CE 退回 `%ZONE`，
  该段之后的元素全部丢失。
- 拼名时如果变量**自带前导 `/`**（例如 `safeName = "/" + eqName`），就不要再 `"/" + var`。
  肉眼极难发现 → **交付前 `grep -n "//" file`**。
- **基本体（`CYLI/BOX/EXTR/SNT/CTOR/DISH`）一律不写独立 `NAME` 行**：`NAME` 会写数据库名字表，
  重名时抛 `Unhandled Database error 0 from db_cxx_get_name_table` 并中断整个宏。
  AVEVA 官方表单里 `NAME` 必须包在 `handle ANY` 内，注释原文："You never know! User could have just
  created something with this name elsewhere"；全 PMLLIB「NEW 基本体 + NAME」用法为 **0 处**。
  可读性用 `--` 注释表达（注释被 PDMS 忽略）。

## 3. 层次：栈式 `NEW` / `END`

```text
NEW EQUIPMENT            -- 无名：父 = 执行时选中的 ZONE
NAME /T-101
  NEW SUBEQUIPMENT
  NAME /T-101-SHELL
    NEW CYLI ... END
  END                    -- 回弹到 SUBEQUIPMENT 之外
END                      -- 回弹到 ZONE
NEW STRUCTURE            -- 与设备同级
NAME /T-101-ACC
  NEW PLTFRM ... END
END
```

- **顶层元素也要 `END`**：漏写会让后续 `NEW` 挂到非法父下（典型：`RLADDR` 挂进 `HANDRA`）。
- `NEW` 数 − `END` 数：**0 正常**；若根元素留给 PDMS 收口，**1 也允许**；**> 1 = 有顶层元素漏 END**。
- **宏里没有变量抓引用、没有 CE 切换**：官方 3121 个 `.pmlmac` 中 `!x = !!ce` / `!!ce = !x` 出现 **0 次**。
  唯一例外是**数组元素赋值** `!名[序号] = 值`（且声明放在 `$S-` 之前）。
- 元素命名：`NEW <TYPE>` 无名（父 = 当前 CE）+ `NAME /纯名`。
  `!!ce.name = 'X'` 会被翻成内部命令 `NAME X`（无前导 `/`）→ `(46,60) Form/gadget name must begin with letter`。
- **`VAR` 要写就得带类型**，`VAR !x` 会报 `(47,62) Incomplete command line`。稳妥做法：一条 `VAR` 都不写，
  直接在 `INPUT BEGIN` 之前用 `var !units units` 这类官方形态。

## 4. 坐标：`POS` 参考系是 owner

```
POS E … N … U …           -- 相对父元素；ZONE 无旋转时等价于世界
```

嵌套元素（`PLTFRM → RPATH → POINTR`）用 `POS` 会逐层叠加 → 整体错位。绝对坐标写：

```pml
!!ce.position = object POSITION('E 811.197963 N 966.748087 U 7300.000000 WRT WORLD')
```

（该写法属 PML2 表达式，只在命令级输入 / 函数里可用；`POS … WRT` 命令**不存在**。）

朝向用复合方向命令表达任意方位角：

```pml
ORI Y is E 50 N and Z is U        -- 起始轴 角度 终止轴；两轴正交
```

## 5. 基本体定位：`POS` 指哪儿？

| 类型 | `POS` 指 | 实证 |
|---|---|---|
| `CYLI` / `BOX` / `CONE` / `PYRAMID` | **几何中心** | 官方生成宏里 底环板 `POS U 8 HEIG 16`(0~16) + 筋板 `POS U 116 HEIG 200`(16~216) + 盖板 `POS U 224 ZLEN 16`(216~232) 三段严丝合缝，POS 全是中点 |
| `EXTRUSION` | **轮廓所在基准面**（向 +Z 挤出 `HEIGHT`） | 官方 `dbeextrusion.pmlfrm`：`NEW EXTRUSION` + `AT <plane.position>` + `ORI` + `HEIGHT` |
| `DISH` / `REVO` / `SNOUT` | 按对应官方表单核对 | — |

⇒ 叠罗汉式摆放零件，坐标一律写中点 `底 + h/2`；只有挤出板件写"底/基准面"。

### 5.1 挤出板件（法兰环、平台板、筋板）

```text
NEW EXTRUSION
POS E 0 N 0 U <基准面标高>
ORI Y is N and Z is U        -- 局部 X=E、Y=N ⇒ 轮廓 (x,y) 直接就是 E/N
HEIG <板厚>
NEW LOOP
NEW VERTEX
POS E x N y U 0              -- 二维轮廓点，第 3 个坐标必须 0
END
... 每个 VERTEX 一个 END ...
END                          -- 关 LOOP
END                          -- 关 EXTRUSION
```

环形板拆扇环时：**整圆开缝环两端径向线重合 → 内核不成面**，要拆成 3 段 120°；
扇环轮廓顺序 = 外弧 → 径向段 → 内弧（反向）→ 闭合。

## 6. 薄壁件：正负基本体成对

基本体全是**实心体**。薄壁件（裙座、筒体、锥壳）不能只输出一个整径 `CONE/CYLINDER`，
否则高度区间一重叠就把邻件整个吞掉。

```text
NEW CONE   DBOT <外径>  DTOP <外径>  HEIG h ... END
NEW NCON   DBOT <内径>  DTOP <内径>  HEIG h ... END
```

- 负基本体作用域 = **所在那一层**，所以薄壁件要放进**自己的 SUBEQUIPMENT**，
  绝不能和筒体/封头同层（否则负体会把筒体一起挖掉）。
- 负基本体属性名与正基本体**完全相同**。

## 7. 分段构件的定位补偿（导出端标准算法）

问题：设备由 N 段裙座（或 N 段支腿）组成时，本体定位基准若只取**第一条记录**，本体整体下沉
（Σ − 第一段），第二段起穿进下封头/筒体。

```
segs   = 所有分段构件:{定位点Z, 高度}
if segs.Count <= 1: 不修正（单段本来就对，零风险）
# 1) 自下而上重排：按 (定位点Z, 链序号) 升序累加
footing = min(定位点Z); cursor = footing
for s in sorted(segs):  s.重排底面 = cursor;  cursor += s.高度
stackTop = cursor                       # = footing + Σ各段高度
# 2) 模型已计入的基准 = 非分段构件的"受压元件"最低定位点（筒体/封头/锥体）
bodyRefZ = min(定位点Z of 类型 ∈ {筒体, 封头, 锥体})
# 3) 修正量只取正，对已正确的模型自动为 0
lift = max(0, stackTop − bodyRefZ)
```

- **分段构件**用 `s.重排底面` 定位（首尾相接、无缝无叠）；
- **其余全部构件**（本体 + 接管 + 吊耳/铭牌等附件）统一 `+= lift`（附件不跟着走就与本体脱开）；
- 只在最低段输出的构件（地脚螺栓座 / 基础环）用 `s.重排底面 == min` 兜底判定；
- 输出一行注释把 `Σ各段高度` 与 `lift` 打进宏里，现场一眼核对。

为什么用 `bodyRefZ` 而不是"第一段高度"：`lift = stackTop − bodyRefZ` 是**自校正**的 ——
已修好的模型 `bodyRefZ == stackTop ⇒ lift = 0`；直接写死 `Σ段高 − 第一段高` 会把好模型抬飞。

**同一构件族的直径字段要统一 ODBasis 口径**：例如 `ODBasis == 0` 时字段存内径（外径 = 值 + 2×壁厚），
其它值存外径。壳本体按内径写、螺栓座按外径写，结果就差 2t（筋板贴不上裙壳）。口径只写在一个地方。

## 8. SLH 布局模式（Layout）：只写属性 + `RULE REXE`

- 原生元素（`PLTFRM/HANDRA/RLADDR/RLCAGE/RLGATE`）在装好 SLH 的项目里，**只赋属性 + 刷新规则**
  就能出几何，不需要 `GENSEC/POINSP` 明细构件。
- **`HANDRA` 必须给 `railHeight` 数组**：一个数组元素 = 一道横杆，未设 = 零横杆（"平台建出来了、栏杆一根没有"）。
  `[1]` 是最高那道（扶手），其余升序。
- `RLADDR` 四件套：`ldrDirection`（指向设备壁）+ `lPitch`（90deg）+ `headroom` + `exHeight`，
  再加 `obsWidth/obsDepth = 笼宽/深`、`footRoom = 0`。漏 `lPitch` 几何未定义；`headroom` 与 `exHeight`
  写反会导致"第一环悬空 / 梯梁延伸不足"。
- **SLH 自带库（`asloladder` 等）在裸装环境不可用**：它靠 Assembly 拷贝 + 项目侧
  `APPLDW`(PURP=SLH) / `DDSE`(FUNC=HANDRA) + 目录截面。要"装了就能用"就走原生元素直写
  （见 `examples/native-access.pmlmac`）。
- **`PLTGRD`（格栅）无 PML 先例**：全 PMLLIB `NEW PLTGRD` 命中 0 次，只由 GUI 创建，属性类型无实证 → 不要贸然写。
- 裸装 E3D 下原生元素是**结构化占位**（拓扑/属性正确、无自生成几何）：可见几何仍由同段基本体提供，
  原生段写在基本体**之后**（某属性不被接受时，前面的几何不丢）。

## 9. CSV 数据契约（外部程序 ↔ PML）

| 项 | 约定 |
|---|---|
| 编码 | UTF-8；写给 Excel 再加 BOM |
| 分隔符 | 逗号；PML 侧整行用 `\|…\|` 定界，再 `split(',')` |
| 注释 / 空行 | `#` 开头跳过；空行跳过；表头自动跳 |
| 缺列 | 先补齐到固定列数（`while !row.size() lt N: !row.append('')`），缺列不报错 |
| 单位 | 一律 mm；PML 侧 `.real() * 1mm` |
| 坐标 | E/N/U 世界坐标；点串格式 `E:N:U;E:N:U;…` |
| 方位角 | 明确写清 0° 指哪、顺时针还是逆时针（工程上 0=北、顺时针最常见） |
| 父级引用 | 用位号（如 `P-101`）而不是序号，导入时按位号查已建元素 |

样例：`examples/access-import-sample.csv`（32 列，直梯 / 平台 / 护栏 / 斜梯段）与读它的
`examples/access-import.pmlfnc`。

## 10. 宏交付前机械检查（30 秒）

```bash
grep -n "//"  file.pmlmac          # 应为空
grep -c  "^NAME" file.pmlmac       # 只应有元素名，不该有基本体的
python ../scripts/pml_lint.py --context macro file.pmlmac
```

再人工核三件：`NEW`/`END` 平衡、每个 `NEW` 的父链合法（db-model §1）、
所有 `POS` 是否用了正确的参考点/参考系。
