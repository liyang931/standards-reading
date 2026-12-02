# Evidence Guardian v0.1

Evidence Guardian 审查关键引用、时效和覆盖范围。它用确定性脚本核对冻结清单、逐项结论和独立复核记录。政策和工程标准还有专门的官方查证流程。适用于政策、工程规范、财报、技术文档及其他关键事实核查。

## 安装与首次运行

要求 Python 3.9 或更新版本。把本目录完整复制到目标项目的 `.agents/skills/evidence-guardian/`，在该项目中打开新的 Codex 对话并调用 `$evidence-guardian`。如果技能未出现在列表中，重新打开 Codex。其他支持 Agent Skills 规范的客户端可按各自的目录机制加载 `SKILL.md`。 [Codex 项目级技能文档](https://developers.openai.com/codex/skills)

可直接在技能目录运行如下命令。Windows 的 `python` 若不可用，可用已安装的 `py -3`。

```powershell
python -B tests/test_gate.py
python -B scripts/gate.py check --plan tests/fixtures/plan.json --packet tests/fixtures/packet.json --ledger tests/fixtures/ledger.json
```

第二条是已确认状态的离线示例。预期 `gate_pass=true` 且 `release_ready=false`，合成证据只能用于测试。其他案例集中于 `tests/fixtures/cases.json`，可在相同结构下扩充历史错误。

[v0.1 验收记录](VALIDATION.md) 包含 38 个离线用例和一次实际工程规范核验。

## 真实核验

1. 冻结 `plan.json`，包括全部待核文件或事项、实际应用范围和计划检索的官方栏目。由用户或独立复核者在开始前保存文件及其 SHA-256。
2. 撰写者实际检索并提交 `packet.json`。独立复核者单独获取原始资料及检索输出，在独立控制的 `ledger.json` 中保存材料和所审范围的 `plan_sha256`，再与待发布结论逐项比对。使用 `python -B scripts/gate.py claim-digests packet.json` 生成待比对的逐项摘要。独立复核者将其明确认可的摘要写入 ledger，并在自己的上下文中计算 ledger 的 SHA-256。
3. 从可信渠道取得独立保存的两个摘要和本次实际核验日期。用下方命令代入这些参数。审查者可用 PowerShell 的 `Get-FileHash -Algorithm SHA256 文件名` 计算文件摘要。执行门禁的一方应使用独立复核者提供的值，作者自行计算两份摘要不能建立独立复核。
4. 仅当门禁退出 0 且输出 `release_ready=true`，才可将 `findings` 中获批的句子、状态和用途作为已验收结果。退出 1 表示证据或覆盖检查失败，退出 2 表示参数、文件或结构有误。失败时列出已检查范围、缺口和原因。仅就实际完成情况交付待核结果。

```powershell
python -B scripts/gate.py check --live --plan plan.json --packet packet.json --ledger ledger.json --plan-sha256 PLAN_SHA256 --ledger-sha256 LEDGER_SHA256 --checked-on YYYY-MM-DD
```

[数据契约](references/contract.md) 说明所有输入字段和状态。中国政策、工程规范使用 [中国政策与工程规范适配器](references/cn-authority.md)。`standards-reading` 如已安装，可先负责提取文件和条款，再由本技能独立检查来源、时效及用途。

## 能力边界

Python 门禁检查范围、检索记录、原文匹配、状态日期、引用用途以及复核后的内容完整性。独立复核者负责核实官方站点身份、检索实际发生、证据语义、适用范围及冲突处置。文件摘要只能绑定已信任的材料。复核者身份、工具结果及官方来源的真实性需要通过可信渠道控制和回访核实。离线通过率只反映已编写用例的行为。

v0.1 由 Agent 的实际检索工具或人工进行在线检索，脚本不发出网络请求。缺失任一计划项、关键官方证据、所需工具或独立复核都会锁住整批发布。已获取的发现、核查范围和阻塞原因仍可在明确标明待核的报告中交付。公开检索范围受索引、附件可访问性、时点与地域限制。

## 上一轮 GitHub 项目复核

2026-12-02 查看了以下九个 GitHub 仓库及其公开许可声明。运行时只使用 Python 标准库。v0.1 自行实现了新鲜验证、独立判断绑定与确定性回归这三项机制。

| 项目 | 核对的许可与 v0.1 决定 |
| --- | --- |
| Superpowers | MIT。沿用交付前重新执行验证、读取退出码和输出的流程。 [技能原文](https://github.com/obra/superpowers/blob/main/skills/verification-before-completion/SKILL.md) · [许可证](https://github.com/obra/superpowers/blob/main/LICENSE) |
| Microsoft Agentic AI Design Patterns | MIT。仓库目录将 Verify Before Approve 标为 preview。借鉴独立验证和批准绑定制品摘要。 [模式原文](https://raw.githubusercontent.com/microsoft/agenticai-design-patterns/main/assets/orchestration-and-workflows/verify-before-approve/README.md) · [许可证](https://github.com/microsoft/agenticai-design-patterns/blob/main/LICENSE) |
| Promptfoo | 仓库根 LICENSE 为 MIT。复用由输入、预期结果和实际结果组成的确定性断言流程。 [许可证](https://github.com/promptfoo/promptfoo/blob/main/LICENSE) · [断言文档](https://www.promptfoo.dev/docs/configuration/expected-outputs/) |
| CN Law Hub | 默认分支 Apache-2.0。仓库同时说明截至 v2.0.2 的旧发布包留有历史竞赛许可。v0.1 直接检索官方来源。 [仓库与许可证说明](https://github.com/ZongziForu/cn-law-hub) |
| Legal Skills Chinese | 仓库声明列表与文档为 CC BY-NC-ND 4.0。仅核对项目和许可。 [许可声明](https://github.com/THUYRan/Legal-Skills-Chinese) |
| Source Verifier Skill | MIT。仅核对项目和许可。 [仓库许可](https://github.com/qyw233/source-verifier-skill) |
| OWASP AISVS | CC BY-SA 4.0。仅核对项目和许可。 [官方仓库许可](https://github.com/OWASP/AISVS) |
| LangChain Open Deep Research | MIT。仅核对项目和许可。 [仓库许可](https://github.com/langchain-ai/open_deep_research) |
| LastSearch | 公开 SDK、MCP 等为 Apache-2.0，仓库说明私有核验引擎另按 BSL 1.1 提供。 [组件许可](https://github.com/LastSearch-HQ/lastsearch#license) |


### v0.2 开发分支：历史回放

`--live` 要求账本核验日等于执行机本地当前日。历史账本可用同样的参数将 `--live` 替换为 `--replay`，始终不输出可发布结论。时钟和独立摘要须由可信宿主保管，哈希不证明来源真实性。

## v0.2 Preview 使用说明
普通 live 门禁与外部证据链严格验收不同；完整仓库的 core/strict_gate.py 需要由可信宿主调用。项目级安装方法见仓库 QUICKSTART.zh-CN.md。
