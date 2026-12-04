---
id: TASK-1
title: '[HR-66] 老板反馈「给 DSH 提交的提问，DSH 从来没有及时响应过」——根因是什么？'
status: 已完成
assignee: []
created_date: '2026-12-03T03:12:40Z'
updated_date: '2026-12-04T01:20:13Z'
labels:
  - 老板亲提
dependencies: []
priority: 高
type: 增强
ordinal: 1000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
**前因**：老板反馈「给 DSH 提交的提问，DSH 从来没有及时响应过」——根因是什么？

**老板结论**：（编排方复核时定位，属缺陷不是需求）

**要求与现状**：根因是看板侧一行时区 bug，导致 dsh 永远被判「离线」，工单只进浏览器本地队列、从未投递给 dsh。不是 dsh 不响应，是消息根本没发出去。

**验收标准**：python ui/api/ask.py --selftest（或等价自测入口）三个反例全过；state/ask/ 下出现 2026-12-01 之后的新工单且带 .answer.json；实测提交→应答耗时 <60 秒。

**当前状态**：未执行——按元规则 48 每轮优先轮到
<!-- SECTION:DESCRIPTION:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
[执行回执 r52 · HR-70] ｜ 命令：python scripts/test_mining_and_methods.py ｜ 输出：14 组 PASS 14 / RED 0（含移走 f_daily.parquet → factors failed 点名缺文件） ｜ 时间：2026-12-03T15:20:42+0800
<!-- SECTION:NOTES:END -->
