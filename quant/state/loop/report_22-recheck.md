# 第 22 轮复核（recheck · backbone）

复核对象：`evidence_22.json`（第一趟）+ `evidence_22b.json`（第二趟）。未读 `result_22.json` / `report_22-dev.md`。
所有结论只采信本机重跑输出。

## 逐条 verdict

| id | queue | verdict | 关键实测 |
|---|---|---|---|
| R1-15 | T5 | **closed** | `return _not_wired(` 计数 **0**；`state/jobs` 在位、`actions.txt` **13** 行；真服务 8892 + `accept_job_m4.py` → **RESULT: PASS**；13 POST http=200 且 job_id 非空、13 GET http=200 五字段「缺=无」、单飞锁 **409 JOB_RUNNING**、非法入参 **400×3**；`verify_board.py --round 22` **EXIT=0**，桩 **0**、契约缺口 **0**、POST 键错位 **0**、`job_system_built=true`、13 动作状态无 NOT_BUILT；`/api/meta/not_wired` count=0，横幅不再加载 |
| R21-01 | T2 | **closed** | 库实测 `(trace_backfill_unavailable=190, trades=235, order_trace=1342)`，与本轮基线 235/1342 一致；`e/out/trace_backfill_20261126.json` 的 227/37/190 与库一致；新成交强制校验三例：缺 order_id → `TraceContractError E_ORDER_CONTRACT_VIOLATION`、带 order_id → checked=1 通过、2026-11-19 历史 → checked=0 不追溯 |
| R18-03 | T2 | **closed** | `pragma table_info(order_trace)` = **23 列**，含 `order_id/valid_until/audit_id/reason_trace`；`reason_trace is null` = **0**；触发器 `trg_order_trace_required_ins/upd` 在位；临时副本插入 6 列行 → `IntegrityError E_ORDER_CONTRACT_VIOLATION` |

## 裁定合规（ruling_22 / DR22-01）

1. `choose="B"` **逐字等于** `decision_request_22.json` 的 `options[].key="B"` ✅
2. `evidence_checked` 非空（3 条）✅
3. 三条 cmd 全部重跑，输出相符：`227 / 37`（记 kept=227 with_src=37）✅、`dup_grp=52` ✅、`maxdate=2026-11-19 / place_rows=37` ✅
4. `executed=true`，`executed_at=2026-11-26T05:50:00+08:00`，系统时间 05:51:45 → **不晚于当前时刻** ✅

## 三个数字（§4.1）

- `source=stub`：**0**（25 个 GET 中 real 24 / empty 1，empty 为 `/api/overview` 当日无产物）
- 未接线按钮：**0**（`return _not_wired` 0 处；仅 `ui/server.py:277` 残留一行注释）
- 参数可溯源：**69 / 69**（source_locator 69、source_file 存在 69、desc 63）

## 新发现（new_findings_count=2，仅记录，未写 issues_23）

1. **b/package 默认参数必败**（major）：`ui/api/jobs.py:172-178` 在请求不带 `pkg` 时默认 `b/packages` 包根，`b.batch promote-official` 报「缺 package.json」→ 作业稳定 exit=3。13 动作里唯一长期失败项，接线成立但默认值错。
2. **operator 仍单值**（major，M3 尾巴）：`order_trace.operator` 只有 `manual`，DR22-01(B) 范围只覆盖历史标记与新成交 order_id，未覆盖「谁下的单」。

## 服务清理

8892 端口 pid 44428 已 `taskkill /F`，复测 LISTENING 计数 0，无僵尸进程。
