---
id: TASK-6
title: '[HR-71] 老板要求：盘感转策略太简单，要整体性框架，适配量价/波浪/缠论等，开放可塑'
status: 待办
assignee: []
created_date: '2026-12-03T03:15:21Z'
updated_date: '2026-12-06T11:28:47Z'
labels:
  - 老板亲提
dependencies: []
priority: 高
type: 增强
ordinal: 6000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
**前因**：老板要求：盘感转策略太简单，要整体性框架，适配量价/波浪/缠论等，开放可塑

**老板结论**：可插拔方法论库 + 自由文本兜底

**要求与现状**：重构成三层：方法论注册表（yaml 驱动，加一种理论=加一个 yaml 不改代码）+ 通用问答引擎（只读 yaml）+ 自由文本通道（未覆盖的盘感→策略骨架，标未校验）。

**验收标准**：curl /api/c/methods 返回 ≥5 种；加 test_method.yaml 后 ≥6 且页面可见（反例 cmd+out）；自由文本 1 条真实输入产出带 unverified 的骨架 JSON；截图一张

**当前状态**：未执行——按元规则 48 每轮优先轮到
<!-- SECTION:DESCRIPTION:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
[执行回执 r59 · HR-71] ｜ 命令：GET http://127.0.0.1:8877/api/c/methods（加/删 test_method.yaml 对照）+ POST /api/c/freeform ｜ 输出：方法数 7→加yaml→8(test_method可见)→删→7；自由文本 draft FF-20261206-192812-1146 unverified=true；截图 state/board_shots/round59/c_methods.png（7种·盘感转策略页） ｜ 时间：2026-12-06T19:28:47+0800
<!-- SECTION:NOTES:END -->
