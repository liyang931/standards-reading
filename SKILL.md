---
name: standards-reading
description: 通读一本工程建设标准（GB/GB/T/行业标准）并蒸馏为可引用知识：条文抽取、强制性条文识别、指标口径对照、数值表逐页原图校准、引用标准现行有效性核查、版本与废止跟踪。用于把半导体厂房、总图、洁净等规范的重点提炼出来，供快速学习与日常查用；蒸馏出的可引用知识亦可用于汇报引用。
version: 0.4.0-dev
status: 本地验证中，未发布；v0.2.1 按 GPT-6、GPT-5.6 Sol、Grok 4.7、Gemini Neon 四场最高强度评审修订；v0.2.2 修 coverage_check 条文号归一化（GB 50073 盲测缺陷）；v0.2.3 新增 numeric_lint 例外登记（GB 50073 的 8 个已核实报警逐条签收，--strict --exceptions 退出 0）与发布计数口径分离（clauses.jsonl 记录数 ≠ citation_gate 核查条文数）；v0.2.4 修全角字形归一化与章标题/节标题正则（GB 50472 盲测缺陷 1、2 及同族缺陷 3、4），GB 50472 三门禁重跑通过、L2 升 content_verified；v0.2.5 修 coverage_check 条文号粘连提取（GB 50187 清理，来源 242→271 条）；v0.2.6 新增 effective L0 机制（GB 50187 门禁统一复核缺陷修复：l0_apply_patch v1.1 + citation_gate v0.2.2），GB 50187 L2 升 content_verified；v0.3.0-dev 启动 v1.1 跨书对数：claims.jsonl 落地，首案 0.15 阻尼比已裁决（GB 50073/50472 取 0.15），新门禁 scripts/claims_check.py；v0.4.0-dev 启动 v1.2 强条现况：mandatory-map.jsonl 落地（GB 50073 47 条 + GB 50472 49 条，96 条全 A），人读图谱见 reading-vault/02_Wiki/cross-book/强条现况图谱.md
license: MIT
---

# standards-reading（本地开发版 v0.4.0-dev）

本技能是 reading-pipeline 在“读规范”场景的专用层，
定位为 reading-pipeline 的 **profile=engineering_standard**：
注入规范专用的 schema、validators、质量门与后处理器，不另立一套
平行的 L0/L2 生命周期。接口一句话：**输入是 reading-pipeline 的 L0，
输出是符合 templates/standard-note.md 的 L2**。

本技能补齐规范独有的五件事：

1. **条文抽取**：按章—节—条抽取，保留条文编号、原文、用词等级
   （必须/严禁｜应/不应或不得｜宜/不宜｜可）。
2. **强制性条文识别**：黑体字条文 = 原发布时的强制性条文；当前能否
   作为强条引用，须另查 GB 550xx 通用规范及其公告（见 §四）。
3. **指标口径对照**：同一指标在不同文件中的口径三分法——用地面积口径 /
   地上建筑总量口径 / 建筑面积口径，三者不得直接比较；换算须明示方法
   （如 GB 50187-2012 附录 B B.0.14 行政办公用地分摊法）。
4. **数值表逐页原图校准**：OCR 提取的数值表一律以扫描原图逐页核对
   （见 references/calibration.md）；数值字段 100% 登记，不抽查。
5. **引用标准现行有效性核查**：逐条核查引用标准号的现行/废止/被替
   代状态，核查源为全国标准信息公共服务平台（openstd.samr.gov.cn）。

## 复用优先（用户定 2026-11-23）

- **本技能不自研解析与识别。** 扫描、OCR、表格抽取一律借助现有技能
  与工具；本技能只做编排、校准与蒸馏。目标是速度：站在别人肩膀上，
  用现成工具把脏活累活做完，本技能聚焦规范独有的判断（口径、强制性、
  有效性）。
- **目视读页是最终仲裁手段，不是主流程。** 主流程由解析引擎跑；
  人工只核查引擎标出的低置信度项、争议数值与单位陷阱。
  GB 50187-2012 试读时 23 页全目视是“笨办法”（当时未接解析引擎），
  今后不得以全书目视代替解析。
- **三模型评审是开发流程，不是质量保证机制。** 三个模型可能相信同一
  个错误 OCR；真正的发布门禁是可重复运行的 validators + 原件证据
  （见 §五）。三模型评审降级为 optional adversarial review。

