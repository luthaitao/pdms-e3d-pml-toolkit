#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
pml_scaffold.py —— 生成 PML 骨架文件（函数 / 对象 / 窗体 / 命令 / 宏 / 命令级宏）

用法:
    python pml_scaffold.py --type fnc --name myExport [--module design]
    python pml_scaffold.py --type mac --name CreateVessel --module design -o ./out
    python pml_scaffold.py --list-types

选项:
    --type     fnc | obj | frm | cmd | mac | cmdm      （必填）
    --name     符号名，可带 !! 前缀（必填）
    --module   模块名，写入文件头并给出建议目录（默认 common）
    --desc     一句话描述
    --author   作者（默认空）
    -o DIR     输出目录；不给则打印到 stdout
    --force    覆盖已存在文件

约定: 文件名 = 符号名全小写；扩展名全小写；放置目录见 SKILL.md §5。
"""

from __future__ import print_function

import io
import os
import re
import sys

TYPES = {
    'fnc':  ('.pmlfnc', 'functions',  '函数 / 过程'),
    'obj':  ('.pmlobj', 'objects',    '用户对象类型'),
    'frm':  ('.pmlfrm', 'forms',      '窗体'),
    'cmd':  ('.pmlcmd', 'commands',   '命令对象'),
    'mac':  ('.pmlmac', 'data',       '宏（带 INPUT 块，可容错）'),
    'cmdm': ('.pmlmac', 'data',       '命令级宏（零容错，供导入）'),
}

HEADER = """----------------------------------------------------------------------
--
-- File:            {fname}
--   Type:          {ftype}
--   Group:         General Application
--     Keyword:     GEN
--   Module:        {module}
--
-- Author:          {author}
-- Created:         {date}
--
-- Description:
-- {desc}
--
----------------------------------------------------------------------
"""

FNC = HEADER + """-- Function Type:   Function
-- Arguments:
--   [#] [R/RW] [Data Type] [Description]
--    1   R      STRING      <参数说明>
-- Return:
--   BOOLEAN  TRUE if succeeded
----------------------------------------------------------------------

define function !!{sym}(!arg is STRING) is BOOLEAN

  -- 1) 参数校验
  if (!arg.eq('')) then
    !!alert.error('Argument is required.')
    return false
  endif

  -- 2) 改库脚本必须加撤销标记（只读脚本删掉这段）
  !undo = object UNDOABLE()
  !undo.description('{sym}')
  !undo.add()

  -- 3) 业务逻辑：任何可能 unset 的属性读取都套 handle
  !value = ''
  handle any
    !value = (description)
  endhandle

  -- 4) 结果反馈
  !!alert.info(|Done: $!value|)
  return true

endfunction
-- End of function definition for !!{sym}
"""

OBJ = HEADER + """-- Methods defined:
--  Method call                Return     Description
--  {sym}(DBREF)               -          Constructor method
----------------------------------------------------------------------

define object {OBJ}
  member .reference is DBREF
  member .name      is STRING
endobject
-- End of object definition

define method .{sym}(!ref is DBREF)
  !this.reference = !ref
  !this.name = ''
  handle any
    !this.name = !ref.name
  endhandle
endmethod
"""

FRM = HEADER + """-- 旧式窗体骨架（需要 anchor / dock 可缩放时改用 layout form，
-- 见 references/templates.md）
----------------------------------------------------------------------

setup form !!{sym}

  !!{sym}.formTitle = '<窗体标题>'
  !!{sym}.iconTitle = '<短标题>'
  !!{sym}.callback  = '!!{sym}.init()'

  member .value is STRING

  frame .main ' Options ' at xmin ymin width 24 height 3
    text .prefix 'Prefix  ' at xmin+1 ymax width 8 is STRING
    toggle .flag 'Enable' at xmin+1 ymax+0.2
  exit

  button .ok     '  OK  ' at x0 ymax+0.5 ok
  button .cancel 'Cancel' at xmax form-size ymin cancel

exit
-- End of form definition for !!{sym}

define method .{sym}()
  !this.value = ''
endmethod

define method .init()
  !this.prefix.val = !this.value
endmethod

define method .ok()
  !this.value = !this.prefix.val
  hide !!{sym}
endmethod

define method .cancel()
  hide !!{sym}
endmethod
"""

CMD = HEADER + """----------------------------------------------------------------------

setup command !!{sym}
exit

define method .{sym}()
  !this.key     = 'AVEVA.{module}.Command{sym}'
  !this.execute = 'execute'
endmethod

define method .execute(!dummyArgs is ARRAY)
  !!alert.info('Command {sym} executed.')
endmethod
"""

MAC = HEADER + """-- 上下文: 宏文件（INPUT 块 + 宏级错误处理）
-- 要点:  UNITS 必写；INPUT BEGIN 必须配 INPUT END；NEW 与 END 靠栈配对；
--        输错时跳 LABEL 并 RETURN ERROR；ONERROR RETURN 复位防死循环。
----------------------------------------------------------------------

$S-
ONERROR GOLABEL /MACERR
UNITS mm DISTANCE
UNITS mm BORE

