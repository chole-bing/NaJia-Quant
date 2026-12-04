---
id: TASK-39
title: 待老板拍板：轮次以哪本账为准（loop_state 停在 54，实际已跑到 56）
status: 待办
assignee: []
created_date: '2026-12-04T09:17:34Z'
updated_date: '2026-12-04T01:20:30Z'
labels:
  - 老板拍板
dependencies: []
priority: 高
type: 任务
ordinal: 39000
---

## Description
**这是什么**：轮次计数存在两本账且互相矛盾，差距随轮次推进还在扩大，需要老板定一条规则。

**前因**：协议里有「闸门红则 round 不推进」的先例（round6_handoff 曾注明），所以 FAIL 轮次停留在旧数字可能是设计意图；但 `result_NN.json` 的 round 字段照常递增，两边没有对账闸门，谁也不知道哪个是权威。

**问题（实测，2026-12-04 09:14）**：`loop_state.round = 54`；`result_56.json` 已存在且第 56 轮正在跑（实际已到 56）；`result_54.json` 不存在（54 轮无产物）；`next_run_at = 2026-11-30T20:05:04` 停在三天前（该字段早已不维护）；`heartbeat_at = 2026-12-03T16:31:35` 也落后于真实产物时间 12-04 09:14。**判自动化活没活着，目前只能看产物 mtime，不能看这两个字段。**

**要求（待老板拍板）**：拍一条规则——轮次以 `result_NN.round` 为准还是以 `loop_state.round` 为准；拍板后自动化做两件事：① 把另一本账对齐；② 加一条闸门专查两个数字相等，不相等判红。附带的两个同源拍板项也在此一并定：r55 的 FAIL（G22/G23/G24）是补工时重跑还是人工豁免；`next_run_at` / `heartbeat_at` 这两个陈旧字段是修复还是删除。

**验收**：规则写入 `human_rulings.json`（applied 流程走完）；两账数字一致且有新闸门守护；下次 anyone 查进度时不再需要考古。

**复现命令**：`python -c "import json; d=json.load(open('quant/state/loop/loop_state.json',encoding='utf-8-sig')); print(d['round'], d['next_run_at'])"` 对照 `ls quant/state/loop/result_5*.json`
