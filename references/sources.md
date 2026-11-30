# 上游案例与可复用件（核查日期 2026-11-23）

结论先行：GitHub 上规范类仓库确实存在，分三类；但没有“通读整本规范
并蒸馏为可引用知识”的专用技能，缺口成立。以下按“能否复用”分类。

## 一、可复用：取数工具

### 1. SocialSisterYi/OpenSTD_Spider（113★，GPL-3.0）
- 国家标准全文公开系统（openstd.samr.gov.cn）下载工具：搜索、元数据
  查询、PDF 下载，CLI + 库调用，Python ≥ 3.10。
- 复用点：本技能的取数环节可直接调用其 `search/info/download`。
- 局限：只解决“拿到官方 PDF”，不读、不蒸馏。
- 2026-11-24 实测（v0.1.1，PyPI，venv `~/workspace/tools/openstd-venv`）：相对 openstd 现行站点已过期——`/bzgk/gb/std_list` 301 跳转至 `/bzgk/std/std_list`（已本地补丁 `follow_redirects=True`）；新页结构致 search 解析器在有结果时崩溃（`AttributeError: 'NoneType' object has no attribute 'strip'`，如 GB/T 7714）；**GB 50xxx 工程建设标准不在库内**（GB 50463/50073/50009 检索 count=0，对照 GB/T 7714 count=1）；gb688.cn 镜像 404。另：本机 NO_PROXY 含括号 IPv6（`[::1]`）致 httpx 解析失败，须以无括号形式覆盖后方可运行。
- 链接：https://github.com/SocialSisterYi/OpenSTD_Spider

### 2. hootoovv/openstd-crawler（11★）
- GB 与行业标准（HB）全量数据爬取及 PDF 下载，断点续爬、验证码自动
  识别，数据存 SQLite。
- 复用点：批量建本地标准库时的取数备选。
- 链接：https://github.com/hootoovv/openstd-crawler

### 3. dec32/gb-dl（0★）
- openstd PDF 下载器（轻量）。
- 链接：https://github.com/dec32/gb-dl

### 搜建筑网 soujianzhu.cn（2026-11-24 实测）
- 工程建设标准全文在线阅读库：GB 50463-2019（id=460）、GB 50073-2013（id=609）、GB 50472-2008（id=1515）、GB 55037-2022（id=2295）均在库，全文免费、无需登录；详情页 `NormAndRules/gfnr.aspx?id=…`，全文模式 `NormAndRules/NormContent.aspx?id=…`。
- 局限：只在线阅读，不提供 PDF 下载（全站无 PDF 下载入口）；站内搜索为模糊匹配（一标准号返回几十至几百篇，需按书名+标准号核对）；不定期触发滑块真人验证（直接进详情页时尤易触发），文字抓取会被挡，须走浏览器。
- 直接取全文的方法（2026-11-24 实测，GB 50463-2019）：全文按 conid 分节挂在 `NormAndRules/gfnr.aspx?id=<标准id>&conid=<节id>` 上，内容在 `<div id="lemmaContent">` 内；32 节一次取完须走固定出口链（轮换出口 32 节全撞验证，固定出口 13.140.240.227 返回 302 状态但正文完整，见 `downloads/standards-index/fetch_gb50463_soujianzhu.py` 与 `GB50463-2019_搜建筑全文/`）。
- 适用：第三方全文转载核对（与 elongtu、yuanlin8 同级：仅核全文页）、GB 550xx 全文查阅。

## 二、可借鉴：工程技能库（把标准当权威依据，但不蒸馏整本标准）

### 4. milklong888/chemical-engineering-skills（11★，MIT，2026-09-09 创建）
- 化工设计工作库：20 个 Skill、分层知识、17 类设备计算后台、原生工具
  调用、任务结束后的经验更新；当前维护版 0.4.14。
