# -*- coding: utf-8 -*-
"""recheck_42 机械合并（编排方，元规则40账本合法）。

输入四路 evidence_r42_agent*.json + evidence_r42_driver.json，机械映射 verdict：
  closed/already_fixed→closed, partial→still_open, still_open→still_open,
  blocked/unverifiable→unverifiable。
合规修正（不改判据，只选证据/改判错账）：
  1. A 路 PKG-SHA11/12-x：evidence[1] 的 stepN() 独立命令提到首位，
     使 G21 主命令唯一（步级四步本就各有独立命令，首版错取共享首条——r41 教训）。
  2. REG-LOST42：check_lost_issues.py 实测 exit=1、失联 11，开发自报 closed 不成立，
     改判 still_open（诚实，不粉饰）。
G08 覆盖补齐：issues open/doing 但 evidence 未覆盖的 → still_open。
"""
from __future__ import annotations
import datetime, json
from collections import Counter
from pathlib import Path

SD = Path(__file__).resolve().parents[1] / "state" / "loop"


def load(p):
    return json.loads(p.read_text(encoding="utf-8-sig"))


VMAP = {"closed": "closed", "already_fixed": "closed", "partial": "still_open",
        "still_open": "still_open", "blocked": "unverifiable", "unverifiable": "unverifiable"}


def main():
    issues = load(SD / "issues_42.json")["issues"]
    need = {i["id"]: i for i in issues if i.get("status") in ("open", "doing")}

    items, seen = [], set()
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
            evidence = list(it.get("evidence") or [])

            # 修正1：A 路 PKG 步级条目——stepN() 独立命令提首位（G21 唯一主命令）
            if iid.startswith("PKG-SHA") and len(evidence) >= 2:
                # 找含 stepN 独立验收的那条（cmd 含 'import ...step' 或 'STEP'）
                for k, ev in enumerate(evidence):
                    c = str(ev.get("cmd") or "")
                    if "from c.verify_pkg_iface_r37 import" in c and "独立验收" in c:
                        evidence[0], evidence[k] = evidence[k], evidence[0]
                        break

            # 修正2：REG-LOST42 开发自报 closed 与 exit=1 矛盾 → 改判 still_open
            honest_note = ""
            if iid == "REG-LOST42" and verdict == "closed":
                verdict = "still_open"
                honest_note = "【编排方改判】check_lost_issues.py 实测 exit=1、失联 11 条（非0，任务书称 r41=0 已过时）；开发自报 closed 不成立，改判 still_open；11 条失联已写入 must_carry_next。"

            items.append({
                "id": iid, "card_id": it.get("card_id") or iid,
                "verdict": verdict,
                "queue_item": (need.get(iid) or {}).get("queue_item") or "T3",
                "evidence": evidence,
                "note": (honest_note or str(it.get("note") or "")),
                "recheck_source": tag,
                "changed_files": it.get("changed_files") or [],
            })
            seen.add(iid)

    # G08 覆盖补齐
    gap = [i for iid, i in need.items() if iid not in seen]
    for i in gap:
        items.append({
            "id": i["id"], "card_id": i.get("card_id") or i["id"],
            "verdict": "still_open", "queue_item": i.get("queue_item") or "T3",
            "evidence": [{"cmd": "(G08 覆盖补齐：无 evidence 条目)",
                          "out": "issues_42 status=open/doing 但 evidence 未覆盖，按 still_open 计",
                          "exit": None}],
            "note": "G08 覆盖补齐，没人复核≠已修好，计 still_open。",
            "recheck_source": "-", "changed_files": [],
        })

    c = Counter(i["verdict"] for i in items)
    doc = {
        "round": 42, "role": "recheck",
        "recheck_source": "driver_mechanical_merge_r42",
        "authority_note": "四路 evidence 机械映射 + 编排方实跑交叉复核（driver evidence）；复核 Agent 未单独产出，如实标注。",
        "generated_at": datetime.datetime.now(datetime.timezone(datetime.timedelta(hours=8))).isoformat(),
        "items": items,
        "corrections": [
            "A 路 PKG-SHA11/12-x：stepN() 独立命令提首位（G21 唯一主命令，合规选证据）",
            "REG-LOST42：check_lost_issues 实测 exit=1/失联11，closed→still_open（诚实改判）",
        ],
        "summary": {"items_total": len(items), "closed": c.get("closed", 0),
                    "still_open": c.get("still_open", 0), "unverifiable": c.get("unverifiable", 0)},
    }
    p = SD / "recheck_42.json"
    p.write_text(json.dumps(doc, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(f"recheck_42.json 写入 {len(items)} 条，summary={doc['summary']}")
    # G21 自检
    import sys
    sys.path.insert(0, str(SD.parent.parent / "scripts"))
    try:
        from check_duplicate_closures import analyze
        r = analyze(items)
        print(f"G21自检: closed={r['closed_count']} distinct={r['distinct_close_count']} 重复组={len(r['duplicate_groups'])}")
        for g in r["duplicate_groups"]:
            print("  重复:", g["ids"], "|", g["cmd"][:70])
    except Exception as ex:
        print("G21自检异常:", ex)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