## 职责分工

| 步骤 | reading-pipeline 负责 | standards-reading 新增 |
| --- | --- | --- |
| 提取 | L0 原文提取 | 标准专用的提取梯队（文档分型 + 决策树） |
| 通读 | L1 摘要 | 条文结构化（章—节—条）、强制性条文识别 |
| 蒸馏 | L2 笔记 | 数值、单位、口径、引用标准、有效性、版本 |
| 校准 | 通用校对 | 数值逐条核对、计数检查、覆盖率检查、页码门 |

**本技能不重复实现**：不自己写 PDF 下载（用 OpenSTD_Spider）、
不自己写通用摘要（用 reading-pipeline 的 L1）、不自己写 OCR
（用 MinerU / Docling / PaddleOCR）。

## 工作流（五段）

### 一、取数
- 优先取官方全文：国家标准全文公开系统（openstd.samr.gov.cn），
  工具可用 OpenSTD_Spider（搜索/元数据/PDF 下载，GPL-3.0，
  SocialSisterYi/OpenSTD_Spider）或 openstd-crawler（全量爬取，SQLite）。
  接口契约：OpenSTD 只返回 source artifact + metadata；本技能不复制
  其下载逻辑。
- **非 GB 来源路由**：行业标准、地方标准、团体标准不能假设 OpenSTD
  全覆盖，须按标准类别另行确定来源并记录。
- 其次取已验证的公开全文（如合景净化 hejiejh.com 的 GB 50472-2008）。
- 记录：标准号、名称、发布/实施日期、状态（现行/废止）、来源 URL、
  文件 SHA256、页数、文本层有无、水印情况。

### 一点五、版本核查（新增，防引用废止条文）
- 查 openstd 或标准全文公开系统，记录：标准状态（现行/废止/被替代）、
  代替标准号、实施日期、是否有修改单。
- 查强制性条文是否被后续 GB 550xx 通用规范替代（通用规范全部条文
  必须严格执行，与通用规范不一致的，以通用规范为准）。分级执行：
  通读阶段允许标记 pending_gb550xx_check 并完成内容级可用
  （content_verified）；仅在对外汇报引用强条时（authority_verified）
  强制完成上位核查。openstd 无“某旧标准强条被哪本 GB 550xx 废止”
  的直接查询接口，不得把无抓手的核查设为硬门禁。
- L2 模板 front matter 增加字段：status（现行/废止/被替代）、
  superseded_by、amendments；L2 开头标注版本与核查日期、来源。
  例：GB 50187-2012 须标注“2012 版，现行有效（截至 2026-11-23 核查）”。

### 二、提取（L0，决策树——先文档分型，再路由）
1. **检测文本层质量**（`pdfinfo` + 抽样 5 页 `pdftotext`）：单页平均
  有效中文字符 < 50 或乱码率 > 10% 即判为扫描件，走扫描梯队；
  否则走文本层梯队。
2. **文本层可靠（born-digital）** → `pdftotext` 或 Docling native
   pipeline；不得为此上 MinerU 云端（浪费时间、上传、页数配额与隐私边界）。
3. **扫描件** → **MinerU-Skill 首选**（Nebutra/MinerU-Skill，138★，
   MIT，技能搜集 1 号候选 3 号）：PDF/Office/图片 → 含 LaTeX 与表格的
   Markdown；免费 Agent API 无需 token、无需安装；MinerU2.5
   OmniDocBench 90.67。限制：免费档 10MB/20 页——见分段合并协议。
   云端解析仅用于已公开的标准全文；内部资料不得上传，改走本地梯队。
4. **本地结构化** → **Docling**（IBM 开源，本地离线；多 pipeline：
   Standard / VLM / Native，可针对扫描件、复杂版式、纯数字 PDF 分别
   选择；多 OCR engine：RapidOCR、Tesseract、EasyOCR 等）与
   **PaddleOCR / PP-StructureV3**（中文扫描件：直接处理 PDF/图片，
   输出 Markdown/JSON，含版面、表格、公式、阅读顺序与单元格级结果；
   中文、表格与复杂文档能力强）。两者做 2 本标准的 A/B benchmark
   后再定谁排第一；目前并列为本地首选候选。
5. **保底** → **tesseract chi_sim**（本机已装 5.3.4）：仅当以上工具
   都不可用时使用，预期需要大量人工校对。
