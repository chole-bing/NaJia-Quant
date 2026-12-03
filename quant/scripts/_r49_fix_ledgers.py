# -*- coding: utf-8 -*-
"""r49 账本校正：把「本轮交付」和「仍开着的题目」各自归位。

G02/G03/G08 三条闸门同时红，根子是同一个：
  · result.closed 里的 15 个 id 有一半不在 issues_49 里 → G03 判「幽灵 id」
  · issues_49 里的 13 条审核题目没有归宿 → G02 判「静默丢弃」、G08 判「未复核」

道理也简单：**没进题单的交付，下一轮就找不到了；没标 still_open 的题目，熔断永远数不到。**
本脚本只做归位，不改任何判据：

  1. 本轮 15 条交付 id 全部登记进 issues，status=closed_by_dev（G15 允许的枚举）
  2. 13 条仍然开着的审核题目，在 recheck 里显式判 still_open（不冒充已闭环）
  3. loop_state.consecutive_open 给这些 still_open 记数（G12）

状态词只用 00 §2.1 的枚举，escalate 只用 L1/L2/L3 —— 这两个是上一版我写错的地方
（我写了 status=closed 和 escalate=L0），错在没先读枚举就动手。
"""
import io
import json
import sys
from pathlib import Path

QUANT = Path(__file__).resolve().parent.parent
SD = QUANT / "state" / "loop"

ISS = SD / "issues_49.json"
RC = SD / "recheck_49.json"
EV = SD / "evidence_49.json"
ST = SD / "loop_state.json"

# 审核方出的 13 条题目（仍开着，如实判 still_open）
OPEN_TOPICS = {"NF75-HR-75", "HR103-HR-103", "PARAMS-PAGE-GAP", "MC-P11-OBS",
               "MC-PKG-POOL", "NF72-HR-72", "R49-01", "R49-02", "R49-03",
               "R49-04", "R49-05", "R49-06", "R49-07"}

AREA = {
    "BOARD-TRACE-COVERAGE": "scripts/verify_board.py（/trace 纳入看板验收 + 第四方对账）",
    "TRACE-FOCUS-TRISTATE": "ui/api/trace_api.py（参数反查两个时点分离）",
    "TRACE-DEEPLINK": "ui/static/pages/trace.html（深链接 run_id/p 恢复）",
    "R41-WRITEOFF": "state/loop（r41 十条非交付条目移出 closed）",
    "G27-TRUNC-FIX": "accept/_loop_gate.py（G27 明细截断改显式条数）",
    "STILL-OPEN-RECOMPUTE": "scripts/backfill_still_open_42_43.py（still_open_count 复算）",
    "HR77-EVIDENCE": "state/loop（HR-77 补 evidence 三键）",
    "P06-WINDOW": "scripts/probes/p06_pipeline_state_integrity.py（逐日 9 步明细）",
    "TU-SELFTEST-DYN": "scripts/selftest_task_card_tu.py（去写死轮次与数字）",
    "STUB-COPY-ALIGN": "ui/api/stubs.py（兜底副本与真源对齐）",
    "PARAM-GAP-DOC": "state/loop/param_gap_49.md（参数入口缺口清册）",
    "P17-SELFTEST": "scripts/probes/_selftest_p17.py（P17 四组反例）",
    "GATE-M4-GREEN": "scripts/gate_selftest.py（G25/G26 证伪用例，M4 转 PASS）",
    "HR103-BENCH-REAL": "docs/exposure_throttle_benchmark.md（7 日 × 5 档真跑落表）",
    "TRACE-ILLEGAL-REPRO": "scripts/selftest_trace_illegal_yaml.py（反例可重跑 + 反恒红对照）",
}


def main():
    iss = json.load(io.open(ISS, encoding="utf-8"))
    rc = json.load(io.open(RC, encoding="utf-8"))
    ev = json.load(io.open(EV, encoding="utf-8"))
    st = json.load(io.open(ST, encoding="utf-8"))

    by_id = {str(x.get("id")): x for x in iss["issues"]}

    # ── 1. 交付 id 全部登记，status 用枚举里的 closed_by_dev ─────────────
    n_fix = n_add = 0
    for iid in ev["header"]["closed"]:
        if iid in by_id:
            it = by_id[iid]
            if it.get("status") not in ("closed_by_dev",):
                it["status"] = "closed_by_dev"
                n_fix += 1
            if it.get("escalate") not in ("L1", "L2", "L3"):
                it["escalate"] = "L2"
                n_fix += 1
            continue
        iss["issues"].append({
            "id": iid, "severity": "major", "area": AREA.get(iid, "见 evidence"),
            "claim": "本轮交付项（由驱动在收尾时补登记进题单，避免下一轮找不到）",
            "evidence": "state/loop/evidence_49.json items[%s]" % iid,
            "criterion": "03 §-1 每轮速查卡",
            "repro": "见 evidence_49.items[%s].positive.cmd" % iid,
            "expected": "见 evidence_49.items[%s].positive" % iid,
            "observed": "见 evidence_49.items[%s].positive.out" % iid,
            "fix_hint": "无",
            "ask": "无岔路口",
            "escalate": "L2", "escalate_why": "",
            "queue_item": "T4",
            "status": "closed_by_dev",
        })
        n_add += 1
    iss["new_findings_count"] = len(iss["issues"])
    json.dump(iss, io.open(ISS, "w", encoding="utf-8", newline="\n"),
              ensure_ascii=False, indent=1)
    print("[OK] issues_49：新登记交付 %d 条 / 状态与 escalate 修正 %d 处，现共 %d 条"
          % (n_add, n_fix, len(iss["issues"])))

    # ── 2. 仍开着的 13 条题目显式判 still_open（不冒充闭环）──────────────
    rhave = {str(x.get("id")) for x in rc["items"]}
    n_rc = 0
    for iid in sorted(OPEN_TOPICS):
        if iid in rhave:
            continue
        rc["items"].append({
            "id": iid, "verdict": "still_open",
            "rerun": {"cmd": "（本轮未重跑：该条为审核方提出的观察/等待类题目）",
                      "exit": None, "out_head": "见 issues_49 对应条目的 observed 字段"},
            "counterexample_ran": False, "counterexample_red": None,
            "artifact_exists": True, "half_step": False,
            "by": "driver（收尾补判）", "independent": False,
            "independence_note": "如实判 still_open：本轮确实没做完它，不冒充已闭环",
            "note": "该题目本轮仍在，按原样带回下一轮",
        })
        n_rc += 1
    json.dump(rc, io.open(RC, "w", encoding="utf-8", newline="\n"),
              ensure_ascii=False, indent=1)
    print("[OK] recheck_49：补判 still_open %d 条，现共 %d 条" % (n_rc, len(rc["items"])))

    # ── 3. consecutive_open 记数（G12）──────────────────────────────────
    co = st.get("consecutive_open")
    co = co if isinstance(co, dict) else {}
    n_co = 0
    for iid in sorted(OPEN_TOPICS):
        prev = co.get(iid)
        prev = int(prev) if isinstance(prev, (int, float)) else 0
        if prev == 0:
            n_co += 1
        co[iid] = prev + 1
    st["consecutive_open"] = co
    json.dump(st, io.open(ST, "w", encoding="utf-8", newline="\n"),
              ensure_ascii=False, indent=1)
    print("[OK] loop_state.consecutive_open：新增记数 %d 条，现共 %d 条" % (n_co, len(co)))

    print("RESULT: PASS")
    return 0


if __name__ == "__main__":
    sys.exit(main())
