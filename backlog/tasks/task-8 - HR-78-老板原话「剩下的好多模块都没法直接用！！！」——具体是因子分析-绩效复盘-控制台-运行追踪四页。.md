---
id: TASK-8
title: '[HR-78] 老板原话「剩下的好多模块都没法直接用！！！」——具体是因子分析 / 绩效复盘 / 控制台 / 运行追踪四页。'
status: 待办
assignee: []
created_date: '2026-12-03T03:16:03Z'
updated_date: '2026-12-06T11:44:46Z'
labels:
  - 老板亲提
dependencies: []
priority: 高
type: 增强
ordinal: 8000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
**前因**：老板原话「剩下的好多模块都没法直接用！！！」——具体是因子分析 / 绩效复盘 / 控制台 / 运行追踪四页。

**老板结论**：四项全选（因子分析 / 绩效复盘 / 控制台 / 运行追踪）

**要求与现状**：四页各立一条「最小可用路径」验收：从进入页面到拿到一个真实结果，全程不需要命令行、不需要重开页面。每页必须有一条可复现的自检命令，与 HR-72 的 13 动作自检同一套判据口径（能点 + 点了有反馈 + 结果可追到真源）。

**验收标准**：四页各有一条可重跑自检命令 + exit code；四页在无命令行介入下各完成一次真实闭环（附截图或接口返回）；四条反例输出齐全。

**当前状态**：未执行——按元规则 48 每轮优先轮到
<!-- SECTION:DESCRIPTION:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
[执行回执 r59 · HR-78] ｜ 命令：.venv/Scripts/python.exe scripts/test_pages_rename_counter.py; a/stop 实弹（a-run-20261206-194258-56ec） ｜ 输出：物理改名反例 4/4（data.ok=False+FACTOR_SOURCE_MISSING 显式报缺、sha 无损、还原后恢复）；a/stop 实弹 pid=7936 exit=-15 finished_reason=人工停止，P06 仍绿 ｜ 时间：2026-12-06T19:44:45+0800
<!-- SECTION:NOTES:END -->
