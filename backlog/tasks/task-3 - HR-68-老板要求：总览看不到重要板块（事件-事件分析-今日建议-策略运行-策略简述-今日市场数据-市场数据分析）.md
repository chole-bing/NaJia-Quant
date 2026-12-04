---
id: TASK-3
title: '[HR-68] 老板要求：总览看不到重要板块（事件/事件分析/今日建议/策略运行/策略简述/今日市场数据/市场数据分析）'
status: 已完成
assignee: []
created_date: '2026-12-03T03:13:27Z'
updated_date: '2026-12-04T01:20:19Z'
labels:
  - 老板亲提
dependencies: []
priority: 高
type: 增强
ordinal: 3000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
**前因**：老板要求：总览看不到重要板块（事件/事件分析/今日建议/策略运行/策略简述/今日市场数据/市场数据分析）

**老板结论**：（模块范围全选）

**要求与现状**：总览重建成 7 块，顺序按「先结论→再依据→最后明细」：今日建议、事件、事件分析、策略运行情况、策略简述、今日市场数据、市场数据分析。每块必须真数据，不许空壳。

**验收标准**：curl /api/overview 返回 7 key 且各带 sources；python scripts/check_overview_blocks.py → exit=0 且 7/7 有源；反例 cmd+out；1440 截图一张

**当前状态**：未执行——按元规则 48 每轮优先轮到
<!-- SECTION:DESCRIPTION:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
[执行回执 r53 · HR-68] ｜ 命令：.venv/Scripts/python.exe scripts/check_overview_blocks.py && .venv/Scripts/python.exe scripts/check_overview_blocks.py --selftest ｜ 输出：正文 exit=0（七块 7/7 有源 / 缺 0 / missing_blocks=[]）; 控制组 exit=0（正例7/7绿 + source缺失反例红且指名 ov-market + status非ok反例红） ｜ 时间：2026-12-03T15:49:59+0800
<!-- SECTION:NOTES:END -->