- **最值得借鉴的是其 authority-registry 方法**
  （backends/equipment/equipment_selection_graph/00-authority-registry.md，
  核验日期 2026-07-12）：
  - 权威顺序：项目资料 → 全国标准信息公共服务平台题录/状态 →
    本地同版本标准正文 → 设备厂家数据 → 手册教材仅作方法。
  - 证据等级 A0–A4（A0 仅官方题录无正文；A1 正文身份已核但无页表索引；
    更高等级须页表/标记语法闭合）。
  - 每标准节点保存：标准号、名称、发布/实施日期、状态、替代关系、
    本地路径、SHA256、页数、文本可用性、核验日期。
  - 版本迁移硬门槛：实施日前不得把新版写成当前已实施依据。
- 局限：标准是其设计流程的“依据源”，不是蒸馏对象；不产出整本
  标准的 L2 笔记或概念页。
- 链接：https://github.com/milklong888/chemical-engineering-skills

### 5. ScottDuncanAI/claude-manufacturing-skills（95★）
- Claude Skills，编码化工流程与制造工程实践。
- 借鉴点：领域 Skill 的组织方式（按任务入口分模块）。
- 链接：https://github.com/ScottDuncanAI/claude-manufacturing-skills

### 6. jskherman/engg-skills（12★）
- 化工、流程工程、应用科学的 Agent skills。
- 链接：https://github.com/jskherman/engg-skills

## 三、可借鉴：审查函解析（最接近“读规范”的已验证技能）

### 7. adu-corrections-interpreter（mikeOnBreeze，TomeVault 分发）
- 读加州 ADU 许可审查函（PDF/PNG 目视读取），逐条抽取审查意见 +
  规范引用（CRC R302.1、ASCE 7-16 §30.11、CBC Ch. 7A），分 6 类，
  并行子代理查规范原文，产出可执行拆解 + 高 effort 标记。
- 局限：美国规范；解读的是审查函而非整本标准；无数值表抽取、
  无强制性条文跟踪、无版本/废止跟踪。
- 借鉴点：逐条解析 + 规范原文核查 + 分类的工作流。

### 8. jishuzhan.net 从业者方法（文章，非技能）
- 把 GB 50187-2012 + GB 50016 转为可核查规则表，列：来源标准/
  条款号/适用条件（可判断表达式）/要求距离/是否强制/生效版本；
  多命中取最严值并保留全部命中记录。
- 借鉴点：规则表 schema 可直接作为本技能 L2 的“条文规则表”模板。

## 四、明确不是本技能的（检索中出现，需排除）

- **Quongboo/KG-RAG-FOR-ARCH（42★）**：建筑规范文本知识图谱实体
  关系提取 + RAG DEMO。做检索增强，不做整本蒸馏与校准。
- **tomatoparkdao/registered-architect（13★）**：注册建筑师专业 Skill，
  引导做规范决策（先定项目所在地与适用法规，中/美/英/德/日/新/澳）。
  是决策引导，不是读规范。
- **building-code-lookup-james**：仅见于 explainx.ai 博客提及（称 v3.0.0，
  内置混凝土 C15–C80 表格），精确检索与 ClawHub 检索均未找到可安装
  实体，可能已下架或仅为演示。**不得作为既有技能引用。**
- **商业产品（非技能）**：OneClick Code、InQI Codes.IQ、lotcheck.ai
  Plan Check——地址→规范查询/合规报告。
- **全文镜像/书单类**：Dujltqzv/Some-Many-Books（个人藏书列表）、
  各类 Go 语言“规范”仓库（语言规范，非工程建设标准）。
- **专项检索为零**：GitHub 仓库检索 “GB 50187” 总数 0；“GB/T 50073”
  总数 0。两本核心规范在 GitHub 上无任何专用仓库。

## 五、对本技能设计的直接影响
1. 取数层：优先接 OpenSTD_Spider（官方源），不自建爬虫。
2. 证据层：照搬 chemical-engineering-skills 的节点字段
   （SHA256、状态、替代关系、核验日期）与 A0–A4 等级思想。
3. 条文层：采用 jishuzhan 规则表 schema + adu 的逐条核查流程。
4. 差异化：整本通读 + 逐页原图校准 + 口径对照，是三类现有仓库
   都不做的部分，即本技能的存在理由。

## 六、第二轮补查（2026-11-23 17:45，学术与商业案例）

结论不变：仍无现成“读规范并蒸馏为可引用知识”的 Agent Skill。
以下为第二轮检索新增的接近案例，记入本技能的设计参考：

