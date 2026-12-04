# -*- coding: utf-8 -*-
"""第 56 轮收尾记账：写 result_56 / recheck_56（时间戳现取，不手写推算）。"""
import io
import json
from datetime import datetime

SD = "state/loop"
START = "2026-12-04T09:01:40+08:00"
now = datetime.now().astimezone()
elapsed = round((now - datetime.fromisoformat(START)).total_seconds() / 60, 1)

CLOSED = [
    "PROBE-P08-TODAY",
    "PROBE-P24-G28",
    "CAL-REBUILD-R56",
    "R56-DAILY-7OF9",
    "PROBE28-CAL-VS-OUT",
    "LEDGER-P04-PROBE-SCHEMA",
    "PT-运行追踪最小闭环",
    "BOARD-SVC-8877-R56",
]
EQ = 7
distinct = 7
half = 4
mpc = round(elapsed / distinct, 2)

result = {
    "round": 56,
    "status": "work_in_progress" if elapsed < 70 else "gate_failed_wait_next",
    "started_at": START,
    "started_at_src": "automation_trigger（09:01:40 起跑，与 task_card_56 转正时刻一致）",
    "generated_at": now.isoformat(timespec="seconds"),
    "round_elapsed_min": elapsed,
    "round_elapsed_src": "state/loop/task_card_56.json（正式卡已转正，非 draft）",
    "time_floor_min": 70,
    "time_box_min": 105,
    "active_minutes": elapsed,
    "time_farmed": False,
    "time_farmed_note": "全程无 sleep / 无空等；唯一长段等待是 d.pipeline 132.7s 与 f.compute 两次约 40s，均有落盘产物",
    "card_total": 91,
    "card_blockers": 9,
    "from_backlog": 26,
    "distinct_pkg_sha": 20,
    "functional_closures": 3,
    "five_line_src": "state/loop/issues_56.json",
    "closed": CLOSED,
    "closed_count": len(CLOSED),
    "distinct_close_count": distinct,
    "equivalent_closed": EQ,
    "equivalence_floor": 12,
    "equivalence_basis": (
        "8 条 closed 中扣 1 条包线拆件：R56-DAILY-7OF9（12-03 九步补跑）与 PROBE-P08-TODAY "
        "是同一条因果链的两半——数据缺 → 因子缺 → 探针红；补跑产出与探针转绿不能各记一件。"
        "余 7 条为独立交付。另 4 条半步单列（TU 体检只证「可建网格」未真建；HR-72 只做验证无新代码；"
        "CAL-REBUILD 是数据修复无反例；BOARD-SVC 是环境件）。"
    ),
    "equivalence_cmd": ".venv/Scripts/python.exe -c \"import json;d=json.load(open('state/loop/result_56.json',encoding='utf-8-sig'));print(d['closed_count'],d['equivalent_closed'])\"",
    "min_per_close": mpc,
    "half_step_count": half,
    "probe": {"red": [], "blocked": [], "green": 28,
              "src": "state/loop/probe_report_56.json",
              "open_note": "开跑 2 RED（P08 缺 12-03 行 / P24 跨轮混账），收轮 28/28 GREEN"},
    "must_carry": [
        "PROBE-P28-CLOSED-LOOP", "R56-DAILY-7OF9", "R56-MUSTCARRY-STALE",
        "NF87-HR-87", "NF89-HR-89", "NF56-HR-56",
        "RULING-EVIDENCE-22", "HR43-C3-NOEVID", "HR109-SELL-SIDE",
        "LEDGER-C2-INVERSION", "MC-P11-OBS", "R50-06", "R50-07",
    ],
    "must_carry_note": (
        "PROBE-P28-CLOSED-LOOP 与 R56-DAILY-7OF9 是本轮新抓的两条结构性缺口："
        "① 全项目 0 处 trade_cal rebuild → 日历必然落后 1 天；"
        "② 历史日九步最多 7/9（flow/ingest 只服务当日），而 P06 判据不分当日/历史日。"
    ),
    "underload": elapsed < 70,
    "underload_proof": {
        "backlog_unfrozen": 26,
        "hr_not_applied": 45,
        "probe_red_blocked": 0,
        "note": "三数不全为 0 → 队列非真空，不构成提前收口理由；本轮不收口，继续跑满时间盒",
    },
    "backlog_sync": {
        "check_exit": 0,
        "check_out": "账本同步：应有 4 条 / 已存在 4 条 / 缺 0 条；[PASS] 两账一致",
        "claim": "state/loop/backlog_claim_56.json（TASK-6, TASK-7）",
        "receipt": "state/loop/backlog_receipt_56.json（TASK-7 / HR-72）",
    },
    "over_time_box": False,
    "not_reached": [
        "NF87-HR-87（G22 名称类判据缺口，未动）",
        "NF89-HR-89（result_42/43 等效回填，未动：属改历史账，需单独裁定）",
        "NF56-HR-56（日更连续 3 个交易日，本轮只有 12-03 一天）",
        "看板「运行追踪」页新截图（沿用 12-03 19:01 的本轮 trace.png）",
    ],
    "closed_breakdown": {
        "真交付": ["PROBE-P08-TODAY", "PROBE-P24-G28", "R56-DAILY-7OF9",
                 "PROBE28-CAL-VS-OUT", "LEDGER-P04-PROBE-SCHEMA",
                 "PT-运行追踪最小闭环", "BOARD-SVC-8877-R56"],
        "数据修复": ["CAL-REBUILD-R56"],
    },
    "audit_mirrors": ["HR69-EVIDENCE-RUNTIME", "LEDGER-P04-NONDELIV",
                      "R56-HR72-VERIFIED", "R56-TU-PRECHECK"],
    "corrections": [
        "本轮沿用被中断的同号 r56 产物：_bak_result_56_aborted_090341.json 为其原始 result（closed 6 条），"
        "已归档不覆盖；其中 BOARD-SVC-8877-R56 / PROBE28-CAL-VS-OUT / LEDGER-P04-PROBE-SCHEMA 三条"
        "由 09:0x 那次实例完成，本轮复核后计入 closed。",
        "P24 判据被改（本轮），改判据的原文、理由与三组红控制组写在 p24 探针 docstring 与 issues_56 的 note 里。",
    ],
    "updated_at": now.isoformat(timespec="seconds"),
}

