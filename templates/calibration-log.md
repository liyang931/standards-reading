# 校准日志模板（v0.2：每行一条核对记录，不得写成自由文本）

## 标准
- 标准号 / 名称 / 本地路径 / 页数 / SHA256

## 方法
- 渲染：pdftoppm -r 150 全书；数值表/公式页 -r 300
- 提取梯队档位：MinerU（分段 manifest 附后）/ Docling / PaddleOCR /
  pdftotext / tesseract（写明实际所用档位与页码范围）
- 页码映射：文件页 __–__ ≈ 印刷页 __–__（偏移 __）；文件页 __–__ ≈ 印刷页 __–__（偏移 __）
- 页码权威：本日志为准；L2、概念页、技能参考文件的页码须与本日志逐条对过（Citation Integrity Gate）

## 数值逐条核对登记（必备，100%）
| # | 条文号 | 原文值 | L2 值 | 是否一致 | 证据页码（印刷） | 核对人 | 核对日期 |
| --- | --- | --- | --- | --- | --- | --- | --- |

## 计数一致性登记（必备）
| # | L2 计数主张（如“共 11 项”） | 总数来源（逐条数了 / 照抄原文标题数字） | 条目清单 | 是否一致 |
| --- | --- | --- | --- | --- |

## 覆盖率检查（必备）
- source manifest 总数：__ 条；L2 覆盖：__ 条；未覆盖清单（每条标注
  extracted / summarized / cited / intentionally_skipped，省略须写理由）：
| # | 未覆盖条文号 | 状态 | 省略理由（如适用） |
| --- | --- | --- | --- |

## 修正清单
| # | 位置 | v1 内容 | 校准后内容 | 证据（印刷页码） | 已写回 |
| --- | --- | --- | --- | --- | --- |

## 数值例外登记（numeric_lint --strict 报警签收，v0.2.3）

- 登记文件：与本日志同目录，`<标准号>-numeric-exceptions.json`（按本
  存放，不设全局登记）；登记文件 SHA256 记入本节，事后改动可发现。
- 规则：`numeric_lint --strict --exceptions 登记.json` 时，每条严格报警
  （%/‰ 冲突、L2 独有的高危单位数值）须有登记条目覆盖，否则仍退出 1；
  无 `--exceptions` 时行为与旧版一致。登记只覆盖“已由人工核实”的报警，
  不放宽判定。
- 条目字段（每条一条报警）：
  `kind`（`l2_unique_high_risk` | `percent_permill_conflict`）、
  `token`/`value`/`unit`（独有数值类）或 `value`/`l0_units`/`l2_units`
  （冲突类）、`clause_ref`（条文，如 §4.3.5；跨文件写明来源标准）、
  `clause_number`（条文号数字部分，用于锚点匹配；无条文锚点的跨文件
  数值填 null 并以 `context` 子串锚定）、`context`（可选，出现行须含
  该子串）、`l2_line`（审计备注，不参与匹配与哈希）、`anomaly`（异常
  内容：L0 如何错读/缺失）、`evidence`（人工核实证据：原图页码/DPI
  或跨文件原文出处）、`result`（须为 `verified_correct`）、
  `verified_by`/`verified_date`、`entry_hash`。
- 防篡改：每条 `entry_hash` = SHA256（标准号 + 源 PDF 哈希 +
  L0 哈希 + 报警身份 + 异常内容 + 证据 + 结论 + 核实人/日期 的规范
  JSON）；登记文件顶层另绑定 `source_hash`（源 PDF）与 `l0_sha256`
  （冻结版 L0）。改动条目而不重算哈希 → 加载失败；改动后重算哈希 →
  仍须与当前实际报警逐条匹配（token + 条文号/上下文锚点），改去覆盖
  另一报警即失配 → 失败。源文件或 L0 一换，整份登记失效，须重新核实签署。
- 本书登记文件：__；SHA256：__；条目数：__；`--strict --exceptions`
  退出码：__（日期 __）。

## 未决项
| # | 事项 | 档位（Blocker / Known Limitation） | 原因 | 下一步 |
| --- | --- | --- | --- | --- |
注：水印遮挡事项状态一律写 UNRESOLVED_SOURCE_DAMAGE，不得猜补；
Blocker（影响正文核心数值或强条）未解决者不得标记 content_verified；
Known Limitation（非关键位置遮挡且已标注）须在 L2 front matter 与
§7 明示，方可通过内容级门禁。

## 结论
- L2 版本：v__（修正 __ 处；grep 校验残留 0）
- 发布分档：release_status __（draft / content_verified /
  authority_verified）；GB 550xx 状态：done / pending_gb550xx_check
- 校准日期 / 校准人（Muse）
