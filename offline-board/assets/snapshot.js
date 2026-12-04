/* 自动生成：tools/build.py —— 不要手改。
   快照时间：2026-12-04 11:53:25
   接口数：9；键为 path（不含 query）。
   值是服务端原始信封 {ok, endpoint, data, ...}，api() 会解包成 .data。 */
window.__NJ_SNAP__ = {
"/api/a/tasks": {
"data": {
"_adapter": "ledger.duckdb:trials",
"as_of": "2026-12-04 11:53:25",
"budget": {
"left": null,
"total": null,
"used": 104
},
"budget_disp": null,
"note": "任务 = 账本里的 run；used_backtests 不含 dryrun；预算总额无真实字段，显示「暂无」",
"tasks": [
{
"actions": [
{
"action": "a/run",
"blocked_reason": null,
"lock_path": "state\\jobs\\.lock.a-run",
"state": "free"
},
{
"action": "a/stop",
"blocked_reason": null,
"lock_path": "state\\jobs\\.lock.a-stop",
"state": "free"
}
],
"bar": null,
"blocked_reason": null,
"budget_disp": null,
"clickable": true,
"created_at": "2026-11-25 04:59:04",
"id": "R10G8-20261125T045904",
"locked_at": null,
"name": "R10G8-20261125T045904",
"note": "账本 trials 2 条；无 rounds 结论产物（n_passed_all 未知，按 draft 呈现）",
"progress": {
"budget": null,
"round": 1,
"total": null,
"used_backtests": 2
},
"role": null,
"round_disp": "1",
"status": "draft",
"status_badge": "draft",
"status_label": "草稿",
"strategy_type": null,
"strategy_type_label": null,
"total_disp": null,
"used_backtests_disp": "2"
},
{
"actions": [
{
"action": "a/run",
"blocked_reason": null,
"lock_path": "state\\jobs\\.lock.a-run",
"state": "free"
},
{
"action": "a/stop",
"blocked_reason": null,
"lock_path": "state\\jobs\\.lock.a-stop",
"state": "free"
}
],
"bar": null,
"blocked_reason": null,
"budget_disp": null,
"clickable": true,
"created_at": "2026-11-16 18:05:51",
"id": "RUN-001",
"locked_at": "2026-11-18 00:25:34",
"name": "RUN-001",
"note": "账本 trials 98 条；0 条通过全部闸门；A6 锁参核验 未通过",
"progress": {
"budget": null,
"round": 6,
"total": null,
"used_backtests": 98
},
"role": null,
"round_disp": "6",
"status": "draft",
"status_badge": "draft",
"status_label": "草稿",
"strategy_type": null,
"strategy_type_label": null,
"total_disp": null,
"used_backtests_disp": "98"
},
{
"actions": [
{
"action": "a/run",
"blocked_reason": null,
"lock_path": "state\\jobs\\.lock.a-run",
"state": "free"
},
{
"action": "a/stop",
"blocked_reason": null,
"lock_path": "state\\jobs\\.lock.a-stop",
"state": "free"
}
],
"bar": null,
"blocked_reason": null,
"budget_disp": null,
"clickable": true,
"created_at": "2026-11-19 16:35:50",
"id": "RUN-002",
"locked_at": "2026-11-19 16:35:36",
"name": "RUN-002 · 正式统计",
"note": "账本 trials 4 条；其中 dryrun 2 条（不入正式统计）；无 rounds 结论产物（n_passed_all 未知，按 draft 呈现）；A6 锁参核验 通过",
"progress": {
"budget": null,
"round": 6,
"total": null,
"used_backtests": 2
},
"role": "formal",
"round_disp": "6",
"status": "draft",
"status_badge": "draft",
"status_label": "草稿",
"strategy_type": null,
"strategy_type_label": null,
"total_disp": null,
"used_backtests_disp": "2"
},
{
"actions": [
{
"action": "a/run",
"blocked_reason": null,
"lock_path": "state\\jobs\\.lock.a-run",
"state": "free"
},
{
"action": "a/stop",
"blocked_reason": null,
"lock_path": "state\\jobs\\.lock.a-stop",
"state": "free"
}
],
"bar": null,
"blocked_reason": null,
"budget_disp": null,
"clickable": true,
"created_at": "2026-11-19 16:43:20",
"id": "RUN-003",
"locked_at": "2026-11-19 16:42:45",
"name": "RUN-003 · 复现校验",
"note": "账本 trials 2 条；无 rounds 结论产物（n_passed_all 未知，按 draft 呈现）；A6 锁参核验 通过",
"progress": {
"budget": null,
"round": 6,
"total": null,
"used_backtests": 2
},
"role": "repro-verification",
"round_disp": "6",
"status": "draft",
"status_badge": "draft",
"status_label": "草稿",
"strategy_type": null,
"strategy_type_label": null,
"total_disp": null,
"used_backtests_disp": "2"
},
{
"actions": [
{
"action": "a/run",
"blocked_reason": null,
"lock_path": "state\\jobs\\.lock.a-run",
"state": "free"
},
{
"action": "a/stop",
"blocked_reason": null,
"lock_path": "state\\jobs\\.lock.a-stop",
"state": "free"
}
],
"bar": null,
"blocked_reason": null,
"budget_disp": null,
"clickable": true,
"created_at": null,
"id": "G8PROBE-20261125T005854",
"locked_at": null,
"name": "G8PROBE-20261125T005854",
"note": "账本 trials 0 条；无 rounds 结论产物（n_passed_all 未知，按 draft 呈现）",
"progress": {
"budget": null,
"round": null,
"total": null,
"used_backtests": 0
},
"role": null,
"round_disp": null,
"status": "draft",
"status_badge": "draft",
"status_label": "草稿",
"strategy_type": null,
"strategy_type_label": null,
"total_disp": null,
"used_backtests_disp": "0"
}
]
},
"endpoint": "a/tasks",
"job_id": null,
"job_started_at": null,
"method": "GET",
"ok": true,
"source": "real",
"ts": "2026-12-04 11:53:25"
},
"/api/job": {
"actions": [
"a/task",
"a/run",
"a/stop",
"a/finalize",
"b/parse",
"b/translate",
"b/verify",
"b/package",
"c/mode",
"c/answer",
"c/draft",
"c/finalize",
"d/liquidate"
],
"jobs": [
{
"action": "a/run",
"argv": [
"E:\\Deepseek Harness Project\\纳佳量化工作台\\quant\\.venv\\Scripts\\python.exe",
"-m",
"d.pipeline",
"--as-of",
"2026-12-01"
],
"created_at": "2026-12-01T07:55:03",
"date": "2026-12-01",
"error_summary": "breadth  ok            22.7s     328  \nfactors  ok            39.0s     300  \nconfig   ok             0.0s      54  \nchain    failed         5.2s       -  RuntimeError: 盘后包 20261201 不可用：status=404\naccept   skipped        0.0s       -  依赖未完成：chain\n------------------------------------------------------------------------------\n合计 ok=7 failed=1 skipped=1  耗时 113.7s  → state\\pipeline\\2026-12-01.json\n[job] status=failed exit_code=1 finished_at=2026-12-01T07:56:57",
"exclusive": true,
"exit_code": 1,
"finished_at": "2026-12-01T07:56:57",
"job_id": "a-run-20261201-075503-d037",
"label": "跑 A 线九步（真实执行）",
"log_path": "state\\jobs\\a-run-20261201-075503-d037.log",
"pid": 23960,
"requested_by": "ui/api/job",
"started_at": "2026-12-01T07:55:03",
"status": "failed",
"timeout": 900
},
{
"action": "a/run",
"exit_code": -1,
"finished_at": "2026-12-01T07:56:25",
"job_id": "a-run-20261201-075625-7a28",
"label": "跑 A 线九步（真实执行）",
"params": {},
"payload_keys": [
"task_id"
],
"requested_by": "ui/post-adapter",
"result": "a/run 已有作业在跑：a-run-20261201-075503-d037",
"started_at": "2026-12-01T07:56:25",
"status": "rejected"
},
{
"action": "a/run",
"exit_code": -1,
"finished_at": "2026-12-01T07:56:01",
"job_id": "a-run-20261201-075601-9a48",
"label": "跑 A 线九步（真实执行）",
"params": {},
"payload_keys": [
"task_id"
],
"requested_by": "ui/post-adapter",
"result": "a/run 已有作业在跑：a-run-20261201-075503-d037",
"started_at": "2026-12-01T07:56:01",
"status": "rejected"
},
{
"action": "a/run",
"exit_code": 0,
"finished_at": "2026-12-01T07:55:03",
"job_id": "a-run-20261201-075503-5972",
"label": "跑 A 线九步（真实执行）",
"params": {},
"payload_keys": [
"task_id"
],
"requested_by": "ui/post-adapter",
"result": "a/run 已提交：job_id=a-run-20261201-075503-d037（GET /api/job/<id> 查状态）",
"started_at": "2026-12-01T07:55:03",
"status": "success"
},
{
"action": "a/stop",
"exit_code": 0,
"finished_at": "2026-12-01T07:55:02",
"job_id": "a-stop-20261201-075502-b311",
"label": "停止正在跑的 a/run",
"params": {},
"payload_keys": [],
"requested_by": "ui/post-adapter",
"result": "a/stop 已提交：job_id=a-stop-20261201-075502-6b83（GET /api/job/<id> 查状态）",
"started_at": "2026-12-01T07:55:02",
"status": "success"
},
{
"action": "a/stop",
"argv": [
"builtin:a/stop"
],
"created_at": "2026-12-01T07:55:02",
"date": "2026-12-01",
"exclusive": false,
"exit_code": 0,
"finished_at": "2026-12-01T07:55:02",
"job_id": "a-stop-20261201-075502-6b83",
"label": "停止正在跑的 a/run",
"log_path": "state\\jobs\\a-stop-20261201-075502-6b83.log",
"pid": null,
"requested_by": "ui/api/job",
"started_at": "2026-12-01T07:55:02",
"status": "success",
"timeout": 120
},
{
"action": "a/run",
"argv": [
"E:\\Deepseek Harness Project\\纳佳量化工作台\\quant\\.venv\\Scripts\\python.exe",
"-m",
"d.pipeline",
"--as-of",
"2026-12-01"
],
"created_at": "2026-12-01T07:54:42",
"date": "2026-12-01",
"exclusive": true,
"exit_code": -15,
"finished_at": "2026-12-01T07:55:02",
"finished_reason": "人工停止（a-stop-20261201-075502-6b83）",
"job_id": "a-run-20261201-075442-2799",
"label": "跑 A 线九步（真实执行）",
"log_path": "state\\jobs\\a-run-20261201-075442-2799.log",
"pid": 29384,
"requested_by": "ui/api/job",
"started_at": "2026-12-01T07:54:42",
"status": "stopped",
"timeout": 900
},
{
"action": "a/run",
"exit_code": -1,
"finished_at": "2026-12-01T07:55:01",
"job_id": "a-run-20261201-075501-007f",
"label": "跑 A 线九步（真实执行）",
"params": {},
"payload_keys": [
"task_id"
],
"requested_by": "ui/post-adapter",
"result": "a/run 已有作业在跑：a-run-20261201-075442-2799",
"started_at": "2026-12-01T07:55:01",
"status": "rejected"
},
{
"action": "a/task",
"argv": [
"E:\\Deepseek Harness Project\\纳佳量化工作台\\quant\\.venv\\Scripts\\python.exe",
"-m",
"d.pipeline",
"--as-of",
"2026-12-01",
"--dry-run"
],
"created_at": "2026-12-01T07:54:56",
"date": "2026-12-01",
"exclusive": false,
"exit_code": 0,
"finished_at": "2026-12-01T07:54:56",
"job_id": "a-task-20261201-075456-7e71",
"label": "生成九步执行计划（dry-run）",
"log_path": "state\\jobs\\a-task-20261201-075456-7e71.log",
"pid": 14224,
"requested_by": "ui/api/job",
"started_at": "2026-12-01T07:54:56",
"status": "success",
"timeout": 120
},
{
"action": "a/task",
"exit_code": 0,
"finished_at": "2026-12-01T07:54:56",
"job_id": "a-task-20261201-075456-517a",
"label": "生成九步执行计划（dry-run）",
"params": {},
"payload_keys": [
"COMMISSION_RATE",
"INIT_CAPITAL",
"MIN_COMMISSION",
"SLIPPAGE_TICKS",
"W_L0",
"W_L1",
"W_L2",
"W_L3",
"alerts_prefix",
"blacklist_block_buy",
"blacklist_force_liquidate",
"cap_ratio",
"cash_budget",
"cusum_h",
"cusum_k",
"cutover_date",
"daily_base",
"daily_days",
"decay_unit",
"drift_n",
"drift_threshold",
"enforce_monotone",
"etf_daily_path",
"f_daily_path",
"f_dry_run",
"h_regime",
"h_strategy",
"industry_cap",
"lot",
"max_industry_pos",
"max_symbol_pos",
"max_total_pos",
"min_history",
"min_order_amount",
"momentum_window",
"name",
"orders_prefix",
"out_dir",
"pool_category",
"recur_base",
"scores_prefix",
"source",
"sources_registry",
"strategy_type",
"t_low",
"top_n",
"total_asset",
"total_rule",
"tracking_fast",
"tracking_mid",
"tracking_slow",
"tracking_very_slow",
"w_min",
"watch_coeff",
"z_threshold",
"z_window"
],
"requested_by": "ui/post-adapter",
"result": "a/task 已提交：job_id=a-task-20261201-075456-7e71（GET /api/job/<id> 查状态）",
"started_at": "2026-12-01T07:54:56",
"status": "success"
},
{
"action": "a/run",
"exit_code": -1,
"finished_at": "2026-12-01T07:54:47",
"job_id": "a-run-20261201-075447-8759",
"label": "跑 A 线九步（真实执行）",
"params": {},
"payload_keys": [
"task_id"
],
"requested_by": "ui/post-adapter",
"result": "a/run 已有作业在跑：a-run-20261201-075442-2799",
"started_at": "2026-12-01T07:54:47",
"status": "rejected"
},
{
"action": "a/run",
"exit_code": -1,
"finished_at": "2026-12-01T07:54:46",
"job_id": "a-run-20261201-075446-a020",
"label": "跑 A 线九步（真实执行）",
"params": {},
"payload_keys": [
"task_id"
],
"requested_by": "ui/post-adapter",
"result": "a/run 已有作业在跑：a-run-20261201-075442-2799",
"started_at": "2026-12-01T07:54:46",
"status": "rejected"
},
{
"action": "a/run",
"exit_code": -1,
"finished_at": "2026-12-01T07:54:43",
"job_id": "a-run-20261201-075443-7437",
"label": "跑 A 线九步（真实执行）",
"params": {},
"payload_keys": [
"task_id"
],
"requested_by": "ui/post-adapter",
"result": "a/run 已有作业在跑：a-run-20261201-075442-2799",
"started_at": "2026-12-01T07:54:43",
"status": "rejected"
},
{
"action": "a/run",
"exit_code": 0,
"finished_at": "2026-12-01T07:54:42",
"job_id": "a-run-20261201-075442-3bb4",
"label": "跑 A 线九步（真实执行）",
"params": {},
"payload_keys": [
"task_id"
],
"requested_by": "ui/post-adapter",
"result": "a/run 已提交：job_id=a-run-20261201-075442-2799（GET /api/job/<id> 查状态）",
"started_at": "2026-12-01T07:54:42",
"status": "success"
},
{
"action": "a/stop",
"argv": [
"builtin:a/stop"
],
"created_at": "2026-12-01T05:03:26",
"date": "2026-12-01",
"exclusive": false,
"exit_code": 0,
"finished_at": "2026-12-01T05:03:26",
"job_id": "a-stop-20261201-050326-b2fe",
"label": "停止正在跑的 a/run",
"log_path": "state\\jobs\\a-stop-20261201-050326-b2fe.log",
"pid": null,
"requested_by": "ui/api/job",
"started_at": "2026-12-01T05:03:26",
"status": "success",
"timeout": 120
},
{
"action": "a/stop",
"argv": [
"builtin:a/stop"
],
"created_at": "2026-12-01T05:03:26",
"date": "2026-12-01",
"exclusive": false,
"exit_code": 0,
"finished_at": "2026-12-01T05:03:26",
"job_id": "a-stop-20261201-050326-a912",
"label": "停止正在跑的 a/run",
"log_path": "state\\jobs\\a-stop-20261201-050326-a912.log",
"pid": null,
"requested_by": "ui/api/job",
"started_at": "2026-12-01T05:03:26",
"status": "success",
"timeout": 120
},
{
"action": "a/stop",
"argv": [
"builtin:a/stop"
],
"created_at": "2026-12-01T05:03:13",
"date": "2026-12-01",
"exclusive": false,
"exit_code": 0,
"finished_at": "2026-12-01T05:03:14",
"job_id": "a-stop-20261201-050313-7a1a",
"label": "停止正在跑的 a/run",
"log_path": "state\\jobs\\a-stop-20261201-050313-7a1a.log",
"pid": null,
"requested_by": "ui/api/job",
"started_at": "2026-12-01T05:03:13",
"status": "success",
"timeout": 120
},
{
"action": "a/run",
"argv": [
"E:\\Deepseek Harness Project\\纳佳量化工作台\\quant\\.venv\\Scripts\\python.exe",
"-m",
"d.pipeline",
"--as-of",
"2026-12-01"
],
"created_at": "2026-12-01T05:03:05",
"date": "2026-12-01",
"exclusive": true,
"exit_code": -15,
"finished_at": "2026-12-01T05:03:13",
"finished_reason": "人工停止（a-stop-20261201-050313-7a1a）",
"job_id": "a-run-20261201-050305-de65",
"label": "跑 A 线九步（真实执行）",
"log_path": "state\\jobs\\a-run-20261201-050305-de65.log",
"pid": 6128,
"requested_by": "ui/api/job",
"started_at": "2026-12-01T05:03:05",
"status": "stopped",
"timeout": 900
},
{
"action": "a/stop",
"argv": [
"builtin:a/stop"
],
"created_at": "2026-12-01T04:34:38",
"date": "2026-12-01",
"exclusive": false,
"exit_code": 0,
"finished_at": "2026-12-01T04:34:38",
"job_id": "a-stop-20261201-043438-75ee",
"label": "停止正在跑的 a/run",
"log_path": "state\\jobs\\a-stop-20261201-043438-75ee.log",
"pid": null,
"requested_by": "ui/api/job",
"started_at": "2026-12-01T04:34:38",
"status": "success",
"timeout": 120
},
{
"action": "a/run",
"argv": [
"E:\\Deepseek Harness Project\\纳佳量化工作台\\quant\\.venv\\Scripts\\python.exe",
"-m",
"d.pipeline",
"--as-of",
"2026-12-01"
],
"created_at": "2026-12-01T04:34:26",
"date": "2026-12-01",
"exclusive": true,
"exit_code": -15,
"finished_at": "2026-12-01T04:34:38",
"finished_reason": "人工停止（a-stop-20261201-043438-75ee）",
"job_id": "a-run-20261201-043426-5ee0",
"label": "跑 A 线九步（真实执行）",
"log_path": "state\\jobs\\a-run-20261201-043426-5ee0.log",
"pid": 13272,
"requested_by": "ui/api/job",
"started_at": "2026-12-01T04:34:26",
"status": "stopped",
"timeout": 900
}
],
"ok": true
},
"/api/loop/quality": {
"data": {
"missing": [],
"note": "本卡只陈述机器判据：探针 exit 由 red/blocked 现场推、裁定欠账只数机读清单、TU 只报体检结论。缺源显示 null 与 missing，不显示任何默认绿。",
"probe": {
"blocked": 0,
"exit": 1,
"green": 31,
"red": 3,
"round": 57,
"src": "state\\loop\\probe_report_57.json",
"total": 34
},
"rulings": {
"applied": 79,
"bad_ids": [
"HR-32",
"HR-37",
"HR-64",
"HR-65",
"HR-68",
"HR-70",
"HR-71",
"HR-73",
"HR-96",
"HR-97",
"HR-98",
"HR-102",
"HR-107",
"HR-108",
"HR-109",
"HR-110",
"HR-111",
"HR-112",
"HR-114",
"HR-115",
"HR-116",
"HR-118"
],
"bad_total": 22,
"decision_only": 50,
"implemented": 27,
"src": "state\\loop\\ruling_evidence_56.json",
"unapplied": 46
},
"tu": {
"blocked_reasons": [],
"distinct_config_sha": 20,
"distinct_strategy_type": 3,
"pkg_dirs": 24,
"src": "state\\loop\\tu_preflight_55.json",
"strategy_counts": {
"breakout": 6,
"ma_cross": 14,
"pool_rotation": 4
},
"verdict": "TU_READY"
}
},
"endpoint": "loop/quality",
"job_id": null,
"job_started_at": null,
"method": "GET",
"ok": true,
"source": "real",
"ts": "2026-12-04 11:53:24"
},
"/api/meta/health": {
"data": {
"adapters": [
{
"adapter": "adapt_d_orders",
"available": true,
"endpoint": "d/orders",
"note": "d/out/orders_*.csv + limits_*.json + sells_*.csv"
},
{
"adapter": "adapt_provenance",
"available": true,
"endpoint": "provenance",
"note": ""
},
{
"adapter": "adapt_e_report",
"available": true,
"endpoint": "e/report",
"note": "e.db + e/metrics/perf.metrics"
},
{
"adapter": "adapt_d_conflicts",
"available": true,
"endpoint": "d/conflicts",
"note": "e.db 三通道持仓（口径 = perf.reconcile_rate）"
},
{
"adapter": "adapt_a_round",
"available": true,
"endpoint": "a/round",
"note": "runs/RUN-001/rounds/round_06.json"
},
{
"adapter": "adapt_d_config_with_docs",
"available": true,
"endpoint": "d/config",
"note": "config_bridge: d/config.yaml + d/f/registry.yaml + e/config.py"
},
{
"adapter": "adapt_e_interventions",
"available": true,
"endpoint": "e/interventions",
"note": "e/out/interventions.json"
},
{
"adapter": "handle_get",
"available": true,
"endpoint": "ask",
"note": ""
},
{
"adapter": "get_tiers",
"available": true,
"endpoint": "params/tiers",
"note": ""
},
{
"adapter": "get_audit",
"available": true,
"endpoint": "params/audit",
"note": ""
},
{
"adapter": "get_explain",
"available": true,
"endpoint": "params/explain",
"note": "需要参数（空调用无法判，端点本身可用）"
},
{
"adapter": "get_cutover",
"available": true,
"endpoint": "params/cutover",
"note": "d.data_root.cutover_date + data/_split_history.csv"
},
{
"adapter": "get_trace",
"available": true,
"endpoint": "trace",
"note": ""
},
{
"adapter": "get_runs",
"available": true,
"endpoint": "trace/runs",
"note": ""
},
{
"adapter": "handle_get",
"available": true,
"endpoint": "overview/analysis",
"note": ""
},
{
"adapter": "adapt_inspect",
"available": true,
"endpoint": "admin/inspect",
"note": ""
},
{
"adapter": "adapt_pipeline",
"available": true,
"endpoint": "admin/pipeline",
"note": ""
},
{
"adapter": "adapt_params",
"available": true,
"endpoint": "admin/params",
"note": ""
},
{
"adapter": "adapt_runs",
"available": true,
"endpoint": "runs",
"note": "state/pipeline/*.json + accept/_last_check.json + data/_test/_LOCK.json"
},
{
"adapter": "adapt_meta_enums",
"available": true,
"endpoint": "meta/enums",
"note": "d/f/registry.yaml + c/templates/registry.yaml"
},
{
"adapter": "adapt_b_report",
"available": true,
"endpoint": "b/report",
"note": "b/work/*/06_compare.json"
},
{
"adapter": "adapt_c_types",
"available": true,
"endpoint": "c/types",
"note": "c/templates/registry.yaml + c/methods/*.yaml"
},
{
"adapter": "adapt_c_template",
"available": true,
"endpoint": "c/template",
"note": "c/slots/schema.py + c/templates/registry.yaml"
},
{
"adapter": "adapt_c_preview",
"available": true,
"endpoint": "c/preview",
"note": "c/work/<cfg_id>/config.json + strategy.py"
},
{
"adapter": "get_methods",
"available": true,
"endpoint": "c/methods",
"note": ""
},
{
"adapter": "get_tools",
"available": true,
"endpoint": "mining/tools",
"note": ""
},
{
"adapter": "get_pipeline",
"available": true,
"endpoint": "mining/pipeline",
"note": ""
},
{
"adapter": "get_six",
"available": true,
"endpoint": "params/six",
"note": ""
},
{
"adapter": "get_graph",
"available": true,
"endpoint": "params/graph",
"note": ""
},
{
"adapter": "analyze",
"available": true,
"endpoint": "factor/analyze",
"note": ""
},
{
"adapter": "series",
"available": false,
"endpoint": "factor/series",
"note": ""
},
{
"adapter": "get_levels",
"available": true,
"endpoint": "exposure/levels",
"note": ""
},
{
"adapter": "chain",
"available": true,
"endpoint": "exposure/chain",
"note": ""
},
{
"adapter": "preflight_all",
"available": true,
"endpoint": "actions/preflight",
"note": ""
},
{
"adapter": "adapt_a_tasks",
"available": true,
"endpoint": "a/tasks",
"note": "ledger.duckdb:trials"
},
{
"adapter": "adapt_overview",
"available": true,
"endpoint": "overview",
"note": "overview_today.build_real + state/pipeline + d.data_root.etf_daily"
},
{
"adapter": "adapt_meta_health",
"available": true,
"endpoint": "meta/health",
"note": ""
},
{
"adapter": "adapt_a_form",
"available": true,
"endpoint": "a/form",
"note": "config_bridge.read_config_yaml + d.data_root.cutover_date"
},
{
"adapter": "not_wired_catalog",
"available": true,
"endpoint": "meta/not_wired",
"note": "adapt_actions.not_wired_catalog（动作清单来自 api/jobs.ACTIONS）"
},
{
"adapter": "<lambda>",
"available": true,
"endpoint": "job",
"note": ""
},
{
"adapter": "get_theme_list",
"available": true,
"endpoint": "theme/list",
"note": ""
},
{
"adapter": "get_pref",
"available": true,
"endpoint": "pref",
"note": ""
},
{
"adapter": "get_latest",
"available": true,
"endpoint": "probes/latest",
"note": ""
},
{
"adapter": "get_quality",
"available": true,
"endpoint": "loop/quality",
"note": ""
},
{
"adapter": "e/out/health_report.json",
"available": true,
"endpoint": "e/report(health)",
"note": "健康度报告文件（供 E 屏健康度块使用，不是 e/report 的数据源）"
},
{
"adapter": "e/out/health_report_live.json",
"available": true,
"endpoint": "e/report(health.live)",
"note": "live 账户健康度报告"
},
{
"adapter": "<lambda>",
"available": true,
"endpoint": "d/preview",
"note": "试算预览，真读 scores parquet"
},
{
"adapter": "adapt_d_config_save",
"available": true,
"endpoint": "d/config_save",
"note": "唯一写路径：真写 d/config.yaml（备份→改写→自校验→回滚）"
},
{
"adapter": "api/overview_today.py",
"available": true,
"endpoint": "overview.today",
"note": "端口契约壳 today-shell/0.3.0（pending/demo 两态，非真数据）"
}
],
"backend": "http.server（标准库）",
"build_files": 39,
"build_id": "20261203-174631-248ed91a",
"build_id_now": "20261203-174631-248ed91a",
"build_latest_mtime": "2026-12-03T17:46:31",
"build_stale": false,
"calendar_source": "trade_cal",
"checks": [
{
"detail": "ok",
"id": "freshness",
"label": "数据新鲜度可读",
"ok": true
},
{
"detail": "见 /api/meta/enums",
"id": "enums",
"label": "枚举已下发",
"ok": true
},
{
"detail": "1 步，失败 0 步",
"id": "pipeline",
"label": "九步流水线无失败步",
"ok": true
}
],
"dsh": {
"_source": "real",
"banner": false,
"detail": "浮层可用（status 探通，心跳 16 秒前）",
"heartbeat_age_s": 16.5,
"heartbeat_stale": false,
"probe_error": null,
"reachable": true,
"text": ""
},
"endpoints": 75,
"freshness": {
"calendar_end": "2026-12-03",
"calendar_expired": false,
"calendar_lag_days": 1,
"calendar_source": "trade_cal",
"checked_at": "2026-12-04T11:53:24",
"evidence": {
"daily_ext": "2026-12-03",
"scores": "2026-12-03",
"strategy": "2026-12-03"
},
"lag_trading_days": 0,
"last_trade_date": "2026-12-03",
"latest_available": "2026-12-03",
"latest_source": "strategy_product",
"message": "可用于当日决策",
"rejects_available": true,
"rejects_count": 0,
"sla_hours": 17,
"status": "ok"
},
"glob_routes": 4,
"ok": true,
"pages": [
"/",
"/a",
"/admin",
"/b",
"/c",
"/d",
"/e",
"/help",
"/params",
"/trace"
],
"pid": 20720,
"process_start": "2026-12-04T08:43:03",
"python": "3.x",
"routes": 70,
"service": "纳佳量化工作台 · UI",
"stub_mode": false
},
"endpoint": "meta/health",
"job_id": null,
"job_started_at": null,
"method": "GET",
"ok": true,
"source": "real",
"ts": "2026-12-04 11:53:24"
},
"/api/meta/not_wired": {
"data": {
"_adapter": "adapt_actions.not_wired_catalog（动作清单来自 api/jobs.ACTIONS）",
"channels": [
{
"endpoint": "/api/e/import",
"key": "e/import(csv_export / ocr / manual)",
"real_entry": "python -m e.run_daily（csv_export / ocr 走它的入库步骤）",
"why": "只有 paper 通道接通；其余通道返回 CHANNEL_NOT_WIRED"
}
],
"channels_count": 1,
"count": 0,
"items": [],
"note": "13 个动作已全部接通 POST /api/job/<action>；作业状态落 state/jobs/，前端轮询 GET /api/job/<id>。"
},
"endpoint": "meta/not_wired",
"job_id": null,
"job_started_at": null,
"method": "GET",
"ok": true,
"source": "real",
"ts": "2026-12-04 11:53:24"
},
"/api/overview": {
"data": {
"_adapter": "overview_today.build_real + state/pipeline + d.data_root.etf_daily",
"alert_count": 4,
"alert_count_disp": "4",
"alerts": [
{
"at": "2026-11-16",
"href": "/e",
"id": "P20260803-A-0004",
"level": "broken",
"level_label": "broken",
"title": "sim · P20260803-A-0004：已于 2026-12-04T02:09:27+00:00 判 broken，需人工恢复（写 operator 执行 resume）后才回升",
"tone": "bad"
},
{
"at": "2026-11-16",
"href": "/e",
"id": "P20260803-B-0002",
"level": "watch",
"level_label": "watch",
"title": "sim · P20260803-B-0002：连亏2笔",
"tone": "warn"
},
{
"at": "2026-11-16",
"href": "/e",
"id": "P20260803-C-0003",
"level": "degraded",
"level_label": "degraded",
"title": "sim · P20260803-C-0003：连亏4笔",
"tone": "warn"
},
{
"at": "2026-12-01T04:34:20",
"href": "/admin#job-b-package-20261201-043419-0cf3",
"id": "job:b/package",
"level": "broken",
"level_label": "broken",
"title": "动作 b/package 上次作业失败：[job] status=failed exit_code=3 finished_at=2026-12-01T04:34:20",
"tone": "bad"
}
],
"analysis": {
"as_of": "2026-12-03",
"note": "当日尚未生成研判。点「生成研判」会把快照写成工单交给 dsh。",
"status": "absent"
},
"as_of": "2026-12-03",
"as_of_range": "2026-12-03",
"cards": [
{
"disp": "-28.00",
"href": "/e",
"key": "pnl",
"label": "最近交易日盈亏（sim·2026-11-16）",
"sub": "策略日 2026-12-03（落后 0 个交易日，盘中·应收日 2026-12-03·今日数据未到（日历未覆盖 20261204，按工作日推断为交易日） · 行情块 参考·非策略日（切片 2026-12-03）） · -0.03% · 估值日 2026-11-16（滞后 18 天，mark_to_last）",
"tone": "num-down",
"unit": "元"
},
{
"disp": "3534 / 1868",
"href": "/d",
"key": "breadth",
"label": "涨跌家数",
"sub": "策略日 2026-12-03（落后 0 个交易日，盘中·应收日 2026-12-03·今日数据未到（日历未覆盖 20261204，按工作日推断为交易日） · 行情块 参考·非策略日（切片 2026-12-03）） · 涨跌比 1.89 · 涨停 105 · 炸板率 +36.0% · as_of 2026-12-03",
"tone": "num-up",
"unit": ""
},
{
"disp": "3 / 16",
"href": "/d",
"key": "factors",
"label": "F 因子覆盖",
"sub": "策略日 2026-12-03（落后 0 个交易日，盘中·应收日 2026-12-03·今日数据未到（日历未覆盖 20261204，按工作日推断为交易日） · 行情块 参考·非策略日（切片 2026-12-03）） · f_total 0.9 · 13 个源无数据",
"tone": "bad",
"unit": "个"
},
{
"disp": "4",
"href": "/e",
"key": "alerts",
"label": "告警条数",
"sub": "策略日 2026-12-03（落后 0 个交易日，盘中·应收日 2026-12-03·今日数据未到（日历未覆盖 20261204，按工作日推断为交易日） · 行情块 参考·非策略日（切片 2026-12-03）） · 2 条需人工处理 · 其余为观察/降权",
"tone": "bad",
"unit": "条"
}
],
"data_state": "latest_available",
"headline": "今日 20261204 无产物，以下为策略日 2026-12-03（落后 0 个交易日，盘中·应收日 2026-12-03·今日数据未到（日历未覆盖 20261204，按工作日推断为交易日） · 行情块 参考·非策略日（切片 2026-12-03））：4 条告警（2 条需人工处理）；sim 盈亏 -28.00 元；涨跌 3534 / 1868",
"latest_artifact_date": "2026-12-03",
"market": [
{
"code": "flow",
"disp_chg": "",
"disp_last": "最新 -9.28（15:00，源未标注）",
"name": "沪股通",
"tone": "num-flat"
},
{
"code": "flow",
"disp_chg": "",
"disp_last": "最新 379.75（09:44，源未标注）",
"name": "深股通",
"tone": "num-flat"
},
{
"code": "flow",
"disp_chg": "",
"disp_last": "启明星辰 2.80亿",
"name": "龙虎榜",
"tone": "num-flat"
},
{
"code": "flow",
"disp_chg": "",
"disp_last": "建设工业 1.44亿",
"name": "龙虎榜",
"tone": "num-flat"
},
{
"code": "flow",
"disp_chg": "",
"disp_last": "多氟多 -2232.90万",
"name": "龙虎榜",
"tone": "num-flat"
},
{
"code": "flow",
"disp_chg": "",
"disp_last": "933.90亿 元",
"name": "上证指数",
"tone": "num-flat"
},
{
"code": "flow",
"disp_chg": "",
"disp_last": "1154.13亿 元",
"name": "深证综指",
"tone": "num-flat"
},
{
"code": "flow",
"disp_chg": "",
"disp_last": "2088.03亿 元",
"name": "两市成交额合计",
"tone": "num-flat"
}
],
"market_reason": null,
"missing_blocks": [],
"mode": "live",
"note": "四指标 / 行情 / 告警 / 流转全部来自真产物（source=real 指来源不是桩，新鲜度看 data_state/staleness）；读不到的块 disp=None 显示「暂无」，绝不填 0。数据来源见 ui/api/adapt_overview.py 头注。",
"pipeline": [
{
"bar": null,
"href": "/params",
"key": "config",
"name": "配置闸门",
"progress_disp": null,
"progress_total_disp": null,
"stage": "S1",
"status": "ok",
"status_badge": "plain",
"status_label": "ok",
"summary": "耗时 0.2s · 产出 57 行"
}
],
"pipeline_reason": null,
"snapshot_id": null,
"snapshot_label": "快照 未记录（无快照登记表）",
"snapshot_state": "not_recorded",
"source": "real",
"sources": {
"as_of": "2026-12-04T11:53:24",
"blocks": {
"ov-advice": {
"behind_days": 6,
"data_date": "2026-11-27",
"date_src": "path",
"fields": [
"strategies",
"account_level",
"freshness.lag_trading_days"
],
"freshness": "lagged",
"label": "今日建议",
"source": "d/out/<date>/health_report.json + /api/meta/health.freshness",
"source_path": "E:\\Deepseek Harness Project\\纳佳量化工作台\\quant\\d\\out\\2026-11-27\\health_report.json",
"status": "ok",
"today_data": false,
"updated_at": "2026-11-28T08:32:42"
},
"ov-event-analysis": {
"behind_days": 8,
"data_date": "2026-11-25",
"date_src": "mtime",
"fields": [
"E_score",
"funnel",
"levels"
],
"freshness": "lagged",
"label": "事件分析",
"source": "d/events/resolve.py → today.events.escore/levels",
"source_path": "E:\\Deepseek Harness Project\\纳佳量化工作台\\quant\\d\\events\\resolve.py",
"status": "ok",
"today_data": false,
"updated_at": "2026-11-25T16:30:30"
},
"ov-events": {
"behind_days": -1,
"data_date": "2026-12-04",
"date_src": "path",
"fields": [
"candidates",
"clustered",
"themes",
"items"
],
"freshness": "today",
"label": "事件",
"source": "d/out/events_<date>.parquet（d/events/resolve.py）",
"source_path": "E:\\Deepseek Harness Project\\纳佳量化工作台\\quant\\d\\out\\events_20261204.parquet",
"status": "ok",
"today_data": true,
"updated_at": "2026-12-04T09:35:44"
},
"ov-market": {
"behind_days": -1,
"data_date": "2026-12-04",
"date_src": "mtime",
"fields": [
"up",
"down",
"limit_up",
"zhaban_ratio"
],
"freshness": "today",
"label": "今日市场数据",
"source": "d/out/breadth_daily.parquet",
"source_path": "E:\\Deepseek Harness Project\\纳佳量化工作台\\quant\\d\\out\\breadth_daily.parquet",
"status": "ok",
"today_data": true,
"updated_at": "2026-12-04T09:06:50"
},
"ov-market-analysis": {
"behind_days": -1,
"data_date": "2026-12-04",
"date_src": "mtime",
"fields": [
"f_total",
"covered",
"universe"
],
"freshness": "today",
"label": "市场数据分析",
"source": "d/out/f_daily.parquet",
"source_path": "E:\\Deepseek Harness Project\\纳佳量化工作台\\quant\\d\\out\\f_daily.parquet",
"status": "ok",
"today_data": true,
"updated_at": "2026-12-04T09:15:35"
},
"ov-strategy-brief": {
"behind_days": 6,
"data_date": "2026-11-27",
"date_src": "path",
"fields": [
"strategies",
"account_level",
"interventions"
],
"freshness": "lagged",
"label": "策略简述",
"source": "d/out/<date>/health_report.json",
"source_path": "E:\\Deepseek Harness Project\\纳佳量化工作台\\quant\\d\\out\\2026-11-27\\health_report.json",
"status": "ok",
"today_data": false,
"updated_at": "2026-11-28T08:32:42"
},
"ov-strategy-run": {
"behind_days": -1,
"data_date": "2026-12-04",
"date_src": "path",
"fields": [
"steps",
"status"
],
"freshness": "today",
"label": "策略运行情况",
"source": "state/pipeline/<date>.json",
"source_path": "E:\\Deepseek Harness Project\\纳佳量化工作台\\quant\\state\\pipeline\\2026-12-04.partial.json",
"status": "ok",
"today_data": true,
"updated_at": "2026-12-04T09:21:27"
}
},
"blocks_without_today": [
"ov-advice",
"ov-event-analysis",
"ov-strategy-brief"
],
"count": 7,
"lagged_blocks": [
"ov-advice",
"ov-event-analysis",
"ov-strategy-brief"
],
"ref_date": "2026-12-03",
"schema": "r53+per-block-staleness",
"status_semantics": "ok = 源声明存在且可读，不代表今天有数据；判断今天请读 today_data",
"today_data_blocks": [
"ov-events",
"ov-market",
"ov-market-analysis",
"ov-strategy-run"
],
"today_data_count": 4,
"today_note": "4/7 块有今日数据；其余按最新可用日显示，不冒充今天",
"worst_behind_days": 8,
"worst_block": "ov-event-analysis"
},
"staleness": {
"behind_days": 1,
"latest_available": "2026-12-03",
"market_date": "2026-12-03",
"reason": "今日无数据：d/out 下没有 scores_20261204.parquet，e/e.db 也没有今天的成交；最新可用数据 2026-12-03，各块按该日显示，不冒充今天",
"render_available": "2026-12-03",
"strategy_date": "2026-12-03",
"today": "20261204"
},
"strategy_verdict": {
"account_level": {
"exposure": 2.9514,
"mdd": -0.004786
},
"as_of": "2026-11-27",
"counts": {
"broken": 1,
"degraded": 1,
"healthy": 2,
"warmup": 2,
"watch": 1
},
"interventions": {
"counts": {
"executed": 2,
"pending": 10,
"proposed": 3,
"suppressed": 7
},
"pending_ids": [
"IV-d48f6a7c4dd2",
"IV-28d89c8d24be",
"IV-84e6da3040cc",
"IV-cbdaf5b49728",
"IV-956b8c0a3dbd",
"IV-65da98a9d94d",
"IV-99a54af3bc67",
"IV-940feb534f96",
"IV-11f10452ee47",
"IV-d52dbb196805"
],
"scan_note": "本次 2026-11-27 扫描：proposals 3 条 / suppressed 7 条"
},
"note": null,
"source": "E:\\Deepseek Harness Project\\纳佳量化工作台\\quant\\d\\out\\2026-11-27\\health_report.json",
"status": "ok",
"strategies": [
{
"consecutive_losses": 7,
"mdd_60d": -0.0028,
"reasons": [
"已于 2026-11-17T06:58:08+00:00 判 broken，需人工恢复（写 operator 执行 resume）后才回升"
],
"rolling_ir_20d": -4.7456,
"rolling_ir_60d": 3.35,
"strategy_id": "P20260803-A-0004",
"verdict": "broken",
"verdict_label": "已失效",
"weight_coeff": 0.0
},
{
"consecutive_losses": 4,
"mdd_60d": -0.0016,
"reasons": [
"连亏4笔"
],
"rolling_ir_20d": 2.1281,
"rolling_ir_60d": 6.8411,
"strategy_id": "P20260803-C-0003",
"verdict": "degraded",
"verdict_label": "降权",
"weight_coeff": 0.4
},
{
"consecutive_losses": 2,
"mdd_60d": -0.0008,
"reasons": [
"连亏2笔"
],
"rolling_ir_20d": 6.5662,
"rolling_ir_60d": 9.5611,
"strategy_id": "P20260803-B-0002",
"verdict": "watch",
"verdict_label": "观察",
"weight_coeff": 0.7
},
{
"consecutive_losses": 2,
"mdd_60d": -0.0007,
"reasons": [
"样本不足 N=12，暂不判定（阈值 20 个交易日）"
],
"rolling_ir_20d": null,
"rolling_ir_60d": null,
"strategy_id": "PKG-A-001",
"verdict": "warmup",
"verdict_label": "预热中",
"weight_coeff": 1.0
},
{
"consecutive_losses": 2,
"mdd_60d": -0.0009,
"reasons": [
"样本不足 N=12，暂不判定（阈值 20 个交易日）"
],
"rolling_ir_20d": null,
"rolling_ir_60d": null,
"strategy_id": "PKG-B-002",
"verdict": "warmup",
"verdict_label": "预热中",
"weight_coeff": 1.0
},
{
"consecutive_losses": 0,
"mdd_60d": -0.0003,
"reasons": [
"20日IR +7.75，60日IR +7.75，连亏0笔（<2 阈），60日MDD -0.03%（未破 -6% 阈）"
],
"rolling_ir_20d": 7.7485,
"rolling_ir_60d": 7.7485,
"strategy_id": "D-GATE",
"verdict": "healthy",
"verdict_label": "健康",
"weight_coeff": 1.0
},
{
"consecutive_losses": 1,
"mdd_60d": -0.0004,
"reasons": [
"20日IR +2.13，60日IR +3.61，连亏1笔（<2 阈），60日MDD -0.04%（未破 -6% 阈）"
],
"rolling_ir_20d": 2.1261,
"rolling_ir_60d": 3.6083,
"strategy_id": "P20260803-A-0001",
"verdict": "healthy",
"verdict_label": "健康",
"weight_coeff": 1.0
}
]
},
"today": {
"as_of": null,
"data_state": "no_data",
"events": {
"escore": {
"as_of": "2026-12-04",
"disp": "1.0000",
"effective": false,
"note": "当日无生效事件 → E_score=1.0（无事件的层从乘积省略）",
"value": 1.0
},
"funnel": {
"candidates": 20,
"clustered": 0,
"themes": 0
},
"items": [
{
"at": "09:35",
"source": "cls",
"title": "国家消防工作“十五五”规划发布"
},
{
"at": "09:35",
"source": "cls",
"title": "电子特气概念震荡走弱 华特气体跌超10%"
},
{
"at": "09:31",
"source": "cls",
"title": "存储芯片概念震荡反弹 国芯科技涨超10%"
},
{
"at": "09:31",
"source": "cls",
"title": "财联社12月4日电，港股Minimax涨幅迅速扩大至40%。"
},
{
"at": "09:31",
"source": "cls",
"title": "【盘中宝·记者一线】AI算力需求驱动需求增加，该行业扩产积极，这家企业产品满产满销，新产线预计年底投产试用"
},
{
"at": "09:28",
"source": "cls",
"title": "港股AI相关个股走强 MINIMAX涨近15%"
},
{
"at": "09:27",
"source": "cls",
"title": "竞价看龙头"
},
{
"at": "09:26",
"source": "cls",
"title": "网络安全、量子科技概念大幅高开 格尔软件等多股涨停"
},
{
"at": "09:25",
"source": "cls",
"title": "三大指数集体高开"
},
{
"at": "09:21",
"source": "cls",
"title": "财联社12月4日电，央行今日进行2,230亿元人民币隔夜逆回购操作，操作利率1.25%。"
},
{
"at": "09:21",
"source": "cls",
"title": "香港恒生指数开盘跌0.34% MIniMax大涨超14%"
},
{
"at": "09:19",
"source": "cls",
"title": "今起中东部大范围雨雪上线 南方“先暖后冷”前后温差极大"
},
{
"at": "09:16",
"source": "cls",
"title": "财联社12月4日电，人民币兑美元中间价报6.7050，上调2点。"
},
{
"at": "09:14",
"source": "cls",
"title": "12月3日股票型ETF份额变动前三"
},
{
"at": "09:13",
"source": "cls",
"title": "12月3日ETF资金整体净申购69.87亿元"
},
{
"at": "09:12",
"source": "cls",
"title": "ETF两市融资融券余额1228.92亿元 增加0.31亿元"
},
{
"at": "09:08",
"source": "cls",
"title": "MiniMax发布3T级开源旗舰M4 已在国产芯片超节点上推理部署"
},
{
"at": "09:06",
"source": "cls",
"title": "11月中国物流业景气指数为50.9% 连续7个月保持扩张"
},
{
"at": "09:01",
"source": "cls",
"title": "Anthropic将于12月21日纳入纳斯达克100指数"
},
{
"at": "09:00",
"source": "cls",
"title": "财联社12月4日电，台交所加权股价指数上涨1%至42,466.63点。"
}
],
"levels": [],
"mode": "candidate_only",
"not_for_escore": true,
"reason": "今日实时采集 events_20261204.parquet",
"status": "ok"
},
"flow": {
"date_source": "源未提供日期",
"items": [
{
"title": "沪股通 最新 -9.28（15:00，源未标注）"
},
{
"title": "深股通 最新 379.75（09:44，源未标注）"
},
{
"title": "龙虎榜 启明星辰 2.80亿"
},
{
"title": "龙虎榜 建设工业 1.44亿"
},
{
"title": "龙虎榜 多氟多 -2232.90万"
},
{
"title": "上证指数 933.90亿 元"
},
{
"title": "深证综指 1154.13亿 元"
},
{
"title": "两市成交额合计 2088.03亿 元"
}
],
"not_for_escore": false,
"reason": "今日实时采集 flow_20261204.parquet",
"status": "ok"
},
"is_demo": false,
"is_today": false,
"latest_artifact_date": "20261203",
"market": {
"as_of": null,
"breadth": {
"down": null,
"down_disp": null,
"flat": null,
"flat_disp": null,
"limit_up": null,
"limit_up_disp": null,
"total": null,
"total_disp": null,
"up": null,
"up_disp": null,
"up_ratio": null,
"up_ratio_disp": null,
"zhaban": null,
"zhaban_disp": null,
"zhaban_ratio": null,
"zhaban_ratio_disp": null
},
"degraded": [
"F_oil",
"F_fx",
"F_rate",
"F_credit",
"F_vix",
"F_commodity",
"F_north",
"F_margin",
"F_news",
"F_liquid",
"F_share",
"F_valuation",
"F_basis"
],
"f_dry_run": null,
"f_factors": {
"covered": null,
"covered_disp": null,
"items": [],
"summary": null,
"universe": 16,
"universe_disp": "16"
},
"f_raw": null,
"f_raw_disp": null,
"f_total": null,
"f_total_disp": null,
"reason": "今日无数据：d/out 下没有 scores_20261204.parquet，e/e.db 也没有今天的成交；最新可用数据 2026-12-03，各块按该日显示，不冒充今天",
"status": "empty"
},
"pnl": {
"live": {
"amount": null,
"amount_disp": null,
"as_of": null,
"cum_amount": null,
"cum_amount_disp": null,
"cum_pct": null,
"cum_pct_disp": null,
"equity": null,
"equity_disp": null,
"fee": null,
"fee_disp": null,
"init_capital": null,
"pct": null,
"pct_disp": null,
"stale_days": null,
"tone": "num-flat",
"trading_days": null,
"valuation": "mark_to_last"
},
"note": "按最后成交价估值（mark_to_last），非收盘价；无成交日不建净值点",
"reason": "今日无数据：d/out 下没有 scores_20261204.parquet，e/e.db 也没有今天的成交；最新可用数据 2026-12-03，各块按该日显示，不冒充今天",
"sim": {
"amount": null,
"amount_disp": null,
"as_of": null,
"cum_amount": null,
"cum_amount_disp": null,
"cum_pct": null,
"cum_pct_disp": null,
"equity": null,
"equity_disp": null,
"fee": null,
"fee_disp": null,
"init_capital": null,
"pct": null,
"pct_disp": null,
"stale_days": null,
"tone": "num-flat",
"trading_days": null,
"valuation": "mark_to_last"
},
"status": "empty"
},
"reason": "今日无数据：d/out 下没有 scores_20261204.parquet，e/e.db 也没有今天的成交；最新可用数据 2026-12-03，各块按该日显示，不冒充今天",
"shell_version": "today-shell/0.3.0",
"source": "empty",
"status": "empty",
"strategy": {
"attention": [],
"live": {
"as_of": null,
"by_verdict": {},
"dist_text": null,
"exposure": null,
"exposure_disp": null,
"mdd": null,
"mdd_disp": null,
"total": null,
"total_disp": null
},
"reason": "今日无数据：d/out 下没有 scores_20261204.parquet，e/e.db 也没有今天的成交；最新可用数据 2026-12-03，各块按该日显示，不冒充今天",
"sim": {
"as_of": null,
"by_verdict": {},
"dist_text": null,
"exposure": null,
"exposure_disp": null,
"mdd": null,
"mdd_disp": null,
"total": null,
"total_disp": null
},
"status": "empty"
}
},
"today_artifact": "missing"
},
"endpoint": "overview",
"job_id": null,
"job_started_at": null,
"method": "GET",
"ok": true,
"source": "real",
"ts": "2026-12-04 11:53:24"
},
"/api/pref": {
"data": {
"from_file": true,
"saved_at": "2026-12-04T11:44:55",
"theme": "ocean",
"themes": [
"ink",
"neon",
"ocean",
"paper",
"tool"
]
},
"endpoint": "pref",
"job_id": null,
"job_started_at": null,
"method": "GET",
"ok": true,
"source": "real",
"ts": "2026-12-04 11:53:24"
},
"/api/probes/latest": {
"data": {
"banner": {
"numbers": null,
"show": true,
"source": "state\\loop\\probe_report_57.json",
"text": "【无法判定】F 折减状态：P11 没给出结构化数字（缺 calib, overdue），不拿 fact 中文里的数字凑",
"tone": "unknown"
},
"counts": {
"blocked": 0,
"green": 31,
"red": 3,
"total": 34
},
"generated_at": "2026-12-04T10:31:28+08:00",
"ok": true,
"probes": [
{
"fact": "检查 10 个交易日 state：2026-11-18: ok=9/9；2026-11-20: ok=6/9 failed=['accept'] skipped=['flow', 'ingest']；2026-11-26: ok=6/9 failed=['accept'] skipped=['flow', 'ingest']；2026-11-27: ok=7/9 skipped=['flow', 'ingest']；2026-11-28: ok=6/9 failed=['accept'] skipped=['flow', 'ingest']；2026-11-30: ok=9/9；2026-12-01: ok=9/9；2026-12-02: ok=9/9；2026-12-03: ok=7/9 skipped=['flow', 'ingest']；2026-12-04: ok=6/9 failed=['factors'] skipped=['chain', 'accept']；已登记接受 5 天：2026-11-20（flow/ingest 两步为实时采集步（资金流/财联社快讯），管线 SkipStep 机制按设计拒绝补历史日（强行跑会把今日数据记到别的日期名下），无历史快照可回填；accept 步经 2026-12-01 真实补跑（d.pipeline --resume）仍 failed：D1 审计读取全部历史 logs/ratelimit/*.jsonl，2026-11-30.jsonl 里 6 条修复前违规记录（ok=False）是真实事实不可改写，故 accept 无法通过。limiter 缺陷已于 2026-12-01 修复（P07 已转 GREEN），但 D1 无豁免机制且 accept/check.py 不在修改白名单内。）、2026-11-26（同 2026-11-20：flow/ingest 实时步无历史快照（SkipStep 按设计）；accept 因 D1 读取全部历史限流登记（含 2026-11-30 修复前 6 条真实违规）无法通过，2026-12-01 真实补跑复现同样 FAIL。）、2026-11-27（flow/ingest 两步为实时采集步（SkipStep 按设计，无历史快照）；accept 步本身 ok（7 ok，无 failed）。缺的 2 步与 2026-11-20/26/28 同类：实时数据源（资金流/财联社快讯）不留历史，不可回填。）、2026-11-28（同 2026-11-20：flow/ingest 实时步无历史快照（SkipStep 按设计）；accept 因 D1 读取全部历史限流登记（含 2026-11-30 修复前 6 条真实违规）无法通过，2026-12-01 真实补跑复现同样 FAIL。）、2026-12-03（flow（资金流）/ ingest（财联社快讯）两步是实时采集步，管线 SkipStep 按设计拒绝补历史日（强行跑会把今日快讯记到 12-03 名下，等于造数据）；与已登记的 2026-11-27 同型：accept 步本身 ok。本日其余 7 步全部 ok，chain 出 434 行 / 发单 2 只 / E=1.0000 / F_total=0.9。根因在日更断链：12-03 当天没有跑管线（state/pipeline 最新为 12-02），不是补跑能力问题。）｜历史缺口 6 天（其中已登记接受 5 天）/ 当前连续 0 天九步全 ok（基准日 2026-12-04）",
"facts": {
"accepted_days": 5,
"checked_days": 10,
"consecutive_ok_days": 0,
"consecutive_window": [],
"expected_steps": 9,
"gap_days": 6,
"latest_date": "2026-12-04"
},
"probe": "P06",
"repro": "python scripts/probes/p06_pipeline_state_integrity.py",
"title": "日更九步 state 历史完整性",
"verdict": "RED"
},
{
"fact": "f_daily 313 行；dry 持续 12 日；校准期 60；超期 -48 日；已压低未生效 4 日；书面裁定=HR-102；替代控制：5 档 / 最大相邻差 20% / 未标 untested 0 个",
"facts": {
"branch": "behavior_changed",
"dry_days": 12,
"f_total_not_one": 94,
"flipped_days": 301
},
"probe": "P11",
"repro": "python scripts/probes/p11_f_dry_expiry.py",
"title": "F 折减被擅自转正（违反 HR-102「不切 f_dry_run」）",
"verdict": "RED"
},
{
"fact": "① 本轮闸门结果已落账（未通过也必须留痕） → ok（账本记本轮 FAIL（gate_last_round=56）；gate_passed_at=2026-12-03T16:34:25+08:00 来自第 ? 轮 → FAIL 已留痕，通过时刻属更早轮次）；② 快照被通过时刻锚住 → ok（本轮 FAIL，无本轮通过时刻可锚；快照 generated_at=2026-12-04T10:26:52+08:00（0 条 regate）→ 不据此声称 PASS 有效，改由判据① 判 FAIL 是否留痕）；③ 有写入必有更晚的 regate → FAIL（最后写入 2026-12-04T10:13:37+08:00 / 最后 regate 无（写入 58 条 / regate 0 条））；④ 收口工具轮次无关 → ok（close_round_postwrite.py：--round 参数=True；代码里写死的轮次路径=无）",
"facts": null,
"probe": "P24",
"repro": "python scripts/probes/p24_g28_bookkeeping.py",
"title": "G28 的账没人维护，「PASS 对应最新快照」是空话",
"verdict": "RED"
},
{
"fact": "本金 100,000.00；真成交 69 笔（status=filled）；台账中被风控拦掉 145 笔（status=suppressed，不参与回放）；独立复算现金 61,698.00；负持仓 无；对外声明 cash=61698.0 negative_positions={}",
"facts": null,
"probe": "P01",
"repro": "python scripts/probes/p01_account_truth.py",
"title": "模拟账户真值自洽",
"verdict": "GREEN"
},
{
"fact": "台账 69 条；可比对 68 条；不一致 0 条；不解析 1 条",
"facts": null,
"probe": "P02",
"repro": "python scripts/probes/p02_params_vs_source.py",
"title": "参数台账与真源一致（可比对部分）",
"verdict": "GREEN"
},
{
"fact": "包 24 个 → 已开发 **3 套策略**（strategy_type 3 种：{'ma_cross': 14, 'breakout': 6, 'pool_rotation': 4}）；用途分级：test_scaffold 3 套（测试脚手架）/ production 0 套（可交付）/ 未登记 0 套；包级 logic_class 分布 {'test_scaffold': 24}；distinct config_sha256 = 20；rank 分布 {'official': 15, 'draft': 9}；供给口径：24 个包目录 / 20 份不同配置 / 20 个计供给 / 4 个复制件 ['P20261130-C-0013', 'P20261201-C-0001', 'P20261201-C-0002', 'P20261201-C-0003']；strategy_type 硬编码 0 处 []",
"facts": null,
"probe": "P03",
"repro": "python scripts/probes/p03_strategy_diversity.py",
"title": "24 个包目录 = 20 份计供给配置（另 4 个复制件已标身份），已开发 3 套策略（用途 test_scaffold 测试脚手架），可交付生产 0 套",
"verdict": "GREEN"
},
{
"fact": "第 57 轮：recheck 判 closed 8 条；无非交付条目需剔除，可交付闭环 8 条；result.closed_count = 8；result.closed 数组长度 = 8；probe_report.red 集合 = ['P06', 'P11', 'P24']；result.probe.red 集合 = ['P06', 'P11', 'P24']（比对时两侧剔除自指 P04）",
"facts": null,
"probe": "P04",
"repro": "python scripts/probes/p04_ledger_reconcile.py",
"title": "四本账闭环数一致且 probe.red 集合一致",
"verdict": "GREEN"
},
{
"fact": "行情最新日 2023-12-29；日历覆盖到 2026-12-04；日历交易日 3623 天",
"facts": null,
"probe": "P05",
"repro": "python scripts/probes/p05_calendar_freshness.py",
"title": "交易日历覆盖最新行情日",
"verdict": "GREEN"
},
{
"fact": "解析 11 个登记文件 2481 条记录（坏行跳过 0），31 个真源、1725 条可比间隔：baidu_gst: 可比0/最低间隔None/声明1.0, bse: 可比15/最低间隔1.0/声明1.0, cctv: 可比0/最低间隔None/声明1.0, cffex: 可比4/最低间隔1.0/声明1.0, chinabond: 可比0/最低间隔None/声明1.0, chinamoney: 可比15/最低间隔1.0/声明1.0, cls: 可比8/最低间隔17.781/声明1.0, cnindex: 可比30/最低间隔1.0/声明1.0, cninfo: 可比1/最低间隔10.875/声明1.0, csindex: 可比0/最低间隔None/声明1.0, czce: 可比4/最低间隔1.0/声明1.0, em_datacenter: 可比8/最低间隔15.531/声明1.5, em_push2: 可比18/最低间隔1.36/声明1.5/违规2(2026-11-30.jsonl:gap=1.36<mi=1.5;2026-11-30.jsonl:gap=1.391<mi=1.5), em_reportapi: 可比0/最低间隔None/声明1.5, gfex: 可比4/最低间隔1.0/声明1.0, ine: 可比1/最低间隔1.0/声明1.0, pbc: 可比0/最低间隔None/声明1.0, sge: 可比0/最低间隔None/声明1.0, shfe: 可比1/最低间隔1.0/声明1.0, sina: 可比18/最低间隔0.297/声明0.3/违规3(2026-11-30.jsonl:gap=0.297<mi=0.3;2026-11-30.jsonl:gap=0.297<mi=0.3), sse: 可比0/最低间隔None/声明1.0, sseinfo: 可比30/最低间隔1.0/声明1.0, stats: 可比0/最低间隔None/声明1.0, sw: 可比0/最低间隔None/声明1.0, szse: 可比1272/最低间隔0.985/声明1.0/违规1(2026-11-30.jsonl:gap=0.985<mi=1.0), tdx: 可比30/最低间隔0.047/声明0.0, tencent: 可比258/最低间隔0.25/声明0.25, ths_basic: 可比0/最低间隔None/声明1.0, ths_hot: 可比0/最低间隔None/声明1.0, ths_hsgt: 可比8/最低间隔5.594/声明1.0, wallstreetcn: 可比0/最低间隔None/声明1.0；其中 6 条为修复前历史违规，已按（文件名,sid）登记豁免（logs/ratelimit/_historical_waiver.json，条目带 reason+evidence+accepted_by）：em_push2×2（2026-11-30.jsonl:gap=1.36<mi=1.5;2026-11-30.jsonl:gap=1.391<mi=1.5）；sina×3（2026-11-30.jsonl:gap=0.297<mi=0.3;2026-11-30.jsonl:gap=0.297<mi=0.3）；szse×1（2026-11-30.jsonl:gap=0.985<mi=1.0）",
"facts": null,
"probe": "P07",
"repro": "python scripts/probes/p07_ingest_rate_audit.py",
"title": "采集端限速审计（实际间隔 ≥ min_interval）",
"verdict": "GREEN"
},
{
"fact": "最新已收盘交易日 T=2026-12-03（阈值：now > T 15:30，now=2026-12-04 10:31）；f_daily 最新行 2026-12-03（共 313 行）；日历交易日 3623 天",
"facts": null,
"probe": "P08",
"repro": "python scripts/probes/p08_f_daily_freshness.py",
"title": "f_daily 覆盖最新已收盘交易日",
"verdict": "GREEN"
},
{
"fact": "1 个包：b\\packages\\P20261201-B-0002\\package.json: 8键/G2=RETIRED；b/batch.py 源头写入标记存在=True",
"facts": null,
"probe": "P09",
"repro": "python scripts/probes/p09_emit_kh_gates.py",
"title": "emit_kh 出包 8 键 G 门块",
"verdict": "GREEN"
},
{
"fact": "扫描 125 条裁定（阈值 ≥75）；boss_answer 含「待老板」且 applied=true 的违规 0 条",
"facts": null,
"probe": "P10",
"repro": "python scripts/probes/p10_ruling_honesty.py",
"title": "裁定诚实性（待老板却 applied=true）",
"verdict": "GREEN"
},
{
"fact": "loop_state.must_carry 19 条（str 形态 19 条）：['HR109-SELL-SIDE', 'HR43-C3-NOEVID', 'HR69-EVIDENCE-RUNTIME', 'LEDGER-C2-INVERSION', 'LEDGER-P04-NONDELIV', 'MC-P11-OBS', 'NF56-HR-56', 'R50-06', 'R50-07', 'R56-CAL-SELFPROOF-REST', 'R56-DAILY-HIST-CAP', 'R56-G28-SELFREF', 'R56-HR107-112-CONTRA', 'R56-HR32-KHPLAN-SHA', 'R56-HR37-FRESH-BYPASS', 'R56-HR68-OVERVIEW-PROOF', 'R56-NEW-SCRIPTS-UNWIRED', 'R56-P11-F-DRY-HIST', 'RULING-EVIDENCE-22']；上轮 result must_carry_next 0 条：[]；check_lost_issues：str 形态分支在（兼容修复已落）；G17 loop_gate：str 形态分支在（兼容修复已落）；端到端：19 条 must_carry 全部在账（issues_57.json 或上轮 closed）",
"facts": null,
"probe": "P12",
"repro": "python scripts/probes/p12_must_carry_wiring.py",
"title": "must_carry 接线完整性（str 形态不被静默忽略）",
"verdict": "GREEN"
},
{
"fact": "登记簿含 human_rulings 全部 125 条 id（含锚点 HR-03/HR-15）；主验 exit=0：PASS：76/76 条参数都有 decision_ref，basis_kind 合法，decision 类引文可在裁定原文逐字搜到；反例必败：decision_ref 改 HR-999999 → exit=1 且点名 anomaly.sources_registry",
"facts": null,
"probe": "P13",
"repro": "python scripts/probes/p13_decision_ref_resolves.py",
"title": "参数 decision_ref 可回搜（登记簿 BOM 假红修复 + 反例必败）",
"verdict": "GREEN"
},
{
"fact": "真账（status=filled，69 笔，末日 2026-11-16）：2026-11-12 → 2026-11-16 权益 107700.8，盈亏 -28.00 元；看板（ui/api/adapt_overview cards[0]）：-28.00 元",
"facts": null,
"probe": "P14",
"repro": "python scripts/probes/p14_board_pnl_vs_filled.py",
"title": "看板今日盈亏与真账一致",
"verdict": "GREEN"
},
{
"fact": "breadth 末行=2026-12-03（当日可得=True）；f_daily 末行=2026-12-03；baostock 可用=True（login ok，当日指数行数=1）",
"facts": null,
"probe": "P15",
"repro": "python scripts/probes/p15_f_failure_attribution.py",
"title": "F 步已产出当日因子",
"verdict": "GREEN"
},
{
"fact": "切分点 2023-12-29（来源 yaml）；研发出目录 2 个行情 csv 全在切分点之内；审计 tape 1225 行 / 693 行越界（原样保留）；越界数据喂 loader 抛 BarsConfigError；三处切分点同为 2023-12-29",
"facts": {
"audit_tape_last": "2026-11-13",
"audit_tape_over": 693,
"audit_tape_rows": 1225,
"cutover": "2023-12-29",
"cutover_source": "yaml",
"cutover_trio": {
"data_root": "2023-12-29",
"engine.panel.TRAIN_END": "2023-12-29",
"engine.pool.OUT_END": "2023-12-29"
},
"loader_raises_on_over": true,
"quote_csv_scanned": 2,
"stray_files": 0
},
"probe": "P16",
"repro": ".venv/Scripts/python.exe scripts/probes/p16_dev_input_isolation.py",
"title": "研发输入的切分点隔离",
"verdict": "GREEN"
},
{
"fact": "通道 本机 CSV（人工下单）（channel=local_csv, live=False, execution=manual）；快照 limits_20261203.json：硬顶 40%、档位 L3、单票上限 0.2125、分析 8 条、档位有效=False",
"facts": null,
"probe": "P17",
"repro": "python scripts/probes/p17_trade_channel.py",
"title": "交易通道与限制/计划/分析快照",
"verdict": "GREEN"
},
{
"fact": "c/work 下 31 份 config.json，其中未校验 0 份；预览默认取 mtime 最新一份 = c/work/d3ac29c4ea8c/config.json；c/drafts 下自由文本产物 5 份",
"facts": {
"configs": 31,
"draft_configs": 5,
"violations": 0
},
"probe": "P18",
"repro": "python scripts/probes/p18_draft_isolation.py",
"title": "未校验产物与正式预览已隔离",
"verdict": "GREEN"
},
{
"fact": "① 区间生效：nav 长度与全期不同 → ok（full=69 / window(2026-09-08~2026-10-16)=23）；② 区间边界：窗口内日期全在 [from,to] → ok（窗口 23 个点；越界 0 个 []）；③ 非法日期显式拒绝（interval_error 非空） → ok（interval_error=\"from='2026-13-99' 不是 YYYY-MM-DD，拒绝静默忽略（区间不会自动退回全期）\"）",
"facts": null,
"probe": "P19",
"repro": "python scripts/probes/p19_interval_params.py",
"title": "区间参数真的生效且非法输入被拒绝",
"verdict": "GREEN"
},
{
"fact": "① title 不含品牌名 → ok（违规 0 页：无）；② 页面内品牌名 ≤1 次 → ok（超限 0 页：无）；③ title 是短名（非空、非纯分隔符） → ok（异常 0 页：无）",
"facts": null,
"probe": "P20",
"repro": "python scripts/probes/p20_title_brand_dup.py",
"title": "页面标题只写短名，品牌名全页最多 1 次",
"verdict": "GREEN"
},
{
"fact": "① 有效档数声明与实测一致 → ok（trim/reject 声明值全部等于重算值）；② 退化档位必须点名 → ok（全部 |Δ|<1pp 的相邻档均已列入 degenerate_pairs）；③ 页面渲染「有效档位」 → ok（risk.html 含 effective_levels=True / 有效档位=True）",
"facts": null,
"probe": "P21",
"repro": "python scripts/probes/p21_exposure_ladder.py",
"title": "敞口档位控件如实声明有效档数并显示退化档",
"verdict": "GREEN"
},
{
"fact": "① 每块都有 data_date/date_src/behind_days/freshness → ok（7 块四个键齐全）；② date_src 只允许 path/mtime/None → ok（全部合法）；③ worst_behind_days == 各块最大值（现算对撞） → ok（声明=8 / 现算=8）；④ 整体落后数不小于最差块，或已暴露 worst_block → ok（参照日 2026-12-03（api/overview.latest_artifact_date）；整体 staleness.behind_days=1；worst=8）；⑤ 今日有数据的块数单独给出且与逐块一致 → ok（today_data_count=4 / 逐块合计=4 / without_today=3）",
"facts": null,
"probe": "P22",
"repro": "python scripts/probes/p22_overview_staleness.py",
"title": "每块落后天数单独可查，整体结论按最差块报",
"verdict": "GREEN"
},
{
"fact": "① 首屏 p50 ≤ 阈值 → ok（p50=107.0 ms（阈值 300）；5 次=93/95/107/110/108）；② 缓存真命中 → ok（连续 3 次调用 hits +3（要求 ≥2））；③ 缓存值 = 现场重算值 → ok（cached=2026-12-03/2026-12-04/stale=1 vs fresh=2026-12-03/2026-12-04/stale=1）",
"facts": null,
"probe": "P23",
"repro": "python scripts/probes/p23_overview_latency.py",
"title": "总览首屏走指纹缓存，且缓存值等于现场重算值",
"verdict": "GREEN"
},
{
"fact": "journal 30 次写入，跟踪 {'human_rulings.json': 0, 'issues_53.json': 46, 'recheck_53.json': 46, 'result_53.json': 41, 'evidence_r53.json': 0, 'loop_state.json': 0, 'result_55.json': 13}，无 id 消失",
"facts": {
"lost": 0,
"records": 30
},
"probe": "P25",
"repro": "python scripts/probes/p25_ledger_lost_update.py --selftest",
"title": "账本不许被并发写入抹掉条目",
"verdict": "GREEN"
},
{
"fact": "applied=78（runtime 39 / 其余已声明 decision_only 39），欠账 11 条全在 state\\loop\\ruling_evidence_56.json",
"facts": null,
"probe": "P26",
"repro": "python scripts/probes/p26_ruling_scope_truth.py",
"title": "「已执行」与证据一致，欠账条目全部机读在册",
"verdict": "GREEN"
},
{
"fact": "卡片三个数字位 id 齐全、无裸数字、JS 均有赋值；接口 tu={\"verdict\": \"TU_READY\", \"pkg_dirs\": 24, \"distinct_config_sha\": 20, \"distinct_strategy_type\": 3, \"strategy_counts\": {\"ma_cross\": 14, \"breakout\": 6, \"pool_rotation\": 4}, \"blocked_reasons\": [], \"src\": \"s",
"facts": null,
"probe": "P27",
"repro": "python scripts/probes/p27_page_numbers_live.py",
"title": "供给三数全部由接口注入，页面上没有裸数字",
"verdict": "GREEN"
},
{
"fact": "日历 max=2026-12-04（meta.generated_at=2026-12-04 09:20:15）｜已产出因子 max=2026-12-03（d/out/f_daily.parquet）｜今天 2026-12-04｜日历落后因子 0 天 / 落后今天 0 天",
"facts": {
"cal_lag_days": 0,
"cal_max": "2026-12-04",
"factor_max": "2026-12-03"
},
"probe": "P28",
"repro": "python scripts/probes/p28_calendar_vs_output.py",
"title": "交易日历不落后于已产出因子，且未停更",
"verdict": "GREEN"
},
{
"fact": "正式账 10 份（已核 10 份，单日步数对照 ORDER=9 步）；子集账 1 份 ['2026-12-04.partial.json']；源码分支 out_p is None=在 / subset 计算=在",
"facts": null,
"probe": "P29",
"repro": "python scripts/probes/p29_partial_ledger.py",
"title": "正式账只由全量跑产生，子集运行另落 .partial.json",
"verdict": "GREEN"
},
{
"fact": "round=56；卡片 blocker 里的 PROBE：无；probe_report_56.json 的红集合：['P06', 'P11']",
"facts": null,
"probe": "P30",
"repro": "python scripts/probes/p30_card_probe_sync.py",
"title": "卡片 PROBE blocker 与探针红集合一致",
"verdict": "GREEN"
},
{
"fact": "scheduler 调 ensure_fresh=在；现场 check_due：is_trade=True can_trigger=False；calendar='skip（日历今天已构建，末日 2026-12-04）'",
"facts": null,
"probe": "P31",
"repro": "python scripts/probes/p31_scheduler_calendar.py",
"title": "调度器先自证日历再判交易日，建不出来时 fail-closed",
"verdict": "GREEN"
},
{
"fact": "端口 58924：200 + 中文命中 + 端口已释放，0.78s",
"facts": null,
"probe": "p32_board_launcher",
"repro": "python scripts/probes/p32_board_launcher.py",
"title": "看板启动器：能拉起 / 返回中文 / 端口释放",
"verdict": "GREEN"
},
{
"fact": "5 套主题 / 75 对比对 / 不达标 0；控制组 9 条全过",
"facts": null,
"probe": "p33_theme_contrast",
"repro": "python scripts/probes/p33_theme_contrast.py",
"title": "五套主题对比度（含组件背景与链接色）每轮真跑",
"verdict": "GREEN"
},
{
"fact": "kh_plan 指纹一致 24/24（漂移 0 / 缺 0）；limits 阶梯自洽",
"facts": null,
"probe": "p34_derived_truth",
"repro": "python scripts/probes/p34_derived_truth.py",
"title": "派生件与真源一致（kh_plan 指纹 / limits 阶梯）",
"verdict": "GREEN"
}
],
"round": 57,
"source": "state\\loop\\probe_report_57.json"
},
"endpoint": "probes/latest",
"job_id": null,
"job_started_at": null,
"method": "GET",
"ok": true,
"source": "real",
"ts": "2026-12-04 11:53:24"
},
"/api/theme/list": {
"data": {
"count": 5,
"default": "ink",
"themes": [
{
"desc": "低饱和青柠，长时间看不刺眼",
"id": "ink",
"label": "青柠暗色",
"scheme": "dark"
},
{
"desc": "紫主 / 绿健康 / 青刻度，带网格",
"id": "neon",
"label": "科幻霓虹",
"scheme": "dark"
},
{
"desc": "亮底冷灰，投屏与打印友好",
"id": "tool",
"label": "冷灰日间",
"scheme": "light"
},
{
"desc": "亮底暖纸，文档感",
"id": "paper",
"label": "暖纸文档",
"scheme": "light"
},
{
"desc": "蓝主 / 青健康，低刺激长看",
"id": "ocean",
"label": "深海蓝",
"scheme": "dark"
}
]
},
"endpoint": "theme/list",
"job_id": null,
"job_started_at": null,
"method": "GET",
"ok": true,
"source": "real",
"ts": "2026-12-04 11:53:24"
}
};
window.__NJ_SNAP_AT__ = "2026-12-04 11:53:25";
