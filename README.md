# Verification Skills | 核查技能 v0.2 Preview

**试用版入口：[快速安装、调用和上海案例验收](QUICKSTART.zh-CN.md)**

Two standalone Agent Skills for fact and policy verification, with a shared validation core and an optional host-side strict evidence gate. The original engineering-standard reader remains available at the repository root. See [quick start](QUICKSTART.zh-CN.md), [trust boundary](core/README.md) and [development roadmap](RELIABILITY-ROADMAP.md).

| Skill | Role |
|---|---|
| [Information Verification](skills/information-verification/) | Fact, policy and numerical audit |
| [Evidence Guardian](skills/evidence-guardian/) | Evidence review and release gate |
| Standards Reading | Engineering standard extraction and calibration (separate dependencies) |

`python -B tools/verify.py self-test` runs the offline suite. `python -B tools/install_skills.py --project PATH` installs both standalone verification skills without overwriting previous versions unless explicitly requested. No live accuracy guarantee.

---

# standards-reading（本地开发版 v0.4.0-dev）

**状态：已发布至 https://github.com/liyang931/standards-reading
（2026-11-30，v0.4.0-dev，MIT）。**

## 目录
- `SKILL.md`——技能主文件（工作流五段：取数/版本核查/提取（决策树）/
  蒸馏与核验/校准/发布；质量门；发布检查清单）
- `references/calibration.md`——通用校准方法（单一事实源：数值全检、
  易混符号清单、计数一致性、覆盖率检查、页码门、水印规则；实例内容
  已移至 `examples/`）
- `references/sources.md`——上游案例核查（取数工具/工程技能库/审查函解析）
  与工具选型矩阵（附 verified_at）
- `templates/standard-note.md`——规范 L2 笔记模板（章节与 reading-pipeline
  §0–§12 对齐，规范四表为附录 §13–§16；三档发布级；机器产物暂缓
  claims.jsonl）
- `templates/calibration-log.md`——校准日志模板（每行一条核对记录；
  未决项分 Blocker / Known Limitation）
- `templates/version-check.md`——版本核查模板（GB 550xx 分级，
  pending_gb550xx_check）
- `templates/release-checklist.md`——发布检查清单（内容级 + 权威级两档）
- `scripts/coverage_check.py`——条文覆盖率检查（source-driven manifest
  diff；v0.2.1 新增条文号连续性、目次核对、--strict；v0.2.2 新增条文号
  归一化：间隔形折叠、o/O→0、s/S→5、章标题宽空格容忍；v0.2.4 新增全角
  字形折叠（．→.、全角数字→0-9）、章标题正则放宽（编号后空格可选、标题
  2–20 字、首字禁情态/动词字）、节标题宽空格容忍）
- `scripts/numeric_lint.py`——数值 token 集合 diff（防 %/‰、单位错读；
  v0.2.1 新增高危单位核对清单、--strict；v0.2.3 新增 --exceptions
  例外登记：已核实报警逐条签收后 --strict 退出 0，见
  templates/calibration-log.md“数值例外登记”；v0.2.4 新增全角字形归一化
  （．→.、％→%、／→/、全角数字→0-9、l/min 复单位小写 l→L，独立 l 不折）
- `scripts/citation_gate.py`——引用完整性门（source_hash、L0 冻结、
  页码冲突、残留完成标记；通过/失败夹具）
- `scripts/clauses_extract.py`——从冻结版 L0 生成 clauses.jsonl（一条文
  一记录；v0.2.2 新增；v0.2.4 新增条文号独占一行定位；行尾/行中标题
  仍无法定位，缺失即退出 1，不得静默忽略）
- `examples/gb50187-2012-calibration.md`——GB 50187-2012 专属校准记录

