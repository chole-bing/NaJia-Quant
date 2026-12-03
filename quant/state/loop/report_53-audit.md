# 第 53 轮审核报告 · 七层覆盖矩阵

> 版本：v2.8.33 ｜ 审核对象：`result_53.json` / `issues_53.json` / `recheck_53.json` / `evidence_r53.json`
> 结论口径：只写「命令 + 实际退出码」，不写「已达成/基本完成」。

## 覆盖矩阵

| 层 | 触达 | 查了什么 | 实测证据 |
|---|---|---|---|
| **L1 真源数据** | 已触达 | 账户/行情/因子三类真源现算 vs 接口声明 | `run_probes.py --round 53` **exit=0**，22 条全 GREEN（P01 账户真值 / P05 日历 / P08 f_daily 新鲜度 / 新增 P20/P21/P22）。额外对撞：`/api/overview` 说「落后 1 天」，真源 `d/out/2026-11-27/health_report.json`（mtime Nov 28 08:32）说明两块落后 5 天、`d/out/2026-12-0*/health_report.json` **一份都没有** |
| **L2 账本口径** | 已触达 | 四本账闭环数、非交付条目、裁定 applied | `check_round_ledgers.py --round 53` **exit=0**（evidence 早于 result / must_carry==issues.open 3 条 / consecutive_open 覆盖 / recheck.closed==result.closed 31 条）。P04 **exit=0**；G27 PASS（28 条全为交付条目）；HR-67/HR-68 `applied` 已由回执脚本联动为 true |
| **L3 后端接口** | 已触达 | 3 个新端点是否真接线（不是死代码） | `factor/analyze`、`factor/series`、`exposure/levels`、`exposure/chain`、`actions/preflight` 全部 200 且 `source=real`；`/api/exposure/chain` 返回 4 步 + 7 档 ladder + `worst_case{target 26%, reject 0%, trim 26%}`。`verify_board.py --round 53` **exit=0**：接口真数据 **27/27（桩 0）**、契约缺口 **0**（后端 69 / 前端 67）、POST 键错位 **0** |
| **L4 前端页面** | 已触达（并补了结构回归基线） | 新卡是否真渲染（不看源码看 DOM/截图） | `verify_board.py --round 53` **exit=0**：页面可达 **10/10**、截图 **10/10**。逐张核过：`overview.png` 顶部出现橙色「最旧块落后 7 天（事件分析 停在 2026-11-25，按文件时间推断）」；`r53_chain.png`（/d）出现「为什么是这个数 · λ → 三道门 → 组合敞口」4 步 + 6 列表 + 最深欠量点；`risk.html` 显示「有效档位 3 / 声明 5」；`mining.html` 工具表三层列 |
| **L5 反例/控制组** | 已触达 | 每个交付是否有一条真能变红的路径 | `test_round53.py` **exit=0，PASS 38 / FAIL 0**（A 6 / B 6 / C 10 / D 4 / E 3 / F 4 / G 日更缺口两视图一致 6）。探针红控制组实跑 3 条：P19 **exit=1**（`adapt_e_report=lambda p:o({})`）、P20 **exit=1**（塞回 `参数台 · 纳佳量化工作台` 后点名 params.html）、P21 **exit=1**（页面不渲染 effective_levels）、P22 **exit=1**（摘掉 worst_behind_days → 声明 None ≠ 现算 7）。`check_overview_blocks.py --selftest` **exit=0**（源改名反例红且指名 `__RENAMED__breadth_daily.parquet`） |
| **L6 时间与负载** | 已触达（结论不乐观） | 时间盒利用率、是否 sleep 凑时长 | `round_elapsed_min=61.5`、`active_minutes=61.5`、`time_farmed=false`、`elapsed_excluded_min=0`；`min_per_close=1.98`（31 条 / 61.5′）。**61.5 < 70 硬底线 → underload，G24 判红，不豁免**。队列实测：backlog 未解冻 26 / HR 未 applied 46 / 探针 RED+BLOCKED 0——不满足「三数全 0」的提前收口条件 |
| **L7 客户可用性** | 已触达（结论不乐观） | 拿客户会先看的东西去核 | 三块数据停在 2026-11-27 / 11-25，比「最近一次产物 2026-12-02」旧 5–7 天，客户今天打开总览，事件/事件分析/策略简述三块是空的；`reject` 敞口档 5 档里 3 档全是 0%，客户按「调到 20% 降风险」操作会直接归零；`b/package` 动作实跑被业务拒绝（包已 official 不许二次升级，`reason_class=business`） |

## L7 的具体证物（这层最容易自欺，单列）

**证物一 · 落后天数的两个数**
```
接口:  staleness.behind_days = 1
真源:  ov-advice          → d/out/2026-11-27/health_report.json  (mtime Nov 28 08:32)
       ov-strategy-brief  → d/out/2026-11-27/health_report.json
       ov-event-analysis  → 2026-11-25（按 mtime）
       d/out/2026-12-0*/health_report.json → 一份都没有
现算:  worst_behind_days = 7（ov-event-analysis）
```
本轮已给每块补 `data_date/date_src/behind_days/freshness` 并上墙（橙色 pill），P22 守卫。

**证物二 · 5 档滑条实际只有 3 档**
```
trim   40.00 / 30.00 / 20.00 / 10.00 /  0.00%   → 5/5 有效
reject 39.96 / 29.89 /  0.00 /  0.00 /  0.00%   → 3/5 有效（λ0.2→0.1、λ0.1→0.0 退化）
```
同一天同一目标（2026-11-16、target 26%）：reject 敞口 0.0%（成交 0 笔，欠 26.0pp）vs trim 26.0%（成交 1 笔，欠 0.0pp）。

**证物三 · 接口 status 与 today_artifact 自相矛盾**
```
today_artifact = missing
七块 status    = 全部 ok
missing_blocks = []
```
`status=ok` 的语义只是「源声明存在且可读」，**不代表今天有数据**。页面之所以没骗人，是前端另外读了 `staleness` 才显示「今日暂无数据」——真相靠前端兜住，接口本身在说反话。**本轮未修**，已进 `result_53.not_reached`。

## 未触达 / 未修的（不粉饰）

- **L1 深度不足**：只对撞了「日期/新鲜度」维度，没有逐笔核成交金额与账户权益的一致性（P01 覆盖了账户自洽，但没覆盖「接口展示的金额 = 库里那笔」）。
- **L4 只做了结构回归、没做像素回归**：本轮新建 `scripts/dom_baseline.py`（id 集合 + 结构 sha + 容器可见字数），能抓「卡片消失 / 容器空 / 内容缩水」；但纯样式错位（间距、颜色、对比）仍只能靠眼睛——本机没有 PIL，纯样式 diff 需另起一条线。
- **接口 status 语义矛盾未修**（见证物三），需要给每块加 `today_data` 字段，本轮时间不够。
- **R50-08** 两账自动修复未做，仍靠 G30 兜底。