### 9. EU Horizon ACCORD / CODE-ACCORD
- 862 条法规句子实体 + 关系标注，Nature Scientific Data 2025；
  仓库 github.com/Accord-Project/CODE-ACCORD。
- 借鉴点：法规文本的结构化标注方法；其预处理明确**去掉不可转换的表格**——
  反证本技能“数值表逐页原图校准”的必要性（表格是现有方法处理不好的部分）。

### 10. Battelle / 美国能源部 Automatic Building Code Review（arXiv:2510.02634，已验证）
- 作者 Hanlong Wan 等，Pacific Northwest National Laboratory；
  BIM 数据抽取 + RAG + MCP agent，数值由美国能源部 COMcheck 确定性引擎
  计算、LLM 只做解释；按 ASHRAE 90.1-2022 做照明核查演示。
- 借鉴点：**数值由确定性引擎算、LLM 只做解释**——与本技能“数值表原图校准、
  不以 LLM 生成数为准”的原则一致。

### 11. document-reader skill（binateam，MIT）
- 其自述局限：未读图片、缺失表格、截断——与 reading-pipeline 的 OCR
  局限同类，可作反面参照。

### 12. Archparse（商业产品）
- 常规场景 98–99%，安全关键场景 100% 人工复核。
- 借鉴点：安全关键内容须人工复核的分级策略，可用于本技能
  强制性条文的复核要求。

### 13. lajark evidence-first-book-to-skill-compiler（8 候选之 6 号）
- 证据台账机制（哈希 + 定位符，每条主张可溯源）可直接用作本技能的校准层。

## 七、工具选型矩阵（verified_at 2026-11-23；参数只记此处，不写入技能正文）

| 工具 | 适用场景 | 页数上限 | 收费 | 中文效果 | 表格效果 | 备注 |
| --- | --- | --- | --- | --- | --- | --- |
| MinerU-Skill（Agent API 免费档） | 扫描件、复杂版式首选 | 10MB/20 页 | 免费，无需 token | 好 | 好 | 云端解析，仅用于已公开标准；超限按 20 页分段 + chunk manifest |
| MinerU Standard API | 大文件 | 200MB/200 页，较高免费页额度 | 需 token（MINERU_TOKEN） | 好 | 好 | 与免费档同一引擎 |
| Docling（IBM） | 本地离线、通用结构化 | 无（本地） | 免费开源 | 好（多 OCR engine：RapidOCR、Tesseract、EasyOCR 等） | 好；2026 年仍有 CJK 表格行/单元格错位公开 issue | 多 pipeline：Standard / VLM / Native；Python 3.10+，约 2GB 模型 |
| PaddleOCR / PP-StructureV3 | 中文扫描件 | 无（本地） | 免费开源 | 强（中文、表格、复杂文档） | 强（版面、表格、公式、阅读顺序、单元格级结果） | 直接处理 PDF/图片，输出 Markdown/JSON；与 Docling 做 A/B benchmark 后定优先级 |
| pdftotext | 有文本层 born-digital | 无 | 免费 | 不适用（取文本层） | 不适用 | 最快；无文本层跳过 |
| tesseract chi_sim | 最后保底 | 无 | 免费 | 明显低于 PaddleOCR | 弱 | 仅当以上工具都不可用时使用，预期大量人工校对；本机已装 5.3.4 |

环境准备：最小可用 = MinerU 免费档 + pdftotext（零安装）；推荐 = + Docling 本地（Python 3.10+，约 2GB 模型）或 PaddleOCR（pip 安装，需下载模型权重）。如果装不上 Docling，先用 MinerU 免费档分段，不要卡在安装上。

### 14. PaddleOCR / PP-StructureV3（v0.2 新增）
- 百度开源 OCR 与文档结构化工具；PP-StructureV3 能直接处理 PDF/图片，输出 Markdown/JSON，提供版面、表格、公式、阅读顺序与单元格级结果；PaddleOCR-VL 已加强中文、表格与复杂文档能力。
- 对“中文 + 表格 + 扫描件”的工程规范场景，优先于裸 tesseract chi_sim；与 Docling 并列本地首选候选，A/B benchmark 后定优先级。