## 验证记录
| 标准 | 日期 | 结果 |
| --- | --- | --- |
| GB 50187-2012《工业企业总平面设计规范》 | 2026-11-23 | 校准完成；L2 v2（v0.2.1 三档发布级：draft，内容级核查基本完成，待过新门）；修正 3 处内容错误（§3.0.14 14类→11项；§10.0.1 第 2 项 hm²→m²；§7.4.5 3%→3‰）；v0.2 另修正技能参考文件 5 处印刷页码错误；强制性条文清单待核实，GB 550xx 状态 pending_gb550xx_check |
| GB 50073-2013《洁净厂房设计规范》 | 2026-11-23 | 盲测完成（v0.2.1，裁决 draft，结论维持不变）；v0.2.2 修复 coverage_check 间隔形条文号缺陷后重跑三门禁：coverage_check --strict --headings 退出 0（来源 247 条，跳号/目次漏节/垃圾编号均为 0），numeric_lint --strict 退出 1（8 个高危报警全部已核实），citation_gate 退出 0（71 条文，0 硬失败）；数值错误 1 处（表 3.0.1 10100→10200）已入 L0 补丁；GB 550xx 上位核查与引用标准 12 项核查完成（2026-11-23），L2 于 2026-11-23 升 content_verified；authority_verified 唯一阻断项为 GB 50463-2019 的 0.15 阻尼比延续性未核对；缺页异常扩大为印刷 pp.46–48、50（UNRESOLVED，来源完整性备注）。**v0.2.3**：8 个报警逐条登记入 `gb50073-2013-numeric-exceptions.json`，`numeric_lint --strict --exceptions` 退出 0。发布计数分开报告：clauses.jsonl 记录数 247 条（提取完整性）与 citation_gate 核查条文数 71 条（引用证据完整性），两者不得混同。 |
| GB 50472-2008《电子工业洁净厂房设计规范》 | 2026-11-23 | 盲测完成（v0.2.2，裁决 draft，结论维持不变）；v0.2.4 修复全角间隔号归一化与章标题正则缺陷（及同族缺陷：节标题宽空格、条文号独占一行未定位）后重跑三门禁：coverage_check --strict --headings 退出 0（来源 355 条：章 15、节/条 336、附录 4；跳号/目次漏节/垃圾编号均为 0），numeric_lint --strict --exceptions 退出 0（4 个报警全部已登记：1500mm、30mm、50%、70%；无登记仍退出 1），citation_gate 退出 0（72 条文，0 硬失败，0 警告）；clauses.jsonl 重跑为 348/355 条（残留 7 条行尾/行中标题未定位，Known Limitation）；L2 于 2026-11-23 升 content_verified；GB 550xx 上位核查仍 pending_gb550xx_check，authority_verified 待核查；citation_gate 不覆盖附录 D 引用证据 11 条（Known Limitation，门控范围本次不扩大）。发布计数分开报告：clauses.jsonl 记录数 348 条（提取完整性）与 citation_gate 核查条文数 72 条（引用证据完整性），两者不得混同。 |

## 变更记录
| 版本 | 日期 | 内容 |
| --- | --- | --- |
| v0.2.4-dev | 2026-11-23 | 修复 GB 50472 盲测缺陷 1、2 及修复中发现的同族缺陷 3、4：① coverage_check 全角字形折叠（条文号间隔号 ．→.、全角数字 ０-９→0-9；L0 全部条文号用全角点，411 行含 ．）；② 章标题正则放宽（编号后空格可选、标题 2–20 字、首字禁情态/动词字——GB 50187 回归实测：无 guard 时 L0 行 48 条文分项残行误增第 1 章）；③ 节标题宽空格容忍（漏 7 节：7.6“排 烟”等）；④ clauses_extract 条文号独占一行定位（112 条属此形）。numeric_lint 同族归一化（．→.、％→%、／→/、全角数字、l/min 复单位小写 l→L，独立 l 不折——不静默改单位符号，残留报警走例外登记）；新增夹具 coverage_fullwidth_*（全角点通过、全角数字通过、宽空格节标题通过、真缺口 3.2.3 仍失败、垃圾标题仍拒绝）、numeric_lint_fullwidth_*（全角字形通过、值变仍报警、独立 l 不折）、clauses_extract_sample 3.0.3 条；GB 50472 的 4 个严格报警逐条登记（`gb50472-2008-numeric-exceptions.json`，SHA256 记入校准日志），`--strict --exceptions` 退出 0，无登记仍退出 1。回归：GB 50187 夹具输出与冻结版逐字节一致，实书 50187 来源 240→242（仅新增第 3、6 章，均为真章标题：L334“3厂址选择”、L958“6 运输线路及码头布置”；跳号 37、目次漏节 0、垃圾编号 10、extra 均未变）；GB 50073 三门禁与 v0.2.2 记录一致（coverage 退出 0、来源 247；numeric --exceptions 退出 0；citation_gate 退出 0、71 条），clauses.jsonl 重跑仍为 247 条（仅 6 条记录文本边界因独占一行条文号归属更正）。**v0.2.2 盲测结论维持不变**：本次为修复 + 验证重跑，非第二次盲测；GB 50472 L2 升为 content_verified（校准日志 §8 逐项核对），authority_verified 仍待 GB 550xx 逐条核查。 |
| v0.2.3-dev | 2026-11-23 | 修复两项 GPT-6 High 评审发现：① numeric_lint 例外登记（`--exceptions`）：已核实严格报警逐条签收后 `--strict` 退出 0；登记按本存放、顶层绑定源 PDF 哈希与 L0 哈希、条目以 entry_hash 绑定报警身份与核实证据（改动不重算哈希即失败，重算后仍须与当前报警逐条匹配）；夹具 numeric_lint_exc_*（已登记通过、未登记/空登记失败、篡改/重签失败、%/‰ 冲突登记通过）；GB 50073 的 8 个报警已逐条登记（`gb50073-2013-numeric-exceptions.json`，SHA256 记入校准日志 §8.10），`--strict --exceptions` 退出 0，无登记仍退出 1。② 发布计数口径分离：clauses.jsonl 记录数（提取完整性，如 247）与 citation_gate 核查条文数（引用证据完整性，如 71）须分开报告并附定义，禁止 N/N 或“全部可引用”混同；README v0.2.2 条目的“247/247”已补定义（clauses.jsonl 记录数 / 来源清单数，提取完整性）。另修：数值 token 清单同行并列排序改为确定性全序（旧排序在同行并列时随进程哈希种子变化）。 |
| v0.2.2-dev | 2026-11-23 | 修复 coverage_check 条文号间隔形缺陷（GB 50073 盲测发现）：提取前条文号归一化（点号前后空白折叠、o/O→0、s/S→5、单例 "6几 7"→6.1.7、"6.6立"→6.6.2、",. 2. 3"→7.2.3（第三条为 clauses.jsonl 生成时新发现，L0 行 1058）、行首二级编号间隔形折叠、章标题字间宽空格容忍；分隔空白只取横向空白，防跨行粘连）；新增 scripts/clauses_extract.py（从冻结版 L0 生成 clauses.jsonl，GB 50073 实测 clauses.jsonl 记录数 247 条 / 来源清单 247 条（提取完整性，不等于 citation_gate 核查条文数 71），夹具 7 条）；新增夹具 coverage_spaced_*（间隔形通过、真缺口 5.2.2 仍失败、垃圾编号 1.20.8 仍报警）；GB 50187 夹具回归输出与 v0.2.1 完全一致，实书 50187 来源 238→240（新增 8.1.7、4.3.1 均为真条文，跳号 38→37、目次漏节 1→0）。**v0.2.1 盲测结论维持不变**：本次为修复 + 验证重跑，非第二次盲测；L2 release_status 升为 content_verified（校准日志 §8 逐项核对），authority_verified 唯一阻断项为 GB 50463-2019 的 0.15 阻尼比延续性未核对。 |
| v0.2.1-dev | 2026-11-23 | 按 GPT-6、GPT-5.6 Sol、Grok 4.7、Gemini Neon 四场最高强度评审修订（L0 冻结+修正层、citation_gate.py、两脚本夹具门控升级、目视范围收窄、水印死锁解除、模板章节对齐、GB 50187 专属内容移至 examples/） |

