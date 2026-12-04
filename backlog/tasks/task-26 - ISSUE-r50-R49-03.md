---
id: TASK-26
title: '[ISSUE r50] R49-03'
status: 待办
assignee: []
created_date: '2026-12-03T03:22:46Z'
updated_date: '2026-12-04T01:20:46Z'
labels:
  - 待查问题
dependencies: []
priority: 中
type: 缺陷
ordinal: 26000
---

## Description
**这是什么**：第 r50 轮自动化检查登记的问题单，当前状态「closed_by_dev」。

**问题**（重要 / major 级，板块：承 issues_49）：HR-87：result_41.closed 里顺延说明被计入闭环

**实测证据**：本轮闭环，证据见 evidence_r50.items.R41-PHANTOM-ASSERT

**预期 vs 实际**：预期「该条转绿」；实际「closed 15 条无非交付字符；顺延 id 在 milestones；G27 双向红绿」。

**验收判据**：见 issues_49.json 同 id 的 criterion

**复现命令**：`.venv/Scripts/python.exe scripts/verify_hr87_r41.py`

**修复提示**：已闭环，无需再排
