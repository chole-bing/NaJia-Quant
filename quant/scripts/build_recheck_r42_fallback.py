# -*- coding: utf-8 -*-
"""recheck_42 driver_fallback（编排方机械复核，非第三方权威，如实标注来源）。

复核 Agent 读长协议卡死时启用。基于四路 evidence + driver evidence 的 verdict
机械映射 + 编排方交叉复核的真实命令输出，再加 G08 覆盖补齐。
**这不是独立第三方复核**——报告首段必须标注 recheck_source=driver_fallback。
"""
from __future__ import annotations
import datetime, json
from collections import Counter
from pathlib import Path

SD = Path(__file__).resolve().parents[1] / "state" / "loop"


def load(p):
    return json.loads(p.read_text(encoding="utf-8-sig"))


VMAP = {
    "closed": "closed",
    "already_fixed": "closed",
    "partial": "still_open",
    "still_open": "still_open",
    "blocked": "unverifiable",
    "unverifiable": "unverifiable",
}


def main():
    issues = load(SD / "issues_42.json")["issues"]
    need = {i["id"]: i for i in issues if i.get("status") in ("open", "doing")}

    items, seen = [], set()
    # 1) 四路 evidence + driver 机械映射
    ev_files = [("agentA", SD / "evidence_r42_agentA.json"),
                ("agentB", SD / "evidence_r42_agentB.json"),
                ("agentC", SD / "evidence_r42_agentC.json"),
                ("agentD", SD / "evidence_r42_agentD.json"),
                ("driver", SD / "evidence_r42_driver.json")]
    for tag, f in ev_files:
        if not f.exists():
            continue
        e = load(f)
        for it in e.get("items", []):
            iid = str(it.get("id") or "").strip()
            if not iid or iid in seen:
                continue
            v = str(it.get("verdict") or "")
            verdict = VMAP.get(v, "still_open")
            items.append({
                "id": iid,
                "card_id": iid,
                "verdict": verdict,
                "queue_item": (need.get(iid) or {}).get("queue_item") or "T3",
                "evidence": it.get("evidence") or [],
                "note": f"driver_fallback：机械映射 {tag} verdict={v}→{verdict}；"
                        f"{'编排方实跑交叉复核见 evidence_r42_driver.json' if tag=='driver' else '复核 Agent 未独立重跑该条'}。",
                "recheck_source": tag,
                "changed_files": it.get("changed_files") or [],
            })
            seen.add(iid)

    # 2) G08 覆盖补齐：issues open/doing 但 evidence 未覆盖的 → still_open
    gap = [i for iid, i in need.items() if iid not in seen]
    for i in gap:
        items.append({
            "id": i["id"],
            "card_id": i.get("card_id") or i["id"],
            "verdict": "still_open",
            "queue_item": i.get("queue_item") or "T3",
            "evidence": [{"cmd": "(G08 覆盖补齐：无 evidence 条目)",
                          "out": "issues_42 status=open/doing 但 evidence 未覆盖，按 still_open 计",
                          "exit": None}],
            "note": "driver_fallback：G08 覆盖补齐，没人复核≠已修好，计 still_open。",
            "recheck_source": "-",
            "changed_files": [],
        })

    c = Counter(i["verdict"] for i in items)
    doc = {
        "round": 42,
        "role": "recheck",
        "recheck_source": "driver_fallback",
        "authority_note": "复核 Agent 未产出独立 recheck；编排方以四路 evidence 机械映射 + "
                          "实跑交叉验证代替独立第三方复核，权威性低于正常 recheck。如实标注，不冒充。",
        "generated_at": datetime.datetime.now(datetime.timezone(datetime.timedelta(hours=8))).isoformat(),
        "items": items,
        "summary": {
            "items_total": len(items), "closed": c.get("closed", 0),
            "still_open": c.get("still_open", 0), "unverifiable": c.get("unverifiable", 0),
            "partial": c.get("partial", 0),
        },
    }
    p = SD / "recheck_42.json"
    p.write_text(json.dumps(doc, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(f"recheck_42.json (driver_fallback) 写入 {len(items)} 条，summary={doc['summary']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