## 评审记录
| 评审 | 日期 | 结论 |
| --- | --- | --- |
| GPT-6（ChatGPT 默认模型） | 2026-11-23 | 16 项发现（6 高/中）；方向对、骨架好，v0.1 不能直接用；先改 6 项再盲测 |
| GPT-5.6 Sol | 2026-11-23 | 17 项发现；v0.1 不能定版；v0.2 须先改 6 件事再盲测 |
| Grok 4.7（CLI，最高推理强度） | 2026-11-23 | 12 项发现；v0.2 尚不能进盲测，须先完成 5 项修复；独立实跑证实两脚本退出码恒为 0、永不失败 |
| Gemini Neon（gemini.google.com，应用内最高档） | 2026-11-23 | 8 项发现；v0.2 暂不宜进盲测，须先做 4 项最小修订（约半天）；抓到发布门禁死锁与六字段过度设计 |
| GPT-4 | 未运行 | ChatGPT 模型选单中无 GPT-4/GPT-4o（仅 GPT-6 与 GPT-5.6 Sol）；如需 GPT-4 评审须另走 API |
| Claude | 待补审 | 官网账号卡在 Persona 政府证件+自拍验证；验证完成后补审 |

四场评审一致点：方向正确、骨架可用；须补数值与单位的确定性校验、
计数校验、覆盖率检查（防漏读）、版本/强制性条文的现行适用性核查、
MinerU 分段合并协议（10MB/20 页两限并行）、水印不许猜补、PaddleOCR
应进入梯队并高于 tesseract；三档发布级（draft → content_verified →
authority_verified），GB 550xx 与引用标准表分级/按需；改完后用
GB 50073-2013 做盲测再定版。v0.2.1 已按四场评审修订（L0 冻结+修正层、
citation_gate.py、两脚本夹具门控升级、目视范围收窄、水印死锁解除、
模板章节对齐、GB 50187 专属内容移至 examples/）。

## 发布事项（2026-11-30 用户定）
- 仓库名：standards-reading；许可协议：MIT；发布身份：用户 GitHub 账号 liyang931（用户 2026-11-30 确认覆盖原“不使用 liyang931 作注册身份”规则，现版即发，不等 v1.0 定版）
- 版本：v0.4.0-dev（首次公开版）；v1.0 待三本验证 + GB 50073 盲测通过后定版
