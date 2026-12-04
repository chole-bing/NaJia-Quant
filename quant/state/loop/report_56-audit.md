# 第 56 轮 · 审核报告（Audit）

> 审核方与开发方分离：本报告只判定「开发方本轮自称的东西能不能被命令复现」，不替开发方写代码。
> 判定口径：**只认退出码与可复跑输出**，不认叙述。报告里不出现「我认为」「应该是」。

## 0. 本轮前提（先说清楚，避免误读）

| 项 | 事实 |
|---|---|
| 轮次 | round=56（同号续跑：09:0x 那次实例在 result 半成品状态被中断，已归档 `_bak_result_56_aborted_090341.json`） |
| 协议 | v2.8.33（版本闸 grep 实测） |
| 开机自检 | `scripts/preflight.py --write` exit=0，C1–C5 全绿，C6 WARN（TEMP/TMP 未指向 `E:\_NAJIA_TMP`，只影响大文件临时写） |
| 起跑探针 | 28 条里 2 条 RED：P08（f_daily 缺 2026-12-03 行）、P24（G28 跨轮混账） |
| 收轮探针 | 28/28 GREEN（复跑见 `state/loop/probe_report_56.json`） |
| 关键背景 | 2026-12-03 当天**日更九步没跑**（`state/pipeline` 最后一份是 12-02），叠加交易日历末日停在 12-03，会同时造成「因子停在昨天」和「日历把今天判成非交易日」两种静默 |

## 1. 覆盖矩阵（L1–L7）

| 层 | 本轮查了什么 | 结论 | 证据（可复跑） |
|---|---|---|---|
| L1 数据源与采集 | 交易日历末日、12-03 行情可获取性、breadth 补数通道 | 日历落后 1 天已重建；akshare 通道 0 行（不可用），tdx 通道可用 | `p08` / `p28`；`fetch_daily_ext --check` 与实测 0 行报错 |
| L2 因子与流水线 | f 步「缺一行仍 exit 0」、日更九步补跑 | 缺行已改硬失败（exit=4）；12-03 补跑 ok=7/skipped=2 | `-m d.f.compute --end 2026-12-04` exit=4；`-m d.pipeline --as-of 2026-12-03` |
| L3 闸门与传导链 | chain 是否真出选股与发单 | 12-03 池内 434 只 / 发单 2 只 / E=1.0000 / F_total=0.9 | `state/pipeline/2026-12-03.json` |
| L4 账本与裁定 | result/recheck/issues 三本账一致性、G28 落账 | P04 绿；G28 从「没人落账」改为闸门自己落账 | `p04`、`g28_bookkeeping --check` |
| L5 探针体系 | 28 条探针红绿迁移、P24 判据是否假红 | P08/P24 由红转绿；P24 判据在 FAIL 轮结构性必红已修 | `run_probes.py`、`p24` 三组红控制组 |
| L6 调度与运维 | 日历重建有没有人负责、子集运行会不会污染当日账 | 两条都补了硬约束（第 0 步重建 / 子集不写正式账） | `d/pipeline.py` 的 `[0/9] calendar` 行；md5 前后一致 |
| L7 看板与客户可见面 | 三页最小路径、13 动作可点性、8877 可用性 | 三页 3/3 通；13 动作 13/13；8877 LISTENING | `check_pages_usable.py`、`check_actions.py`、`netstat` |

## 2. 逐条复核（对 result_56.closed 的 14 条）

- **PROBE-P08-TODAY / R56-DAILY-7OF9（同一条链）**：判定 closed。复核方式不是读代码，而是**反向打一枪**：`--end 2026-12-04` 必须 exit≠0 且文件不变。实测 exit=4、`f_daily` max 仍 12-03。这一枪是开发方自己写的护栏第一次跑就漏判（把「日历里没有」当「非交易日」），改后重打才成立——**漏判本身也记在案**。
- **PROBE-P24-G28**：判定 closed，但**改判据需要留痕**。原判据在「本轮闸门 FAIL」时必然假红（FAIL 轮不存在本轮通过时刻）。改后两态：PASS 轮要求在窗口内且 `gate_passed_round==NN`；FAIL 轮要求留痕且通过时刻属更早轮次。三组红控制组各自独立判红（记上一轮 / 声称 PASS 但时刻早 / 写入晚于 regate），复跑见 issues 的 note。
- **CAL-REBUILD-R56**：判定 closed。两跳：先 12-01→12-03，随即发现仍落后今天，再建到 12-04（3623 行，source=baostock）。
- **PROBE-P28-CLOSED-LOOP**：判定 closed。第 0 步 `_ensure_calendar()` 接线；正例 skip、反例 exit=3。
- **R56-PARTIAL-LEDGER**：判定 closed。子集运行不写当日正式账，md5 前后一致；测试残片已归档并点名。
- **R56-MUSTCARRY-STALE**：判定 closed。探针报告 8 小时旧 → 出卡 exit=3；新鲜 → exit=0 且 blocker 9→5。
- **PT-运行追踪最小闭环**：判定 closed。`check_run_trace` exit=0，7 个 trace 里 3 个 `verdict=red` 反例，截图 `state/board_shots/round56/trace.png`（该图为同日 19:01 本轮的产物，非本轮新拍——已在 result.not_reached 里点名）。
- **NF87-HR-87**：判定 closed。G27 控制组 8/8，第⑧组回放 r41 原案「HR-65..77 applied=false 顺延(本轮入卡8+顺延7)」被点名判红。
- **NF89-HR-89**：判定 closed。`backfill_equiv_42_43.py --check` exit=0，r42=10 / r43=6 与 HR-89 基线一致，幂等复算一致。
- **PROBE28-CAL-VS-OUT / LEDGER-P04-PROBE-SCHEMA / BOARD-SVC-8877-R56**：由 09:0x 那次中断实例完成，本轮复核命令通过后计入。
- **R56-HR72-VERIFIED / R56-TU-PRECHECK**：**半步**，不算等效交付。前者只验证未写新代码，后者只证「可以建网格」没真建。