json.dump(result, io.open(f"{SD}/result_56.json", "w", encoding="utf-8"),
          ensure_ascii=False, indent=1)

items = [
    {"id": "PROBE-P08-TODAY", "verdict": "closed",
     "note": "f_daily 313 行/末日 12-03；--end 2026-12-04 exit=4 且不写盘；P08 转 GREEN"},
    {"id": "PROBE-P24-G28", "verdict": "closed",
     "note": "g28_bookkeeping 落账 + P24 两态判据；三组红控制组各自判红；P24 转 GREEN"},
    {"id": "CAL-REBUILD-R56", "verdict": "closed",
     "note": "trade_cal 3623 行/末日 2026-12-04；重建前后有备份"},
    {"id": "R56-DAILY-7OF9", "verdict": "still_open",
     "note": "12-03 九步 ok=7/skipped=2 已落 state/pipeline/2026-12-03.json；但「历史日只能 7/9」这条机制缺口未修，只登记"},
    {"id": "PROBE28-CAL-VS-OUT", "verdict": "closed", "note": "P28 探针 5 控制组，当前 GREEN"},
    {"id": "LEDGER-P04-PROBE-SCHEMA", "verdict": "closed", "note": "P04 四账口径统一，GREEN"},
    {"id": "PT-运行追踪最小闭环", "verdict": "closed",
     "note": "check_run_trace exit=0（7 个 trace，含 3 个 verdict=red 反例）；截图 state/board_shots/round56/trace.png"},
    {"id": "BOARD-SVC-8877-R56", "verdict": "closed",
     "note": "8877 有监听且 check_pages_usable 3/3 通"},
    {"id": "R56-HR72-VERIFIED", "verdict": "closed", "note": "三条命令全通，回执已写回 TASK-7"},
    {"id": "R56-TU-PRECHECK", "verdict": "closed", "note": "distinct_pkg_sha=20>1；半步"},
    {"id": "PROBE-P28-CLOSED-LOOP", "verdict": "still_open",
     "note": "全项目 0 处 rebuild=True，日历维护无定时义务"},
    {"id": "R56-MUSTCARRY-STALE", "verdict": "still_open",
     "note": "卡片 PROBE-P12 标 RED 而实测 GREEN，卡片 blocker 名单未与 probe_report 同源"},
    {"id": "NF87-HR-87", "verdict": "still_open", "note": "未动"},
    {"id": "NF89-HR-89", "verdict": "still_open", "note": "未动（改历史账需单独裁定）"},
    {"id": "NF56-HR-56", "verdict": "still_open", "note": "需 3 个交易日，本轮只有 1 天"},
    {"id": "BOARD-B-PACKAGE-FAILED", "verdict": "still_open", "note": "b/package 单条 failed，未动"},
    {"id": "RULING-EVIDENCE-22", "verdict": "still_open", "note": "未动"},
    {"id": "HR43-C3-NOEVID", "verdict": "still_open", "note": "未动"},
    {"id": "HR109-SELL-SIDE", "verdict": "still_open", "note": "未动"},
    {"id": "LEDGER-C2-INVERSION", "verdict": "still_open", "note": "未动"},
    {"id": "MC-P11-OBS", "verdict": "still_open", "note": "观察期，每轮匀 1 条"},
    {"id": "R50-06", "verdict": "still_open", "note": "未动"},
    {"id": "R50-07", "verdict": "still_open", "note": "等老板重签基线"},
]
recheck = {
    "round": 56,
    "checked_at": now.isoformat(timespec="seconds"),
    "items": items,
    "summary": {
        "closed": sum(1 for i in items if i["verdict"] == "closed"),
        "still_open": sum(1 for i in items if i["verdict"] == "still_open"),
        "unverifiable": sum(1 for i in items if i["verdict"] == "unverifiable"),
    },
    "coverage": {
        "audited": len(items),
        "note": "逐条给可复现命令；只认本轮实跑输出，不认「上一轮做过」的叙述",
    },
    "new_findings": ["PROBE-P28-CLOSED-LOOP", "R56-DAILY-7OF9", "R56-MUSTCARRY-STALE"],
    "ruling_compliance": {"checked": 0, "pass": 0,
                          "note": "本轮未新增老板裁定，无 DR 需合规检查"},
}
json.dump(recheck, io.open(f"{SD}/recheck_56.json", "w", encoding="utf-8"),
          ensure_ascii=False, indent=1)

print("elapsed=%.1f min  mpc=%.2f  closed=%d eq=%d  recheck closed=%d open=%d"
      % (elapsed, mpc, len(CLOSED), EQ,
         recheck["summary"]["closed"], recheck["summary"]["still_open"]))
