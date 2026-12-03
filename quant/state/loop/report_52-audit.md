# 第 52 轮 · 审核报告（七层覆盖矩阵）

> **必须先说清的一件事**：本轮没有独立的审核子 Agent。
> 协议 B-1 要求「开发与验收必须是不同 Agent」，本轮是**单 Agent 自审**——
> 所以这份报告的定位是「自查记录」，不是独立验收。把它当独立验收会高估本轮质量。
> 这条本身记入 `result_52.not_reached`，下轮应恢复双 Agent。

| 层 | 覆盖 | 查了什么 | 结论（带命令/数） |
|---|---|---|---|
| L1 真源数据 | 已触达 | e/e.db 现算 vs 声明；日历；f_daily 新鲜度 | P01/P05/P08 全 GREEN；`run_probes.py --round 52` exit 0 |
| L2 账本口径 | 已触达 | 四本账闭环数、非交付条目、裁定 applied | P04 GREEN；G27 PASS（closed 10 条全为交付）；HR-70/71 已写回执→applied |
| L3 后端接口 | 已触达 | 6 个新端点是否真接线（不是死代码） | `/api/mining/tools` 104 工具、`/api/mining/pipeline` 9 步、`/api/c/methods` 5 种、3 个 freeform 端点、`/api/params/six` 69 条、`/api/params/graph` 69 节点/98 边；`verify_board.py` 契约缺口 0（后端 64 / 前端 62） |
| L4 前端页面 | 已触达 | 新卡片是否真的渲染（不看源码看 DOM） | `verify_board.py --round 52` 10/10 页 200；`/a` DOM 提取到链路表 9 行含耗时与产物 mtime；`/params` DOM 提取到「4/6 段有内容」与 SVG 节点 |
| L5 反例/控制组 | 已触达 | 每个交付是否有一条真能变红的路径 | 工具/链路 14 组、六段 4 组、依赖图 5 组、G27 8 组、P18 红绿各 1 次；合计 **32 个控制用例，RED 0** |
| L6 时间与负载 | 已触达 | 时间盒利用率、是否 sleep 凑时长 | `round_elapsed_min=32.5`、`active_minutes=32.5`、`time_farmed=false`；**低于 70 硬底线 → underload** |
| L7 客户可用性 | 已触达（结论不乐观） | 拿一个客户会先看的东西去核 | 20 个包只用 2 种策略（ma_cross 14 / breakout 6），`pool_rotation` 登记 0 包；参数六段 **51/69 缺 outputs**（④ 段恒「缺」） |

## L7 的具体证物（这层最容易自欺，单列）

```
$ python -c "统计 c/packages/P*/package.json"
strategy_type {'ma_cross': 14, 'breakout': 6}
rank/purpose {'official': 15, 'draft': 5}

$ python scripts/test_param_six.py
[S3] chain.min_order_amount：output.missing=True coverage=4/6（全库缺 outputs 的参数 51 条）

$ curl '/api/params/graph' → dangling=2（signal.exclude_cross_border / signal.exclude_qdii_name）
                            prose_skipped=10（pairs_with 写成整句）
```

## 本轮审核抓到的、开发方（也就是我自己）确实做错的三处

1. **未校验 config 抢 C 屏预览** —— materialize 写 `c/work/`，而预览默认取 `c/work/*/config.json` 最新一份。
   已改为 `c/drafts/<id>/config.json`，并固化成 P18。
2. **`pairs_with` 当 list 遍历** —— 字符串被按字符拆开，首版依赖图凭空生成 232 条假悬空边（`a`/`s`/`_` 都成了节点）。
   已重写为「像参数路径才算边」，dangling 232 → 2，另设 `prose_skipped` 单独计数。
3. **`/api/c/methods` 404 但数据在** —— 典型「模块存在 ≠ 已接线」（元规则 47）。
   数据一直躺在 `c/methods/*.yaml`，页面调 `c/types` 拿到 methods，验收命令要的 `/c/methods` 却根本没有。

## 未触达 / 做不到的（不粉饰）

- **独立审核**：本轮无第二 Agent，B-1 未满足。
- **G23/G24**：等效交付 8 < 12、工时 32.5 < 70，两条门槛真未达，不申请豁免。
- **NF89**：历史账回填未做（改历史账需先备份，本轮不动）。
- **HR103 实数上台面**：已跑出 `bench_exposure_levels.py` 的关键事实（reject 路径 target 0.26 → 敞口 0.0%，
  trim → 26.0%，C1/C2/C3 PASS），但还没进看板。

[wbs-reply-done]: #
