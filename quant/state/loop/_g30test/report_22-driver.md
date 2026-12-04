> 协议 v2.8.1 · 第 22 轮 · 驱动报告（backbone · M4）· 2026-11-26 05:33–05:54
> ⚠ **红线 11 标红**：C 盘可用 36.76 → 25.23 GB（−11.53 GB）。元凶已定位 = `C:\pagefile.sys` 29.22 GB、mtime **05:50**（本轮期间被系统改写），**不是本循环写的**（`%LOCALAPPDATA%\Temp` 0.91 GB、`E:\_NAJIA_TMP` 0.07 GB，合计 <1 GB）。仍余 25.23 GB 远高于 5 GB 下限，**本轮不停机**，未做任何清理动作。

## 1. 结论（round 22 → 23）

| 项 | 结果 |
|---|---|
| 里程碑 M4（看板 13 动作 HTTP 入口） | **PASS**，`backbone.next = M5` |
| 结构闸门 `_loop_gate.py --round 22` | **exit=0 · PASS=17 WARN=0 FAIL=0**（状态回写前后各跑一次，均 0） |
| 复核 `recheck_22` | 3/3 **closed**（R1-15 / R21-01 / R18-03） |
| 裁定 `DR22-01` | **choose=B**，`executed=true`（05:50:00） |
| `must_carry` | R1-15 → `must_carry_history`，当前 **空** |
| `last_round_verdict` | **PASS** |

**M4 验收（我自己跑，不采信开发方自述）**：起 `ui/server.py --port 8891` → `scripts/accept_job_m4.py --port 8891` → `RESULT: PASS`，exit=0。13/13 POST `http=200` 且有 `job_id`；13/13 GET 五字段齐全（`status/started_at/finished_at/exit_code/log_tail`，`缺=无`）；同 action 二次 POST → **409 JOB_RUNNING**；非法 action/未来日期/非法日期 → **400**。`grep -c "return _not_wired(" ui/api/adapt_actions.py` = **0**；`state/jobs/actions.txt` = **13** 行。复核方独立用 8892 端口复跑，同样 PASS。

## 2. 七层覆盖矩阵（本轮回填自审核报告 + 复核）

| 层 | 结论 | 关键数 |
|---|---|---|
| L1 参数真源 | 触达，无新增 | 参数可溯源 69/69 = 100%；stub 接口 0 |
| L2 数据与账本 | 触达 | T2 两条本轮全闭（R21-01 / R18-03） |
| L3 撮合与风控 | 触达，未改 | M2 的门保持，本轮零改动 |
| L4 契约与审计 | 触达 | `order_trace` 23 列、`reason_trace` 空值 0 |
| L5 日更链 | 触达（只读） | 账本最后一条 11-25，trades 最新 11-19 → 交 M5 |
| L6 dsh 运行时 | 触达 | `verify_dsh_runtime.py` **7/7 exit=0** |
| L7 看板 | 触达，本轮主战场 | 9/9 页可达、未接线按钮 **13 → 0**、`job_system_built=true` |

## 3. 我替你做的决断（1 条）

- `R21-01` / 岔路口：190 笔查不到决策行的历史成交，是**硬补映射**（A）还是**冻结并只约束新成交**（B）。
- 我选 **B**。理由（实测）：227 笔里 **52 组** `(日期,代码,方向)` 是同键多条，A 的匹配规则对这 52 组无法唯一归属 —— 补上去等于**把错账写进审计链**，以后追责追错人。且与上轮 `DR21-01=A`「只标记不补建」同向。
- 错了怎么退：删 `source='backfill_2026-11-26'` 的标记、恢复 order_id 校验为警告；`e/e.db` 已备份 `E:\_NAJIA_ARCHIVE\e_before_R21-01_B.db`（1,167,360 B）。
- `fallback_used`：**0 条**（没有"没细看就按默认选"的）。

## 4. 本轮交付（下一轮不要重做）

- 新增 `ui/api/jobs.py`（13 action 白名单、单飞锁、900/120s 超时、`state/jobs/` 落盘）、`scripts/ui_job_actions.py`、`scripts/accept_job_m4.py`、`scripts/backfill_trace_unavailable.py`。
- 改 `ui/server.py`（`POST /api/job/<action>` / `GET /api/job/<id>`、409/400 透传）、`ui/api/adapt_actions.py`（13 个 `post_*` 全改真提交）、`ui/static/nav_common.js`（轮询 + 删横幅）、`e/order_contract.py` + `e/run_daily.py`（新成交强制 order_id，复用 `TraceContractError`）。
- 数据侧：`e/e.db` 新增旁表 `trace_backfill_unavailable`，标记 **190** 条；`e/out/trace_backfill_20261126.json`（kept 227 / 可追 37 / 不可回填 190）。执行前后 `trades=235`、`order_trace=1342` 未变。

## 5. 不信任清单 / 待办

1. **`R22-B01`**：清单 M4 的验收命令 `grep NOT_BUILT | wc -l = 0` **不可满足**（`.venv` 内 `NOT_BUILT_IN` 2 处 + `verify_board.py:319` 自身含该词），本轮已改用行为判据，请人决定是否改清单原文。
2. **`task_card_22.created_at` 原写 05:58:00（未来时间戳）**，已按文件真实 mtime 改 05:38:08 并留 `_ts_fix` 字段；`G13` 未拦是因为它只查 `loop_state`，**子 Agent 产物仍无闸门覆盖**。
3. 复核方新发现 2 条（未进 issues，按 backbone 规则挂 backlog）：`ui/api/jobs.py:172-178` 的 `b/package` 默认 pkg 指向包根 → 稳定 `exit=3`；`order_trace.operator` 仍只有 `manual`。
4. `b/package` 真实 `exit=3`（`b/packages` 缺 package.json）——**B 线数据缺口，不是 M4 的接线问题**，别在 M5 里当成新 bug 重报。
5. `HR-18` 本轮已 `applied=true`（未闭环 25 → **24**）；其余 23 条仍挂 backlog，进度表写进 `issues_22.json.human_rulings_progress`。
