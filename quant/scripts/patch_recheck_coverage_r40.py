# -*- coding: utf-8 -*-
"""recheck_40 G08 覆盖补齐（编排方机械处理，协议第7步第0件事）。

协议明定：A=issues 里 open/doing 的 id，B=recheck.items[].id；A 中有 B 中没有的，
按 still_open 计（"没人复核 ≠ 已修好"），consecutive_open +1，报告首段标红。
本脚本机械补齐缺口，不改已有 verdict，只追加未覆盖条目。
"""
from __future__ import annotations
import json
from collections import Counter
from pathlib import Path

SD = Path(__file__).resolve().parents[1] / "state" / "loop"


def load(p):
    return json.loads(p.read_text(encoding="utf-8-sig"))


def main():
    issues = load(SD / "issues_40.json")["issues"]
    need = {i["id"]: i for i in issues if i.get("status") in ("open", "doing")}
    p = SD / "recheck_40.json"
    rec = load(p)
    is_list = isinstance(rec, list)
    items = rec if is_list else rec.get("items", [])
    have = {i["id"] for i in items if isinstance(i, dict) and i.get("id")}
    gap = [i for iid, i in need.items() if iid not in have]

    note = "本轮 recheck 未覆盖（issues open/doing 但无 evidence 条目）；按协议第7步第0件事，没人复核≠已修好，计 still_open、consecutive_open +1。"
    for i in gap:
        items.append({
            "id": i["id"],
            "verdict": "still_open",
            "queue_item": i.get("queue_item") or "T3",
            "evidence": [{"cmd": "(G08 覆盖补齐：本轮无独立复核命令)",
                          "out": "issues_40 该条 status=open/doing 但四路 evidence 未覆盖，按 still_open 计",
                          "exit": None}],
            "note": note,
        })

    if is_list:
        rec = items
    else:
        rec["items"] = items
        # summary 机械重算
        c = Counter(i.get("verdict") for i in items if isinstance(i, dict))
        rec["summary"] = {
            "items_total": len(items), "closed": c.get("closed", 0),
            "still_open": c.get("still_open", 0), "unverifiable": c.get("unverifiable", 0),
            "rejected_by_dev": c.get("rejected_by_dev", 0),
            "new_findings": len(rec.get("new_findings") or []),
        }
    p.write_text(json.dumps(rec, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(f"G08 覆盖补齐：+{len(gap)} 条 still_open；recheck 现 {len(items)} 条")
    print("补齐 id（前12）:", [i["id"][:40] for i in gap[:12]])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