## 3. 驳回与保留

- **不认「日更九步已完成」这个整体说法**：12-03 只能 7/9。`flow`/`ingest` 的 SkipStep 写死「采集步只服务当日」，历史日结构上永远补不满。已立 `R56-DAILY-HIST-CAP`，P06 判据是否要分「当日/历史日」需老板在确认牌上单列（HR-56 明文），本轮不动。
- **不认「日历维护已解决」**：只补了当前值 + 管线第 0 步，`ingest/scheduler.py` 仍是裸 `load()`。
- **NF56-HR-56 不结**：要连续 3 个交易日 9/9，本轮只有 1 天可补。

## 4. 对开发方自陈错误的记录

1. 护栏第一版把「日历未覆盖」当「非交易日」→ 反例 exit=0，护栏形同虚设。已改并留痕。
2. 为验证接线跑了一次 `--only config`，把当天正式账写成「ok=1」，P06 当场转红。残片已归档删除，并顺手把这根因固化成代码约束（子集运行不写正式账）。
3. `result.audit_mirrors` 一度塞进两条只由中断实例完成、无前轮史证的条目，被 G11 抓住后清空，改在 corrections 里留档。

## 5. 结论

**判定：部分交付（partial）。** 探针全绿、账本自洽、五条 blocker 里三条结案（PT/TU/NF87），两条（NF89/NF56）一条结案一条不结。
`equivalent_closed=12`（门槛 12，压线）、`closed_count=14`、半步 3 条单列。
本轮真正的价值不在条数，而在把三个「账面看不出来」的静默点变成了会红的判据：f 步缺行、闸门失败不落账、子集运行污染当日账。

---

## 第 56 轮第二段复核（驱动自查，未独立重跑的部分已标出）

| 层 | 覆盖 | 判定 | 依据 |
|---|---|---|---|
| L1 产物真实性 | 5 项 | 通过 | `accept/check.py --all` exit=0（42/42，改动 `c/build.py`、`c/kh_plan.py`、`accept/render_last_report.py` **之后**重跑） |
| L2 端到端接线 | 4 项 | 通过 | `backfill_kh_plan_sha.py --check` 24/24（存量包逐个复算）；C12 对 24 个真实包全通过；`_r56_hm68_counter` 反例判红 |
| L3 反例有效性 | 6 项 | 通过 | kh_plan 真源漂移反例（24 条 DRIFT）/ commission_rate 篡改（B14b）/ overview 源改名（exit=1）/ G24 六场景 / render mtime ≥60s 当场 FAIL |
| L4 判据与验收一致 | 3 项 | **发现 1 处不一致并已修** | `render_last_report.check_fresh` 原把「md 不早于 json」当 PASS，与 HR-37「<60 秒」不符 → 收紧 |
| L5 账本自洽 | 4 项 | 通过 | issues 34 / recheck 34 / result 同集合；`update_consecutive_open --write` 17 条回读一致 |
| L6 门禁诚实 | 3 项 | **FAIL 保留** | G24 工时未达 70；P06 / P11 两条真红未消，如实进 issues |
| L7 交接可用 | 3 项 | 通过 | 三个反例全部固化成 `--counter-drift` / `--selftest` / 独立脚本，不靠「当轮一次性脚本」 |

### 本段发现的「假绿」两处（都是自己抓自己）

1. **HR-32 acceptance 第 2 条从未成立**：`c/packages/*/kh_plan.json` 24/24 无 `source_sha256`，裁定却 `applied=true`。
2. **HR-37 判据被静默放宽**：差 237 秒也判 PASS，文案还写「同一批产物」。

### 没做/没定的（如实列出）

- **P11 语义未定**：`f_dry_run` 列到底是「当日是否 dry 期」还是「当日 F 是否被压下」，两种语义下判据相反。本轮查清分布（dry 仅最前 12 天 2025-08-19→09-03，之后 301 天实盘），但**没定语义、没改数据、没改探针**。
- **12 条裁定证据欠账**：`contradicted` 6 条（HR-107..112 自述「待施」，补证据无效）+ `no_cmd` 6 条（其中 G23/G25 控制组脚本已不在仓库，需重建）。
- **ui/api 两处裸 `trade_cal.load()`** 未改（只读展示，改会动首屏口径）。
