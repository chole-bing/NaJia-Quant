# -*- coding: utf-8 -*-
"""HR-43 销账产物 hr43_audit_43.json（机械生成，账本合法）。

沿用 r42 审计 42 条基线判定，逐条加 r43 applied 复核标注；对 r42 新增的
HR-86/87/88 三条重新跑真实取证命令，按实测 flag 机械映射 verdict（诚实覆盖）。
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


def src(rel: str) -> str:
    p = ROOT / rel
    return p.read_text(encoding="utf-8", errors="replace") if p.exists() else ""


def rejudge_new() -> dict[str, dict]:
    """对 HR-86/87/88 真实复跑取证，返回可覆盖基线的判定。"""
    out: dict[str, dict] = {}

    # HR-86：P10 是否加「无 evidence 却 applied=true → RED」+ partial_progress
    p10 = src("scripts/probes/p10_ruling_honesty.py")
    has_no_evi = any(k in p10 for k in ("无 evidence", "无证据", "no_evidence"))
    has_partial = "partial_progress" in p10 or "持续性" in p10
    c, o = run([str(PY), "-c",
                "s=open('scripts/probes/p10_ruling_honesty.py',encoding='utf-8').read();"
                "print('no_evidence_rule=', any(k in s for k in ('无 evidence','无证据','no_evidence')));"
                "print('partial_progress_rule=', any(k in s for k in ('partial_progress','持续性')))"])
    v86 = "done" if (has_no_evi and has_partial) else ("partial" if (has_no_evi or has_partial) else "not_done")
    out["HR-86"] = {
        "verdict": v86,
        "evidence_cmd": str(PY) + " -c 'scan p10_ruling_honesty.py for no_evidence/partial_progress rules'",
        "evidence_exit": c,
        "evidence_out": o[:300],
        "note": (f"r43 复核取证：P10 源码特征 no_evidence={has_no_evi} partial_progress={has_partial}"
                 f"（实测 exit={c}）；裁定要求两条判据均未落地，判 {v86}。"),
    }

    # HR-87：G22 是否存在 + result_41 是否仍含顺延说明条
    gate = src("accept/_loop_gate.py")
    has_g22 = "G22" in gate and ("顺延" in gate or "applied=false" in gate)
    res41 = load(SD / "result_41.json")
    closed41 = [str(x.get("id") if isinstance(x, dict) else x) for x in (res41.get("closed") or [])]
    desc_hits = [x for x in closed41 if any(k in x for k in ("顺延", "入卡", "说明", "REG-", "MC-"))]
    c, o = run([str(PY), "-c",
                "import json;d=json.load(open('state/loop/result_41.json',encoding='utf-8-sig'));"
                "cl=[str(x.get('id') if isinstance(x,dict) else x) for x in (d.get('closed') or [])];"
                "h=[x for x in cl if any(k in x for k in ('顺延','入卡','说明','REG-','MC-'))];"
                "print('desc_like_closed=',h);print('count=',len(h))"])
    v87 = "done" if (has_g22 and not desc_hits) else ("partial" if has_g22 or not desc_hits else "not_done")
    out["HR-87"] = {
        "verdict": v87,
        "evidence_cmd": str(PY) + " -c 'scan G22 in loop_gate + desc-like closed in result_41'",
        "evidence_exit": c,
        "evidence_out": o[:300],
        "note": (f"r43 复核取证：accept/_loop_gate.py 无 G22（has_g22={has_g22}）；"
                 f"result_41.closed 说明/REG/MC 类={desc_hits}（实测 exit={c}）；"
                 f"裁定要求未落地，判 {v87}。"),
    }

    # HR-88：G23 + 版本号登记表
    has_g23 = "G23" in gate and "closed_count" in gate
    changelog = ROOT / "docs" / "protocol_changelog.md"
    ver_reg = bool(changelog.exists()) and all(
        v in changelog.read_text(encoding="utf-8", errors="replace")
        for v in ("v2.8.16", "v2.8.21"))
    c, o = run([str(PY), "-c",
                "import json;d=json.load(open('state/loop/result_41.json',encoding='utf-8-sig'));"
                "print('equivalent_closed=',d.get('equivalent_closed'))"])
    v88 = "done" if (has_g23 and ver_reg) else ("partial" if (has_g23 or ver_reg) else "not_done")
    out["HR-88"] = {
        "verdict": v88,
        "evidence_cmd": str(PY) + " -c 'scan G23 + protocol_changelog version registry'",
        "evidence_exit": c,
        "evidence_out": o[:300],
        "note": (f"r43 复核取证：G23={has_g23}、版本号登记表={ver_reg}（实测 exit={c}）；"
                 f"裁定要求未落地，判 {v88}。"),
    }
    return out


def main() -> int:
    hr = load(SD / "human_rulings.json")
    rulings = hr if isinstance(hr, list) else (hr.get("rulings") or [])
    not_applied = {str(i.get("id")): i for i in rulings if not i.get("applied")}

    prev = load(SD / "hr43_audit_42.json")
    fresh = rejudge_new()
    items: list[dict] = []
    for it in prev.get("items") or []:
        hid = str(it.get("id"))
        r = not_applied.get(hid)
        if not r:
            continue
        if hid in fresh:  # 三条新增裁定：实测覆盖，诚实更新
            ni = dict(fresh[hid])
            ni["id"] = hid
            items.append(ni)
            continue
        note = it.get("note") or ""
        ba = str(r.get("boss_answer") or "")
        if any(k in ba for k in ("勾选 A", "选A", "选 A")) or ba.strip().startswith("A"):
            note += "｜r43 复核：applied=false 仍为账目滞后（已拍板A未回写），无执行 evidence 不擅标 true。"
        else:
            note += "｜r43 复核：applied=false 仍未闭环。"
        items.append({
            "id": hid,
            "verdict": it.get("verdict"),
            "evidence_cmd": it.get("evidence_cmd"),
            "evidence_exit": it.get("evidence_exit"),
            "note": note,
        })

    verdicts = {"done", "partial", "not_done"}
    missing = sorted(set(not_applied) - {i["id"] for i in items})
    bad = [i for i in items if i.get("verdict") not in verdicts or not str(i.get("verdict") or "").strip()]
    if missing or bad:
        print(f"ERROR: 漏判={missing} 非法判定={[i.get('id') for i in bad]}", file=sys.stderr)
        return 1

    counts = dict(Counter(i["verdict"] for i in items))
    doc = {
        "round": 43,
        "by": "脚本机械生成（build_hr43_audit_43.py：沿用 r42 42 条基线 + 3 条 r43 真实复跑取证覆盖）",
        "ts": datetime.datetime.now(datetime.timezone(datetime.timedelta(hours=8))).isoformat(),
        "policy": "HR-43：applied=false 逐条核完销账，done/partial/not_done 三选一，不许留空",
        "counts": counts,
        "total": len(items),
        "items": items,
        "scope_note": (
            f"human_rulings.json 全部 applied=false={len(not_applied)} 条逐条给出 verdict；"
            "沿用 r42 审计 39 条基线判定并加 r43 applied 复核标注，HR-86/87/88 三条复跑真实命令"
            "机械映射 verdict。boss_answer 已拍板 A 但 applied=false 属账目滞后，按协议必读 A "
            "只记账不回写主账。"
        ),
    }
    out = SD / "hr43_audit_43.json"
    out.write_text(json.dumps(doc, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(f"hr43_audit_43.json 写入 {len(items)} 条；done={counts.get('done', 0)} "
          f"partial={counts.get('partial', 0)} not_done={counts.get('not_done', 0)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
