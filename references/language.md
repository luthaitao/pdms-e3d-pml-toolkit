# PML2 语言速查

> 目标：写出的每一行都能被 E3D 解析。规则来自官方 Software Customisation Guide（SOFTCG）
> 与 AVEVA 自身 PMLLIB 源码的交叉验证。

## 1. 变量与类型

```pml
!name  = 'text'                  -- 局部变量（赋值即创建，无需声明）
!!ce                             -- 系统全局：当前元素 (DBREF)
!!alert                          -- 系统全局：提示对象
!arr   = object ARRAY()          -- 数组：.append() .size() .split() .invert()
!ref   = object DBREF()          -- 数据库引用；空引用判断用 .badref()
!pos   = object POSITION()       -- 位置：.east .north .up .offset() .direction()
!dir   = object DIRECTION()      -- 方向：object DIRECTION('U') / ('E45N') / ('N45E35U')
!f     = object FILE('a.txt')    -- 文件
!fmt   = object FORMAT()         -- 单位/精度
!sel   = object SELECTION()      -- 选择集
!undo  = object UNDOABLE()       -- 撤销标记（改库必加）
```

参数 / 成员声明可用的类型关键字：
`STRING REAL BOOLEAN ARRAY DBREF POSITION DIRECTION ORIENTATION FORMAT GADGET ANY FILE`

**`VAR` 必须带类型**：`VAR !x` 缺类型会报 `(47,62) CP: Incomplete command line`（行尾回显 `^^`）。
官方只有 `VAR !name <TYPE>` 形式。绝大多数场合**不需要** `VAR` —— 直接 `!x = …` 即可创建。

## 2. 控制结构

```pml
if (!a eq 'X') then
  ...
elseif (!b.gt(0)) then
  ...
else
  ...
endif

do !i from 1 to !count
enddo

do !el values !array          -- 遍历元素
enddo

do !i indices !array          -- 遍历下标
enddo

do !lineNo                    -- 无限循环（读文件到 EOF 用）
  breakif(...)
enddo
```

- 循环内 `skip` = continue、`break` = 跳出；`skip if(cond)` / `breakif(cond)` 是简写。
- **`skip` / `break` 只能出现在 `do` 循环里**，不能用来"跳出 handle 块"。
- `return` / `return <值>` 立即结束函数或方法。

## 3. 表达式

| 类别 | 写法 |
|---|---|
| 布尔 | `and` `or` `not`；方法形式 `.and()` `.or()` `.not()` |
| 数值比较 | `eq ne gt lt ge le`；方法形式 `.eq() .gt() .lt() .ge() .le()` |
| 字符串比较 | `eq neq`（不区分大小写，需要时先 `.upcase()`） |
| 拼接 | `&` |
| 集合测试 | `!v.inset('A','B')` |
| 数学 | `sin() cos() tan() asin() sqrt() pow(x,y) abs()` |
| 单位常数 | `1mm` `1deg` `1rad`；`!v.units().isImperial()` 判英制 |

字符串 `.eq()` 与 `eq` 等价；`if !a eq 0` 这种省括号的写法优先级易混，**推荐一律加括号**。

## 4. 字符串与插值

| 场景 | 写法 |
|---|---|
| 三种定界 | `'text'` / `"text"` / `|text|` |
| 含逗号、引号、括号 | **必须** `|...|`（CSV 拼接必用） |
| 变量插值 | `|Total: $!count|` |
| 表达式插值 | `|$(!!user)_$(!!date).csv|` |
| 数值格式化 | `!v.string('D2')`（2 位小数） |
| 按 FORMAT 格式化 | `!value.string(!format)` |
| 取子串 | `!s.before('/')` `.after('.')` `.substring(1,3)` |
| 去空白 | `!s.trim()` |
| 判空 | `!s.unset()`（**不是** `eq ''`，两者不同） |
| 拆分 | `!s.split(',')` → ARRAY |

⚠ `$!var` 有**两种含义**：
- 出现在**命令行位置**：把变量内容当命令执行（`$!nozzles[!i]` = 导航到该元素）。
- 出现在 `|...|` 字符串里：插值。

## 5. 布尔与"陷阱"写法

- `!x.not()` 是方法；`not !x` 是运算符。两者都对，别混着写。
- 判断"未设置"用 `.unset()`；判断"空串"用 `.eq('')`；判断"空引用"用 `.badref()`。
- 一元负号不要直接作用于变量：写 `0mm - !radius`，避免解析歧义。

## 6. 错误处理：`handle` 是**延迟**语义

官方 SOFTCG 11.11.2：错误是否被吃掉，取决于**下一条被处理的命令**是不是匹配的 `handle`。

```pml
-- ✅ 尾随形式（唯一正确形态）
!v = (p1 bore)
handle any
  !v = ''
endhandle

-- ✅ 多分支（照抄官方 genprimitives.pmlfrm 的 createPrimitive）
NEW $!primitiveType
handle (41,8)
  !msg = !!error.text
elsehandle (2,502)
  !msg = !!error.text
elsehandle ANY
  !msg = !!error.text
endhandle

-- ✅ try/ignore：空块
RULE REXE
handle any
endhandle
```

