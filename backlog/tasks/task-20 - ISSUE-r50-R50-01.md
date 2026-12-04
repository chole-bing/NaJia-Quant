---
id: TASK-20
title: '[ISSUE r50] R50-01'
status: 待办
assignee: []
created_date: '2026-12-03T03:20:38Z'
updated_date: '2026-12-04T01:20:46Z'
labels:
  - 待查问题
dependencies: []
priority: 中
type: 缺陷
ordinal: 20000
---

## Description
**这是什么**：第 r50 轮自动化检查登记的问题单，当前状态「closed_by_dev」。

**问题**（阻断 / blocker 级，板块：state/loop/human_rulings.json（裁定销账））：69 条 applied=true 的裁定里只有 13 条证据完整；54 条缺可重跑命令，2 条缺实际结果（HR-32 / HR-100）

**实测证据**：scripts/verify_applied_runtime.py --write --backfill → reprouced 21、回填 21 条、回读 runtime=24；scripts/selftest_applied_evidence.py 20/20 PASS；state/loop/applied_runtime_50.json（69 条逐条判定）

**预期 vs 实际**：预期「每条 applied=true 都带可重跑命令 + 实际结果」；实际「审计定性完成：69 条 applied=true 用统一口径（applied_evidence_lib）复核得 runtime 3 / narrative 21 / weak 37 / empty 8——原『54 条缺证据』是检查器只认一种存放形态造成的假红。随后逐条真跑 69 条命令：reproduced 21 / 不具证伪力 10 / 不一致 3 / 超时 2 / 保守跳过 10 / 无可跑命」。

**验收判据**：03 §三 红线 3「不许 applied=true 却没有 evidence」+ HR-74 ③

**复现命令**：`.venv/Scripts/python.exe scripts/check_applied_evidence.py --limit 20`

**修复提示**：下一轮整批做：逐条补 cmd+实际输出，补不出的回滚 applied=false。不许边补边改数（那就是洗白）。建议先按 id 排序、每轮 20 条、补完跑同一脚本验数
