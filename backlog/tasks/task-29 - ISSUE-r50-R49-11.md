---
id: TASK-29
title: '[ISSUE r50] R49-11'
status: 待办
assignee: []
created_date: '2026-12-03T03:23:44Z'
updated_date: '2026-12-04T01:20:47Z'
labels:
  - 待查问题
dependencies: []
priority: 中
type: 缺陷
ordinal: 29000
---

## Description
**这是什么**：第 r50 轮自动化检查登记的问题单，当前状态「closed_by_dev」。

**问题**（重要 / major 级，板块：承 issues_49）：23 条参数血缘锚点失效（config.yaml 行号漂移后指不到原键）

**实测证据**：本轮闭环，证据见 evidence_r50.items.R49-11-LINEAGE

**预期 vs 实际**：预期「该条转绿」；实际「重建后 TOTAL=76 OK=76 FAIL=0」。

**验收判据**：见 issues_49.json 同 id 的 criterion

**复现命令**：`.venv/Scripts/python.exe scripts/check_lineage_anchors.py`

**修复提示**：已闭环，无需再排
