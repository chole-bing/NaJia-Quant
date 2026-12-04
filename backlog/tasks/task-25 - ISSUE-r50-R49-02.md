---
id: TASK-25
title: '[ISSUE r50] R49-02'
status: 待办
assignee: []
created_date: '2026-12-03T03:22:23Z'
updated_date: '2026-12-04T01:20:46Z'
labels:
  - 待查问题
dependencies: []
priority: 中
type: 缺陷
ordinal: 25000
---

## Description
**这是什么**：第 r50 轮自动化检查登记的问题单，当前状态「closed_by_dev」。

**问题**（重要 / major 级，板块：承 issues_49）：HR-89 ④ still_open_count=79>73、basis 未写算法

**实测证据**：本轮闭环，证据见 evidence_r50.items.STILL-OPEN-RECOMPUTE50

**预期 vs 实际**：预期「该条转绿」；实际「独立复算 93−20=73 / 95−22=73；basis 含算式；equivalence_cmd 幂等 10/6」。

**验收判据**：见 issues_49.json 同 id 的 criterion

**复现命令**：`.venv/Scripts/python.exe scripts/verify_hr89_ledger.py`

**修复提示**：已闭环，无需再排
