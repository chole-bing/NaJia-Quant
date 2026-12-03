# -*- coding: utf-8 -*-
"""r49 收尾最后两件：
  1. 探针 P02 / P04 转红 → 如实立 issues（G20 要求 RED 必须有人认领）
  2. 修 _r49_finalize_result.py 里「探针字段手工回填」的错
     —— 原来把 probe.red 写成 []，一旦探针转红，result 就与真源打架。
     探针结论只能从 probe_report_49.json 读，不许回填。
"""
import io
import json
import sys
from pathlib import Path

QUANT = Path(__file__).resolve().parent.parent
SD = QUANT / "state" / "loop"

ISS = SD / "issues_49.json"
RC = SD / "recheck_49.json"
ST = SD / "loop_state.json"

NEW = [
    ("R49-12", "major", "accept/params.yaml (P02 参数台账)",
     "P02 红：台账里 dry.f_apply_mode 记 'score'，而真源 d/config.yaml 是 'post_cap'（可比对 68 条里不一致 1 条）",
     "exit=1（probe_report_49.json P02 RED）：事实 台账 69 条；可比对 68 条；不一致 1 条；不解析 1 条",
     "① 确认哪个是真源意图（DEC49-F-APPLY-MODE 冻结的是 score，config 里是 post_cap → 两边有一次没同步）；"
     "② 同步后重跑 scripts/run_probes.py 确认转绿"),
    ("R49-13", "major", "state/loop (P04 闭环数对不上)",
     "P04 红：recheck 判 closed 17 条，result.closed_count=16 —— 差的那条是 AUDIT-MIRROR-OUT："
     "它按 G27 属非交付条目、已移进 result.milestones，但 recheck 里仍记 closed",
     "exit=1（probe_report_49.json P04 RED）：recheck closed 17 / result.closed 16",
     "让两本账用同一口径：要么 P04 认 result.milestones 为非交付闭环，要么 recheck 对这类条目"
     "改用单独 verdict。二者都要改判据 → 需同轮升版，故本轮只登记"),
]


def main():
    iss = json.load(io.open(ISS, encoding="utf-8-sig"))
    rc = json.load(io.open(RC, encoding="utf-8-sig"))
    st = json.load(io.open(ST, encoding="utf-8-sig"))

    have = {str(x.get("id")) for x in iss["issues"]}
    added = []
    for iid, sev, area, claim, obs, fix in NEW:
        if iid in have:
            continue
        iss["issues"].append({
            "id": iid, "severity": sev, "area": area, "claim": claim,
            "evidence": "state/loop/probe_report_49.json",
            "criterion": "G20：探针 RED 必须立账；元规则 41（同一事实不许两套判据）",
            "repro": ".venv\\Scripts\\python.exe scripts/run_probes.py --round 49",
            "expected": "P02 / P04 GREEN", "observed": obs,
            "fix_hint": fix, "ask": "无岔路口：先对齐口径再决定改哪一侧",
            "escalate": "L1", "escalate_why": "",
            "queue_item": "T4", "status": "open",
        })
        added.append(iid)

    rhave = {str(x.get("id")) for x in rc["items"]}
    for iid in added:
        if iid in rhave:
            continue
        rc["items"].append({
            "id": iid, "verdict": "still_open",
            "rerun": {"cmd": "见 issues repro", "exit": 1, "out_head": "见 issues observed"},
            "counterexample_ran": False, "counterexample_red": None,
            "artifact_exists": True, "half_step": False,
            "by": "driver（复跑探针时发现）", "independent": False,
            "independence_note": "本轮只登记不修，如实判 still_open",
            "note": "r49 收尾复跑探针时由 GREEN 转 RED，此前一轮是同批改动之后才暴露",
        })

    iss["new_findings_count"] = len(iss["issues"])
    json.dump(iss, io.open(ISS, "w", encoding="utf-8", newline="\n"), ensure_ascii=False, indent=1)
    json.dump(rc, io.open(RC, "w", encoding="utf-8", newline="\n"), ensure_ascii=False, indent=1)

    co = st.get("consecutive_open") if isinstance(st.get("consecutive_open"), dict) else {}
    for iid in added:
        co[iid] = int(co.get(iid) or 0) + 1
    st["consecutive_open"] = co
    json.dump(st, io.open(ST, "w", encoding="utf-8", newline="\n"), ensure_ascii=False, indent=1)

    # ── 修 finalize：探针字段改读真源 ────────────────────────────────────
    fp = QUANT / "scripts" / "_r49_finalize_result.py"
    s = fp.read_text(encoding="utf-8")
    old = '''        "probe": {
            "total": 17, "green": 17, "red": [], "blocked": [],
            "cmd": ".venv\\\\Scripts\\\\python.exe scripts/run_probes.py --round 49 --write",
            "exit": 0,
            "note": "17 条（P17 本轮审核新增，驱动为它补了 4 个反例控制组）；P04 自指，写入 result 后才转绿",
        },'''
    new = '''        "probe": _probe_block(),'''
    if old in s:
        s = s.replace(old, new, 1)
        helper = '''

def _probe_block():
    """探针结论只从 probe_report_49.json 读。

    此前这里把 total/green/red 手写成 17/17/[]——一旦探针转红，result 就与真源打架
    （r49 收尾实测：P02/P04 转红，而 result 仍宣称 17/17 全绿）。手工回填的绿是最危险的一种绿。
    """
    p = os.path.join(SD, "probe_report_49.json")
    try:
        doc = json.load(io.open(p, encoding="utf-8-sig"))
    except Exception:
        return {"total": None, "green": None, "red": None, "blocked": None,
                "cmd": ".venv\\\\Scripts\\\\python.exe scripts/run_probes.py --round 49 --write",
                "exit": None, "note": "probe_report_49.json 读不到 → 按不可判定处理，不许当绿"}
    rows = doc.get("results") or []
    bad_r = [str(x.get("id") or x.get("probe")) for x in rows
             if str(x.get("verdict", "")).upper() in ("RED", "BROKEN")]
    bad_b = [str(x.get("id") or x.get("probe")) for x in rows
             if str(x.get("verdict", "")).upper() == "BLOCKED"]
    ok = [x for x in rows if str(x.get("verdict", "")).upper() == "GREEN"]
    return {"total": len(rows), "green": len(ok), "red": bad_r, "blocked": bad_b,
            "cmd": ".venv\\\\Scripts\\\\python.exe scripts/run_probes.py --round 49 --write",
            "exit": 1 if (bad_r or bad_b) else 0,
            "note": "从 probe_report_49.json 读取，禁手工回填（r49 教训）"}

'''
        s = s.replace("\ndef main():", helper + "\ndef main():", 1)
        fp.write_text(s, encoding="utf-8", newline="\n")
        print("[OK] finalize 已改为从探针真源读取")
    else:
        print("[WARN] finalize 里没找到手写的 probe 块（可能已改过）")

    print("[OK] 立 issue %d 条：%s" % (len(added), ", ".join(added)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
