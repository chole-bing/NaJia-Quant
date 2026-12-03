---
id: TASK-2
title: '[HR-67] 老板要求：看板皮肤可调整，做 4-5 种视觉风格，现在太单一；且 DSH EAC 出现两次观感不好'
status: 待办
assignee: []
created_date: '2026-12-03T03:13:03Z'
updated_date: '2026-12-03T03:46:24Z'
labels:
  - 老板亲提
dependencies: []
ordinal: 2000
---
## Description
**前因**：老板要求：看板皮肤可调整，做 4-5 种视觉风格，现在太单一；且 DSH EAC 出现两次观感不好

**老板结论**：（模块范围全选）

**要求与现状**：主题化改造：把写死的一套深色拆成 token 层，做 5 套可选风格（深色默认/浅色/护眼米色/高对比/极简两色），切换持久化。同时消掉标题重复：页面 title 改短名，侧栏品牌只保留一处。

**验收标准**：curl /api/theme/list 返回 5 个 id；python scripts/check_theme_contrast.py --all → exit=0；curl 页面 grep 品牌名 ≤1；四套非默认主题各一张截图存 docs/

**当前状态**：未执行——按元规则 48 每轮优先轮到
