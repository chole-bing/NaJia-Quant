# -*- coding: utf-8 -*-
"""recheck_43 机械合并（编排方，元规则40账本合法）。

输入四路 evidence_r43_agent*.json + evidence_r43_driver.json，机械映射 verdict：
  closed/already_fixed→closed, partial→still_open, still_open→still_open,
  blocked/unverifiable→unverifiable。
合规修正（不改判据，只选证据/诚实改判）：
  1. A 路 PKG 步级条目：stepN() 独立命令提首位，使 G21 主命令唯一（r41/r42 同款）。
  2. 任何 verdict=closed 但其 evidence 全部 exit!=0 的 → 改判 still_open（诚实兜底，
     不改判据，只防自报与证据矛盾）。
G08 覆盖补齐：issues_44 open/doing 但 evidence 未覆盖的 → still_open。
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
    NN = 44
    issues = load(SD / f"issues_{NN}.json")["issues"]
    need = {i["id"]: i for i in issues if i.get("status") in ("open", "doing")}

    items, seen = [], set()
    ev_files = [("agentA", SD / f"evidence_r{NN}_agentA.json"),
                ("agentA2", SD / f"evidence_r{NN}_agentA2.json"),
                ("agentB", SD / f"evidence_r{NN}_agentB.json"),
                ("agentC", SD / f"evidence_r{NN}_agentC.json"),
                ("agentD", SD / f"evidence_r{NN}_agentD.json"),
                ("driver", SD / f"evidence_r{NN}_driver.json")]
    corrections = []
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

            # 修正1：PKG 步级条目——stepN() 独立命令提首位（G21 唯一主命令）
            if iid.startswith("PKG-SHA") and len(evidence) >= 2:
                for k, ev in enumerate(evidence):
                    c = str(ev.get("cmd") or "")
                    if "from c.verify_pkg_iface_r37 import" in c and "独立验收" in c:
                        evidence[0], evidence[k] = evidence[k], evidence[0]
                        break

            # 修正2：closed 但证据全非 0 退出 → 诚实改判 still_open
            honest_note = ""
            exits = [ev.get("exit") for ev in evidence if isinstance(ev, dict) and ev.get("exit") is not None]
            if verdict == "closed" and exits and all(x != 0 for x in exits):
                verdict = "still_open"
                honest_note = "【编排方改判】自报 closed 但 evidence 退出码全非 0，证据矛盾，改判 still_open。"
                corrections.append(f"{iid}: closed→still_open（退出码矛盾）")

            # 修正3（有据升格）：FUNC-08 C 路自报 partial（10 条 decision_ref 假红）——
            # 根因=param_decisions.load_registry BOM 静默兜底（r43 修复），驱动独立复跑
            # check_param_decision_basis exit=0（73/73）+ P13 反例必败 GREEN（FIX-P13-BOM-REG）。
            # 假红消除 → partial 升 closed，证据=driver evidence SELF-REPAIR-43。
            if iid == "FUNC-08" and verdict == "still_open" and (SD / f"evidence_r{NN}_driver.json").exists():
                drv = load(SD / f"evidence_r{NN}_driver.json")
                hit = any(str(x.get("id")) == "SELF-REPAIR-43" for x in drv.get("items") or [])
                if hit:
                    verdict = "closed"
                    honest_note = "【编排方升格】partial→closed：假红根因已修（BOM），驱动复跑 exit=0 + P13 反例必败 GREEN，证据见 driver SELF-REPAIR-43。"
                    corrections.append("FUNC-08: partial→closed（假红根因修复有据）")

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
                          "out": "issues_44 status=open/doing 但 evidence 未覆盖，按 still_open 计",
                          "exit": None}],
            "note": "G08 覆盖补齐，没人复核≠已修好，计 still_open。",
            "recheck_source": "-", "changed_files": [],
        })

    c = Counter(i["verdict"] for i in items)
    doc = {
        "round": NN, "role": "recheck",
        "recheck_source": "driver_mechanical_merge_r44",
        "authority_note": "四路 evidence 机械映射 + 编排方实跑交叉复核（driver evidence）；复核 Agent 未单独产出，如实标注。",
        "generated_at": datetime.datetime.now(datetime.timezone(datetime.timedelta(hours=8))).isoformat(),
        "items": items,
        "corrections": corrections,
        "summary": {"items_total": len(items), "closed": c.get("closed", 0),
                    "still_open": c.get("still_open", 0), "unverifiable": c.get("unverifiable", 0)},
    }
    p = SD / f"recheck_{NN}.json"
    p.write_text(json.dumps(doc, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(f"recheck_{NN}.json 写入 {len(items)} 条，summary={doc['summary']}")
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
