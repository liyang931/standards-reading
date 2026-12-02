# 核查技能 v0.2 Preview（试用版）

目标：解决过期政策、错误引用、错误测算和复核走过场。先交付可实际调用的版本；不宣传真实准确率 100%。

## 1. 安装（Codex 等支持项目级 Agent Skills 的宿主）

在 PowerShell 进入一个用于存放开源项目的目录，执行：

```powershell
git clone -b verification-v0.2-reliability https://github.com/liyang931/standards-reading.git verification-preview
cd verification-preview
python -B tools/verify.py self-test
python -B tools/install_skills.py --project "C:/你的实际项目目录"
```

Python 3.9+；两个通用技能不需要第三方 Python 包。已有同名技能时默认拒绝覆盖；确认升级后加 `--replace`，旧版移动到目标项目的 `.agents/skill-backups/`。不会修改全局配置。重载宿主后，在**实际项目会话**调用技能。工程规范专用 standards-reading 仍按原有 reading-pipeline 依赖和部署方法独立使用，本安装器不修改它。

## 2. 直接使用

一般政策、企业事实、数值测算优先调用 `$information-verification`。准备对外提交的材料或重新复核现有答案，调用 `$evidence-guardian`。不要把二者当成自动连续调用的两个审查者：第二个需要真正独立的检索上下文或人工复核。

实际任务示例（公开政策、脱敏场景）：

> $information-verification 审核上海松江工业项目的固定资产投资认定和投资补贴依据。先独立发现相关政策，再确认适用范围和判断日期，逐项打开官方原文及清理、修订、替代、反向检索结果。冻结主张和测算依赖，调用实际门禁并读取退出码；如果没有独立复核、官方原文或实际门禁结果，只给待核发现，不得宣称已核实。输出证据表、原文位置、效力、未覆盖项及下游影响。

任务记录应保存在用户指定的本地审计目录，而不是公开仓库。不要上传企业内部材料。

## 3. 不联网的快速验收

```powershell
python -B tools/verify.py songjiang-demo
python -B tools/verify.py plan skills/information-verification/tests/inputs/songjiang.json
```

第一个命令执行公开政策重建回归，预期三项失效主张和两项下游测算被阻断，`release_ready=false`。第二个只生成检索计划。它们都不是本次真实政策认证。

## 4. 交付状态

- **待核**：只有普通搜索、草稿、缺独立复核、门禁未运行或失败；提供证据充分的局部发现和缺口。
- **普通核查通过**：原有技能的 live 门禁通过，仍依赖独立账本真实、完整及宿主行为；不等于严格证据链验收。
- **严格证据链通过**：可信宿主在独立保护的目录内保留实际采集结果、独立发现范围与摘要，运行 `core/strict_gate.py` 并返回 `release_ready=true`；参见 [数据接口](core/README.md)。
- **工程规范权威级**：还要通过专业规范的原件、强条、效力、适用性等核验。不能用通用门禁代替专业审查。

本版尚无自动联网采集器、身份认证服务和宿主强制拦截；普通 Codex Skill 可以指导真实检索和运行脚本，不能强迫宿主调用。严格模式不是开箱即用的在线认证。独立复核能力缺失时，降级为待核，不能靠模型自评放行。

## 5. 已知限制

测试是合成回归及一个公开上海政策案例重放，不是独立盲测准确率。完整生命周期规则、统一数据契约、自动采集、语义判断、全网遗漏发现仍未完成。试用版保留这些边界，避免把研发计划宣传成已实现功能。
