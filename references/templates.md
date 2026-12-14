# 可直接改的骨架

七种骨架，全部对齐 AVEVA 自身写法。**改符号名，保留文件头结构与错误处理形状。**

生成方式（省手打）：

```bash
python ../scripts/pml_scaffold.py --type fnc  --name myExport  --module design
python ../scripts/pml_scaffold.py --type mac  --name CreateVessel --module design -o ./out
python ../scripts/pml_scaffold.py --list-types
```

---

## 1. 函数 / 过程 —— `.pmlfnc`

```pml
----------------------------------------------------------------------
--
-- File:            myexport.pmlfnc
--   Type:          Function Definition
--   Group:         General Application
--     Keyword:     GEN
--   Module:        design
--
-- Author:          <author>
-- Created:         <YYYY-MM-DD>
--
-- Description:
-- 一句话说明这个函数干什么。
--
----------------------------------------------------------------------
-- Function Type:   Function
-- Arguments:
--   [#] [R/RW] [Data Type] [Description]
--    1   R      STRING      Scope description
-- Return:
--   BOOLEAN  TRUE if succeeded
----------------------------------------------------------------------

define function !!myExport(!scope is STRING) is BOOLEAN

  -- 1) 参数校验
  if (!scope.eq('')) then
    !!alert.error('Scope is required.')
    return false
  endif

  -- 2) 业务逻辑（任何可能 unset 的属性读取都套 handle）
  var !items COLLECT ALL NOZZ FOR CE
  handle any
    !!alert.error('Collection failed.')
    return false
  endhandle

  !count = (!items.size())
  if (!count.eq(0)) then
    !!alert.warning('Nothing found in the selected scope.')
    return false
  endif

  do !i from 1 to !count
    $!items[!i]
    handle any
      skip
    endhandle

    !name = (name)
    handle any
      !name = ''
    endhandle
  enddo

  -- 3) 结果反馈
  !!alert.info(|Exported $!count item(s).|)
  return true

endfunction
-- End of function definition for !!myExport
```

纯过程（不返回）去掉 `is BOOLEAN`，`return` 不带值。

---

## 2. 用户对象 —— `.pmlobj`

```pml
----------------------------------------------------------------------
-- File:            mything.pmlobj
--   Type:          Object Definition
--   Module:        design
-- Description:     一句话说明这个对象存什么。
-- Methods defined:
--  Method call                Return     Description
--  myThing(DBREF)             -          Constructor
----------------------------------------------------------------------

define object MYTHING
  member .reference is DBREF
  member .position  is POSITION
  member .xlen      is REAL
  member .name      is STRING
endobject
-- End of object definition

define method .myThing(!thingRef is DBREF)
  !this.reference = !thingRef
  handle any
    !this.position = !thingRef.position
    !this.xlen     = !thingRef.xlen
  endhandle
endmethod
```

对象成员只能在方法里访问；构造方法名与对象名同名（首字母小写）。

---

## 3. 窗体（旧式）—— `.pmlfrm`

```pml
setup form !!myForm

  !!myForm.formTitle = 'My Form'
  !!myForm.iconTitle = 'My'
  !!myForm.callback  = '!!myForm.init()'

  member .data is MYTHING

  frame .options ' Options ' at xmin ymin
    toggle .flag   'Enable something' at xmin+1 ymax
    text   .prefix 'Default prefix  ' at xmin ymax+0.2 width 6 is STRING
  exit

  button .ok     '  OK  ' at x0 ymax+0.5 ok
  button .cancel 'Cancel' at xmax form-size ymin cancel

exit
-- End of form definition for !!myForm

define method .myForm()
  !this.flag.callback = '!!myForm.data.flag(!!myForm.flag.val)'
endmethod

define method .init()
  !this.flag.val = !this.data.flag()
endmethod
```

- `frame` / `bar` 块**也必须 `exit`**，漏一个整个窗体加载失败。
- `ok` / `cancel` 按钮关键字自带关闭行为；需要自定义逻辑就写回调。

## 3b. 窗体（新式 layout，支持 anchor / dock）

