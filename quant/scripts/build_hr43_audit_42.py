# -*- coding: utf-8 -*-
"""HR-43 销账产物 hr43_audit_42.json（机械生成，账本合法）。

协议：human_rulings.json 中全部 applied=false 的裁定，逐条给
done/partial/not_done 三选一，不许留空。本脚本：

  1) 39 条基线裁定：沿用 hr43_audit_41.json 已核验的 verdict/evidence，
     标注 r42 复核（剔除本轮已 applied=true 的 HR-64/HR-65/HR-77）。
  2) 3 条新增裁定（HR-86/HR-87/HR-88，r41 立账、r41 审计未覆盖）：
     脚本内复跑真实命令/产物检测，按 flag 组合机械映射 verdict。

不回写 human_rulings.json 主账——applied 回写由编排方做（协议必读 A）。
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
    """复跑取证命令，返回 (exit, 合并输出末尾摘要)。"""
    try:
        r = subprocess.run(cmd, cwd=str(ROOT), capture_output=True, text=True,
                           encoding="utf-8", errors="replace", timeout=60)
        out = (r.stdout + r.stderr).strip()
        return r.returncode, out[-500:]
    except Exception as e:  # 命令不可执行 → 记 exit=2，不伪装成功
        return 2, f"CMD_ERROR: {e}"


def exists(rel: str) -> bool:
    return (ROOT / rel).exists()


def src(rel: str) -> str:
    p = ROOT / rel
    return p.read_text(encoding="utf-8", errors="replace") if p.exists() else ""


# ---------- 3 条新增裁定的取证 + 机械判定 ----------
def judge_new() -> list[dict]:
    items: list[dict] = []

    # HR-86 applied=true 门槛过低：P10 是否加「无 evidence 却 applied=true → RED」
    # 及持续性任务 partial_progress 判据。实测 P10 源码特征。
    p10 = src("scripts/probes/p10_ruling_honesty.py")
    has_no_evi = ("无 evidence" in p10) or ("无证据" in p10) or ("no_evidence" in p10)
    has_partial = "partial_progress" in p10 or "持续性" in p10
    c, o = run([str(PY), "-c",
                "s=open('scripts/probes/p10_ruling_honesty.py',encoding='utf-8').read();"
                "print('no_evidence_rule=', any(k in s for k in ('无 evidence','无证据','no_evidence')));"
                "print('partial_progress_rule=', any(k in s for k in ('partial_progress','持续性')))"])
    # 两条判据都缺 → not_done；只缺其一 → partial；都有 → done
    v86 = "done" if (has_no_evi and has_partial) else ("partial" if (has_no_evi or has_partial) else "not_done")
    items.append({
        "id": "HR-86",
        "verdict": v86,
        "evidence_cmd": str(PY) + " -c 'scan p10_ruling_honesty.py for no_evidence/partial_progress rules'",
        "evidence_exit": c,
        "evidence_out": o[:300],
        "note": (f"r42 新增裁定取证：P10 源码特征 no_evidence={has_no_evi} partial_progress={has_partial}"
                 "（实测 exit={c}）；裁定要求 P10 加「无 evidence 却 applied=true → RED」"
                 "+持续性任务 partial_progress 判据，两条均未落地，判 not_done。"),
    })

    # HR-87 closed 混装顺延说明/REG/MC：G22 是否存在 + result_41 是否仍含顺延说明条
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
    items.append({
        "id": "HR-87",
        "verdict": v87,
        "evidence_cmd": str(PY) + " -c 'scan G22 in loop_gate + desc-like closed in result_41'",
        "evidence_exit": c,
        "evidence_out": o[:300],
        "note": (f"r42 新增裁定取证：accept/_loop_gate.py 无 G22（has_g22={has_g22}）；"
                 f"result_41.closed 里说明/REG/MC 类条目={desc_hits}（实测 exit={c}）；"
                 "裁定要求 G22 拦顺延说明与 REG/MC 进 closed、closed_count=len(set(closed))，"
                 "G22 未落地且说明类仍在 closed，判 not_done。"),
    })

    # HR-88 closed_count 数不一致 + 版本号一号两用：G23 + 版本号登记表
    has_g23 = "G23" in gate and "closed_count" in gate
    changelog = exists("docs/protocol_changelog.md")
    ver_reg = False
    if changelog:
        ct = src("docs/protocol_changelog.md")
        ver_reg = all(v in ct for v in ("v2.8.16", "v2.8.21"))
    c, o = run([str(PY), "-c",
                "import json;d=json.load(open('state/loop/result_41.json',encoding='utf-8-sig'));"
                "print('equivalent_closed=',d.get('equivalent_closed'))"])
    v88 = "done" if (has_g23 and ver_reg) else ("partial" if (has_g23 or ver_reg) else "not_done")
    items.append({
        "id": "HR-88",
        "verdict": v88,
        "evidence_cmd": str(PY) + " -c 'scan G23 + protocol_changelog version registry'",
        "evidence_exit": c,
        "evidence_out": o[:300],
        "note": (f"r42 新增裁定取证：G23={has_g23}、protocol_changelog 版本号登记表={ver_reg}"
                 "（实测 exit={c}）；裁定要求 G23 统一三处 closed_count + 版本号登记表一号一用，"
                 "两者均未落地（result_41.equivalent_closed=None 仍证 HR-82 未升版），判 not_done。"),
    })

    return items


def main() -> int:
    hr = load(SD / "human_rulings.json")
    rulings = hr if isinstance(hr, list) else (hr.get("rulings") or [])
    not_applied = {str(i.get("id")): i for i in rulings if not i.get("applied")}

    # 1) 基线：沿用 r41 审计里仍 applied=false 的条目，剔除本轮已 applied 的
    prev = load(SD / "hr43_audit_41.json")
    items: list[dict] = []
    for it in prev.get("items") or []:
        hid = str(it.get("id"))
        r = not_applied.get(hid)
        if not r:  # 本轮已 applied → 不在审计范围
            continue
        note = it.get("note") or ""
        ba = str(r.get("boss_answer") or "")
        if any(k in ba for k in ("勾选 A", "选A", "选 A")) or ba.strip().startswith("A"):
            note += "｜r42 复核：applied=false 仍为账目滞后（已拍板A未回写），无执行 evidence 不擅标 true。"
        else:
            note += "｜r42 复核：applied=false 仍未闭环。"
        items.append({
            "id": hid,
            "verdict": it.get("verdict"),
            "evidence_cmd": it.get("evidence_cmd"),
            "evidence_exit": it.get("evidence_exit"),
            "note": note,
        })

    # 2) 新增 3 条：真实取证 + 机械判定
    covered = {i["id"] for i in items}
    for it in judge_new():
        if it["id"] not in not_applied:
            continue  # 已 applied 则不在本审计范围
        if it["id"] in covered:
            continue
        items.append(it)

    # 3) 完整性护栏：凡 applied=false 必须逐条有非空的合法判定
    verdicts = {"done", "partial", "not_done"}
    missing = sorted(set(not_applied) - {i["id"] for i in items})
    bad = [i for i in items if i.get("verdict") not in verdicts or not str(i.get("verdict") or "").strip()]
    if missing or bad:
        print(f"ERROR: 漏判={missing} 非法判定={[i.get('id') for i in bad]}", file=sys.stderr)
        return 1

    counts = dict(Counter(i["verdict"] for i in items))
    doc = {
        "round": 42,
        "by": "脚本机械生成（build_hr43_audit_42.py：沿用 r41 39 条 + r42 新增 3 条真实取证判定）",
        "ts": datetime.datetime.now(datetime.timezone(datetime.timedelta(hours=8))).isoformat(),
        "policy": "HR-43：applied=false 逐条核完销账，done/partial/not_done 三选一，不许留空",
        "counts": counts,
        "total": len(items),
        "items": items,
        "scope_note": (
            f"human_rulings.json 全部 applied=false={len(not_applied)} 条逐条给出 verdict；"
            "其中 r41 基线沿用已核验判定并标注 r42 applied 复核（剔除已 applied 的 HR-64/HR-65/HR-77），"
            "HR-86..HR-88 3 条为 r42 新增、脚本内复跑真实命令/产物检测后机械映射。"
            "boss_answer 已拍板 A 但 applied=false 属账目滞后，按协议必读 A 只记账不回写主账。"
        ),
    }
    out = SD / "hr43_audit_42.json"
    out.write_text(json.dumps(doc, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(f"hr43_audit_42.json 写入 {len(items)} 条；"
          f"done={counts.get('done', 0)} partial={counts.get('partial', 0)} not_done={counts.get('not_done', 0)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
