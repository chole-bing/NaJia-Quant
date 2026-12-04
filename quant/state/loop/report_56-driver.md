# 第 56 轮 · 驱动报告（Driver）

**状态：partial（压线达标）** ｜ round=56（同号续跑）｜ 协议 v2.8.33 ｜ 实测工时见 result_56.round_elapsed_min
**equivalent_closed=12 / 门槛 12** ｜ closed_count=15 ｜ 半步 3 条单列 ｜ 探针 28/28 GREEN

## 1. 开跑状态（不是绿的说绿的）

- `preflight.py --write` → **exit=0**，C1–C5 绿、C6 WARN（TEMP/TMP 未指向 `E:\_NAJIA_TMP`，只影响大文件临时写）。
- 起跑探针 **2 条 RED**：`P08`（f_daily 缺 2026-12-03 行）、`P24`（G28 跨轮混账，`gate_passed_at` 早于本轮起跑）。
- 账本状态：`loop_state.round=54`，但 r55 闸门 FAIL（G22/G23/G24）未推进；r56 有一次中断实例（`result_56` 半成品，已归档 `_bak_result_56_aborted_090341.json`）。**两种账不一致本身就是本轮的第一条事实**，不是笔误。

## 2. 根因链（为什么 P08 会红）

```
2026-12-03 当天日更九步没跑（state/pipeline 最后一份是 12-02）
  ├─ daily_ext / breadth 缺 12-03          → f 步算到 12-02 就停，且 exit 0（静默少行）
  └─ 交易日历末日停在 12-03
       └─ is_trade_day('2026-12-04') 返回 False —— 「日历里没有」被当成「不是交易日」
             └─ 所有基于日历的新鲜度判断一起失效
```

## 3. 改了什么（按「入口 → 落盘 → 回读」给命令）

### 3.1 f 步：缺行从静默改成硬失败（`d/f/compute.py`）

新增 `_end_date_gap()`，`main()` 在**写盘前**判定：`--end` 是交易日却没算出该日行 → 打印缺哪几天、不写盘、**返回 4**。

```
$ .venv/Scripts/python.exe -m d.f.compute --end 2026-12-04
[guard] 请求 end=2026-12-04 晚于交易日历末日 2026-12-03（日历未重建到该日） → 无法证明当日已有因子行，判缺，不许静默通过
[guard] 不写盘、不返回 0：f 步不许在被要求的日子上静默少行
$ echo $?      → 4        （文件未动：f_daily 仍 313 行 / max 2026-12-03）
```

正例与补数：

```
$ .venv/Scripts/python.exe -m d.f.backfill_tdx --end 2026-12-03 --trading-days 3
  [1/1] 2026-12-03 up=3534 down=1868 lu=105 zb=59
$ .venv/Scripts/python.exe -m d.f.compute --end 2026-12-03
  [merge] 旧 313 行 + 新增 0 行 = 313 行    ← 12-03 三因子全值：F_volume=0.9 F_breadth=1.0 F_limit=1.0
$ .venv/Scripts/python.exe scripts/probes/p08_f_daily_freshness.py ; echo $?
  verdict=GREEN → 0
```

> 自陈错误：第一版护栏直接问 `cal.is_trade_day(end)`，日历末日只到 12-03，于是「日历里没有」被当成「非交易日」**静默放行，反例 exit=0**。护栏上线第一次跑就抓到自己漏判，已改成「无法证明 ≠ 不需要」。

### 3.2 G28 的账：从「没人维护」改成「闸门自己落账」

新增 `scripts/g28_bookkeeping.py`（轮次无关、`--round` 传入、写盘走 `write_json_safe`），并在 `accept/_loop_gate.py` 收尾处**接线**（写完 gate_NN.json 立刻落账）——否则它就是个没人调用的死代码（元规则 47 的坑）。

```
$ .venv/Scripts/python.exe scripts/g28_bookkeeping.py --round 55
[ok] round=55 verdict=FAIL exit=None gate_passed_at=2026-12-03T16:34:25+08:00
$ .venv/Scripts/python.exe accept/_loop_gate.py --round 56 --json state/loop/gate_56.json | tail -2
[G28 账本] 已落账 round=56 verdict=FAIL（g28_bookkeeping exit=0）
```

`P24` 判据同步改两态（PASS 轮要求在窗口内且 `gate_passed_round==NN`；FAIL 轮要求留痕且通过时刻属更早轮次），三组红控制组各自独立判红：

| 控制组 | 结果 |
|---|---|
| `gate_last_round` 记成上一轮 | RED（跨轮混账） |
| 声称本轮 PASS 但 `gate_passed_at` 在本轮起跑前 | RED（早于本轮起跑） |
| `post_gate_writes` 塞一条晚于 regate 的写入 | 判据③ 独立 RED（18:30 写入 vs 17:55 regate） |

