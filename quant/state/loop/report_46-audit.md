# 第 46 轮复核报告（driver-mechanical-r46）

> 版本：**v2.8.24**（`_AGENT-LOOP/03-自动化任务提示词.md` 第 1 行；prompt 指针写的 v2.8.15 已过期，按文件自身规定「读更高版本不报人」执行）

## ① 复核范围与方法

- 立场：编排方机械复核（**无独立第三方审核 Agent**，权威性低于 auditor，如实标注）。
- 证据：`recheck_46.json` 每条 `evidence[]` 带 cmd + exit + 原样输出；`probe_report_46.json`。
- 纪律：只认 exit code；未跑的不写 closed；探针 RED 一律保留原色。

## ② 首段必读：preflight + 探针 + 五行 + 里程碑

| 项 | 命令 | 实际输出 |
|---|---|---|
| 开机自检 | `scripts/preflight.py --write` | **exit=0**；C1 OK(cwd→root) / C2 OK(9/9) / C3 OK(v2.8.24≥v2.8.24) / C4 OK(trades=235) / C5 OK(指纹无漂移无洗白) / C6 **WARN**(TEMP 未指向 _NAJIA_TMP) |
| 探针 | `scripts/run_probes.py --round 46 --write` | **exit=1**；15 条 = RED **1**(P11) / BLOCKED 0 / GREEN 14 |
| 出题 | `scripts/build_task_card.py --round 46 --write` | exit=0；草稿 45 → 正式卡 **51** |
| 五行 | card_total **51** / from_backlog **0** / from_packages **12** / distinct_pkg_sha **12** / functional_closures **4** | — |

**探针全表**：P01 G｜P02 G｜P03 G（16 包=已开发 2 套 test_scaffold，可交付生产 0）｜P04 G｜P05 G｜P06 **G（本轮由 RED 转绿）**｜P07 G｜P08 **G（本轮转绿）**｜P09 G｜P10 G｜**P11 RED**｜P12 G｜P13 G｜P14 G｜P15 **G（本轮转绿）**。

**里程碑（元规则 37：只认命令 + exit code）**

| 里程碑 | 验收命令 | 期望 | 实际 exit | 结论 |
|---|---|---|---|---|
| M-A 账本自洽 | `scripts/check_lost_issues.py` | 0 | **0** | 达成 |
| M-B 参数血缘最小闭环 | `scripts/check_run_trace.py` | 0 | **0** | 达成 |
| M-C 出包线真实化 | `distinct_pkg_sha` 计算 | >1 | **12** | 达成 |
| M-D 客户看板可交付 | `scripts/verify_board.py --round 46` | 0 | **0**（8/8 接线、9/9 截图） | 达成；**六维评分未做**（审核方主观项） |
| 闸门 | `accept/_loop_gate.py --round 46` | 0 | **0**（PASS 22/0/0） | 达成 |

## ③ L1–L7 七层覆盖矩阵

| 层 | 内容 | 本轮事实 | 触达 |
|---|---|---|---|
| L1 | 事实层（真源/文件现场） | daily_ext 12/12 交易日齐全；f_daily 311 行至 12-01（F_volume 311/311 有值）；breadth 末行 12-01；e.db sim 末成交 2026-11-16 | 触达 |
| L2 | 声明层（json/yaml/报告） | 账本原写「等 15:30 盘后数据」→ 实为 baostock 10002007 通道故障；看板「今日盈亏」标签挂了 15 天前的数 | 触达 |
| L3 | 探针层（事实 vs 声明对撞） | 15 条，RED 1（P11 如实）；P06/P08/P15 同轮两连跑由 RED 转 GREEN | 触达 |
| L4 | 出题层 | `build_task_card` exit=0 草稿 45 → 正式卡 51（must_carry 5 条原样带回） | 触达 |
| L5 | 开发层 | 闭环 9 条 / 4 个功能批：DATA-REFILL、NINE-STEP、BOARD-WIRING、PNL-LABEL | 触达 |
| L6 | 复核层 | 三问全带命令输出；HR-43 销账 46/46，空判定 0 | 触达 |
| L7 | 闸门层 | `_loop_gate.py --round 46` → PASS 22/0/0 exit=0（本文件是 G16 输入） | 触达 |

## ④ 本轮四个功能批（每批：可调用 + 契约 + 反例 + 可复现命令）

1. **DATA-REFILL**：新增 `scripts/refill_daily_ext.py`，补 11-17 / 11-23 / 11-24 / 11-25 / 12-01 五天日包（52,695–52,855 行），三道护栏（非交易日不发请求 / 薄包拒写 / 缺指数拒写），复跑幂等（第二次 ok=0 skip=12）。随后 `d.f.compute --end 2026-12-01` 把 f_daily **300 行(至 11-16) → 311 行(至 12-01)**。**INCIDENT-F-DAILY 至此收尾。**
   反例：`--date 2026-12-06` → `[FAIL] 不是交易日…不发请求、不写盘` exit=1。
