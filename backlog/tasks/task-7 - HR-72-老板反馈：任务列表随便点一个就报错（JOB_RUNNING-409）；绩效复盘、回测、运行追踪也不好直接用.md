---
id: TASK-7
title: '[HR-72] 老板反馈：任务列表随便点一个就报错（JOB_RUNNING/409）；绩效复盘、回测、运行追踪也不好直接用'
status: 进行中
assignee: []
created_date: '2026-12-03T03:15:42Z'
updated_date: '2026-12-04T01:20:19Z'
labels:
  - 老板亲提
dependencies: []
priority: 高
type: 增强
ordinal: 7000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
**前因**：老板反馈：任务列表随便点一个就报错（JOB_RUNNING/409）；绩效复盘、回测、运行追踪也不好直接用

**老板结论**：（模块范围全选）

**要求与现状**：把「13 个动作能不能点」变成可机判自检：逐个检查 路由→参数→锁→能否 dry-run，不过必须给人话原因。409 要区分「真在跑」与「陈旧锁」，陈旧锁自动释放并提示。

**验收标准**：python scripts/check_actions.py → exit=0 且 13 行表格；两反例 cmd+out；三页各一张截图 + 取数命令

**当前状态**：未执行——按元规则 48 每轮优先轮到
<!-- SECTION:DESCRIPTION:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
[执行回执 r56 · HR-72] ｜ 命令：.venv/Scripts/python.exe scripts/check_actions.py && .venv/Scripts/python.exe scripts/test_job_lock_matrix.py && .venv/Scripts/python.exe scripts/check_pages_usable.py ｜ 输出：check_actions 13/13 可执行 exit=0；lock_matrix PASS 38/FAIL 0（陈旧锁自动释放/pid存活409/生产零污染）；pages_usable 3/3 通 ｜ 时间：2026-12-04T09:17:47+0800
<!-- SECTION:NOTES:END -->
