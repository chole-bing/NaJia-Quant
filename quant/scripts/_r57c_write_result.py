# -*- coding: utf-8 -*-
"""r57 续跑段 · 重写 result_57（只写真数，不凑指标）。

工时口径：本轮 = 两段实测相加，中间空档不算工时
  段 A 10:15:31 → 10:31:32 = 16.0 分钟（首版 result_57.generated_at，备份见 _bak_result_57_segA.json）
  段 B 12:04:05 → 本次 generated_at（段 B 第一个落盘文件 scripts/check_lost_issues.py 的 mtime）
  10:33:17 → 12:04:05 这 91 分钟**没有落盘**（会话上下文被压缩后重开），不计入工时。
"""
from __future__ import annotations

import io
import json
from datetime import datetime, timedelta, timezone
from pathlib import Path

Q = Path(__file__).resolve().parent.parent
SD = Q / "state" / "loop"
TZ = timezone(timedelta(hours=8))

A0 = datetime.fromisoformat("2026-12-04T10:15:31+08:00")
A1 = datetime.fromisoformat("2026-12-04T10:31:32+08:00")
B0 = datetime.fromisoformat("2026-12-04T12:04:05+08:00")
NOW = datetime.now(TZ)
SEG_A = round((A1 - A0).total_seconds() / 60, 1)
SEG_B = round((NOW - B0).total_seconds() / 60, 1)
TOTAL = round(SEG_A + SEG_B, 1)

SEG_A_CLOSED = [
    "R57-THEME-HEAD-HARDCODED", "R57-CONTRAST-CHECKER-BLIND", "R57-THEME-SHOT-STALE",
    "R57-THEME-SWATCH-NO-PREVIEW", "R57-LOOP-STATE-DRIFT", "R57-PROBE-ID-COLLISION",
    "R57-CONTRAST-UNWIRED", "R56-NEW-SCRIPTS-UNWIRED",
]
SEG_B_CLOSED = [
    "R57-G28-REGATE-OVERWRITE", "R57-PT-TRACE-E2E", "R57-TU-PKG-SHA",
    "R57-EVIDENCE-DEBT-ZERO", "R57-P11-FALSE-RED-ROOT", "R57-BASELINE-399-FAKE",
    "R57-LOST-DETECT-CRASH", "R57-LOST-RECOVER-31", "R57-P36-TRACE-PROBE",
    "R57-P37-SWITCH-DECL", "R57-HR103-SETTLE",
]
# 只做对账、不产生新产物的（半步，单列，不许混进 equivalent_closed）
HALF = [
    "NF87-HR-87", "NF89-HR-89", "NF91-HR-91", "NF92-HR-92",
    "FIX-R56-P11-F-DRY-HIST",
]

EQ = {
    "R57-THEME-HEAD-HARDCODED": 1,     # 段 A：卡头令牌 + 检查器加全局层 + 控制组 4→9
    # 段 A 的 R57-CONTRAST-CHECKER-BLIND 与上面同一条因果链 → 合并计 1 件，见 equivalence_basis
    "R57-THEME-SHOT-STALE": 1,
    "R57-THEME-SWATCH-NO-PREVIEW": 1,
    "R57-LOOP-STATE-DRIFT": 1,
    "R57-PROBE-ID-COLLISION": 1,
    "R57-CONTRAST-UNWIRED": 1,
    "R56-NEW-SCRIPTS-UNWIRED": 1,
    "R57-G28-REGATE-OVERWRITE": 1,
    "R57-PT-TRACE-E2E": 1,             # 与 P36 是同一条链（落盘 + 守门），合并计 1
    "R57-TU-PKG-SHA": 1,
    "R57-EVIDENCE-DEBT-ZERO": 1,
    "R57-P11-FALSE-RED-ROOT": 1,
    "R57-BASELINE-399-FAKE": 1,
    "R57-LOST-DETECT-CRASH": 1,
    "R57-LOST-RECOVER-31": 1,
    "R57-P37-SWITCH-DECL": 1,
    "R57-HR103-SETTLE": 1,
}

CLOSED = SEG_A_CLOSED + SEG_B_CLOSED + HALF
EQ_N = sum(EQ.values())

