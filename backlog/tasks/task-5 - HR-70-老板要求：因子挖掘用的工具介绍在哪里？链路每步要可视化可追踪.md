---
id: TASK-5
title: '[HR-70] 老板要求：因子挖掘用的工具介绍在哪里？链路每步要可视化可追踪'
status: 待办
assignee: []
created_date: '2026-12-03T03:14:58Z'
updated_date: '2026-12-03T03:48:31Z'
labels:
  - 老板亲提
dependencies: []
ordinal: 5000
---
## Description
**前因**：老板要求：因子挖掘用的工具介绍在哪里？链路每步要可视化可追踪

**老板结论**：（模块范围全选）

**要求与现状**：因子挖掘页补两块：工具说明卡（每个工具是什么/输入输出/谁调用/失败后果）+ 运行链路时间轴（每步状态/耗时/产物路径/证据），数据来自真实运行记录。

**验收标准**：curl /api/mining/tools 工具数 ≥ 扫描数；curl /api/mining/pipeline 每步带 status/elapsed/output；反例 cmd+out；截图一张

**当前状态**：未执行——按元规则 48 每轮优先轮到