```pml
import 'PositionControl'
handle ANY
endhandle

layout form !!myDlg dialog docking

  button .pick at x0.2 y0 callback '!this.pickMethod()' pixmap width 32 height 32
  line .line1 at xmin ymax anchor left + right + top horizontal width 34
  frame .panel panel anchor left + right + top at xmin ymax+.25 width 34 height 4
    container .netContainer nobox PMLNetCONTROL 'NET' dock fill
  exit

  member .storedPosition is POSITION

  using namespace 'Aveva.Core.Presentation'
  member .posControl is POSITIONCONTROL

exit

define method .myDlg()
  !this.iconTitle = 'My'
  !this.formTitle = 'My Dialog'
  !this.callback  = '!this.init()'
endmethod
```

- `.NET` 成员类型声明前必须先 `using namespace`，且**顺序在 member 之前**。
- 显示 `show !!myForm`；关闭 `hide !!myForm` / `kill !!myForm`；判已显示 `!!myForm.shown()`。

---

## 4. 命令（挂 UI）—— `.pmlcmd`

```pml
setup command !!myCommand
exit

define method .myCommand()
  !this.key     = 'AVEVA.MyCompany.CommandMyThing'
  !this.execute = 'execute'
endmethod

define method .execute(!dummyArgs is ARRAY)
  !!runSynonymWithArgs('CALLG XCRTPURP ZONE $$<My Thing$$>')
endmethod
```

---

## 5. 建模函数（PML2 上下文，可切 CE）

```pml
define function !!createSomething() is BOOLEAN

  -- 1) 参数
  !tag = !!alert.input('位号', 'V-101')
  if (!tag.unset()) then
    return false
  endif

  -- 2) 层次检查（EQUIPMENT 只能建在 ZONE 下）
  !ownerType = !!ce.type
  if (!ownerType.inset('ZONE', 'SITE')) then
    !!alert.error(|当前 CE 是 $!ownerType，请先导航到 ZONE。|)
    return false
  endif

  -- 3) 撤销标记（改库必须）
  !undo = object UNDOABLE()
  !undo.description('Create ' & !tag)
  !undo.add()

  -- 4) 建设备
  NEW EQUIPMENT
  handle any
    !!alert.error('创建 EQUIPMENT 失败: ' & !!error.text)
    return false
  endhandle
  !equi = !!ce
  !equi.name        = !tag                 -- 函数里可用 .name（命令级不行，见 §7）
  !equi.description = 'Created by script'
  !equi.position    = object POSITION('E0 N0 U0 WRT OWNER')

  -- 5) 建基本体（轴向 = 局部 Z）
  NEW CYLI
  handle any
    !!alert.error('创建筒体失败: ' & !!error.text)
    return false
  endhandle
  !shell = !!ce
  !shell.position    = object POSITION('E0 N0 U0 WRT OWNER')
  !shell.orientation = object ORIENTATION('Z IS U')      -- 竖放；卧放改 'Z IS E AND Y IS U'
  !shell.diameter    = 2000mm
  !shell.height      = 6000mm

  -- 6) 循环建子件：每次先回到父级
  do !i from 1 to (!nozzleData.size())
    !!ce = !equi
    NEW NOZZ
    handle (41,8)
      !!alert.warning('当前层次不允许建 NOZZ')
      skip
    endhandle
    !nozz = !!ce
    !nozz.position = !surfacePos
    !nozz.height   = !proj
    ORI P1 IS $!radialDir
  enddo

  !!ce = !equi
  !!alert.info(|已创建 $!tag，校核后请 savework。|)
  return true

endfunction
```

要点：**每次建子件前 `!!ce = !parent`**（`NEW` 之后 CE 就是新元素）；`!ref = !!ce` 抓引用。

---

## 6. 导出函数（文件浏览器 + CSV）