- **升级条件**（每层写清何时升级）：MinerU 返回页数不足、表格错乱率
  >10%、公式丢失 → 换下一层；任何一层输出的争议数值 → 目视仲裁。
- **分段合并协议**（MinerU 免费档 10MB / 20 页，两限并行）：
  1. `pdfinfo` 查总页数与文件体积，算平均每页 MB；
  2. chunk_pages = min(20, floor(9.5 / 平均每页 MB))，切分后先检查
  体积，超 10MB 则二分或降低 DPI 重打包；
  3. 每段单独解析，记录页码范围，建 chunk manifest（每块保留原 PDF
  页号；边界至少 1 页 overlap）；4. 合并时按页码排序，overlap 页
  仅用于修复跨页断句/续表，合并后直接丢弃后一块中重复的 overlap
  页内容，再做条文号连续性检查（`scripts/coverage_check.py`
  --strict）；5. 跨页表格识别到“续表/continued”时强制回原图重组；
  6. 页眉页脚去重。分块解析得到的是“多个小文档”还是一本标准，
  由 manifest + 去重结果判定。
- **扫描件预处理与质量分级**：去倾斜（deskew）、二值化、去噪
  （ocrmypdf 或 PaddleOCR 自带预处理）。分级：清晰（可直接 OCR）/
  一般（需预处理）/ 差（不得硬上 OCR：直接人工读原图做 L2，OCR 只
  用来定位页码）。
- 安装状态：MinerU-Skill 待用户选定后安装（技能搜集 1 号候选 3 号）；
  未安装前梯队自动从本地梯队起用。
- 提取产物与 reading-pipeline L0 相同（txt + headings.md + index.json），
  index.json 须记 extraction_note（来源、所用梯队档位、OCR 局限、
  引用原文的依据）。
- **effective L0（v0.2.6，GB 50187 门禁统一复核缺陷修复）**：冻结版 L0
  不可直接编辑；一切修正只进修正层（`<标准号>-L0_patch.jsonl`）。
  修正层含 insert/suppress 记录时，冻结版 L0 本身不完整，三门禁
  不得读它——须由 `scripts/l0_apply_patch.py` 派生 **effective L0**
  （`<标准号>-patched.txt` + sidecar `<标准号>-patch-sidecar.json`），
  三门禁读同一 effective L0 输入。派生版写出即置只读（0444），sidecar
  绑定冻结版 SHA256 + 修正层 SHA256 + 派生版 SHA256 + 行数 + 记录数；
  `citation_gate.py` H2 凭 sidecar 认出 effective L0 并核对三方 SHA256
  与只读位，任一不符即 H2 失败（防篡改；夹具：通过 / 篡改修正层失败 /
  篡改派生版失败，见 `scripts/fixtures/effective_l0_*`）。修正层仅为
  值修正时，三门禁可读原冻结版 L0（50073/50472 即此情形）。**门禁输入
  规则**：三门禁必须在同一输入上全过，发布清单须逐字记录三条门禁命令
  及其输入（见 templates/release-checklist.md）——混合调用的拼合不得
  报为“三门禁通过”（GB 50187 v0.2 即因此撤回升档）。

### 三、蒸馏与核验（L1–L3）
- 沿用 reading-pipeline 的 L1/L2/L3 流程与质量门。
- L2 须单列：强制性条文清单（附核对状态，四列：原发布时属性 /
  当前强制属性 / 变更依据公告 / 当前适用结论）、口径对照表、
  引用标准有效性表（通读阶段只用 OpenSTD_Spider 批量查现行/废止/
  替代标准号；“新标准是否改变该条款实际要求”改为按需触发，仅当
  汇报真正引用到该条款时才核查；是否存在 GB 550xx 上位强制规范
  按 §一点五分级处理）、数值表校准状态。
- L2 章节编号与 reading-pipeline §0–§12 保持一致，规范专用的 4 张表
  作为附录（§13–§16）追加在末尾，不得替换或删除上游章节
  （Neon 评审发现 5）。
