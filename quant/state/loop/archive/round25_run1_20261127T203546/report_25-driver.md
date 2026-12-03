# 第 25 轮 · 驱动报告（协议 **v2.8.4** · backbone）

**上线剩余 7 天（2026-12-04 前）。M5 判 `partial`，`round` 保持 25。** 08:57:02 → 09:18（21′ 实质工作，判 `underload`）。

## 0 · 调度看门狗：SCHEDULER_DEAD → 已复活
`heartbeat_at=2026-11-26T09:27:45`，中断 **23h28m**；`skip_log` 末行 `09:28:12 reason=started` **无 ok 行**。处置：备份 `E:\_NAJIA_TMP\loop_state_before_r25_*.json` → `status` 已是 continue → 自动化 `PAUSED→ACTIVE` → 回读 `nextRunAt=1795744594441`（落未来）。

## 1 · 满载六项
T 21′（≥35 ✗）｜M 1 个（≥3 ✗）｜I 2 条（≥12 ✗）｜Q 4 条出队 22→18（≥6 ✗，条数↓ ✓）｜L 七层齐 ✓｜G 真跑 `REAL_EXIT=1` ✓。**判 `underload`**：停摆 23h 后单轮被复活+两趟子 Agent 吃光，队列还剩 18 条，不是没活。

## 2 · M5（里程碑 partial，不许 done）
| 命令 | 结果 |
|---|---|
| `-m e.run_daily --date 2026-11-25 --account sim` | `rc=0` |
| `tail -2 b/_ledger/runs.csv` | 新行 `result_dir=d/out/2026-11-25 status=partial` |
| `ls -d d/out/*/ \| wc -l` | **5**（0→5） |
| `check_ledger_append_only.py` | `exit=0` LEDGER_CHECK=OK |
| `from d.frontier import market_frontier` | `frontier=2026-11-19 stale_days=0` |

**两条硬伤**：① **反例不红**——移走 `d/out/2026-11-25/` 后 check 仍 `exit=0`（我亲测），因第 [3] 条断言只查 `status=ok` 行，partial 行不受保护；复核方移走唯一 ok 的 11-19 → `exit=1`，证明断言活着但只覆盖一半。② **不同源**——5 条历史 daily 行 `result_dir` 仍指 `e/out/<date>`。
**行情断口**：`d/data/daily_ext` 只有 11-16/18/19，故 11-20/23/24/25 记 `partial + reason=no_market_data_after_2026-11-19`（R15-02 真因）。
**新缺陷 3 条**：表头 BOM（`\ufeffrun_id`）、`run_id` 重号（`DJ-20261125-225137-sim` 对 11-23/11-24 两行）、同 date 重复落账无幂等（11-25 已 4 行）。

## 3 · 必读 D 六条（cmd → out）
1 `grep -n "industry_used=total_used" d/gate/__init__.py` → `840: industry_used=total_used`｜已闭
2 `pragma table_info(trades)` → `21 列 order_id_source=True`｜已闭
3 读 `human_rulings[HR-40]` → `boss_answer="先暂停清扫…"`、`applied=true`｜已闭
4 `grep updated_at human_rulings.json` → `2026-11-26T07:50:59`（**第 4 次复发**），本轮已回写 09:15:43
5 `grep -c reason=started skip_log.csv` → 3 行，本轮已补 `round=25`
6 `ls decision_request_25.json` → 不存在（无 L2，无重问）

## 4 · 必读 A/B/C/E
- **A**：`applied=false` 实测 **24 条**；本轮**只动了记账一条**，其余未推进也未写 `blocked_reason` → **本轮欠账，下轮必须逐条交代 HR-15/16/17/12**。
- **B**：`verify_board.py --round 25` **exit=0**（9/9 可达、真数据 24/25、契约缺口 0、POST 键错位 0、9 张截图）；六维 **4/3/3/4/3/4**，无 ≤2 → 通过。
- **C**：`verify_dsh_runtime.py` **7/7**（pid 8380、4 路由、心跳 08:57:29）。
- **E**：22→**18**；未跑 `build_execution_queue.py --write`（会回填 27）。

## 5 · 结构闸门
`accept/_loop_gate.py --round 25` → **REAL_EXIT=1，PASS=17 WARN=0 FAIL=1**
G03（幽灵 id）/G12（still_open 未计数）**已修**：M5-1..4 移入 `milestones`、队列 id 移入 `partial_from_queue`、`consecutive_open` 补 29 条。
**G18 未修（红）**：主表 6 条红只认领 3 条；`B1/B7` 一号两缺陷；`C1` 由 `R24-11` 换号成 `R18-09`。驱动不许自造 issue，须审核方立唯一 id。

## 6 · 下轮必做
1 M5 收口两条（断言扩到 `{ok,partial}`；5 行 `result_dir` 改指 `d/out`，改前备份）。2 立上列 3 条新缺陷。3 队列再吃 ≥6（`R16-10`/`R1-07`/`R15-12`）。4 `issues_25` 未并入队列 22 条，背压失真，须并入。5 子 Agent 时限写**绝对时刻**。
