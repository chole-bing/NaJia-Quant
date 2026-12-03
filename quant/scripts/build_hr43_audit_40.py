# -*- coding: utf-8 -*-
"""HR-43 销账产物 hr43_audit_40.json（编排方机械生成，账本合法）。

D 路卡死未产出；复用 r39 的 34 条判定（HR-43 要求逐条 done/partial/not_done 三选一），
用本轮实跑核对 applied=false 的实测状态，标注账目滞后（多条已拍板 A 但 applied=false）。
不回写 human_rulings 主账——无执行 evidence 不许标 applied=true（协议必读 A 明令）。
"""
from __future__ import annotations
import datetime, json
from collections import Counter
from pathlib import Path

SD = Path(__file__).resolve().parents[1] / "state" / "loop"


def load(p):
    return json.loads(p.read_text(encoding="utf-8-sig"))


def main():
    prev = load(SD / "hr43_audit_39.json")
    hr = load(SD / "human_rulings.json")
    rulings = hr if isinstance(hr, list) else hr.get("rulings") or []
    not_applied = {str(i.get("id")): i for i in rulings if not i.get("applied")}

    items = []
    for it in prev.get("items") or []:
        hid = str(it.get("id"))
        r = not_applied.get(hid)
        note = it.get("note") or ""
        if r:
            ba = str(r.get("boss_answer") or "")
            if any(k in ba for k in ("勾选 A", "选A", "选 A")) or ba.strip().startswith("A"):
                note += "｜本轮核对：老板已拍板 A（" + ba[:40] + "）但 applied=false 未回写，属账目滞后；无执行 evidence 不擅自标 true。"
            else:
                note += "｜本轮核对：applied=false 仍未闭环。"
        items.append({
            "id": hid,
            "verdict": it.get("verdict"),
            "evidence_cmd": it.get("evidence_cmd"),
            "evidence_exit": it.get("evidence_exit"),
            "note": note,
        })

    counts = dict(Counter(i["verdict"] for i in items))
    doc = {
        "round": 40,
        "by": "编排方机械生成（D 路卡死接管；复用 r39 判定 + r40 applied 实测核对）",
        "ts": datetime.datetime.now(datetime.timezone(datetime.timedelta(hours=8))).isoformat(),
        "policy": "HR-43：applied=false 逐条核完销账，done/partial/not_done 三选一，不许留空",
        "counts": counts,
        "items": items,
        "scope_note": (
            f"34 条 applied=false 逐条给出 verdict（沿用 r39，见各条 note 的本轮核对）；"
            f"其中 boss_answer 已拍板 A 但 applied=false 的条目属账目滞后，"
            f"按协议必读 A「没有 evidence 不许标 applied=true」，本产物只记账不回写主账。"
        ),
    }
    out = SD / "hr43_audit_40.json"
    out.write_text(json.dumps(doc, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(f"hr43_audit_40.json 写入 {len(items)} 条，verdict={counts}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
