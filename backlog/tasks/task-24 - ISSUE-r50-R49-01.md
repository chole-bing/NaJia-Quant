---
id: TASK-24
title: '[ISSUE r50] R49-01'
status: 待办
assignee: []
created_date: '2026-12-03T03:22:01Z'
updated_date: '2026-12-04T01:20:46Z'
labels:
  - 待查问题
dependencies: []
priority: 中
type: 缺陷
ordinal: 24000
---

## Description
**这是什么**：第 r50 轮自动化检查登记的问题单，当前状态「closed_by_dev」。

**问题**（重要 / major 级，板块：承 issues_49）：/trace 不在 verify_board PAGES，截图验收永远覆盖不到

**实测证据**：本轮闭环，证据见 evidence_r50.items.R49-01-TRACE-PAGE

**预期 vs 实际**：预期「该条转绿」；实际「pages_total=10、shot_coverage=PASS、shot_missing=[]，含 trace.png 162650B」。

**验收判据**：见 issues_49.json 同 id 的 criterion

**复现命令**：`.venv/Scripts/python.exe scripts/verify_board.py --round 50`

**修复提示**：已闭环，无需再排