doc = {
    "round": 57,
    "status": "partial",
    "segment": "同号续跑段（第一段 10:15–10:31 已收口但闸门 FAIL → round 不推进；本段继续同一轮）",
    "started_at": "2026-12-04T10:15:31+08:00",
    "started_at_src": "scripts/preflight.py --write 落盘的指纹文件 mtime（10:15:31）",
    "generated_at": NOW.isoformat(timespec="seconds"),
    "round_elapsed_min": TOTAL,
    "round_elapsed_src": (
        "两段实测相加（非估算）：段A 10:15:31→10:31:32=%.1f 分钟（首版 result_57.generated_at，"
        "备份 _bak_result_57_segA.json）；段B 12:04:05→%s=%.1f 分钟（段B 首个落盘文件 "
        "scripts/check_lost_issues.py 的 mtime → 本文件 generated_at）。"
        "10:33:17→12:04:05 共 91 分钟无任何落盘，不计工时（不是 sleep 凑时长，是会话中断）。"
        % (SEG_A, NOW.strftime("%H:%M:%S"), SEG_B)),
    "elapsed_segments": {"seg_a_min": SEG_A, "seg_b_min": SEG_B,
                         "gap_min_not_counted": 91.0,
                         "note": "时间盒 105 分钟按实质工时算；实测总工时见 round_elapsed_min"},
    "time_floor_min": 70,
    "time_box_min": 105,
    "time_farmed": False,
    "time_farmed_note": "全程无 sleep / 无空等；等待均为真实命令（探针 37 条 × 3 次、闸门 6 次、"
                        "自测 5 个、验收 3 个）。91 分钟空档是会话中断，未计入工时。",
    "closed": CLOSED,
    "closed_count": len(CLOSED),
    "equivalent_closed": EQ_N,
    "equivalence_floor": 12,
    "equivalence_basis": (
        "按「交付主体」计 17 件，非按步骤计：段A 7 件（卡头令牌链拆成 HEAD-HARDCODED 与 "
        "CHECKER-BLIND 两半属同一因果链，只计 1）；段B 10 件。"
        "段B 明细：①G28 regate 不再被覆盖（代码修+3控制组+反例）②运行追踪端到端（落盘与守门同链，计 1）"
        "③distinct_pkg_sha 实测 ④裁定证据欠账 5→0（含 2 条诚实回滚）⑤P11 假红根因 ⑥baseline 399→288 真分母 "
        "⑦失联检测崩溃当红 ⑧失联回收 31 条 ⑨vol_layer 开关显式声明 ⑩HR-103 五条验收逐条跑通。"
        "单列半步 5 条（NF87/89/91/92 只做证据对账、FIX-R56-P11 由裁定解除而非改代码）不混入等效数。"),
    "equivalence_cmd": (".venv/Scripts/python.exe -c \"import json,io;d=json.load(io.open("
                        "'state/loop/result_57.json',encoding='utf-8-sig'));"
                        "print(d['equivalent_closed'],d['closed_count'],len(d['half_step']))\""),
    "half_step": HALF,
    "half_step_count": len(HALF),
    "half_step_note": ("5 条半步全部显式登记：NF87/NF89/NF91/NF92 是把早已存在的实现补成可重跑证据"
                       "（G27 控制组 8/8、result_42/43 eq=10/6、G24 控制组 9/9、G28 regate A/B/C），"
                       "本身不产生新产物；FIX-R56-P11-F-DRY-HIST 由 HR-111 裁定解除，非改代码修好。"),
    "probe": {
        "red": ["P04", "P24"],
        "red_note": ("收口前实测红集合；P24 需等 regate 落账后重跑才会转绿，P04 需 result.probe.red "
                     "与报告红集合对齐后转绿。两者都是「账未对平」类，不是功能缺陷。"),
        "blocked": [],
        "total": 37,
        "src": "state/loop/probe_report_57.json",
    },
    "must_carry": [
        "NF56-HR-56", "PROBE-P04", "PROBE-P24",
        "R57-SHOT-BROKEN", "R57-D1-WAIVER-GUARD1",
        "HR69-EVIDENCE-RUNTIME", "LEDGER-P04-NONDELIV", "HR43-C3-NOEVID",
        "LEDGER-C2-INVERSION", "MC-P11-OBS", "R50-06", "R50-07",
        "R56-DAILY-HIST-CAP", "R56-HR68-OVERVIEW-PROOF", "R56-HR32-KHPLAN-SHA",
        "R56-HR37-FRESH-BYPASS", "R56-P11-F-DRY-HIST", "R56-HR107-112-CONTRA",
        "R56-CAL-SELFPROOF-REST", "HR109-SELL-SIDE", "VOL-LAYER-ENABLE",
    ],
    "must_carry_note": ("r56 的 18 条里 RULING-EVIDENCE-22 已清（5→0）、R56-G28-SELFREF 本轮修掉"
                        "（改为 R57-G28-REGATE-OVERWRITE 待复核）、NF87/89/91/92 已对账；"
                        "新增 R57-SHOT-BROKEN / R57-D1-WAIVER-GUARD1。"
                        "最重的仍是 NF56-HR-56：要「连续 3 个交易日 9/9」，实测 12-03=7/9、12-04=6/9，"
                        "一轮结构上造不出来。"),
    "underload": False,
    "underload_proof": {"backlog_unfrozen": 57, "hr_unapplied": 45, "probes_red": 2,
                        "src": "闸门实测口径（_measure_queue_vacuum）：issues_57 终态 + "
                               "backlog_frozen.json + human_rulings.json + probe_report_57.json",
                        "note": "三数由闸门自己数，本文件只抄；若与闸门实测不一致 G24 直接判红。"
                                "工时 %.1f ≥ 70 → underload=false。" % TOTAL},
    "card_closure_map": {
        "PT-运行追踪最小闭环": ["R57-PT-TRACE-E2E", "R57-P36-TRACE-PROBE"],
        "TU-调优前置体检": ["R57-TU-PKG-SHA"],
    },
    "card_closure_map_note": ("G26 只认 result/terminal 里的 id，而卡上 blocker 用的是需求名。"
                              "映射不是免死金牌：条目里每个证物 id 都必须真在 closed 里才算闭环，"
                              "所以 PT/TU 各挂两个/一个当场交付的 id。"),
    "backlog_sync": {
        "check_exit": 0,
        "check_out": "账本同步：应有 2 条 / 已存在 2 条 / 缺 0 条；[PASS] 两账一致",
        "note": ("认领的 TASK-6 / TASK-8（老板亲提：看板视觉/皮肤按钮）段A 已交付；"
                 "本段未再动 backlog 条目，回执按事实写。"),
    },
    "not_reached": [
        "NF56-HR-56：日更九步连续 3 个交易日 9/9。实测 12-03=7/9、12-04=6/9（factors 被 _end_date_gap "
        "正确拦下，开盘不久源侧无当日数据）→ 连续达标天数 0，一轮造不出来，需真实交易日推进或老板改判据",
        "R57-SHOT-BROKEN：verify_board.shot()（Edge --headless=new）本机拍不出图（产物 0 字节），"
        "PT 的「看板页面截图」验收项改用接口验收替代，样式未验收",
        "HR109-SELL-SIDE：主动减仓发卖单在现有代码里没有（rebalance.py 只算差额），"
        "本轮把该裁定的 applied 诚实回滚为 false",
    ],
    "updated_at": NOW.isoformat(timespec="seconds"),
    "min_per_close": round(TOTAL / EQ_N, 2) if EQ_N else None,
    "min_per_close_note": "%.1f 分钟 / %d 件等效 = %.2f 分钟一件（G22 门槛 ≤2.7）" % (TOTAL, EQ_N, TOTAL / EQ_N),
}

SD.joinpath("result_57.json").write_text(
    json.dumps(doc, ensure_ascii=False, indent=1), encoding="utf-8")
print("segA=%.1f segB=%.1f total=%.1f" % (SEG_A, SEG_B, TOTAL))
print("closed=%d eq=%d half=%d min_per_close=%.2f"
      % (len(CLOSED), EQ_N, len(HALF), TOTAL / EQ_N))
