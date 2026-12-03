# 第 31 轮驱动报告（round31-r5 续跑收口）

> 协议版本：**v2.8.6**（`03-自动化任务提示词.md` 第 3 行）。本文件按该唯一逻辑源执行。
> 上线剩余 **4 天**（2026-12-04 前）。当日必须交付项「客户看板可见数据接入 + 研判结果」**已达成**；未卡在具体命令，卡在 B5 主表红条仍无人认领（G18 WARN）。
> **判 `underload`（红）**：本段实质工作约 13 分钟（10:07→10:20），低于 35 分钟门槛。上段 r4 于 23:18→23:48 完成出题/开发/裁定后中断；本段承接其产物收口。这是记账，不是失败。
> 闸门：**REAL_EXIT=0，PASS=18 WARN=1 FAIL=0**（首跑 exit=1：G03 幽灵 id / G05 缺 request_id / G19 报告过期；修账后复跑转绿）。按退出码 `round` 31→**32**；`last_round_verdict=REJECT`（复核仍 17 条 still_open）。未熔断：本轮仅新增冻结 1 条（R29-12 minor=2），不足连续 3 条。

## 一、七节必读前置（逐节给事实）

**必读 G（最高优先，客户交付 · 全绿）**

| 判据 | 实测 |
|---|---|
| dsh 运行时 | `verify_dsh_runtime.py` **exit=0 / 7/7**（pid 10760，宿主已被老板重启，命令行 `eac-cli.js --profile web-desktop`） |
| 端口误判 | `curl 127.0.0.1:62309/api/njquant/status` → `foreign:false, running:true, reason:ok, service=纳佳量化工作台 · UI` |
| health 耗时 | `curl -w %{time_total} /api/meta/health` → **0.919758s < 1.2s**；`build_stale=false`，process_start 08:48:34，pid 21460 |
| 连接泄漏 | `netstat -ano \| grep :8877 \| grep CLOSE_WAIT \| wc -l` → **0** |
| 数据卡 | `curl /api/overview`：`data.cards` 四个 disp = **163.08 / 5384:181 / 3:16 / 5**，`source=real` |
| 研判卡 | `data.strategy_verdict.status=ok`、`as_of=2026-11-27`、**7 个策略**，源 `d/out/2026-11-27/health_report.json` |
| 客户可见 | Edge 截图 `quant/state/board_shots/round_31/overview.png`（169,664 B），首屏四卡 + 策略研判卡均实际渲染 |
| 首屏闸门 | `today_artifacts()`：`has_today=false`、`latest_scores=20261127`、`e_db_today=false`、`behind_days=3`；headline 明写策略日 2026-11-27 及落后 0 个交易日。**未拿旧数冒充今天，未改插件绕过闸门** |

**必读 A**：`human_rulings.json` 实测 `applied=false` **18 条**（HR-02/04/10/12/13b/16/17/23/24/25/27/28/29/30/31/34/35/39）。HR-16/HR-17 记 `not_reached`；其余 16 条本轮未推进，已在 `task_state`/handoff 留痕，下轮不得静默略过。HR-20 本轮 dsh 已 7/7，但**驱动不自行标 applied**，交审核方复议。

**必读 B**：审核方独立跑 `verify_board.py --round 31` **exit=0**；页面 9/9、真数据 25/25（桩 0）、契约缺口 0、POST 键错位 0、插件三页账 9/9、动作真接线 8/8、截图 9/9。六维 **4/4/4/3/4/4**，无 ≤2 分，不触发打回。扣分点：11-30（周一）首屏仍标「今天非交易日」，口径表述有瑕疵。

**必读 C**：真实 DSH_HOME 由进程命令行定位；未改插件，备份在 `E:\_NAJIA_ARCHIVE`，无 DSH_HOME 内旧包残留。

**必读 D · 整改 6 条（逐条 cmd / out）**

1. `python -c "from d.gate.limits import check_intent; print(callable(check_intent))"` → `True`；行业门全局累计口径保持。
2. `python -c "import sqlite3;…pragma table_info(trades)"` → `['order_id_source']`，逐笔来源列在。
3. `python -c "json.load(human_rulings)…HR-40"` → `boss_words_len=22, applied=True`。
4. 同上 → `updated_at=2026-11-29T19:58:37+08:00`（晚于最近裁定写入，未再复发）。
5. `wc -l < state/loop/skip_log.csv` → **52**（本轮 ok 行已追加）。
6. `grep -c 'R21-01' decision_request_*.json` → `21:2 / 22:3`（历史重复出题仍在归档里；本轮未复发，但**未见销项记录**，下轮需正式复议，不许当已闭）。

**必读 E**：`execution_queue.json` `total_after_merge=3`（R3-04 / R15-07 / R15-02），无 blocker_pending / verify_first / executable，无可出队头部；队列未下降，是 underload 成因之一。R15-07 核验台沿用最小可判集、R15-02 缺交易日清单保持、R3-04 挂 L3 问题单。

