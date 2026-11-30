# 发布检查清单（v0.2.2；只做条目勾选，规则见 references/calibration.md）

## 内容级门禁（content_verified：可日常查用）
- [ ] 数值逐条核对完成（校准日志数值登记无遗漏）
- [ ] 高危单位核对清单已逐条目视原图（numeric_lint.py --strict 通过，
      或全部报警已在例外登记中签收：`--strict --exceptions
      <标准号>-numeric-exceptions.json` 通过，见校准日志“数值例外登记”）
- [ ] 计数一致性检查通过（所有“×项/×类”主张有计数证据）
- [ ] 覆盖率检查通过（未覆盖条文有明确理由，四状态齐全；
      coverage_check.py --strict 通过，或跳号/漏节已在校准日志确认）
- [ ] 三门禁命令与输入已逐字记录在校准日志（v0.2.2 新增，防混合调用
      拼合）：coverage_check、numeric_lint、citation_gate 三条命令的
      完整命令行（含 --strict/--headings/--exceptions 等全部参数）、
      输入文件（L0/L2/修正层/例外登记，须为同一 L0 输入——修正层含
      insert/suppress 时为同一 effective L0）与退出码均已写入日志；
      任一条命令缺失、输入不一致或退出码非 0 即不通过。仅报“三门禁
      通过”而不附逐字命令与输入者，视为未通过本项
- [ ] 版本核查完成（标准现行有效）
- [ ] 水印/遮挡项已处理或标注 UNRESOLVED_SOURCE_DAMAGE（无猜补正文）；
      无 Blocker 未解决项；Known Limitation 已在 L2 front matter 与 §7 明示
- [ ] 页码门通过（citation_gate.py 通过：无冲突页码、无残留已勾选标记、
      L0 已冻结（effective L0 时 sidecar 三方 SHA256 已核对通过）、
      修正层有效；核查条文数 = L2 实际引用条文数，不等于
      clauses.jsonl 记录数；W1 警告已全部清零或逐条记为 Known Limitation）
- [ ] 每条引用标三档置信度（已核原件/仅核全文页/未核）；未核项未作为对外引用依据
- [ ] clauses.jsonl 已生成（claims.jsonl 与 evidence_crop 暂缓，不列入本门禁）
- [ ] 发布计数分开报告并附定义（v0.2.3）：clauses.jsonl 记录数（提取
      完整性）与 citation_gate 核查条文数（引用证据完整性）分别列出；
      禁止以 N/N 或“全部可引用”混同两者
- [ ] 版本历史已追加记录

## 权威级门禁（authority_verified：可对外汇报引用；须另过内容级全部项）
- [ ] 强制性条文已识别并标注（四列表完整；已按批准公告原文 → 权威
      索引 → 300 DPI 人工翻页的优先级核对）
- [ ] GB 550xx 上位核查完成（pending_gb550xx_check 已清除）
- [ ] 引用标准有效性表完成（逐条有结论与核查日期，无空白；
      被汇报实际引用的条款已完成“新标准是否改变实质要求”核查）
