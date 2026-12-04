---
id: TASK-27
title: '[ISSUE r50] R49-04'
status: 待办
assignee: []
created_date: '2026-12-03T03:23:00Z'
updated_date: '2026-12-04T01:20:46Z'
labels:
  - 待查问题
dependencies: []
priority: 中
type: 缺陷
ordinal: 27000
---

## Description
**这是什么**：第 r50 轮自动化检查登记的问题单，当前状态「closed_by_dev」。

**问题**（重要 / major 级，板块：承 issues_49）：P06 只给聚合数，缺连续 3 天逐日 9 步明细

**实测证据**：本轮闭环，证据见 evidence_r50.items.P06-BASE-DAY-DETAIL

**预期 vs 实际**：预期「该条转绿」；实际「facts.consecutive_window 已含 3 天×9 步逐步 status；本轮再把基准日 9 步印进 fact」。

**验收判据**：见 issues_49.json 同 id 的 criterion

**复现命令**：`.venv/Scripts/python.exe scripts/probes/p06_pipeline_state_integrity.py`

**修复提示**：已闭环，无需再排
