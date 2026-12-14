#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
pml_lint.py —— PDMS / E3D PML 脚本结构与上下文检查器

在没有 E3D 环境时做冒烟检查：块配对、定界符闭合、宏栈平衡、上下文非法语句、
裸 VAR、双斜杠名字、基本体独立 NAME、长度属性缺单位等。只做结构与词法判定，
语义 / 元素层次 / 几何仍需人工按 review-playbook 的 L2-L4 核查。

用法:
    python pml_lint.py [选项] <文件...>

选项:
    --context {auto,fnc,macro,command}  执行上下文（默认 auto，按扩展名+内容推断）
    --json                             输出 JSON（便于程序消费）
    -o <path>                          同时把文本报告写成 UTF-8 文件
    --strict                           把 warning 也当失败（退出码 1）
    --list-rules                       打印规则码表
    --no-color                         兼容占位（默认不着色）

退出码:
    0 = 无 error; 1 = 有 error（或 --strict 下有 warning）; 2 = 用法错误

上下文速记:
    fnc     = 编译后函数 / 方法 / 窗体定义 (.pmlfnc .pmlobj .pmlfrm .pmlcmd)
    macro   = 宏文件 (.pmlmac .dat)，命令 + PML1 控制流 + INPUT 块
    command = 命令级输入 (Command/Form Input)，逐行求值，禁一切宏级错误处理