- **机器产物**（L2 Markdown 只作人读视图）：
  盲测阶段只保留 `clauses.jsonl`（一条文一记录，由 `scripts/clauses_extract.py` 从冻结版 L0 自动
  生成）与整页 PNG 引用（按 printed_page 定位）；`claims.jsonl`
  （一主张一证据）已于 v1.1 落地（首案：隔振阻尼比 0.15 跨书对齐，
  6 条记录，见 reading-vault/02_Wiki/cross-book/claims.jsonl），
  门禁为 `scripts/claims_check.py`（JSON + 必填字段 + 本地源 PDF
  SHA256 + 原文摘录归一化比对；无 PDF 的记录须标 仅核全文页 并跳过
  文本核对）；`mandatory-map.jsonl`（一强条一记录）已于 v1.2 落地
  （首批：GB 50073 47 条 + GB 50472 49 条，96 条全 A，见
  reading-vault/02_Wiki/cross-book/mandatory-map.jsonl），字段：
  map_id、standard、clause（归一化带 §）、clause_as_printed、theme、
  original_status、current_status（A 仍有效 / B 强制属性已废止 / C
  待核实）、current_status_text、governing、applies_as、printed_page、
  check_level（per_clause 逐条核查 / standard_level 整本级核查）、
  checked_date、source_file、notes；人读图谱见同目录 强条现况图谱.md。
  逐条 evidence_crop 仍暂缓，待下游检索器建立后再上。
  日常查询只召回对应 clause，不加载整本 L2。
- **发布计数口径（v0.2.3，两个计数不得混同）**：`clauses.jsonl`
  记录数 = `coverage_check` 来源清单数，是**提取完整性**计数
  （例 GB 50073-2013：247，证明源文档条文已全部定位提取，不证明
  任何一条已被引用核查）；`citation_gate` 的 `clauses_checked` =
  L2 实际引用且带页码锚点的条文数，是**引用证据完整性**计数
  （例 GB 50073-2013：71，证明这 71 条的引用坐标经门控核查无冲突，
  不证明其余条文已被引用核查）。发布陈述须同时列出两个数并附定义；
  禁止以 `N/N`（如 247/247）或“全部可引用”把两者等同——247/247
  只表示提取记录与来源清单一致。规则全文见
  references/calibration.md §12，模板见 templates/standard-note.md §17。
- 引用口径：每一条引用须带条文号 + 印刷页码（文件页码与印刷页码
  存在偏移时以印刷页码为准，并在 index.json 中记页码映射）。
  页码可用起止范围（如 p.16–17）。

### 四、校准（必做，见 references/calibration.md）
- **单一事实源**：校验规则只写在 references/calibration.md；
  本文件只写流程编排与路由；release-checklist.md 只做条目勾选，
  不重复解释规则（防四处粘贴导致版本漂移）。
- **数值逐条核对（100%）**：L2 所有带数值条目逐条登记
  “原文值 / L2 值 / 是否一致 / 证据页码”，不抽查；无记录者不得
  标记 complete。
- **易混符号清单**（§3，v0.2.1 收窄）：仅针对 L2 实际引用/摘录的
  数值条款与表格，只保留会产生数量级或逻辑反转风险的符号对
  （%/‰、m²/hm²、m/mm、²/³、上风侧/下风侧、不应/宜）；, 与 。、
  - 与 ～、0 与 O、1 与 l 不再强制目视。
- **计数一致性检查**：凡 L2 出现“共×项/×类/×条/×种”，须附计数证据
  （逐条数了，还是照抄原文标题数字）与条目清单；枚举提取自动 diff。
- **覆盖率检查**（source-driven，防漏读）：从源文档独立生成章—节—条
  manifest，与 L2 覆盖的条文号集合做差集；每条未覆盖标注四种状态：
  extracted / summarized / cited / intentionally_skipped（须写省略理由）。
  脚本 `scripts/coverage_check.py`。
- **Citation Integrity Gate**（脚本 `scripts/citation_gate.py`，
  须过通过/失败夹具）：每条可引用知识保存 standard_id +
  clause_id + pdf_page + printed_page + source_hash；页码可用起止
  范围（如 p.16–17，`pp.` 亦接受，v0.2.2）；同一 clause 出现两个互不相容的单页页码即
  阻断发布；已勾选“校准已完成”而 release_status 未达标即阻断。
  evidence_crop 暂缓（见 §三机器产物）。H2 冻结校验：--l0 为原冻结版
  时须只读且修正层在场；--l0 为 effective L0（`*-patched.txt` + sidecar）
  时 H2 核对 sidecar 三方 SHA256 与只读位（见 §二 effective L0）。
