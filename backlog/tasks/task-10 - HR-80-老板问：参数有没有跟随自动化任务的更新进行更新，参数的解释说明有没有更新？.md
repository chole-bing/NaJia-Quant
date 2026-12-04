---
id: TASK-10
title: '[HR-80] 老板问：参数有没有跟随自动化任务的更新进行更新，参数的解释说明有没有更新？'
status: 已完成
assignee: []
created_date: '2026-12-03T03:16:45Z'
updated_date: '2026-12-04T01:20:19Z'
labels:
  - 老板亲提
dependencies: []
priority: 高
type: 增强
ordinal: 10000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
**前因**：老板问：参数有没有跟随自动化任务的更新进行更新，参数的解释说明有没有更新？

**老板结论**：只做定时校验（老板勾选；明确不卡轮）

**要求与现状**：参数文档同步改为「定时校验」：按固定节奏（每轮或每日，取较短者）跑一次文档与真源的一致性检查，不一致时在报告首段与看板参数台显式报警，但**不阻塞该轮**。老板已知代价：可能带着过期的说明交付。

**验收标准**：state/param_docs_check.json 有带时间戳的记录；报告首段有同步那一行；参数台顶部可见两个时间；6 条 meaning 补齐；校验失败时 round 仍可推进但有告警记录。

**当前状态**：已执行（有证据留档）

**证据**：回执格式修复后重跑：命令与输出须在卡片里完整可见
<!-- SECTION:DESCRIPTION:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
[执行回执 r52 · HR-71] ｜ 命令：python scripts/test_mining_and_methods.py ｜ 输出：A1-A3 方法论 5→6→5；B1 未确认落 config=409；B3 越界仓位=422；B4 config 回读 slots=6 ｜ 时间：2026-12-03T15:20:47+0800
<!-- SECTION:NOTES:END -->
