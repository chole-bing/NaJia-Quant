# -*- coding: utf-8 -*-
"""HR-43 销账产物 hr43_audit_44.json（机械生成，账本合法）。

沿用 r43 审计 42 条基线判定，逐条加 r44 applied 复核标注；对 r44 新增的
HR-89/HR-91 两条重新跑真实取证命令，按实测 flag 机械映射 verdict（诚实覆盖）。
不回写 human_rulings.json 主账——applied 回写由编排方做。
"""
from __future__ import annotations

import datetime
import json
import subprocess
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SD = ROOT / "state" / "loop"
PY = ROOT / ".venv" / "Scripts" / "python.exe"


def load(p: Path):
    return json.loads(p.read_text(encoding="utf-8-sig"))


def run(cmd: list[str]) -> tuple[int, str]:
    try:
        r = subprocess.run(cmd, cwd=str(ROOT), capture_output=True, text=True,
                           encoding="utf-8", errors="replace", timeout=60)
        out = (r.stdout + r.stderr).strip()
        return r.returncode, out[-500:]
    except Exception as e:
        return 2, f"CMD_ERROR: {e}"


def ids(d) -> list[str]:
    return [str(x.get("id") if isinstance(x, dict) else x) for x in (d.get("closed") or [])]


def rejudge_new() -> dict[str, dict]:
    """对 HR-89/HR-91 真实复跑取证，返回可覆盖基线的判定。"""
    out: dict[str, dict] = {}

    # HR-89：equivalent_closed 三字段 + 违规 id 剔除 + milestone evidence
    r42 = load(SD / "result_42.json")
    r43 = load(SD / "result_43.json")
    eq_ok = r42.get("equivalent_closed") == 10 and r43.get("equivalent_closed") == 6
    fields_ok = all(k in r42 and k in r43 for k in ("equivalence_basis", "equivalence_cmd"))
    c42, c43 = ids(r42), ids(r43)
    bad42 = [x for x in c42 if x in ("REG-KEEP42", "REG-BOARD42", "MC-C3-PROTOCOL-VERSION", "NF69-74-HR43-AUDIT")]
    bad43 = [x for x in c43 if x in ("FUNC-05", "FUNC-07", "FUNC-09")]
    clean_ok = not bad42 and not bad43
    mile_ok = bool(r42.get("milestone")) and bool(r43.get("milestone"))
    n89 = sum([eq_ok, fields_ok, clean_ok, mile_ok])
    v89 = "done" if n89 == 4 else ("partial" if n89 > 0 else "not_done")
    c, o = run([str(PY), "-c",
                "import json;"
                "a=json.load(open('state/loop/result_42.json',encoding='utf-8-sig'));"
                "b=json.load(open('state/loop/result_43.json',encoding='utf-8-sig'));"
                "print('eq=',a.get('equivalent_closed'),b.get('equivalent_closed'));"
                "print('fields=',all(k in a and k in b for k in ('equivalence_basis','equivalence_cmd')));"
                "print('bad42=',[x for x in (a.get('closed') or []) if x in ('REG-KEEP42','REG-BOARD42','MC-C3-PROTOCOL-VERSION','NF69-74-HR43-AUDIT')]);"
                "print('bad43=',[x for x in (b.get('closed') or []) if x in ('FUNC-05','FUNC-07','FUNC-09')]);"
                "print('milestone=',bool(a.get('milestone')),bool(b.get('milestone')));"
                "raise SystemExit(0 if (a.get('equivalent_closed')==10 and b.get('equivalent_closed')==6 "
                "and all(k in a and k in b for k in ('equivalence_basis','equivalence_cmd'))) else 1)"])
    out["HR-89"] = {
        "verdict": v89,
        "evidence_cmd": str(PY) + " -c 'scan equivalent_closed/equivalence_basis/equivalence_cmd + bad ids in result_42/43'",
        "evidence_exit": c,
        "evidence_out": o[:400],
        "note": (f"r44 复核取证：equivalent_closed r42={r42.get('equivalent_closed')} r43={r43.get('equivalent_closed')}；"
                 f"三字段={fields_ok}；bad42={bad42} bad43={bad43}；milestone={mile_ok}（实测 exit={c}）；"
                 f"裁定四项判据落地 {n89}/4，判 {v89}。"),
    }

    # HR-91：underload 三字段 + 闸门 G25
    gate = (ROOT / "accept" / "_loop_gate.py")
    gtxt = gate.read_text(encoding="utf-8", errors="replace") if gate.exists() else ""
    fields91 = all(k in r42 and k in r43 for k in ("underload", "underload_proof", "early_close_reason"))
    g25 = "G25" in gtxt and "underload" in gtxt
    n91 = sum([fields91, g25])
    v91 = "done" if n91 == 2 else ("partial" if n91 > 0 else "not_done")
    c, o = run([str(PY), "-c",
                "import json;"
                "a=json.load(open('state/loop/result_42.json',encoding='utf-8-sig'));"
                "b=json.load(open('state/loop/result_43.json',encoding='utf-8-sig'));"
                "g=open('accept/_loop_gate.py',encoding='utf-8',errors='replace').read();"
                "print('underload_fields=',all(k in a and k in b for k in ('underload','underload_proof','early_close_reason')));"
                "print('G25=',('G25' in g and 'underload' in g));"
                "raise SystemExit(0 if (all(k in a and k in b for k in ('underload','underload_proof','early_close_reason')) "
                "and 'G25' in g and 'underload' in g) else 1)"])
    out["HR-91"] = {
        "verdict": v91,
        "evidence_cmd": str(PY) + " -c 'scan underload三字段 in result_42/43 + G25 in accept/_loop_gate.py'",
        "evidence_exit": c,
        "evidence_out": o[:400],
        "note": (f"r44 复核取证：underload 三字段={fields91}；G25={g25}（实测 exit={c}）；"
                 f"裁定两项判据落地 {n91}/2，判 {v91}。"),
    }
    return out


