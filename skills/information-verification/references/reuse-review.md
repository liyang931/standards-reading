# 开源项目与技术复用评估

核对日期为 2026-12-02。以论文、仓库许可、实际源文件或可打开的构建清单为依据。下表区分源码能证实的机制、项目声明及当前访问缺口。本轮没有运行第三方项目基准。

| 项目 | 实际查到的技术材料 | 许可、成本和 v0.1 决定 |
| --- | --- | --- |
| VeriScore | 宋等论文给出断言提取、证据检索及验证三段法。查阅 `claim_extractor.py`，确认按句拆分、保留上下文并调用模型抽取独立断言，外部模型路径与本地模型加载路径可区分。包配置和仓库说明列有外部检索及模型依赖，实际正确率需单独运行。 | 根 LICENSE 为 Apache-2.0，`setup.py` 仍把许可证分类标为 MIT，直接复用前需澄清发布版本和授权范围。依赖成本较高。v0.1 自行实现结构化逐项计划，语义拆解由用户或 Agent 完成。 [论文](https://aclanthology.org/2024.findings-emnlp.552/) · [提取器](https://github.com/Yixiao-Song/VeriScore/blob/main/veriscore/claim_extractor.py) · [根许可证](https://github.com/Yixiao-Song/VeriScore/blob/main/LICENSE) · [包配置](https://github.com/Yixiao-Song/VeriScore/blob/main/setup.py) |
| ProofPath | 对应 `Yigtwxx/proofpath` 的引用核查项目。打开实际 `pyproject.toml`，确认包含 HTTP、HTML/PDF/DOCX 解析、检索和终端 UI 依赖。运行时的引用存在、撤回及语义蕴含是项目描述，本次未能打开对应实现文件或运行样例。 | 构建清单声明 MIT。直接引入的依赖和维护成本中高。后续可考虑单独评估学术引用模块，v0.1 使用自有的逐字匹配、来源定位和发布状态。 [项目](https://github.com/Yigtwxx/proofpath) · [实际构建清单](https://github.com/Yigtwxx/proofpath/blob/main/pyproject.toml) |
| Research Assistant | 名称不唯一。检查了 `florencevision/grok-skills` 中同名 `SKILL.md` 的实际工作流程，包含工具检索、综合判断及报告写作。另找到 `lifrocszh/research-assistant`，仓库声明有 fixture/live 两条路径，但源文件和构建清单未能打开。该执行链及确定性仍待验证。 | `lifrocszh` 仓库标为 MIT。同名 Grok 技能的单独复用许可本轮未确认。两者只作为流程对照。v0.1 用 Python 自有测试运行器；引入另一套规划或代理注册协议的成本偏高。 [实际技能文件](https://github.com/florencevision/grok-skills/blob/main/skills/research-assistant/SKILL.md) · [另一同名项目](https://github.com/lifrocszh/research-assistant) |
| DeepScout | 查阅 `backend/main.py`、`app/graph/workflow.py` 与 `app/agents/verifier.py`。实际入口初始化检索与模型客户端，工作流接入 LangGraph、验证、反证、置信度和降级逻辑。验证器中的已有裁决和降级处理可见。 | 仓库为 MIT。完整引入涉及 FastAPI、LangGraph、搜索和模型配置，成本高。v0.1 独立实现检索失败、证据不足和冲突状态，发布判断由证据与门禁决定。 [入口源码](https://github.com/AdnanZamanNiloy/deepscout/blob/main/backend/main.py) · [工作流源码](https://github.com/AdnanZamanNiloy/deepscout/blob/main/backend/app/graph/workflow.py) · [验证器源码](https://github.com/AdnanZamanNiloy/deepscout/blob/main/backend/app/agents/verifier.py) · [许可证](https://github.com/AdnanZamanNiloy/deepscout/blob/main/LICENSE) |
| Open Laws Foundation | 查阅规范、摄取流程和适配器目录。其方案以 Akoma Ntoso 及时间元数据表达规范、版本与引文。适配器目录可见，具体 Python 适配器源码未成功打开。没有验证出支持中国政策效力的可运行实现。 | 基金会对 spec、pipeline、diff 声明 Apache-2.0，archive 单列 CC0-1.0。引入格式映射、司法辖区适配和历史数据清洗成本较高。v0.1 借鉴时间事件与主文绑定的思路，数据直接来自官方文件。 [规范](https://github.com/OpenLawsFoundation/spec) · [适配器目录](https://github.com/OpenLawsFoundation/pipeline/tree/main/pipeline/adapters) · [流程及许可](https://github.com/OpenLawsFoundation/pipeline) |
| OWASP AISVS | 查阅版本、章节和编号规则及实际 LICENSE.md。它提供可核查的控制项和证据要求，适合作为审计参考。仓库资料不足以验证自动化政策效力判断能力。 | CC BY-SA 4.0。吸收“逐项可核验的验收条件”方法，v0.1 未复制条文或引入内容依赖。 [仓库](https://github.com/OWASP/AISVS) · [实际许可证](https://github.com/OWASP/AISVS/blob/main/LICENSE.md) |

## 本地复用决策

已检查当前工作区、可见技能目录及可列出的项目，未定位到用户的 `standards-reading` 源码。实现中采用需求给出的原文校准、单位转换、版本事件、逐项回归方式，未从该项目复制实现，也未改变其安装或文件。现有 Evidence Guardian 中的严格 JSON 读取与校验代码经检查后转入新项目，两个技能分别运行。Agent Skills 结构以官方规范为准。 [Agent Skills 规范](https://agentskills.io/specification)

下一轮只有在能取得上游清单、固定提交与原始行为样例时，才评估抽取器、引用验证器或法律格式适配器的可维护复用成本。