- **确定性 lint**：脚本 `scripts/numeric_lint.py` 做数值 token 集合
  diff（数字+单位视为不可分割 token）；L0、L2 正文、引用表三处
  numeric-token 集合自动 diff。另须输出**高危单位核对清单**
  （L2 中所有含 %/‰/m²/hm²/mm 的数值，逐条目视原图核对）——
  本脚本无法发现同源 OCR 错误（L0 把 3‰ 错识为 3%，L2 忠实抄入
  后两者一致，脚本报 0 错误），该类错误只能由清单逐条目视发现。
  `--strict` 下 %/‰ 冲突或 L2 独有的高危单位数值即退出码 1
  （%↔‰ 等值换算与已在校准日志确认的外引数值除外）。
- **例外登记（v0.2.3）**：已由人工核实（原图或跨文件证据）的严格报警，
  可逐条登记入按本存放的 `<标准号>-numeric-exceptions.json`（与校准
  日志同目录），再以 `numeric_lint --strict --exceptions 登记.json`
  重跑；全部报警有登记时退出 0，任一报警无登记仍退出 1。登记不放宽
  判定：无登记时行为不变。条目以 `entry_hash` 绑定源 PDF 哈希、L0
  哈希、报警身份与核实证据（改动条目而不重算哈希即加载失败；重算后
  仍须与当前实际报警逐条匹配），登记文件 SHA256 记入校准日志。格式
  与规则见 references/calibration.md §2 与
  templates/calibration-log.md“数值例外登记”一节；夹具见
  scripts/fixtures/numeric_lint_exc_*（已登记通过、未登记失败、
  篡改失败、%/‰ 冲突登记通过）。
- **水印与遮挡**：遮挡内容 = UNRESOLVED_SOURCE_DAMAGE，不得按常规表述
  猜补；推断单列 inference，不得进入 authoritative text。未解决项拆
  两档：阻塞项（Blocker，影响正文核心数值或强条）与已知局限
  （Known Limitation，非关键位置遮挡且已标注）；携带非关键遮挡的
  规范可在 front matter 与 §7 明示后通过发布门禁，不再永久锁死。
- **状态拆分（v0.2.1，三档发布级）**：draft → content_verified
  （提取、数值、页码已核，可日常查用）→ authority_verified
  （强条、GB 550xx、引用标准已核，可对外汇报引用）。六字段拆分
  （extraction/calibration/authority/referenced_standards/citation
  status）已废止——维护成本过高，实例自己都填不全。GB 50187-2012
  实例已于 2026-11-23 升 content_verified（v0.2.2，effective L0 机制
  修复 + 三门禁同输入重跑全过，见验证计划）。
- 校准未完成前，L2 笔记 §7 须保留“未校准”意见，不得删除。

### 五、发布（release checklist，机器可判定）
- 模板 `templates/release-checklist.md`，逐项勾选，缺一项即不允许
  标记 complete。至少包括：数值逐条核对完成；计数一致性通过；覆盖率
  通过（未覆盖条文有明确理由）；版本核查完成（标准现行有效）；
  引用标准有效性表完成；强制性条文已识别并标注（含 GB 550xx 核查）；
  水印/遮挡项已处理或标注存疑；校准日志已填写，无未解决项；
  页码门通过（无冲突）；发布计数分开报告（clauses.jsonl 记录数与
  citation_gate 核查条文数分别列出并附定义，v0.2.3）。
- 版本号规则：v0.x = 草稿，v1.0 = 已通过发布检查清单，v1.x = 修订版。
  L2 front matter 须含 version_history，每次修订追加记录，不得覆盖。

## 环境准备
- **最小可用环境**（零安装）：MinerU 免费档 + pdftotext。
- **推荐环境**：+ Docling 本地（Python 3.10+，约 2GB 模型）；
  PaddleOCR（pip 安装，PP-StructureV3 需下载模型权重）。
- **如果装不上 Docling，先用 MinerU 免费档分段，不要卡在安装上。**
- 各工具的安装命令、预计耗时、磁盘占用、是否需要 GPU、Windows 支持
  情况，见 references/sources.md 工具选型矩阵（附 verified_at）。