```pml
define function !!exportToCsv()
  using namespace 'Aveva.Core.Presentation'
  !browser  = object PMLFILEBROWSER('SAVE')
  !seedFile = |Export_$(!!user)_$(!!date).csv|
  !browser.show(|%AVEVA_DESIGN_USER%|, !seedFile, 'Save CSV', false,
                'CSV Files (*.csv)|*.csv', 1)
  if (!browser.file().eq('')) then
    return
  endif
  !fileName = !browser.file()

  !out = object FILE(!fileName)
  !out.open('OVERWRITE')
  handle any
    !!alert.error(|无法创建文件: $!fileName|)
    return
  endhandle

  -- 表头：|...| 定界 + \uFEFF（Excel 中文不乱码）
  !out.writeRecord(|\uFEFFName,Bore(mm),E,N,U|)

  var !list COLLECT ALL NOZZ FOR CE
  !n = (!list.size())

  do !i from 1 to !n
    $!list[!i]
    handle any
      skip
    endhandle

    !name = (name)
    !bore = (p1 bore)
    handle any
      !bore = ''
    endhandle
    !pw = (pos wrt world)
    handle any
      !pw = object POSITION()
    endhandle

    !line = |$!name,$!bore,$(!pw.east.string('D2')),$(!pw.north.string('D2')),$(!pw.up.string('D2'))|
    !out.writeRecord(!line)
  enddo

  !out.close()
  !!alert.info(|已导出 $!n 条到 $!fileName|)
endfunction
```

`browser.file()` 为空 = 用户取消 → 立即 return；`close()` 不可省。

---

## 7. 宏（带 INPUT 块，可容错）—— `.pmlmac` / `.dat`

```pml
$S-                           -- 同义词转换 OFF
ONERROR GOLABEL /MACERR       -- 出错跳转
UNITS mm DISTANCE             -- 必写：数值单位不随 session 变
UNITS mm BORE

INPUT BEGIN

  NEW EQUIPMENT
  NAME /V-101                 -- 只写一个前导斜杠 + 纯名
  DESC Vertical tank

    NEW CYLI
    POS E 0 N 0 U 5000        -- POS 的参考系 = owner
    ORI Z is U
    DIAM 4000
    HEIG 8000
    END                       -- 顶层元素也要 END，否则后续 NEW 挂错父

  END

INPUT END                     -- 必须与 INPUT BEGIN 配对

LABEL /MACERR
ONERROR RETURN                -- 复位，防止 INPUT 本体出错时跳回标签死循环
handle ANY
  $S+
  RETURN ERROR
endhandle
$S+                           -- 同义词转换 ON
```

变量只能写在 `INPUT BEGIN` **之前**（如 `var !units units`）；INPUT 区内只放命令。

---

## 8. 命令级宏（零容错，给 E3D 导入用）—— `.pmlmac`

命令级输入不支持 `ONERROR/handle/write/if`，所以**一条都不写**：

```pml
-- 变量：只允许「数组元素赋值」，且放在 $S- 之前
!railH[1] = 1100mm

$S-
UNITS mm DISTANCE
UNITS mm BORE

NEW EQUIPMENT
NAME /V-101
!!ce.description = 'Vertical tank'
!!ce.position = object POSITION('E0 N0 U0 WRT WORLD')

  NEW CYLI
  !!ce.position = object POSITION('E0 N0 U5000 WRT WORLD')
  !!ce.orientation = object ORIENTATION('Z IS U')
  !!ce.diameter = 4000mm
  !!ce.height = 8000mm
  END

END

NEW STRUCTURE                 -- 与设备同级，同挂一个 ZONE
NAME /V-101_ACC
!!ce.position = object POSITION('E0 N0 U0 WRT WORLD')

  NEW PLTFRM
  NAME /V-101_ACC_P1
  !!ce.position = object POSITION('E0 N0 U4500 WRT WORLD')
  !!ce.thickn = 8mm
  !!ce.closeFlag = true
    NEW RPATH
      NEW POINTR
      !!ce.position = object POSITION('E2000 N-1500 U4500 WRT WORLD')
      END
    END
  RULE REXE
  END

END

$S+
```

完整可运行版本：`examples/native-access.pmlmac`（平台 + 护栏 + 直梯 + 护笼）。