**必读 F**：automation `status=ACTIVE`、`rrule=FREQ=HOURLY;INTERVAL=1`、prompt 一行指针（红线 17 合规），本轮真实触发；上一条心跳 2026-11-29T23:18:50 超 125 分钟，按第 0 步第 3 条判「上一轮疑似异常中断」并改 continue，未走 skip。未发现 `SCHEDULER_DEAD`。C 盘 **42.75 → 42.53 GB（−225 MB < 500 MB）**，不触发红线 11。

## 二、我替你做的决断（承接 r4，9 条，均 `fallback_used=false`）

| issue | 岔路口 | 我选了 | 为什么 | 错了怎么退 |
|---|---|---|---|---|
| R31-13 | 0 个正式包，升级门沿用旧的还是加硬门 | `add_dual_sha_hard_gate` | 12 个候选包全 draft、双 sha 0 个，宁可 B1 继续红也不放没自证的包上线 | 用 `_bak/r31r4` 覆盖 `b.batch`/`check.py` |
| R31-14 | 先建回测包还是先补消费方 | `defer_history_key_to_driver` | B4/B5 真红源于无正式包，不能凭空造；换号冲突转驱动裁定 | 撤回 g18_mapping 裁定 |
| R31-19 | 清历史文本还是定唯一队列键 | `rule_single_queue_key` | 统一取 B7 为出包自证唯一键，不动已归档文件 | 改回 g18_mapping 原值 |
| R31-20 | 周末无数据是否要造当日产物 | `keep_weekend_empty_state` | 11-29 是周日、当日成交 0，造数即造假 | 报告撤掉周末标注 |
| R31-01 | 代码已修但证据过期，沿用还是重开 | `refresh_evidence_keep_ruling` | 自检 45/45，代码与判据没变，只换快照并标时点 | 保留旧裁定不改文件 |
| R31-12 | 证据重跑不符一律判违规？ | `state_change_aware` | 执行后状态本就应变，一律判违规会误伤已执行裁定 | 改回一律判违规口径 |
| R30-05 | 滞后用自然日还是交易日 | `unify_trading_day` | health 实测 `lag_trading_days=0`，「落后 2 天」拿自然日冒充 | 恢复 overview presenter 原文案 |
| R30-01 | 是否补跑非交易日凑连续三天 | `wait_natural_consecutive` | 只有 11-27 有完整终态，skipped 不能冒充 ok | 改补跑方案需重裁 |
| R31-10 | dsh 死时是否改代码凑绿 | `keep_not_reached_wait_boss_restart` | 当时 3/7 且心跳过期是宿主死的结果 | 宿主重启后重跑七项复议 |

**复核复议**：choose/evidence_checked 形式合规 9/9，但 6 条 `out` 与实测不符（DR32-02/03/05/06/07/09，执行后状态变了、快照未更新）。据此单提 **R31-21..R31-26** 六条 still_open，未及正式立条，已写进 handoff。

## 三、复核、闸门与账

- `recheck_31.json`（覆盖旧快照）：20 items，**2 closed**（R31-09 条数收敛、R31-17 看板真接线 8/8）、**17 still_open**、**1 unverifiable**（R31-07 需人眼对拍，机器不可自证）；14 条必覆盖 id 集合全覆盖。
- `consecutive_open` 按 verdict 逐条 +1/删除；`R29-12` minor 达 2 轮 → 冻结（`frozen.json` 共 19），**未达连续 3 条，不熔断**。
- 闸门首跑红三项已修账：G03 五条前段已闭 id 移入 `bookkeeping_closed_previous_segments`；G05 九条裁定补 `request_id`→`decision_id`；G19 跑 `render_last_report.py` 重生成（mtime 差 0.0s）。报告内容判定仍🔴不可采信（1 项检查器完整性告警），不是闸门红。
- 覆盖矩阵 L1–L7 七行齐全（G16 PASS）。无 `defer_to_human`、无新增 Q。

## 四、需要你拍板的事

**B5（出包自证）主表红条连续多轮无人认领**，G18 只 WARN 不拦；另 6 条裁定证据时效待定口径。详见 `问题单-给老板.md` 与 `loop_state.round31_r5_handoff`。

## 五、下一轮第一动作

1. R31-21..R31-26 正式立 issue，定「快照时点」口径。
2. B5 单独立条并写 `accept_item`；正文不许出现红条编号（第 27/31 轮同型教训）。
3. `must_carry=['R30-01']` 原样带回；HR-20 交审核方复议 applied。
4. 队列无 executable 时用主表红条 + 新发现补量，别空转。

**本轮 C 盘可用空间：42.75 GB → 42.53 GB（变化 −225 MB）**。