## 质量门（任一不通过即不交付）
- L0 页数与原 PDF 页数一致，且非空白页提取率 ≥ 95%（v0.2.1：
  reading-pipeline 的 50,000 字符门槛是读整本书的量，20–30 页的
  短规范必然误报，已废止）。
- 数值逐条核对记录完整；计数一致性通过；覆盖率 100%（或有明确省略理由）。
- 强制性条文清单标注核对状态（含 GB 550xx 核查），不得以“未核实”冒充“已核实”。
- 引用标准有效性逐条有结论（现行/废止/被替代/未查到），不得留空。
- 数值引用全部可溯源到印刷页码；页码门通过（无冲突）。
- 每条引用标三档置信度（已核原件/仅核全文页/未核）；未核的不得作为
  对外引用依据。
- 水印遮挡项已标注 UNRESOLVED_SOURCE_DAMAGE，无猜补正文。

## 可复用上游（详见 references/sources.md）
- 解析：MinerU-Skill（云端首选）、Docling（本地离线）、
  PaddleOCR / PP-StructureV3（中文扫描件）、tesseract（保底）；
  取数：OpenSTD_Spider、openstd-crawler。
- 方法：chemical-engineering-skills 的 authority-registry（证据等级
  A0–A4、SHA256、版本迁移硬门槛）；adu-corrections-interpreter 的
  审查函逐条解析；jishuzhan.net 的规则表 schema（来源标准/条款号/
  适用条件/要求距离/是否强制/生效版本）；lajark 的证据台账机制
  （哈希 + 定位符，每条主张可溯源）直接用作校准层。
- 工具参数（benchmark、模型大小、版本号）只写在
  references/sources.md 工具选型矩阵中，附 verified_at；技能正文只写
  “能力边界和选择条件”，避免正文随工具版本迅速过时。
- 明确不是本技能的：全文镜像库、在线查询网站、商业合规产品
  （OneClick Code、InQI Codes.IQ、lotcheck.ai）、建筑规范 RAG demo
  （KG-RAG-FOR-ARCH）。

## 验证计划（本地）
- 已验证：GB 50187-2012（2026-11-23，校准完成；v0.1 曾 23 页全目视，
  已记为教训；v0.2 修正了 5 处印刷页码错误；L2 已升 content_verified
  （v0.2.2，effective L0 机制修复 + 三门禁同输入重跑全过，见下）；
  表 A 注 2 改回 UNRESOLVED_SOURCE_DAMAGE）。
  **v0.2.5 GB 50187 清理（2026-11-23，v1.0 step 1 收尾）**：coverage_check
  --strict 原报 37 跳号 + 10 垃圾编号，根因为两项技能侧缺陷——①
  `CLAUSE3_RE` 前瞻集不含汉字/斜杠，OCR 粘连条文号（"3.0.3厂址选择"、
  "5.3.3/氧…"）漏提；② 表格数字粘连（"2.0"+"1.5"→"2.01.5"）被
  `int("01")==1` 误读成假条文号。已修复：前瞻集加汉字与 `/／`（
  `clauses_extract.py` 行首规则同步放宽）；新增 `no_leading_zero`
  （任一组带前导零即拒绝，单零合法）；同族：`CLAUSE2_LINE_RE` 编号与
  节标题粘连（"9.1一般规定"、"6.4道路"）亦放宽，标题首字禁 "不" 防表
  格碎片（"1.5不限"）。夹具 `coverage_glued_*`（粘连通过、斜杠通过、
  前导零拒绝、粘连节标题通过、"1.5不限" 拒绝）。重跑：来源 242→271 条
  （+30 真条文、+6 节记录、−7 假编号），跳号 37→9，垃圾编号 10→1（仅
  1.20.8 表格数字汤，无安全规则，仍报垃圾）；目次漏节 0（headings.md
  补 7.5 土（石）方工程）。余 9 处跳号皆为真 L0 提取丢失（2.0.3、4.5.2、
  4.5.3、5.1.5、5.1.6、5.1.7、5.3.7、5.3.8、6.3.2，均已原书页图核实），
  另 L2 引用中 17 条不在来源清单（第 4 章 4.1.1/4.1.4/4.1.5、4.2.1–
  4.2.4、4.3.3、4.4.1/4.4.3/4.4.5、4.5.3、4.7.1、4.8.3 及 5.2.1–5.2.3，
  皆为整段丢失，连续性检查看不见）与 §5.1 边缘丢失 5.1.1、5.1.9、5.1.10，
  L2 达 content_verified 须先补提这批条文（重 OCR 受影响页或手工补入
  L0 补丁层）。已知小局限：节标题含全角括号（"7.5土（石）方工程"）与
  标题断行（"4.3" 独占一行）仍漏提 2-part 节记录，不影响门禁裁决。
  回归：GB 50073、GB 50472 三门禁仍全绿（247/355 条，引用 71/72 条）。
  **v0.2.6 GB 50187 补缺与门禁统一复核（2026-11-23）**：58 条补缺记录
  由 300 DPI 原图补录入 L0 修正层（28 条缺口条文 + 5 条连续性缺口 +
  5 条行首条文号头 + 4 章标题 + 7 节标题 + 3 条正文补全 + 2 段问答残句
  删除 + 4 条值修正），L2 v0.2 升档后被主会话复核撤回——所报“三门禁
  重跑通过”是混合调用的拼合（coverage/numeric 读补丁后 L0，
  citation_gate 读原冻结版 L0 且 H2 退出 1，另 23 项 W1 缺页锚）。
  **v0.2.6 修复该技能缺陷**（effective L0 机制：l0_apply_patch v1.1
  写出即置只读 0444，citation_gate v0.2.2 凭 sidecar 核对三方 SHA256；
  另修 pp. 锚正则——docstring 承诺 pp. 但旧正则丢弃；夹具：
  effective_l0_pass / effective_l0_tampered_patch / L2_pp.md），
  并更正补丁层 §4.6 页码记录（19/12→18/11，目次 + 文件页 p.18 原图为
  证；派生文本逐字节不变，patched SHA256 仍 cb0e7562…）。三门禁在
  同一 effective L0 输入上重跑全过：coverage_check --strict --headings
  退出 0（来源 309 条，跳号 0、目次漏节 0），numeric_lint --strict
  --exceptions 退出 0（4 项报警全部登记签收），citation_gate 退出 0
  （l0_mode: effective，23 条，0 硬失败，0 警告）。L2 升
  content_verified（v0.2.2 条目：修复 + 验证，非新的盲测）。反向证明：
  原冻结版 L0 上 coverage --strict 退出 1（9 处跳号即上述 9 真缺口）、
  无登记 numeric --strict 退出 1、篡改修正层/派生版 citation_gate 均
  H2 退出 1。回归：GB 50073、GB 50472 三门禁仍 0/0/0。
