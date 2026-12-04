---
id: TASK-31
title: '[ISSUE r50] R49-13'
status: 待办
assignee: []
created_date: '2026-12-03T03:24:26Z'
updated_date: '2026-12-04T01:20:47Z'
labels:
  - 待查问题
dependencies: []
priority: 中
type: 缺陷
ordinal: 31000
---

## Description
**这是什么**：第 r50 轮自动化检查登记的问题单，当前状态「closed_by_dev」。

**问题**（重要 / major 级，板块：承 issues_49）：P04 红：recheck 判 closed 17 条 vs result.closed_count 16

**实测证据**：本轮闭环，证据见 evidence_r50.items.PROBE-P04

**预期 vs 实际**：预期「该条转绿」；实际「剔除 AUDIT-MIRROR-OUT（G27 同一非交付口径）后两侧同为 16，exit=0 GREEN，7 控制组」。

**验收判据**：见 issues_49.json 同 id 的 criterion

**复现命令**：`.venv/Scripts/python.exe scripts/probes/p04_ledger_reconcile.py`

**修复提示**：已闭环，无需再排