```pml
-- ❌ 前置块：没有未决错误时整块被跳过，语句根本不执行
handle any
  RULE REXE
endhandle
```

要点：
- `elsehandle NONE` = **没有错误时**才执行的分支（`handle any … elsehandle none` 可做"成功/失败"分流）。
- `handle` 块内**可以** `return`（AVEVA 源码就这么写）。
- 整段容错（宏）：段首 `ONERROR GOLABEL /L`，段尾 `LABEL /L` + `handle ANY` +
  `ONERROR RETURN` 复位（不复位会跳回标签造成死循环）。

## 7. 文件 IO

```pml
!f = object FILE(!fileName)
!f.open('OVERWRITE')        -- 'READ' / 'APPEND'
handle any
  !!alert.error(|Unable to create file: $!fileName|)
  return
endhandle

!f.writeRecord(!line)       -- 写一行
!lines = !f.readFile()      -- 一次读成 ARRAY
!f.writeFile('OVERWRITE', !lines)
!f.close()                  -- 忘了 close，Excel 会打不开
```

逐行读：

```pml
do !lineNo
  !text = !f.readRecord()
  handle (41,319)           -- EOF
  elsehandle (41,384)       -- 行太长
    skip
  elsehandle ANY
    break
  endhandle
  if (!text.unset()) then
    break
  endif
enddo
```

UTF-8 BOM（Excel 打开中文不乱码）：表头字符串前加转义 `\uFEFF`，即
`` |\uFEFFCol1,Col2| ``（竖线定界 + 转义序列，不要真的贴一个不可见 BOM 字符）。

## 8. 对话框

```pml
!!alert.info('...')      !!alert.warning('...')      !!alert.error('...')

!tag = !!alert.input('位号', 'V-101')     -- 用户取消 → 返回 unset
if (!tag.unset()) then
  return false
endif
if (!tag.eq('')) then
  return false
endif
```

文件浏览器（.NET 互操作，必须先 import + namespace）：

```pml
import 'PMLFileBrowser'
handle any
endhandle
using namespace 'Aveva.Core.Presentation'

!browser = object PMLFILEBROWSER('SAVE')      -- 或 'OPEN'
!browser.show(|%AVEVA_DESIGN_USER%|, 'seed.csv', 'Title', false,
              'CSV Files (*.csv)|*.csv', 1)
if (!browser.file().eq('')) then              -- 空 = 用户取消
  return
endif
!fileName = !browser.file()
```

`import 'xxx'` 一定要套 `handle any`，否则缺 DLL 时整个脚本挂掉。

## 9. 数据库访问

```pml
!!ce.type                       -- 'EQUI' / 'ZONE' / 'NOZZ' / 'PLTFRM' …
(name)  (description)           -- 属性读取用括号
(pos wrt world)                 -- POSITION 对象
(p1 bore)  (p1 dir in site)
!!ce.position = object POSITION('E0 N0 U1000 WRT OWNER')
!!ce.orientation = object ORIENTATION('Z IS E AND Y IS U')

var !list COLLECT ALL NOZZ FOR CE
var !list COLLECT ALL NOZZ WITH (NOT BADREF(SITE))
!n = !list.size()
$!list[!i]                      -- 导航（会改 CE！）
```

- 属性可能 **unset**：`(description)`、`(p1 bore)` 这类读取一律套 `handle` 或先判。
- `COLLECT … FOR CE` 只搜当前元素子树；全库用 `WITH (NOT BADREF(SITE))`。
- 循环里 `$!list[!i]` 会改 CE，循环结束后记得把 CE 切回去。
- 写库后用 `savework`；脚本里加 `UNDOABLE` 才能一键撤销。

## 10. 类型名对照（写代码常查）

| 概念 | PML 关键字 |
|---|---|
| 设备 / 子设备 | `EQUIPMENT` / `SUBEQUIPMENT` |
| 管口 | `NOZZLE`（缩写 `NOZZ`） |
| 圆柱 / 盒 / 锥 / 封头 | `CYLI` / `BOX` / `CONE` / `DISH` |
| 挤出体 / 回转体 / 环 | `EXTRUSION`（`EXTR`） / `REVOLUTION`（`REVO`） / `TORUS` |
| 负基本体 | `NCYL NBOX NCON NDIS NPYR NSLC NSNO NCTO NRTO NXTR NREV` |
| 结构 | `STRUCTURE` `FRMWORK` `SBFRAMEWORK` |
| 梯子平台 | `PLTFRM` `HANDRA` `RLADDR` `RLCAGE` `RLGATE` `STRFLT` |
| 路径 | `RPATH` + 子元素 `POINTR` |
| 轮廓 | `LOOP` + 子元素 `VERT`（`VERTEX`） |

文件扩展名与放置见 `SKILL.md` §5；元素合法父链与属性见 `db-model.md`。