2. **NINE-STEP**：`d.pipeline --as-of 2026-12-01` **9/9 全 ok**，chain 池 435 只发单 2 只，accept D 组 6 条 PASS——事故后第一次真跑完。
3. **BOARD-WIRING**：`/api/probes/latest` 补真适配器（此前只在 ROUTES 带 fn、未进 ADAPTERS，source 一路被判 stub）→ 端点零 stub **55/56 → 56/56**，verify_board 动作接线 **7/8 → 8/8**。反例：报告缺失必须 `ok=false / NO_PROBE_REPORT`，实测未假绿。
4. **PNL-LABEL**：总览「今日盈亏 −28.00」实为 **11-16 相对 11-12** 的净值差（滞后 15 天）。滞后 >0 时标题改「最近交易日盈亏（sim·2026-11-16）」；反例 stale=0 时仍为「今日盈亏」。

## ⑤ 三问（每问带当场命令输出）

**Q1 今天交付客户，客户第一句会骂什么？** ——「你这盈亏是 15 天前的数吧」。
`e.db` sim 69 笔成交，最后一笔 **2026-11-16**，之后 15 天零成交；卡片大字 −28.00 是 11-16 vs 11-12 的差。本轮改了标题随滞后改名，但**账户 15 天不交易**本身没修——那是 dry 期策略不出手的后果（P11）。

**Q2 对外展示的哪个数字最可能是假的？** ——「今日盈亏 −28.00」。
回溯：`overview_today._fill_pnl` → perf 复算 eq(11-16)=107,700.80、eq(11-12)=107,728.80，差 **−28.00**，与卡片一致——**数是真的，标签是假的**。已修标签，`disp` 不变。

**Q3 哪条「已修」最可能是没修的？** —— P15「F 步通道故障已定位」。
上轮只写归因、f_daily 仍停 11-16 → 等于没修。本轮重跑 `run_probes.py`：P15 转 GREEN、末行 2026-12-01，才算真修。另一条自查：`FIX-PROBE-P14`（看板盈亏与真账一致）本轮只改标签未改估值口径，如实留 open。

## ⑥ 本轮事故：同一 round 46 被两路并发写入（必须点名）

时间线（全部文件 mtime 实测）：

| 时刻 | 事实 |
|---|---|
| 17:07–17:20 | `d/f/compute.py` 出现「R46 加的写盘校验」改动；`state/loop/_bak_f_daily_r46_pre.parquet`(17:20:19) 与 `_bak_f_daily_r45_truncated24.parquet`(17:07:39) |
| 17:16:02 | **本轮（我）**起跑：preflight exit=0 |
| 17:32:06 | 出现 `scripts/build_r46_ledgers.py`（**非本进程所写**） |
| 17:32 | 出现 `state/loop/report_46-audit.md`，其中写「正式卡 59 / 闭环 11」——与本轮真实账本（卡 51 / 闭环 9）**口径不一致** |
| 17:34 | 本进程写 `scripts/build_ledger_46.py` 并接管四本账 |

**处置**：不删异路产物（历史留档），已把异路报告原样存到 `_bak/r46/report_46-audit.foreign-1732.md`；本轮账本（`task_card_46` / `recheck_46` / `issues_46` / `result_46` / 本报告）为唯一权威。已立账 **CONCURRENT-WRITER-46**（blocker，open）。
**风险（未解决）**：两路同时写 `issues_46.json` / `result_46.json` 会互相覆盖，账本随时可能被后写者抹掉；根因疑似平台对同一 round 重复触发。**这一条不修，后面每轮的账都不可信。**

## ⑦ 未做 / 下一轮

1. **PROBE-P11**（唯一 RED）：dry 已 311 交易日、超期 251 > 180 判据，**是否关 dry 属老板拍板（HR-65）**，未拍板不自行生效。
2. **HR-44 TU**：`distinct_pkg_sha=12` 但 12 包是同一份配置复制 12 份 → 标 **TU_BLOCKED**，不出调优结论。
3. must_carry 原样带回：`MC-C3-LEAK` / `MC-P11-OBS` / `MC-PKG-POOL` / `BOARD-STALE-FAILREG`。
4. PKG-SHA1..12 本轮 0 推进（12 个包），下轮按批任务做。
5. `CONCURRENT-WRITER-46`：定位重复触发源，并补一条能判红的探针。
