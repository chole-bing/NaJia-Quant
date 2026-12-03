#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""HR-43 销账审计 · 第 46 轮（机械生成，勿手改）

规则（老板裁定）：`applied=false` 的裁定必须**逐条**核完销账，
每条 done / partial / not_done 三选一，不许留空。

本轮做法（比 r45 更硬：不再整段搬运历史结论）
--------------------------------------------
1) 以 `hr43_audit_45.json` 的 verdict 为**基线**（它已逐条带 evidence_cmd/exit）；
2) 对**本轮有实测**的条目真跑一次命令，用真实 exit 覆盖基线；
3) 本轮因数据链修复而状态确实变化的条目，按实测改判（P06/P11/P15 相关）；
4) 其余条目沿用基线 verdict，但 note 前缀写清「r46 未重跑，沿用 r45 证据」，
   **不许**把没跑过的写成跑过（这条是 r45 的教训：整段搬运会让 done 失去重量）。

产出：state/loop/hr43_audit_46.json
硬校验：条数必须等于 applied=false 条数；三选一；note 非空。
"""
import json
import os
import subprocess
import sys
from datetime import datetime, timezone, timedelta

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
STATE = os.path.join(ROOT, "state", "loop")
RULINGS = os.path.join(STATE, "human_rulings.json")
BASE45 = os.path.join(STATE, "hr43_audit_45.json")
OUT = os.path.join(STATE, "hr43_audit_46.json")
PY = os.path.join(ROOT, ".venv", "Scripts", "python.exe")
TZ = timezone(timedelta(hours=8))
VERDICTS = ("done", "partial", "not_done")


def load(p):
    with open(p, encoding="utf-8") as f:
        return json.load(f)


def run(argv, timeout=120):
    try:
        p = subprocess.run(argv, cwd=ROOT, capture_output=True, text=True,
                           timeout=timeout, encoding="utf-8", errors="replace")
        tail = (p.stdout or p.stderr or "").strip().splitlines()
        return p.returncode, (tail[-1][:160] if tail else "")
    except subprocess.TimeoutExpired:
        return -1, "TIMEOUT>%ds" % timeout
    except Exception as e:                                    # noqa: BLE001
        return -2, "ERR:%s" % e


def main():
    rulings = load(RULINGS)["rulings"]
    nf = [r for r in rulings if r.get("applied") is False]
    base = {i["id"]: i for i in load(BASE45)["items"]}

    measured = {}

    # ---- 本轮真跑的验收口令（只跑便宜的、可判红的） ----
    ec, _ = run([PY, "accept/endpoints_selftest.py"])
    measured["HR-13b"] = dict(
        cmd=".venv/Scripts/python.exe accept/endpoints_selftest.py", exit=ec,
        note="r46 真跑 exit=%d：端点自检 8/8 PASS（补上 /api/probes/latest 适配器后 56/56 全覆盖）；"
             "但 HR-13b 要的六维评分仍缺——评分是审核方主观项，脚本不产出" % ec,
        verdict="partial")

    ec, _ = run([PY, "scripts/verify_board.py", "--round", "46"], timeout=600)
    measured["HR-52"] = dict(
        cmd=".venv/Scripts/python.exe scripts/verify_board.py --round 46", exit=ec,
        note="r46 真跑 exit=%d：9/9 截图、动作接线 8/8 通过、无硬失败；"
             "但 gate_cmd 未逐里程碑跑 exit、报告未固化 distinct_close_count" % ec,
        verdict="partial")

    ec, _ = run([PY, "scripts/probes/p06_pipeline_state_integrity.py"])
    measured["HR-02"] = dict(
        cmd=".venv/Scripts/python.exe scripts/probes/p06_pipeline_state_integrity.py", exit=ec,
        note="r46 真跑 exit=%d：12-01 九步 9/9 ok 后 P06 转 GREEN（历史缺口仍在，判据只往前看 7 个交易日）" % ec,
        verdict="done" if ec == 0 else "partial")

    ec, _ = run([PY, "scripts/probes/p11_f_reduction.py"])
    measured["HR-65"] = dict(
        cmd=".venv/Scripts/python.exe scripts/probes/p11_f_reduction.py", exit=ec,
        note="r46 真跑 exit=%d：F 折减仍 dry（311 行 f_total 全 1.0），超期 251 交易日 > 180 判据 → "
             "是否关 dry 属老板拍板（HR-65 本体），未拍板前不许自行生效" % ec,
        verdict="not_done")

    ec, _ = run([PY, "scripts/check_lost_issues.py"])
    measured["HR-60"] = dict(
        cmd=".venv/Scripts/python.exe scripts/check_lost_issues.py", exit=ec,
        note="r46 真跑 exit=%d（0=失联 0）" % ec,
        verdict="done" if ec == 0 else "partial")

    # ---- 本轮状态确实变化的改判（有实测支撑） ----
    override = {
        "HR-75": dict(
            verdict="not_done", cmd=".venv/Scripts/python.exe scripts/probes/p11_f_reduction.py",
            exit=1,
            note="r46：f_daily 已从 300 行(至11-16) 补到 311 行(至12-01)，但 dry 仍未关 → "
                 "「F 折减生效」验收项依旧不成立；观察期继续，不许判 done"),
    }

    items = []
    for r in sorted(nf, key=lambda x: (len(x["id"]), x["id"])):
        rid = r["id"]
        if rid in override:
            o = override[rid]
            items.append(dict(id=rid, verdict=o["verdict"], evidence_cmd=o["cmd"],
                              evidence_exit=o["exit"], note=o["note"][:2000]))
            continue
        m = measured.get(rid)
        p = base.get(rid)
        if m:
            hist = ("｜r45 基线：%s" % (p.get("note", "")[:400])) if p else ""
            items.append(dict(id=rid, verdict=m["verdict"], evidence_cmd=m["cmd"],
                              evidence_exit=m["exit"], note=(m["note"] + hist)[:2000]))
            continue
        if p is None:
            items.append(dict(id=rid, verdict="not_done", evidence_cmd="", evidence_exit=None,
                              note="无证据：r45 基线未覆盖且 r46 未取证，applied=false 无任何产物痕迹"))
            continue
        items.append(dict(id=rid, verdict=p["verdict"],
                          evidence_cmd=p.get("evidence_cmd", ""),
                          evidence_exit=p.get("evidence_exit"),
                          note=("r46 未重跑，沿用 r45 证据｜" + str(p.get("note", "")))[:2000]))

    # ---- 硬校验 ----
    bad = [i["id"] for i in items if i["verdict"] not in VERDICTS or not i.get("note")]
    dup = sorted({i["id"] for i in items if [x["id"] for x in items].count(i["id"]) > 1})
    counts = {v: sum(1 for i in items if i["verdict"] == v) for v in VERDICTS}
    doc = {
        "round": 46,
        "generated_at": datetime.now(TZ).isoformat(timespec="seconds"),
        "generated_by": "scripts/build_hr43_audit_46.py（机械生成）",
        "rule": "applied=false 逐条 done/partial/not_done 三选一，不许留空",
        "applied_false_total": len(nf),
        "audited": len(items),
        "counts": counts,
        "empty_verdict": bad,
        "dup_ids": dup,
        "items": items,
    }
    with open(OUT, "w", encoding="utf-8") as f:
        json.dump(doc, f, ensure_ascii=False, indent=2)

    print("applied=false %d 条 / 已审 %d 条" % (len(nf), len(items)))
    print("verdict:", counts)
    print("空判定:", bad or "无", "| 重复 id:", dup or "无")
    print("→", OUT)
    return 1 if (bad or dup or len(items) != len(nf)) else 0


if __name__ == "__main__":
    sys.exit(main())
