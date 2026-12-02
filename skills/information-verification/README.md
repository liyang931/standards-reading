# information-verification v0.2 Preview

信息核查与可信度审计 Agent Skill。冻结逐项断言、独立查证、复核引用和金额，并依据确定性门禁交付。通用核心之外附中国政策、工程规范、企业研究检索规则。

## 安装和运行

将目录复制到项目的 `.agents/skills/information-verification/`，在支持 Agent Skills 的宿主中调用 `$information-verification`。脚本需要 Python 3.9+，运行时使用标准库。

```powershell
python -B tests/run_regressions.py
python -B scripts/audit.py plan tests/inputs/songjiang.json
```

第二条命令只读取待核输入并列出检索任务。`tests/inputs/songjiang.json` 是公开回归输入（已有公开重放答案，不能再作为盲测）。重做真实检索时将检索者置于单独上下文，仅提供该输入、schema 和必要工作规则。独立复核者保存原始检索结果，并提供其账本、冻结 case 的 SHA-256 和实际核验日期。盲测评分所需的答案及留档应由评估者另外保管。

```powershell
python -B scripts/audit.py check --live --case CASE.json --ledger LEDGER.json --case-sha256 CASE_SHA256 --ledger-sha256 LEDGER_SHA256 --checked-on YYYY-MM-DD
```

退出码 0 表示门禁检查通过，1 表示阻断，2 表示输入或格式错误。生产交付还须确认 `release_ready=true`。仓库内的合成演示可用 fixture ledger 执行，省略 `--live` 与摘要参数。合成测试只能用于本地验收。

## 资料

- [开源项目与技术复用评估](references/reuse-review.md)
- [架构、数据与发布门禁](references/architecture.md)
- [领域检索规则](references/domains.md)
- [测试设计与验收](references/test-design.md)
- [JSON Schema](schema/evidence.schema.json)
- [执行报告与已知边界](references/validation.md)

项目原创代码及文档按所附 MIT 许可证提供。官方文献及第三方作品的权利与许可各自适用。 [MIT 许可证](LICENSE)

