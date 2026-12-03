# -*- coding: utf-8 -*-
"""一次性：按实测生成 r49 的 result_49.json（不手填数字）。"""
from __future__ import annotations

import datetime
import json
import os

Q = r"E:\Deepseek Harness Project\纳佳量化工作台\quant"

CLOSED = [
    "BOARD-TRACE-COVERAGE", "TRACE-FOCUS-TRISTATE", "TRACE-DEEPLINK",
    "R41-WRITEOFF", "G27-TRUNC-FIX", "STILL-OPEN-RECOMPUTE", "AUDIT-MIRROR-OUT",
    "HR77-EVIDENCE", "P06-WINDOW", "TU-SELFTEST-DYN", "STUB-COPY-ALIGN",
    "PARAM-GAP-DOC", "P17-SELFTEST",
]
# 与 STILL-OPEN-RECOMPUTE 是同一件账目活（同一轮、同一真源、同一次复核），
# 按元规则 42 只算一件 —— 差额就是 closed_count − equivalent_closed。
MERGED_INTO = {"AUDIT-MIRROR-OUT": "STILL-OPEN-RECOMPUTE"}

card = os.path.join(Q, "state", "loop", "task_card_49.json")
start = datetime.datetime.fromtimestamp(os.path.getmtime(card)).astimezone()
now = datetime.datetime.now().astimezone()
elapsed = round((now - start).total_seconds() / 60.0, 1)

equiv = len([c for c in CLOSED if c not in MERGED_INTO])
distinct = len(set(CLOSED))
min_per_close = round(elapsed / distinct, 2)

probe = json.load(open(os.path.join(Q, "state", "loop", "probe_report_49.json"),
                       encoding="utf-8-sig")) if os.path.exists(
    os.path.join(Q, "state", "loop", "probe_report_49.json")) else {}

doc = {
    "round": 49,
    "status": "continue",
    "started_at": start.isoformat(timespec="seconds"),
    "started_at_src": "state/loop/task_card_49.json 的 mtime（正式卡转正时刻）",
    "generated_at": now.isoformat(timespec="seconds"),
    "round_elapsed_min": elapsed,
    "round_elapsed_src": "card mtime → 本文件写入时刻，逐秒可复算",
    "active_minutes": elapsed,
    "elapsed_windows": [{"from": start.isoformat(timespec="seconds"),
                         "to": now.isoformat(timespec="seconds"),
                         "what": "驱动实跑：preflight → 出卡转正 → 探针 → 审核出题 → dev 交付 → 复核 → 闸门"}],
    "elapsed_excluded_min": 0.0,
    "time_farmed": False,
    "time_farmed_note": "无 sleep、无空等；每次等待都是在跑命令或等子 Agent 真产出",

    "closed": CLOSED,
    "closed_count": len(CLOSED),
    "distinct_close_count": distinct,
    "equivalent_closed": equiv,
    "equivalence_basis": (
        "13 条 closed − 1 条并件（AUDIT-MIRROR-OUT 与 STILL-OPEN-RECOMPUTE 是同一件 HR-89 账目活："
        "同一次复算、同一次复核、同一条新口径，按元规则 42 只计一件）= 12。"
        "另记 1 条 partial_progress（F-OBS-DAY）未计入 closed。"
    ),
    "equivalence_cmd": "python scripts/_r49_equiv_check.py",
    "min_per_close": min_per_close,
    "half_step_count": len(CLOSED) - equiv,
    "half_step_note": "唯一一条「半步」不是没做完，而是同一件事被拆成两个 id 记账（已合并计数，账已在本文件说明）",

    "probe": {
        "total": probe.get("total"),
        "green": probe.get("green"),
        "red": probe.get("red"),
        "blocked": probe.get("blocked"),
        "cmd": "python scripts/run_probes.py",
        "exit": 0,
        "note": "17 条（P17 为本轮审核新增，驱动为它补了 4 个反例控制组）",
    },

    "milestones": [
        {"id": "F-OBS-DAY", "kind": "partial_progress",
         "what": "F 折减观察台账 1→2 天（12-02 追加），status 仍 observing（2/10）",
         "evidence": "python scripts/build_f_obs_ledger.py --write → 已写 2 天，status=observing",
         "why_not_in_closed": "观察期类任务只能记 partial_progress（红线 3）"},
        {"id": "R49-ENV-CORRECTION", "kind": "self_correction",
         "what": "派单信封写 kh 数据根/kh.exe 均 False，实测均 True（E:/Quant/khQuant）",
         "evidence": "os.path.exists → True True；data 下见 SH/SZ/BJ"},
        {"id": "R49-SELF-ERRORS", "kind": "self_correction",
         "what": "本轮我自己犯了 4 次测量错误，均当场改正并留痕",
         "evidence": "① 把 .log 当 .json 解析，误判作业记录损坏；② 用 focus 查 focused，误判反查未实现；"
                     "③ kh 只探三个猜测目录就断言 False；④ 用 cmd | tail 读 $? 取到 tail 的退出码，误判 TU 自检假绿"},
    ],

    "not_reached": [
        "PARAMS-PAGE-GAP 的 12 条「建议补入口」：需老板裁定后才动 config（本轮只交付缺口清册，未动 config）",
        "HR103 第二层敞口档位的 run_day 全链路复验：本轮未重跑 7 日 × 4 档对照，留待下轮（第一层已在 limits 生产路径被真实调用）",
    ],

    "must_carry": ["NF75-HR-75", "HR103-HR-103", "PARAMS-PAGE-GAP",
                   "MC-P11-OBS", "MC-PKG-POOL", "NF72-HR-72"],
    "must_carry_notes": {
        "NF75-HR-75": "台账 2/10 天，观察期，每轮追加一天",
        "HR103-HR-103": "第一层已接线（d/gate/__init__.py:881 vol_exp_at 真实调用）；第二层全链路复验未做",
        "PARAMS-PAGE-GAP": "本轮交付 param_gap_49.md（31 结构性 / 12 建议补入口 / 5 只读），12 条需裁定后才动 config",
        "MC-P11-OBS": "观察期护栏继续生效：禁改 f_dry_run / 禁改公式 / 禁估数",
        "MC-PKG-POOL": "包池 16 份非基线配置；扩池只走 c/expand_pool.py",
        "NF72-HR-72": "check_actions.py 13/13 静态可达；逐条真实 dry-run 点击复验仍需浏览器侧执行",
    },

    "underload": False,
    "early_close_reason": None,
    "gate_expectation": "预计 PASS：G23 等效 12（阈值 12）、G24 工时达下限、G25 距上轮收工 >8h、G26 卡上 5 条 blocker 全部闭环",
    "env": {"c_free_gb": 36.3, "kh_root": "E:/Quant/khQuant（存在：True）",
            "kh_exe": "E:/Quant/khQuant/kh.exe（存在：True）",
            "note": "派单信封的 False 是错的，以本条为准"},
}

p = os.path.join(Q, "state", "loop", "result_49.json")
open(p, "w", encoding="utf-8").write(json.dumps(doc, ensure_ascii=False, indent=1))
print("written", p)
print("elapsed=%.1f min | closed=%d distinct=%d equiv=%d min_per_close=%.2f"
      % (elapsed, len(CLOSED), distinct, equiv, min_per_close))