"""

from __future__ import print_function

import io
import json
import os
import re
import sys

# --------------------------------------------------------------------------
# 规则表
# --------------------------------------------------------------------------
E, W, I = 'ERROR', 'WARNING', 'INFO'

RULES = [
    # code,   severity, title
    ('PML001', E, '块关键字不配对 (define/if/do/handle/form exit)'),
    ('PML002', E, '圆括号 / 方括号不平衡'),
    ('PML003', E, '| ... | 字符串定界符为奇数（未闭合）'),
    ('PML004', E, "单行 '...' / \"...\" 引号未闭合"),
    ('PML005', E, 'skip / break 出现在 do 循环之外'),
    ('PML006', W, 'elseif 缺 then'),
    ('PML007', W, '同一符号被重复 define'),
    ('PML010', E, '扩展名含大写字母（官方要求全小写）'),
    ('PML011', W, '扩展名不在允许集合内'),
    ('PML012', W, '缺文件头注释块 (-- File:)'),
    ('PML013', I, '文件名与内部主符号不一致'),
    ('PML020', E, '出现 // （路径或名字双斜杠，必中断宏）'),
    ('PML021', E, 'NEW / END 栈不平衡'),
    ('PML022', E, '基本体带独立 NAME 行'),
    ('PML023', E, '裸 VAR !x （缺类型声明）'),
    ('PML024', E, '宏里用 .name = 给元素命名'),
    ('PML025', E, '宏里抓 CE 引用 (= !!ce / !!ce = !x)'),
    ('PML026', E, 'INPUT BEGIN 缺对应 INPUT END'),
    ('PML027', E, '有 NEW 但缺 UNITS 声明'),
    ('PML028', W, '有 NEW 但缺 $S- （同义词未关）'),
    ('PML029', W, 'ONERROR GOLABEL 之后未 ONERROR RETURN 复位'),
    ('PML030', E, '命令级输入里出现宏级错误处理 / write / 块状 if'),
    ('PML040', W, '长度类属性赋裸数字（无单位）'),
    ('PML041', I, '宏里 POS 未带 WRT（嵌套元素会逐层叠加）'),
    ('PML042', W, '宏里调用 PML2 对象 / !!alert'),
    ('PML044', W, "CSV 行用 '...' 定界且含逗号（应用 |...|）"),
]

SEVERITY_ORDER = {E: 0, W: 1, I: 2}

ALLOWED_EXT = {'.pmlfnc', '.pmlobj', '.pmlfrm', '.pmlcmd', '.pmlmac', '.dat',
               '.pmlinc', '.pmltxt', '.pml'}

PRIMITIVE_TYPES = {
    'CYLI', 'CYLINDER', 'BOX', 'CONE', 'DISH', 'EXTR', 'EXTRUSION',
    'SNOUT', 'TORUS', 'PYRAMID', 'REVO', 'REVOLUTION', 'CTORUS',
    'SLOPE', 'SLC', 'SNO',
}

LENGTH_PROPS = ('height', 'diameter', 'radius', 'xlen', 'ylen', 'zlen',
                'thickn', 'width', 'depth', 'bore', 'spacing', 'lPitch')

# 块配对：start 用「行首」匹配，end 用整词匹配
BLOCK_PAIRS = [
    ('函数块',   r'^\s*define\s+function\b', r'\bendfunction\b'),
    ('方法块',   r'^\s*define\s+method\b',   r'\bendmethod\b'),
    ('对象块',   r'^\s*define\s+object\b',   r'\bendobject\b'),
    ('IF 块',    r'^\s*if\b',                r'\bendif\b'),
    ('DO 块',    r'^\s*do\b',                r'\benddo\b'),
    ('HANDLE 块', r'^\s*handle\b',           r'\bendhandle\b'),
]


class Finding(object):
    def __init__(self, code, line, msg, severity=None):
        self.code = code
        self.line = line
        self.msg = msg
        self.severity = severity or severity_of(code)

    def as_dict(self):
        return {'code': self.code, 'severity': self.severity,
                'line': self.line, 'message': self.msg}


def severity_of(code):
    for c, s, _ in RULES:
        if c == code:
            return s
    return W


# --------------------------------------------------------------------------
# 文本扫描：去注释、遮字符串
# --------------------------------------------------------------------------
def scan_lines(text):
    """返回 (masked_lines, raw_nocomment_lines)

    masked  : 注释去掉、字符串字面量替换为 '#'
    raw     : 只去注释，保留字符串原文
    """
    masked, raw = [], []
    for ln in text.splitlines():
        out, keep = [], []
        i, n = 0, len(ln)
        while i < n:
            ch = ln[i]
            if ch in ("'", '"', '|'):
                j = ln.find(ch, i + 1)
                if j < 0:                       # 未闭合：原样保留，交给 PML004/003
                    out.append(ln[i:])
                    keep.append(ln[i:])
                    break
                out.append('#')
                keep.append(ln[i:j + 1])
                i = j + 1
                continue
            if ln.startswith('--', i) or ln.startswith('$*', i):
                break
            out.append(ch)
            keep.append(ch)
            i += 1
        masked.append(''.join(out))
        raw.append(''.join(keep))
    return masked, raw


def count(pat, lines, flags=re.I):
    return sum(len(re.findall(pat, ln, flags)) for ln in lines)


# --------------------------------------------------------------------------
# 主检查
# --------------------------------------------------------------------------
def detect_context(ext, text):
    """macro = 带 INPUT 块 / ONERROR 的宏文件；command = 逐行求值的命令级输入"""
    has_input = re.search(r'^\s*(INPUT\s+BEGIN|ONERROR|GOLABEL|LABEL)\b',
                          text, re.M | re.I) is not None
    if ext in ('.pmlmac', '.dat'):
        return 'macro' if has_input else 'command'
    if re.search(r'^\s*(define\s+(function|method|object)|setup\s+form|'
                 r'layout\s+form|setup\s+command)\b', text, re.M | re.I):
        return 'fnc'
    if re.search(r'^\s*NEW\b', text, re.M | re.I):
        return 'macro' if has_input else 'command'
    return 'fnc'


def lint_text(path, text, context='auto'):
    ext = os.path.splitext(path)[1].lower() if path != '<stdin>' else '.pmlfnc'
    real_ext = os.path.splitext(path)[1] if path != '<stdin>' else '.pmlfnc'
    ctx = detect_context(ext, text) if context == 'auto' else context
    masked, raw = scan_lines(text)
    out = []

    def add(code, idx, msg):
        out.append(Finding(code, idx + 1, msg))

    # ---------------- 文件级 ----------------
    if real_ext and real_ext != real_ext.lower():
        add('PML010', 0, '扩展名 "%s" 含大写，须改为 "%s"' % (real_ext, real_ext.lower()))
    if ext and ext not in ALLOWED_EXT:
        add('PML011', 0, '未知扩展名 "%s"' % ext)
    if ext in ('.pmlfnc', '.pmlobj', '.pmlfrm', '.pmlcmd', '.pmlmac'):
        head = '\n'.join(text.splitlines()[:40])
        if '-- File:' not in head:
            add('PML012', 0, '文件头 40 行内未找到 "-- File:" 注释块')

    # ---------------- 块配对 ----------------
    for label, s_pat, e_pat in BLOCK_PAIRS:
        a = count(s_pat, masked)
        b = count(e_pat, masked)
        if a != b:
            add('PML001', 0, '%s 不配对：起始 %d 个 / 结束 %d 个' % (label, a, b))

    forms = count(r'^\s*(setup|layout)\s+form\b', masked)
    exits = count(r'^\s*exit\b', masked)
    if forms > 0 and exits < forms:
        add('PML001', 0, 'form 定义 %d 个但 exit 只有 %d 个（frame/bar 块也需 exit）'
            % (forms, exits))

    # ---------------- 定界符 ----------------
    flat = '\n'.join(masked)
    for op, cl, name in (('(', ')', '圆括号'), ('[', ']', '方括号')):
        a, b = flat.count(op), flat.count(cl)
        if a != b:
            add('PML002', 0, '%s不平衡：%d vs %d' % (name, a, b))
    # 已闭合的字符串在 masked 里变成 '#'，残留定界符即未闭合
    for idx, ln in enumerate(masked):
        if '|' in ln:
            add('PML003', idx, '本行 | 定界符未闭合')
        if "'" in ln or '"' in ln:
            add('PML004', idx, '本行引号未闭合')
        if re.match(r'^\s*elseif\b', ln, re.I) and 'then' not in ln.lower():
            add('PML006', idx, 'elseif 缺 then')

    # ---------------- 循环内 skip / break ----------------
    do_depth = 0
    for idx, ln in enumerate(masked):
        if re.match(r'^\s*enddo\b', ln, re.I):
            do_depth = max(0, do_depth - 1)
            continue
        if re.match(r'^\s*do\b', ln, re.I):
            do_depth += 1
            continue
        if re.match(r'^\s*(skip|break)\b', ln, re.I) and do_depth == 0:
            add('PML005', idx, '%s 在 do 循环之外' % ln.strip().split()[0].upper())

    # ---------------- 重复 define ----------------
    seen = {}
    for idx, ln in enumerate(masked):
        m = re.match(r'^\s*define\s+(?:function|method|object)\s+(!!?\w+|\.\w+)',
                     ln, re.I)
        if m:
            sym = m.group(1).lower()
            if sym in seen:
                add('PML007', idx, '符号 %s 已在第 %d 行定义' % (m.group(1), seen[sym] + 1))
            else:
                seen[sym] = idx

    # ---------------- 文件名 vs 主符号 ----------------
    if ext == '.pmlfnc' and path != '<stdin>':
        base = os.path.splitext(os.path.basename(path))[0].lower()
        syms = set(s.lower() for s in
                   re.findall(r'^\s*define\s+function\s+!!(\w+)', flat, re.I | re.M))
        if syms and base not in syms:
            add('PML013', 0, '文件名 "%s" 与文件内任何函数名都不一致（建议与主函数同名）'
                % base)

    # ================= 语句型文件（宏 / 命令级输入）公共规则 =================
    if ctx in ('macro', 'command'):
        # PML020 双斜杠
        for idx, ln in enumerate(raw):
            if '//' in ln:
                add('PML020', idx, '出现 "//"，名字/路径只允许一个前导斜杠')

        # PML021 NEW / END 栈
        depth, min_depth, nnew, nend = 0, 0, 0, 0
        for idx, ln in enumerate(masked):
            if re.match(r'^\s*NEW\b', ln, re.I):
                depth += 1
                nnew += 1
            elif re.match(r'^\s*END\b', ln, re.I):
                depth -= 1
                nend += 1
                min_depth = min(min_depth, depth)
        if min_depth < 0:
            add('PML021', 0, 'END 多于 NEW（NEW=%d, END=%d），存在多余 END' % (nnew, nend))
        elif nnew - nend > 1:
            add('PML021', 0, 'NEW/END 不平衡：NEW=%d END=%d（差值应为 0；根元素留收口时为 1）'
                % (nnew, nend))

        # PML022 基本体带 NAME
        last_new, last_idx = None, 0
        for idx, ln in enumerate(masked):
            m = re.match(r'^\s*NEW\s+([A-Za-z0-9_]+)', ln, re.I)
            if m:
                last_new, last_idx = m.group(1).upper(), idx
                continue
            if re.match(r'^\s*NAME\b', ln, re.I) and last_new in PRIMITIVE_TYPES:
                add('PML022', idx, '基本体 %s（第 %d 行）不应写独立 NAME 行'
                    % (last_new, last_idx + 1))

        # PML023 裸 VAR
        for idx, ln in enumerate(masked):
            if re.match(r'^\s*VAR\s+!\w+\s*$', ln, re.I):
                add('PML023', idx, '裸 VAR 缺类型：应写 VAR !x <TYPE>，或直接赋值创建')

        # PML024 .name =
        for idx, ln in enumerate(masked):
            if re.search(r'\.name\s*=', ln, re.I) and 'NAME /' not in ln.upper():
                add('PML024', idx, '.name 赋值在宏里会走 gadget 命名路径，改用 NAME /纯名')

        # PML025 抓 CE
        for idx, ln in enumerate(masked):
            if re.search(r'!\w+\s*=\s*!!ce\s*$', ln, re.I) or \
               re.match(r'^\s*!!ce\s*=\s*!', ln, re.I):
                add('PML025', idx, '宏里不要抓 CE 引用；用 NEW/END 栈表达层次')

        # PML027 / PML028
        if count(r'^\s*NEW\b', masked) > 0:
            if count(r'^\s*UNITS\b', masked) == 0:
                add('PML027', 0, '有 NEW 但缺 UNITS 声明（数值单位会随 session 变）')
            if count(r'^\s*\$S-\s*$', masked) == 0:
                add('PML028', 0, '有 NEW 但缺 $S- （同义词未关，缩写行为不受控）')

    # ================= 宏文件（含 INPUT 块）专属 =================
    if ctx == 'macro':
        nb = count(r'^\s*INPUT\s+BEGIN\b', masked)
        ne = count(r'^\s*INPUT\s+END\b', masked)
        if nb != ne:
            add('PML026', 0, 'INPUT BEGIN %d 个 / INPUT END %d 个' % (nb, ne))

        if count(r'ONERROR\s+GOLABEL', masked) > 0 and \
           count(r'ONERROR\s+RETURN', masked) == 0:
            add('PML029', 0, 'ONERROR GOLABEL 之后没有 ONERROR RETURN 复位')

        # PML041 POS 无 WRT（INPUT 块内相对坐标很常见，仅提示）
        for idx, ln in enumerate(masked):
            if re.match(r'^\s*POS\b', ln, re.I) and 'WRT' not in ln.upper():
                add('PML041', idx, 'POS 未带 WRT：嵌套元素会逐层叠加')

        # PML042 PML2 调用
        for idx, ln in enumerate(masked):
            if re.search(r'!!alert\.|object\s+\w+\s*\(', ln, re.I):
                add('PML042', idx, '宏里出现 PML2 对象/!!alert 调用，命令级可能不识别')

    # ================= 命令级输入上下文 =================
    if ctx == 'command':
        illegal = [
            (r'^\s*ONERROR\b', 'ONERROR'),
            (r'^\s*LABEL\b', 'LABEL'),
            (r'^\s*GOLABEL\b', 'GOLABEL'),
            (r'^\s*handle\b', 'handle'),
            (r'^\s*elsehandle\b', 'elsehandle'),
            (r'^\s*endhandle\b', 'endhandle'),
            (r'^\s*write\b', 'write'),
        ]
        for idx, ln in enumerate(masked):
            for pat, token in illegal:
                if re.match(pat, ln, re.I):
                    add('PML030', idx, '命令级输入不支持 %s （(46,80) Invalid syntax）' % token)
            if re.match(r'^\s*if\b.*\bthen\s*$', ln, re.I):
                add('PML030', idx, '命令级输入不支持块状 if ... then ... endif')

    # ================= 通用语义启发 =================
    len_alt = '|'.join(LENGTH_PROPS)
    for idx, ln in enumerate(masked):
        m = re.search(r'\.(%s)\s*=\s*(-?\d+(?:\.\d+)?)\s*$' % len_alt, ln, re.I)
        if m:
            add('PML040', idx, '属性 .%s 赋裸数字 %s（缺单位，英制项目会差 25.4 倍）'
                % (m.group(1), m.group(2)))
        if re.search(r'write(Record|File|Line)', ln, re.I):
            if '|' not in ln and re.search(r"'[^']*,[^']*'", ln):
                add('PML044', idx, "CSV 用 '...' 定界且含逗号，应改用 |...|")

    # 排序去重
    uniq, seen_key = [], set()
    for f in sorted(out, key=lambda x: (SEVERITY_ORDER[x.severity], x.line, x.code)):
        k = (f.code, f.line, f.msg)
        if k in seen_key:
            continue
        seen_key.add(k)
        uniq.append(f)
    return uniq, ctx


# --------------------------------------------------------------------------
# 输出
# --------------------------------------------------------------------------
def format_report(results):
    lines, nerr, nwarn = [], 0, 0
    for path, findings, ctx in results:
        lines.append('=' * 72)
        lines.append('file: %s   [context: %s]' % (path, ctx))
        if not findings:
            lines.append('  OK  未发现问题')
        for f in findings:
            if f.severity == E:
                nerr += 1
            elif f.severity == W:
                nwarn += 1
            loc = ('line %-5d' % f.line) if f.line else 'file      '
            lines.append('  [%s] %-7s %-8s %s' % (f.severity[0], f.code, loc, f.msg))
        lines.append('')
    lines.append('-' * 72)
    lines.append('汇总: %d error, %d warning  →  %s'
                 % (nerr, nwarn, '通过' if nerr == 0 else '未通过'))
    return '\n'.join(lines), nerr, nwarn


def print_rules():
    for code, sev, title in RULES:
        print('%s  %-7s %s' % (code, sev, title))


def read_text(path):
    data = io.open(path, 'rb').read()
    for enc in ('utf-8-sig', 'utf-8', 'gbk'):
        try:
            return data.decode(enc)
        except UnicodeDecodeError:
            continue
    return data.decode('utf-8', 'replace')


def main(argv):
    args = list(argv[1:])
    context = 'auto'
    as_json = strict = False
    out_path = None

    if '--list-rules' in args:
        print_rules()
        return 0
    if '--context' in args:
        i = args.index('--context')
        if i + 1 >= len(args):
            print('--context 需要一个值: auto|fnc|macro|command')
            return 2
        context = args[i + 1].lower()
        if context not in ('auto', 'fnc', 'macro', 'command'):
            print('未知上下文: %s' % context)
            return 2
        del args[i:i + 2]
    if '-o' in args:
        i = args.index('-o')
        out_path = args[i + 1] if i + 1 < len(args) else None
        del args[i:i + 2]
    if '--json' in args:
        as_json = True
        args.remove('--json')
    if '--strict' in args:
        strict = True
        args.remove('--strict')
    for flag in ('--no-color',):
        if flag in args:
            args.remove(flag)

    files = [a for a in args if not a.startswith('-')]
    if not files:
        print(__doc__)
        return 2

    results, missing = [], False
    for p in files:
        if not os.path.exists(p):
            print('找不到文件: %s' % p)
            missing = True
            continue
        text = read_text(p)
        findings, ctx = lint_text(p, text, context)
        results.append((p, findings, ctx))

    if as_json:
        payload = {
            'files': [{'path': p, 'context': c,
                       'findings': [f.as_dict() for f in fs]} for p, fs, c in results],
            'summary': {
                'errors': sum(1 for _, fs, _ in results for f in fs if f.severity == E),
                'warnings': sum(1 for _, fs, _ in results for f in fs if f.severity == W),
                'infos': sum(1 for _, fs, _ in results for f in fs if f.severity == I),
            },
        }
        text_out = json.dumps(payload, ensure_ascii=False, indent=2)
        print(text_out)
        nerr = payload['summary']['errors']
        nwarn = payload['summary']['warnings']
    else:
        text_out, nerr, nwarn = format_report(results)
        print(text_out)

    if out_path:
        io.open(out_path, 'w', encoding='utf-8').write(text_out)

    if missing:
        return 2
    if nerr or (strict and nwarn):
        return 1
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv))
