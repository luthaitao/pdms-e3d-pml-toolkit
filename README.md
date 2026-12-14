# PDMS / E3D PML 脚本工具箱

> AVEVA PDMS / Everything3D (E3D) 的 PML2 脚本「生成 + 审查」工具箱：一条命令生成合规骨架，27 条规则静态检查器兜住语法、层次、坐标与单位类错误。

写的是 **PML2**（不是 PML1）。产出可直接放进 `PMLLIB` 搜索路径，被 `pml rehash` 索引。

## ✨ 特性

- **可执行的静态检查器** —— `pml_lint.py` 内置 27 条规则，按 `fnc` / `macro` / `command` 三种上下文切换规则集。命令级输入里写了 `ONERROR`/`handle`/`write` 这类必然触发 `(46,80)` 的写法，能在上传前就被拦下。
- **骨架生成器** —— `pml_scaffold.py` 生成 6 类文件骨架（函数 / 对象 / 窗体 / 命令 / 建模宏 / 命令级宏），生成的骨架自身即通过检查器。
- **元素父链与几何属性表** —— 合法父链、基本体轴向与 `POS` 参考点、`DISH`/`REVO`/`EXTRUSION` 参数、原生 Access 属性，附 E3D 官方手册章节号，避免「属性名拼对但挂错父」。
- **审查方法论** —— 四层检查法（结构 → 上下文 → 父链与属性 → 几何与单位）、P0–P3 定级、固定四段报告模板，附两个完整实战案例。
- **真实示例** —— 6 个可直接跑的 PML 文件 + 1 份 32 列 CSV 样例，覆盖管口导出、卧式容器、椭圆封头、梯子平台批量导入。

## 🚀 快速开始

```bash
# 环境要求：Python 3.8+（仅用标准库，无第三方依赖）
git clone https://github.com/luthaitao/pdms-e3d-pml-toolkit.git
cd pdms-e3d-pml-toolkit

# 1) 自检：示例应全部 0 error 0 warning
python scripts/pml_lint.py examples/*.pmlfnc examples/*.pmlmac

# 2) 生成一个函数骨架
python scripts/pml_scaffold.py --type fnc --name ExportTagList --module design -o ./out

# 3) 检查自己的 PML 文件
python scripts/pml_lint.py --context macro path/to/x.pmlmac
```

退出码：`0` 无 error / `1` 有 error / `2` 用法错误，可直接接进 CI 或提交前钩子。

## 📁 目录结构

```
pdms-e3d-pml-toolkit/
├── SKILL.md                       入口：分流 → 铁律 → 生成 6 步 → 审查 4 层 → 规则码表
├── references/
│   ├── language.md                PML2 语法、handle 延迟语义、文件 IO、对话框、DB 访问
│   ├── db-model.md                合法父链表、基本体轴与 POS 参考点、原生 Access 属性
│   ├── macro-authoring.md         宏五件套、命名/栈/坐标规则、薄壁负体、CSV 契约
│   ├── templates.md               9 类可直接改的骨架
│   ├── pitfalls.md                报错码 → 含义 → 首查项，按语法/层次/几何/IO/改库分组
│   └── review-playbook.md         审查方法论 + 报告模板 + 2 个完整案例
├── scripts/
│   ├── pml_lint.py                27 条规则检查器（--context / --json / --strict）
│   └── pml_scaffold.py            6 类骨架生成器
└── examples/                      4 个 PML + 1 个宏 + 1 份 CSV 样例
```

## 📖 使用说明

### 场景 1：审查别人给的 PML

```bash
python scripts/pml_lint.py --json --context macro 收来的导入宏.pmlmac
```

先过脚本（L1 结构层），再按 `references/review-playbook.md` 走 L2–L4，输出「结论一句 + 问题清单 + 已核对无问题项 + 修复补丁」。

### 场景 2：导出管口坐标到 CSV

参考 `examples/ExportNozzlePositions.pmlfnc`：文件浏览器选路径 → `COLLECT` 遍历 → 单位格式化 → 写 UTF-8 BOM 表头（Excel 打开中文不乱码）。

### 场景 3：批量导入梯子/平台/护栏

参考 `examples/ImportAccessData.pmlfnc` 与 `examples/AccessImport_sample.csv`，走 Layout 模式 + `RPATH` + rule `rexec`。

### 装进 WorkBuddy / Claude 技能目录

把整个目录复制到 `~/.workbuddy/skills/`（或 `~/.claude/skills/`）即可被识别为技能。

## 🔧 环境依赖

- Python 3.8+（只用标准库：`re` / `os` / `json` / `argparse`）
- 可选：AVEVA PDMS 12.x 或 E3D 2.x 实机环境（用于把脚本真正跑进 `PMLLIB`）

## ⚠️ 注意事项

- 检查器只做**结构与词法**判定，语义、层次、几何仍需人工核对（见 `references/review-playbook.md`）。
- `--context` 选错会误报：文件里有 `define function` → `fnc`；有 `NEW` / `INPUT BEGIN` → `macro`；命令级输入框粘贴的脚本 → `command`。
- `examples/ImportAccessData.pmlfnc` **保留原始缺陷**作为审查案例，文件头有标注。直接拿它当模板前请按 `review-playbook.md` 案例 2 的 7 条结论修改。

## 📄 License

MIT，详见 [LICENSE](LICENSE)。

## 👤 作者

**设备人** — luthaitao@qq.com