def main() -> int:
    hr = load(SD / "human_rulings.json")
    rulings = hr if isinstance(hr, list) else (hr.get("rulings") or [])
    not_applied = {str(i.get("id")): i for i in rulings if not i.get("applied")}

    prev = load(SD / "hr43_audit_43.json")
    fresh = rejudge_new()
    items: list[dict] = []
    for it in prev.get("items") or []:
        hid = str(it.get("id"))
        r = not_applied.get(hid)
        if not r:
            continue
        if hid in fresh:  # 新增裁定：实测覆盖
            ni = dict(fresh[hid])
            ni["id"] = hid
            items.append(ni)
            continue
        note = it.get("note") or ""
        ba = str(r.get("boss_answer") or "")
        if any(k in ba for k in ("勾选 A", "选A", "选 A")) or ba.strip().startswith("A"):
            note += "｜r44 复核：applied=false 仍为账目滞后（已拍板A未回写），无执行 evidence 不擅标 true。"
        else:
            note += "｜r44 复核：applied=false 仍未闭环。"
        items.append({
            "id": hid,
            "verdict": it.get("verdict"),
            "evidence_cmd": it.get("evidence_cmd"),
            "evidence_exit": it.get("evidence_exit"),
            "note": note,
        })

    # 新增裁定（不在 prev 基线里）必须补进 items，否则漏判
    for hid, ni in fresh.items():
        if hid in not_applied and hid not in {i["id"] for i in items}:
            x = dict(ni)
            x["id"] = hid
            items.append(x)

    verdicts = {"done", "partial", "not_done"}
    missing = sorted(set(not_applied) - {i["id"] for i in items})
    bad = [i for i in items if i.get("verdict") not in verdicts or not str(i.get("verdict") or "").strip()]
    if missing or bad:
        print(f"ERROR: 漏判={missing} 非法判定={[i.get('id') for i in bad]}", file=sys.stderr)
        return 1

    counts = dict(Counter(i["verdict"] for i in items))
    doc = {
        "round": 44,
        "by": "脚本机械生成（build_hr43_audit_44.py：沿用 r43 42 条基线 + 2 条 r44 真实复跑取证覆盖）",
        "ts": datetime.datetime.now(datetime.timezone(datetime.timedelta(hours=8))).isoformat(),
        "policy": "HR-43：applied=false 逐条核完销账，done/partial/not_done 三选一，不许留空",
        "counts": counts,
        "total": len(items),
        "items": items,
        "scope_note": (
            f"human_rulings.json 全部 applied=false={len(not_applied)} 条逐条给出 verdict；"
            "沿用 r43 审计 42 条基线判定并加 r44 applied 复核标注，HR-89/HR-91 两条复跑真实命令"
            "机械映射 verdict。boss_answer 已拍板 A 但 applied=false 属账目滞后，按协议必读 A "
            "只记账不回写主账。"
        ),
    }
    out = SD / "hr43_audit_44.json"
    out.write_text(json.dumps(doc, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(f"hr43_audit_44.json 写入 {len(items)} 条；done={counts.get('done', 0)} "
          f"partial={counts.get('partial', 0)} not_done={counts.get('not_done', 0)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
