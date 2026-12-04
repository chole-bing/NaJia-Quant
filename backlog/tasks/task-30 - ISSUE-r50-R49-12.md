---
id: TASK-30
title: '[ISSUE r50] R49-12'
status: 待办
assignee: []
created_date: '2026-12-03T03:24:04Z'
updated_date: '2026-12-04T01:20:47Z'
labels:
  - 待查问题
dependencies: []
priority: 中
type: 缺陷
ordinal: 30000
---

## Description
**这是什么**：第 r50 轮自动化检查登记的问题单，当前状态「closed_by_dev」。

**问题**（重要 / major 级，板块：承 issues_49）：P02 红：台账 dry.f_apply_mode 记 score，真源是 post_cap

**实测证据**：本轮闭环，证据见 evidence_r50.items.PROBE-P02

**预期 vs 实际**：预期「该条转绿」；实际「台账已重生成：不一致 0/68，exit=0 GREEN」。

**验收判据**：见 issues_49.json 同 id 的 criterion

**复现命令**：`.venv/Scripts/python.exe scripts/probes/p02_params_vs_source.py`

**修复提示**：已闭环，无需再排
