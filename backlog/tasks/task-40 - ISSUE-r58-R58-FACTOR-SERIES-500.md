---
id: TASK-40
title: '[ISSUE r58] R58-FACTOR-SERIES-500'
status: 待办
assignee: []
created_date: '2026-12-04T07:30:48Z'
labels: []
dependencies: []
ordinal: 40000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
claim：/api/factor/series 自上线以来从未成功过一次：server 对路由统一 fn(params,payload) 约定，series 原签名 series(factor,window,horizon,tail) 把 params dict 当 factor 收下 → 'factor not in f.columns' 抛 TypeError:
<!-- SECTION:DESCRIPTION:END -->
