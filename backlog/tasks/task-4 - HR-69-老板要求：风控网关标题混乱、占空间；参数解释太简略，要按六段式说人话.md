---
id: TASK-4
title: '[HR-69] 老板要求：风控网关标题混乱、占空间；参数解释太简略，要按六段式说人话'
status: 进行中
assignee: []
created_date: '2026-12-03T03:14:10Z'
updated_date: '2026-12-04T01:20:19Z'
labels:
  - 老板亲提
dependencies: []
priority: 高
type: 增强
ordinal: 4000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
**前因**：老板要求：风控网关标题混乱、占空间；参数解释太简略，要按六段式说人话

**老板结论**：先 20 个高频打样，你验收规范后全量

**要求与现状**：① 风控网关改两列网格+分组折叠，向参数台看齐；② 参数说明按六段式重写，且必须由脚本从真源生成，不许手写——手写一定会过期。先 20 个打样，验收后全量。

**验收标准**：python scripts/gen_param_docs.py --check → exit=0；20 条六段齐全，chain 首句是人话（抽 3 条确认）；反例 cmd+out；风控网关截图一张

**当前状态**：未执行——按元规则 48 每轮优先轮到
<!-- SECTION:DESCRIPTION:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
[执行回执 r55 · HR-69] ｜ 命令：grep -c 'api/params/six' ui/static/pages/params.html ui/static/pages/risk.html; curl -s 'http://127.0.0.1:8877/api/params/six?path=chain.t_low' ｜ 输出：r55 已给 risk.html 补六段懒加载（bindSix，risk.html 0→3 处引用），接口 chain.t_low 覆盖 6/6 段+箭头 3 条；仍不标完成，因为还没在真浏览器里点开逐条确认渲染（自审不能代替点击）。 ｜ 时间：2026-12-03T17:55:50+0800
<!-- SECTION:NOTES:END -->
