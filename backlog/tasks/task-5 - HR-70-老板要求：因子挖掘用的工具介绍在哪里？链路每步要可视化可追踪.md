---
id: TASK-5
title: '[HR-70] 老板要求：因子挖掘用的工具介绍在哪里？链路每步要可视化可追踪'
status: 已完成
assignee: []
created_date: '2026-12-03T03:14:58Z'
updated_date: '2026-12-04T01:20:19Z'
labels:
  - 老板亲提
dependencies: []
priority: 高
type: 增强
ordinal: 5000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
**前因**：老板要求：因子挖掘用的工具介绍在哪里？链路每步要可视化可追踪

**老板结论**：（模块范围全选）

**要求与现状**：因子挖掘页补两块：工具说明卡（每个工具是什么/输入输出/谁调用/失败后果）+ 运行链路时间轴（每步状态/耗时/产物路径/证据），数据来自真实运行记录。

**验收标准**：curl /api/mining/tools 工具数 ≥ 扫描数；curl /api/mining/pipeline 每步带 status/elapsed/output；反例 cmd+out；截图一张

**当前状态**：未执行——按元规则 48 每轮优先轮到
<!-- SECTION:DESCRIPTION:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
[执行回执 r55 · HR-70] ｜ 命令：curl -s http://127.0.0.1:8877/api/mining/tools ; curl -s http://127.0.0.1:8877/api/mining/pipeline ｜ 输出：tools_n=104（三层：是什么/怎么用/出错怎么办，doc_missing=45 显式标缺）；pipeline 九步逐步 state+elapsed_ms+artifact；页面 mining.html 2 处接这两个接口，截图 state/board_shots/round55/mining.png ｜ 时间：2026-12-03T17:49:03+0800
<!-- SECTION:NOTES:END -->