- **GB 50073-2013《洁净厂房设计规范》（索引已有，118 页），盲测已完成
  （2026-11-23，v0.2.1）**：改走 v0.2 新提取梯队与质量门，数值核对抓到
  1 处此前未知的新错误（表 3.0.1 第 5 级 0.3µm 列：L0 作 10100，原书
  10200）；coverage_check --strict 退出 1，根因为技能侧缺陷（pdftotext
  -layout 间隔形条文号提取失败，37 处跳号 + 2 处目次漏节全为假阳性），
  发布裁决保持 draft（见校准日志 §6.4，v0.2.1 盲测结论维持不变，本次
  仅为修复 + 验证重跑，非第二次盲测）。**v0.2.2 已修复该缺陷**（条文号
  归一化：点号前后空白折叠、o/O→0、s/S→5、单例 "6几 7"→6.1.7、
  "6.6立"→6.6.2、章标题字间宽空格容忍；夹具：间隔形通过、真缺口仍失败、
  垃圾编号仍报警），重跑三门禁：coverage_check --strict --headings 退出 0
  （来源 247 条：章 9、节/条 235、附录 3；跳号 0、目次漏节 0、垃圾编号 0；
  L2 引用外仅 5.7.1 一条为跨文件引用），numeric_lint --strict 退出 1
  （8 个高危报警全部已核实，见校准日志 §6.2），citation_gate 退出 0
  （71 条文，0 硬失败，0 警告）。L2 已按发布清单升 content_verified（用户 2026-11-23 19:54 将三项决策交由 Muse 自行决定）。
  **v0.2.3**：8 个报警已逐条登记入
  `gb50073-2013-numeric-exceptions.json`（校准日志 §6.2/§8.10，登记
  文件 SHA256 已记入日志），`numeric_lint --strict --exceptions`
  退出 0；无登记的 `--strict` 仍退出 1。发布计数分开报告：
  clauses.jsonl 记录数 247 条为提取完整性，citation_gate 核查条文数
  71 条为引用证据完整性，两者不得混同（见 §三发布计数口径）。
  **v1.1 首案（2026-11-24，v0.3.0-dev）**：隔振阻尼比 0.15 跨书对齐——
  GB 50073 §4.5.4（0.15，不应小于）与 GB 50472 §15.3.4（0.15，不应小于）
  对 GB 51076-2015 §7.3.8（0.08，不宜小于）与 GB 50463-2019 §5.2.6
  （0.10，不宜小于；另 §5.3.3 精密机床条件 0.15），裁决为口径分层非真冲突，
  洁净厂房取 0.15（claims.jsonl 6 条，claims_check.py 通过，见
  reading-vault/02_Wiki/cross-book/隔振阻尼比0.15跨书对齐.md）。
  GB 50463 §5.2.6 以双全文转载互证核对（仅核全文页；2026-11-24 实测
  openstd 不收录 GB 50xxx，官方免费 PDF 无此渠道），ChatGPT 二手答复
  全部证实；authority_verified 唯一阻断项实质解除，整本升档仍待出版
  PDF 或纸质版核对后定。附带发现：两本 L2 的 §4.5.4/§15.3.4 印刷页各差
  1 页（p.13→p.14、p.49→p.50），以门控值为准，L2 已随 v0.2.3/v0.2.1 更正。
