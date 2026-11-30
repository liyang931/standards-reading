# standards-check-toolkit（独立校验工具包，未发布）

从 standards-reading 技能（v0.2.6-dev）拆出的确定性校验器与派生工具。
只做一件事：**检查一份“已提取的规范文本 + 一份蒸馏笔记”是否自洽、可追溯**。
不解析 PDF，不做 OCR，不联网，不生成摘要——解析交给 MinerU / Docling /
pdftotext 等工具，本包只校验它们的产出。

脚本均为 Python 3 标准库，无第三方依赖，可在任意目录独立运行。

## 三个检查器 + 一个派生工具

| 脚本 | 检查什么 | 输入 |
| --- | --- | --- |
| `coverage_check.py` | 覆盖率：源文档的章—节—条清单与笔记覆盖的条文号做差集；条文号连续性（跳号）、目次核对（漏整节）、垃圾编号 | L0 文本 + L2 笔记（`--headings` 接目次文件时做目次核对） |
| `numeric_lint.py` | 数值 token 集合 diff：L2 独有的数值（疑似转录错）、%/‰ 用法冲突、高危单位（%/‰/m²/hm²/mm）核对清单 | L0 文本 + L2 笔记 |
| `citation_gate.py` | 引用完整性：每条引用须带条文号 + 印刷页码 + 来源哈希；同一条文两个互不相容的页码即阻断；L0 未冻结或“校准已完成”残留标记即阻断；effective L0 时凭 sidecar 核对三方 SHA256 | L2 笔记 + L0 文本 |
| `l0_apply_patch.py` | 派生工具：冻结版 L0 + 修正层 → effective L0（写出即置只读 0444）+ sidecar（审计链）+ line_map | 冻结版 L0 + 修正层 jsonl |

## 用法

```bash
# 覆盖率（--strict：跳号 / 目次漏节即退出 1）
python3 coverage_check.py --strict --headings headings.md L0.txt L2.md

# 数值 lint（--strict：%/‰ 冲突或 L2 独有高危数值即退出 1）
python3 numeric_lint.py --strict L0.txt L2.md
# 已人工核实并登记的报警，用例外登记放行（见 numeric_lint.py --help）：
python3 numeric_lint.py --strict --exceptions numeric-exceptions.json L0.txt L2.md

# 引用门（--report 写 JSON 报告；--l0 为 effective L0 时按约定找
# <stem>-patch-sidecar.json，--sidecar 可显式指定）
python3 citation_gate.py --l2 L2.md --l0 L0.txt --report report.json

# 派生 effective L0（修正层含 insert/suppress 时，三门禁须读此输出，
# 不得读原冻结版 L0；sidecar 供 citation_gate H2 核对）
python3 l0_apply_patch.py --l0 frozen-L0.txt --patch L0_patch.jsonl \
    --out effective-patched.txt --sidecar effective-patch-sidecar.json
```

退出码：0 = 通过；1 = 未通过（报告中列出具体项）。

## effective L0（v0.2.6，GB 50187 门禁统一复核缺陷修复）

冻结版 L0 不可直接编辑；修正只进修正层。修正层含 insert/suppress
记录时，冻结版 L0 本身不完整，三门禁不得读它——`l0_apply_patch.py`
派生 effective L0（写出即置只读 0444），sidecar 绑定冻结版 / 修正层 /
派生版三方 SHA256；`citation_gate.py` H2 凭 sidecar 认出 effective L0
并核对三方 SHA256 与只读位，任一不符即 H2。修正层仅为值修正时，
三门禁可读原冻结版 L0。**三门禁必须在同一输入上全过**；发布清单须
逐字记录三条门禁命令及其输入——混合调用的拼合不得报为“三门禁通过”。

## 夹具证明了什么（`fixtures/`，55 个文件）

- `coverage_pass_*` / `coverage_fail_*`：完整覆盖通过、缺条文失败。
- `coverage_spaced_*`：pdftotext `-layout` 产出的间隔形条文号（`3. 0. 1`、
  `1. o. 2`）能归一化通过；真缺口（删 5.2.2）仍失败；垃圾编号（1.20.8）仍报警。
- `coverage_fullwidth_*`：全角间隔号条文号（`3．0．1`）能归一化通过；
  真缺口仍失败。
- `numeric_lint_pass_*` / `numeric_lint_fail_*`：数值一致通过、L2 独有数值失败。
- `numeric_lint_exc_*`：已登记的报警放行（exit 0）；无登记 / 空登记 /
  篡改登记（哈希不匹配）/ 篡改后重算哈希（覆盖匹配失败）均失败。
- `numeric_lint_fullwidth_*`：全角 ％/． 归一化；未归一化的失败对照。
- `citation_gate_pass.md` / `citation_gate_fail.md`：引用完整通过、页码冲突失败。
- `clauses_extract_sample_*`：条文抽取样例（供参考，不属于本包运行依赖）。
- `l0_apply_patch_fixture_*`：修正层应用通过（与预期输出逐字节一致，
  写出即置只读 0444）、坏锚点失败。
- `effective_l0_pass/`：effective L0 通过（`l0_mode: effective`，0 硬
  失败，0 警告）；`L2_pp.md` 证明 `pp.1–2` 范围锚亦接受（v0.2.2）。
- `effective_l0_tampered_patch/`：修正层被篡改（一条证据改一字，记录
  仍合法）→ H2 失败（修正层哈希与 sidecar 不符）。

## 真实世界抓到的错误（这就是本包存在的理由）

- **GB 50073-2013《洁净厂房设计规范》表 3.0.1**：第 5 级 0.3µm 列，
  提取作 10100，原书 10200——数值 lint + 原图校准抓到，式（3.0.1）验算佐证。
- **GB 50187-2012**：§3.0.14“14 类”实为 11 项；§10.0.1 第 2 项单位
  hm² 实为 m²；§7.4.5 明沟纵坡 3% 实为 3‰——三处均为数量级/单位级错误。
- **GB 50472-2008《电子工业洁净厂房设计规范》**：§6.2.7 注“1500m×1850mm”
  应为“1500mm×1850mm”（1000 倍单位错误）；附录 D §D.3.3（1）
  “采样量大于 1 l／mm”应为“1 l/min”；附录 D §D.3.6（4）“至少 6mm
  进行 1 次读数”为原书印误（双语版英文亦作 every 6mm）。
- **同源 OCR 错误本包抓不到**：若 L0 本身把 3‰ 错识为 3%，L2 忠实抄入后
  两者一致，脚本报 0 错误——这类错误只能由高危单位核对清单逐条目视原图发现。
  本包的定位是“把能自动化的检查做到确定”，不是“代替人工校对”。

## 计数口径（不要混用）

- `clauses.jsonl` 记录数 = **提取完整性**（从源文档抽出多少条文记录）。
- `citation_gate` 核查条文数 = **引用证据完整性**（多少条文通过了引用门）。
- 两者是不同的量。GB 50073-2013：提取 247 条，引用门核查 71 条；
  GB 50472-2008：提取 348/355 条，引用门核查 72 条（附录条文 D.3.x
  不在门控正则覆盖内，见各书校准日志）。永远不要写“N/N 全部可引用”。

## 来源

拆自 `~/workspace/custom-skills/standards-reading/`（v0.2.5-dev）。
上游技能未发布，本包亦未发布；发布身份、许可、仓库名待定。