INPUT BEGIN

  NEW EQUIPMENT
  NAME /<位号>
  DESC <设备描述>

    NEW CYLI
    POS E 0 N 0 U 5000
    ORI Z is U
    DIAM 4000
    HEIG 8000
    END

  END

INPUT END

LABEL /MACERR
ONERROR RETURN
handle ANY
  $S+
  RETURN ERROR
endhandle
$S+
"""

CMDM = HEADER + """-- 上下文: 命令级输入（Command/Form Input）—— 零容错语句：
--        不写 ONERROR / GOLABEL / LABEL / handle / write / 块状 if。
--        变量只能用「数组元素赋值」，且放在 $S- 之前。
-- 层级:   设备与梯子平台各挂一个顶层元素，同属当前 ZONE，靠 END 收口。
----------------------------------------------------------------------

-- 变量：唯一允许的形态（一个数组元素 = 一个横杆高度）
!railH[1] = 1100mm

$S-
UNITS mm DISTANCE
UNITS mm BORE

NEW EQUIPMENT
NAME /<位号>
!!ce.position = object POSITION('E0 N0 U0 WRT WORLD')

  NEW CYLI
  !!ce.position = object POSITION('E0 N0 U5000 WRT WORLD')
  !!ce.orientation = object ORIENTATION('Z IS U')
  !!ce.diameter = 4000mm
  !!ce.height = 8000mm
  END

END

NEW STRUCTURE
NAME /<位号>_ACC
!!ce.position = object POSITION('E0 N0 U0 WRT WORLD')

  NEW PLTFRM
  !!ce.position = object POSITION('E0 N0 U4500 WRT WORLD')
  !!ce.orientation = object ORIENTATION('Z IS U')
  !!ce.thickn = 8mm
  !!ce.closeFlag = true
    NEW RPATH
      NEW POINTR
      !!ce.position = object POSITION('E2000 N-1500 U4500 WRT WORLD')
      END
      NEW POINTR
      !!ce.position = object POSITION('E4400 N-1500 U4500 WRT WORLD')
      END
      NEW POINTR
      !!ce.position = object POSITION('E4400 N1500 U4500 WRT WORLD')
      END
    END
  RULE REXE
  END

END

$S+
"""

TEMPLATES = {'fnc': FNC, 'obj': OBJ, 'frm': FRM, 'cmd': CMD, 'mac': MAC, 'cmdm': CMDM}


def today():
    import datetime
    return datetime.date.today().isoformat()


def normalise_name(raw):
    name = raw.strip().lstrip('!')
    if not name:
        raise ValueError('名字为空')
    if not re.match(r'^[A-Za-z_][A-Za-z0-9_]*$', name):
        raise ValueError('名字只能是字母 / 数字 / 下划线，且以字母开头: %s' % raw)
    return name


def render(kind, name, module, desc, author):
    ext, subdir, label = TYPES[kind]
    sym = name[0].lower() + name[1:]
    obj = re.sub(r'(?<!^)(?=[A-Z])', '_', name).upper()
    fname = sym.lower() + ext
    body = TEMPLATES[kind].format(
        fname=fname, ftype=label, module=module, author=author or '<author>',
        date=today(), desc=desc or 'TODO: 一句话说明本文件做什么。',
        sym=sym, OBJ=obj)
    return fname, subdir, body


def main(argv):
    args = list(argv[1:])
    if '--list-types' in args:
        for k, (ext, subdir, label) in sorted(TYPES.items()):
            print('%-5s %-8s %-14s %s' % (k, ext, subdir, label))
        return 0

    def take(flag, default=None):
        if flag in args:
            i = args.index(flag)
            if i + 1 >= len(args):
                raise SystemExit('%s 需要一个值' % flag)
            val = args[i + 1]
            del args[i:i + 2]
            return val
        return default

    kind = take('--type')
    name = take('--name')
    module = take('--module', 'common')
    desc = take('--desc', '')
    author = take('--author', '')
    outdir = take('-o')
    force = '--force' in args

    if not kind or not name:
        print(__doc__)
        return 2
    if kind not in TYPES:
        print('未知 --type: %s（可选 %s）' % (kind, '/'.join(sorted(TYPES))))
        return 2
    try:
        name = normalise_name(name)
    except ValueError as exc:
        print(exc)
        return 2

    fname, subdir, body = render(kind, name, module, desc, author)

    if not outdir:
        print(body)
        print('-- 建议放置: %%PMLLIB%%\\%s\\%s\\%s' % (module, subdir, fname))
        return 0

    if not os.path.isdir(outdir):
        print('输出目录不存在: %s' % outdir)
        return 2
    path = os.path.join(outdir, fname)
    if os.path.exists(path) and not force:
        print('已存在，未覆盖（加 --force 覆盖）: %s' % path)
        return 1
    io.open(path, 'w', encoding='utf-8', newline='\n').write(body)
    print('已生成: %s' % path)
    print('建议放置: %%PMLLIB%%\\%s\\%s\\%s' % (module, subdir, fname))
    print('下一步:  pml rehash   然后命令行触发')
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv))