- GB 50472-2008《电子工业洁净厂房设计规范》（合景净化全文整理稿），盲测已完成（2026-11-23，v0.2.2-dev）：L0 全部条文号用全角间隔号 ．（411 行含 ．，0 个 §），冻结版 `normalize_clause_numbers` 不折叠全角点，致 `extract_source` 得 0 条条文、clauses.jsonl 仅 15 条；`CHAPTER_LINE_RE` 要求标题 2–8 字且编号后有空格，漏掉第 3 章（12 字）、第 7 章（11 字）与“1总则”“2术语”（编号后无空格），来源清单章数 11 而非 15；coverage_check --strict 退出 1，发布裁决保持 draft（见校准日志 §6，v0.2.2 盲测结论维持不变，本次仅为修复 + 验证重跑，非第二次盲测）。**v0.2.4 已修复两项盲测缺陷及两项同族缺陷**（全角字形折叠：．→.、全角数字→0-9，numeric_lint 同族归一化 ％→%、／→/、l/min 复单位小写 l→L；章标题正则放宽：编号后空格可选、标题 2–20 字、首字禁情态/动词字；节标题宽空格容忍；条文号独占一行定位；夹具：全角点通过、真缺口仍失败、垃圾标题仍拒绝、l/min 通过/值变仍报警/独立 l 不折），重跑三门禁：coverage_check --strict --headings 退出 0（来源 355 条：章 15、节/条 336、附录 4；跳号 0、目次漏节 0、垃圾编号 0），numeric_lint --strict --exceptions 退出 0（4 个报警全部已登记：1500mm、30mm、50%、70%；无登记仍退出 1），citation_gate 退出 0（72 条文，0 硬失败，0 警告）。clauses.jsonl 重跑为 348/355 条（残留 7 条行尾/行中标题未定位，Known Limitation）。L2 已按发布清单升 content_verified（用户 2026-11-23 19:54 将三项决策交由 Muse 自行决定；GB 550xx 上位核查仍 pending_gb550xx_check，authority_verified 待核查）。发布计数分开报告：clauses.jsonl 记录数 348 条为提取完整性，citation_gate 核查条文数 72 条为引用证据完整性，两者不得混同；另附录 D 引用证据 11 条未经门控核查（Known Limitation，门控范围本次不扩大）。
- **定版评审**：v0.2 已收四场最高强度评审（GPT-6 High、GPT-5.6 Sol
  High、Grok 4.7、Gemini Neon 经 gemini.google.com；ChatGPT 选单
  中无 GPT-4/GPT-4o，GPT-4 评审未实际运行）；Claude 评审待其账号完成
  Persona 身份验证后补审。评审意见为 advisory，不作为发布门禁；
  发布门禁为 validators + 原件证据。
- 三本通过 + 盲测通过后，定版 v1.0，再议 GitHub 发布（发布身份、许可、
  仓库名由用户定；不使用用户 GitHub 账号 liyang931 作注册身份）。