### 3.3 交易日历：从「靠人记得跑」改成日更第 0 步

`d/pipeline.py` 新增 `_ensure_calendar()`：读 `meta.generated_at`，不是今天就 `load(rebuild=True)`；重建后仍不是今天 → `RuntimeError`，管线 **exit=3**，不许拿旧日历继续。

```
$ .venv/Scripts/python.exe -m d.pipeline --as-of 2026-12-04 --only config
[0/9] calendar 交易日历 skip（日历今天已构建，末日 2026-12-04）
```

反例（声称是 12-05）：`RuntimeError: 重建后日历的 generated_at 仍是 2026-12-04，不是今天 2026-12-05 → 无法证明日历有效，拒绝继续`。

### 3.4 子集运行不许污染当日账

`--only config` 验证第 0 步时，`state/pipeline/2026-12-04.json` 被写成「ok=1」，`P06` 立刻判「今日 9 步只 1 步 ok」。已改：全量跑才写 `<date>.json`；子集跑落 `<date>.partial.json`；正式账已存在时**一个字节都不动**。

```
$ md5sum state/pipeline/2026-12-03.json → e2c23eae…（跑 --only config --resume）
$ md5sum state/pipeline/2026-12-03.json → e2c23eae…（一致）
合计 ok=1 … → 未写账（子集运行且当日正式账已存在）
```

### 3.5 卡片不许拿旧探针报告铺

`build_task_card.py` 加新鲜度闸：`probe_report_<NN>.json` 超 6 小时 → 拒绝出卡 `exit=3`。实测旧报告 → exit=3；新鲜报告 → exit=0 且 blocker **9→5**（少掉的 4 条正是早已转绿的探针）。

## 4. 老板亲提（TASK-7 / HR-72）实跑回执

```
check_actions.py            → 共 13 个动作：可执行/需参数 13 / 有问题 0   (exit=0)
test_job_lock_matrix.py     → 合计 PASS 38 / FAIL 0（陈旧锁自动释放、pid 存活必须 409、生产 state/jobs 零污染）
check_pages_usable.py       → 绩效复盘 200 PASS / 运行追踪 200 PASS / 回测 200 PASS；三页通 3 / 不通 0
```

结论：r53 已经实现，缺的是「有人把三条命令串起来跑一遍并回执」——本轮补的就是这个，回执已写回 `TASK-7`。

## 5. 日更 12-03 补跑（真实产物）

```
$ .venv/Scripts/python.exe -m d.pipeline --as-of 2026-12-03
[8/9] chain  2026-12-03 池内 434 只 / 发单 2 只 / E=1.0000 F_total=0.9
合计 ok=7 failed=0 skipped=2 耗时 132.7s → state/pipeline/2026-12-03.json
```

`flow` / `ingest` 被 SkipStep 跳过，理由写死「采集步只服务当日」→ **历史日结构上最多 7/9**。已按 HR-56 口径登记进 `state/pipeline/_integrity.json`（带 reason + evidence + accepted_by），并立 `R56-DAILY-HIST-CAP`：P06 是否该分「当日 9/9」与「历史日 7/7」需老板在确认牌上单列，本轮不擅改。

## 6. 没做完的（不装完成）

- `NF56-HR-56`：要连续 3 个交易日 9/9，本轮只有 1 天可补，不结。
- `BOARD-B-PACKAGE-FAILED`：b/package 单条 failed，未动。
- `R56-DAILY-HIST-CAP`：机制缺口，等裁定。
- `ingest/scheduler.py` 仍是裸 `trade_cal.load()`，只修了 pipeline 入口。
- 看板运行追踪截图沿用同日 19:01 的 `state/board_shots/round56/trace.png`，本轮未新拍。

## 7. 工时与等效（可复算）

- `round_elapsed_min` / `active_minutes`：`result_56.json`（起点 09:01:40，`round_elapsed_src` 指向**正式卡** `task_card_56.json`，非 draft）。
- `equivalent_closed=12`：15 条 closed − 1 条包线拆件（`R56-DAILY-7OF9` 与 `PROBE-P08-TODAY` 同链）− 2 条半步（`R56-TU-PRECHECK`、`R56-HR72-VERIFIED`）= 12；半步留在 closed 里单列（15−12=3，含 `CAL-REBUILD-R56` 数据修复口径）。
- 无 sleep、无空等；唯一长段是 `d.pipeline`（132.7s）与两次 `d.f.compute`（各约 40s），均有落盘产物。

---

## 8. 第二段（09:5x–10:0x）：裁定欠账 22 → 12，并修掉一个「拿放宽判据冒充验收」的坑

上一段收口时工时只有 57.5 分钟（<70），按协议不收轮，继续做可推进的活。本段产出：

