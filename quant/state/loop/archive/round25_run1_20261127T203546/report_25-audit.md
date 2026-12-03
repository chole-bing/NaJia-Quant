# 第 25 轮 · 审核报告（backbone · 2026-11-27 09:00）

**结论：REJECT。** 上线剩余 **7 天**（2026-12-04 截止）。当日必交项：看板验收 ✅ 机器项全绿；M5 日更账本链 ❌ 未交付（`d/out` 为 0）；调度器可观测性 ❌ 无 `next_run_at` 可查。

## 一、必读 B：看板验收（先跑，退出码 0）

`cd quant && TEMP=E:/_NAJIA_TMP .venv/Scripts/python.exe scripts/verify_board.py --round 25`
→ **EXIT=0**，`无硬失败`。要点：页面 9/9；接口真数据 **24/25（桩 0）**；契约缺口 0（后端 50/前端 48）；POST 键错位 **0**；插件三页账 9/9/9；探活通过；动作作业 13 条中 `b/package failed`、`a/run stopped`；空态词 44 处；截图 9/9。

### 六维评分（依据 `state/board_shots/round25/` 实图）

| 维度 | 分 | 定性理由（可定位） |
|---|---|---|
| 美学风格 | 4 | 深色底、橙作强调，对比度够；overview 顶部红色横幅与橙色告警抢视觉重心，层级略乱 |
| 布局合理性 | 3 | overview 四卡栅格对齐，但首屏黄金位被 4 张「今日无数据」占满，真正有用的滞后横幅挤到第二行 |
| 易用性 | 3 | 主任务入口清楚，但 9 页滚动长度大；`b/package` 失败点在页面上无红标，只能靠命令行发现 |
| 信息清晰度 | 4 | 顶栏标了「数据日 2026-11-19 / 滞后 8 天」并给口径，数字带单位；params 页每组标「常量锁定 / 契约授权」 |
| 简单易学 | 3 | 侧栏 9 项命名直白，但「常驻面板/离线渲染」等词需口口相传；help 页仅 1 处空态，无上手流程 |
| 参数介绍 | 4 | params 页 66 参数、决策出处列（如「契约 04 风控模板」「b.select.th_mom」）可追到血缘，含搜索与分组 |

无任一维 ≤2 → **看板本轮通过**；布局/易用/易学各 3 分记待改（R25-01/R25-08/R25-09）。

## 二、覆盖矩阵（L1–L7 全触达）

| L1 | 账本 5 天 metrics/weights | `tail -6 b/_ledger/runs.csv` | fail | 5 天 verdicts 7 键逐字相同，权重 0.0 落在 broken 包 |
| L2 | broken 包是否被拦 | 同上取真值 | fail | broken→0.0，无 excluded_reason、无告警，门等于装饰 |
| L3 | 测试集隔离 | `grep -rl "data[\/]_test" logs/ \| wc -l` | fail | 4 命中（HR-01/R15-10/R15-11/R7-01.log） |
| L4 | 行情前沿 vs 账本日期 | `ls d/data/daily_ext/*.parquet` + parquet max | fail | 末日 2026-11-19，缺 6 个交易日；账本 11-20~25 仍 ok |
| L5 | 日更链是否落盘 d/out | `ls -d d/out/*/ \| wc -l` | fail | 0 个目录，账本 result_dir 全指 e/out |
| L6 | 验收点名的脚本 | `ls scripts/check_ledger_append_only.py` | fail | No such file or directory |
| L7 | 看板 9 页 + 六维 | `verify_board.py --round 25` | pass | 退出码 0、硬失败 0；六维 4/3/3/4/3/4 |

补充：dsh 运行时 `scripts/verify_dsh_runtime.py` → **7/7 绿**，HR-20 可确认 applied。

## 三、本轮最痛的 5 条

1. **R25-02（blocker）** `d/out` 0 个日期目录，账本却 5 天全 ok —— 账本的 ok 只证明脚本没抛异常，不证明有产物。
2. **R25-04（blocker）** 行情末日 2026-11-19，缺 11-20/23/24/25/26/27 六个交易日；而 daily-2026-11-20~25 全部记 ok，**ok 判据不校验行情**。
3. **R25-03（blocker）** 验收命令点名的 `scripts/check_ledger_append_only.py` 不存在，`runs.csv` 已被整份重写（mtime 22:51 与末 5 条同批）。
4. **R25-06（blocker）** B-3 未修：`P20260803-A-0004` verdict=broken 却 weight=0.0，等于从组合里消失。
5. **R25-25（major）** 全仓无 sched/auto 状态文件，只能看到 `heartbeat_at=08:57:02`，`next_run_at` 不可查 —— 上轮卡死 23 小时那类问题仍无机器可观测面。

## 四、裁定清单核对（`human_rulings.json`）

- **HR-20** applied=True 且我实测 **7/7 绿** → 真落地。
- **HR-18** applied=True（jobs 白名单 + 单飞锁），本轮 13 动作有状态，采信但 b/package 失败态未在页面呈现（R25-08）。
- **HR-04** applied=False，`kh_fills_check.csv` 36 行四签名栏空 → 仍差人眼核对（R25-28，L3，deferred 交老板）。
- **HR-02 / HR-12 / HR-15 / HR-16 / HR-17** 全部 applied=False、无 `applied_at`、仓内无落地证据 → R25-26/R25-27。
- HR-24（逐日补行情）未执行：11-21 起 6 天一天没补（R25-04）。
- HR-26（分母 0 判红）、HR-39（三真源）均无实现证据（R25-10/R25-17）。

## 五、不信任清单

- 不信「账本 ok=跑成功」：R25-02/04/18 三条都因它失守。
- 不信「13/13 动作 success」：`b/package failed` 与 `a/run stopped` 藏在 verify 输出里，页面无红标。
- 不信「自检 386/387」：分母 343→387 无 baseline_shift 记录，已按 §2.2 记 `baseline_shift` 待人工确认。
- 不信「B1/B7 已处理」：`grep "B1"` 在 state/loop 下 0 命中，两个编号无定义（R25-31），其中 12 条上轮丢弃项一条未修（R25-30）。
- 不信队列统计：`execution_queue.json` 自报 `verify_first=2`，实测 `by_class.verify_first=7`，`total_after_merge=22` 与 `raw_before_merge=44` 相差 22 条合并，无可复算的合并清单。

## 六、没查完的层

本轮七层全部触达，无 `not_reached`。未做深的两项（L2 塞坏输入验门、L6 枚举验收条目总数）留给第 26 轮最前，理由：10 分钟硬限内已用满，`-m _selftest_all` 单跑 16s 但门实验需构造坏包，成本超预算。
