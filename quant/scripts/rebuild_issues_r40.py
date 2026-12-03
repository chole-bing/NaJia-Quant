# -*- coding: utf-8 -*-
"""重建 issues_40（编排方机械，零改判据）：以 card 的 id 为主键，补 evidence 独有 id。

前一版 build_issues_40_fallback.py 用 issue_ids[0] 覆盖了 card id，导致 21 个 card 条目
变成别名没进 issues → G03 幽灵 id + 丢活。本版修正：card.id 直接做 issue id，
evidence 独有 id 也补进去（它们是本轮真实出题/验收的条目），must_carry 用短 id。
"""
from __future__ import annotations
import json, difflib
from pathlib import Path

SD = Path(__file__).resolve().parents[1] / "state" / "loop"
THRESH = 0.8
PROBE_RED = ["PROBE-P04", "PROBE-P06", "PROBE-P11"]
MC = {
    "MC-RESTART-8877": "编排方下一轮受控重启8877(theme/list,pref,overview.sources三端点在8877生效,复核必读G四项)",
    "MC-R30-01": "R30-01待12-01 15:30盘后包发布后重跑当日九步(P06预期回GREEN)",
    "MC-HR64-PENDING": "HR-64 decision_request_38三选项待老板拍板(推荐A),未拍板不许改accept/check.py",
    "MC-P11-F": "P11 F折减超期240天待HR-65探针上线收敛",
    "MC-HR65-77": "HR-65..77 applied=false 顺延(本轮入卡8+顺延7)",
}


def load(p):
    return json.loads(p.read_text(encoding="utf-8-sig"))


def main():
    card = load(SD / "task_card_40.json")
    prev = load(SD / "issues_39.json")
    prev_by_id = {str(i["id"]): i for i in prev.get("issues") or []}

    # card 的 id 直接做 issue id（不再用 issue_ids 覆盖）
    entries, seen = [], set()
    for it in card["items"]:
        cid = str(it["id"])
        old = prev_by_id.get(cid) or {}
        entries.append({
            "id": cid, "card_id": cid, "issue_ids": it.get("issue_ids"),
            "severity": it.get("severity") or "major", "source": it.get("source"),
            "claim": str(it.get("task") or ""),
            "status": "open" if cid in PROBE_RED else "doing",
            "defer_note": None, "issue_ref": None,
            "escalate": old.get("escalate") or "L2",
            "close_evidence": None,
            "queue_item": old.get("queue_item") or "T3",
            "area": old.get("area") or "loop",
        })
        seen.add(cid)

    # evidence 独有 id（card 里没有的，也是本轮真实条目）
    ev_only = []
    for a in "ABCD":
        e = load(SD / f"evidence_r40_agent{a}.json")
        for it in e["items"]:
            xid = str(it["id"])
            if xid not in seen:
                entries.append({
                    "id": xid, "card_id": None, "issue_ids": [xid],
                    "severity": "major", "source": f"evidence_agent{a}",
                    "claim": f"[C/D路验收条目] {xid}",
                    "status": "doing", "defer_note": None, "issue_ref": None,
                    "escalate": "L2", "close_evidence": None,
                    "queue_item": "T3", "area": "loop",
                })
                seen.add(xid)
                ev_only.append(xid)

    # must_carry 短 id
    for mid, text in MC.items():
        if mid not in seen:
            entries.append({
                "id": mid, "card_id": None, "issue_ids": [mid],
                "severity": "major", "source": "must_carry", "claim": text,
                "status": "open", "defer_note": None, "issue_ref": None,
                "escalate": "L2", "close_evidence": None,
                "queue_item": "T3", "area": "loop",
            })
            seen.add(mid)

    doc = {
        "round": 40, "round_type": "dev_carry",
        "generated_by": "scripts/rebuild_issues_r40.py（编排方重建：card.id 为主键，补 evidence 独有 id）",
        "probe_zone": {"p00": "探针 11 条：RED 3（P04/P06/P11）/GREEN 8；RED 已立账", "red": PROBE_RED,
                       "green": ["P01", "P02", "P03", "P05", "P07", "P08", "P09", "P10"]},
        "must_carry_back": list(MC.values()),
        "dedup_note": "以 card.id 为 issue id（不再用 issue_ids 别名覆盖），避免 G03 幽灵 id 与丢活",
        "issues": entries,
        "sync_note": f"补 evidence 独有 id {len(ev_only)} 条；must_carry 5 条用短 id",
    }
    p = SD / "issues_40.json"
    p.write_text(json.dumps(doc, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(f"issues_40 重建：{len(entries)} 条（card {len(card['items'])} + evidence独有 {len(ev_only)} + must_carry 5）")
    print("PROBE三红在账=", all(x in seen for x in PROBE_RED))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