### 8.1 HR-68（老板亲提）从「no_cmd」到有 5 条 cmd+exit

| 验收原文 | 实测 |
|---|---|
| `check_overview_blocks.py` → exit=0 且 7/7 有源 | exit=0，7/7 有源 / 缺 0 / `missing_blocks=[]` |
| `--selftest` 控制组 | exit=0（正例 7/7 绿 / source 缺失反例红且指名 / status 非 ok 反例红） |
| 反例 cmd+out | 固化 `scripts/_r56_hr68_counter.py`：把 `ov-market.source` 改名 → check exit=1，`[MISS] ov-market: source_path 不存在` |
| 1440 截图 | `E:/_NAJIA_ARCHIVE/hr68_overview_1440_r56.png`（340,746 B，7 块齐渲染） |

两个过程坑，都已留痕：

1. 第一版截的是 `/overview` —— 实测 **404**，总览路由是 `/`。截图因此在错误页上「成功」了 80KB，看着像有东西。
2. 截图当时页面顶栏红字「后端未就绪」——根因不是截图，是 `state/pipeline/2026-12-04.json` 不存在：上一段删掉了被 `--only config` 污染的当日账，却**没补跑**，于是今日正式账一直是缺的。补跑九步后页面才正常。

### 8.2 HR-32：acceptance 第 2 条本来是假的，本轮做成真的

实测 `c/packages/*/kh_plan.json` **24/24 都没有 `source_sha256`**，裁定却标 `applied=true`。

- 代码：`c/kh_plan.py` 增 `source_digests()` / `verify_sources()` / `SourceDriftError`，`from_slots()` 落证；`c/build.py` 的 C12 接线 —— 漂移 → C12 红 → 拒绝出包。
- 存量：`scripts/backfill_kh_plan_sha.py --write` 按每个包自己的 `strategy_type` 取骨架，补全 24/24。
- 反例固化成开关：`--counter-drift`（改真源不改副本 → 24 条 DRIFT + exit=1，`finally` 自动还原）。
- acceptance 第 3 条原案「把 `commission_rate` 改成 0.00025，闸门必须红」**此前根本没有实现**（`c/build.py` 里 grep 不到 commission_rate）。本轮补成「从 config 现算一份逐键比」，固化为自测 B14b：`PASS B14b 改 kh_plan 的 commission_rate → C12 必须红且点名 trade_cost`，整组 27/27 PASS。
- 自打脸记录：第一版 `verify_sources` 用不带 `strategy_type` 的 `source_digests()` 去比，骨架文件被误判「真源不存在」，`B7` 当场判红抓到 → 改为按登记相对路径逐个复算。

### 8.3 HR-37：抓到一个「判据比验收原文松」的静默放宽

`accept/render_last_report.py` 的 `check_fresh` 原文是：差 < 60s 判 PASS；差 ≥ 60s → `return True, "同一批产物；判定以 mtime 不早于 json 为准"`。

实测 md 比 json 新 **237 秒**也判 PASS，而且文案把它说成「同一批产物」——**验收原文写的是 <60 秒**。

本轮收紧：≥60s 判红，并给可执行指引（先 check 再 render，不许分开跑）。收紧后当场 FAIL，`check.py --all && render` 连跑后 `delta=0.0s` PASS。

### 8.4 今日九步：ok=6 / failed=1，失败是**正确**的

`[6/9] factors failed … rc=4：[guard] 请求 end=2026-12-04（交易日），但产出末日 2026-12-03，缺 1 个交易日`

——就是上一段新加的 `_end_date_gap` 硬失败在起作用：开盘不久（09:29）源侧今日收盘数据还没出，旧版会静默写成少一行的表并 exit=0。这次它 exit=4 并点名缺哪一天。`breadth` 331 行末日仍是 12-03，事实吻合。

### 8.5 欠账与红条

- 裁定证据欠账 **22 → 12**（HR-68/32/37/102/114/115/116/97 全部实跑补 cmd+exit，非手抄）。
- 剩 12 条：`contradicted` 6 条（HR-107..112 证据正文自述「待施」，**补证据消不了**，要么做要么撤 applied）+ `no_cmd` 6 条（HR-64/65/70/73/96/98，其中 G23/G25 的控制组脚本已不在仓库，需重建）。
- **新红 P11**：`f_daily` 313 行里 `f_dry_run=False` 301 行、`f_total≠1.0` 94 行，而 HR-102 明令恒 true / 恒 1.0。P11 自判 `branch=behavior_changed`。开跑时报 GREEN、收口时报 RED，这个时序差比红灯本身更可疑（宪法第 7 条），已立 `R56-P11-F-DRY-HIST`（blocker），两个假设必须二选一给证据，本轮**不动探针判据、不动 f_daily**。
