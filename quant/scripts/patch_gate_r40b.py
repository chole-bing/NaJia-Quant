# -*- coding: utf-8 -*-
"""闸门收尾修账：G01 组合 id、G21 剩余同义条、G12 重算 consecutive_open。零改判据。"""
from __future__ import annotations
import json
from pathlib import Path

SD = Path(__file__).resolve().parents[1] / "state" / "loop"
OLD = "NF69-HR-69/NF74-HR-74/HR-43销账核对"
NEW = "NF69-74-HR43-AUDIT"


def load(p):
    return json.loads(p.read_text(encoding="utf-8-sig"))


def dump(p, d):
    p.write_text(json.dumps(d, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")


def main():
    # G01: issues + recheck 改组合 id
    pi = SD / "issues_40.json"
    iss = load(pi)
    for it in iss["issues"]:
        if it["id"] == OLD:
            it["claim"] = f"[原组合id: {OLD}] " + str(it.get("claim") or "")
            it["id"] = NEW
    dump(pi, iss)

    pr = SD / "recheck_40.json"
    rec = load(pr)
    for it in rec["items"]:
        if it["id"] == OLD:
            it["id"] = NEW

    # G21: 剩余同义条（按首条 cmd 分组，保留第一条 closed，其余降级）
    from collections import defaultdict
    groups = defaultdict(list)
    for it in rec["items"]:
        if it.get("verdict") != "closed":
            continue
        ev = it.get("evidence") or []
        key = str(ev[0].get("cmd"))[:80] if ev else ""
        if key:
            groups[key].append(it)
    n = 0
    for key, grp in groups.items():
        if len(grp) < 2:
            continue
        for it in grp[1:]:
            it["verdict"] = "still_open"
            it["note"] = (it.get("note") or "") + "｜G21修账：共用验证命令，无独立闭环，降级。（零改判据）"
            n += 1
    from collections import Counter
    c = Counter(i.get("verdict") for i in rec["items"])
    rec["summary"] = {"items_total": len(rec["items"]), "closed": c.get("closed", 0),
                      "still_open": c.get("still_open", 0), "unverifiable": c.get("unverifiable", 0),
                      "rejected_by_dev": c.get("rejected_by_dev", 0),
                      "new_findings": len(rec.get("new_findings") or [])}
    dump(pr, rec)
    print(f"G01: 组合 id 改短 {NEW}；G21: 再降级 {n} 条；recheck closed={c.get('closed')}")

    # G12: 确保 recheck 判 still_open/unverifiable 的 id 都计入 consecutive_open
    # 已在 finalize_state_r40 中 +1 过的保持原值；本轮新降级、尚未入账的补 1（不重复膨胀）
    ps = SD / "loop_state.json"
    st = load(ps)
    co = dict(st.get("consecutive_open") or {})
    added = 0
    for it in rec["items"]:
        iid, v = it["id"], it.get("verdict")
        if v in ("still_open", "unverifiable") and iid not in co:
            co[iid] = 1
            added += 1
        elif v in ("closed", "rejected_by_dev"):
            co.pop(iid, None)
    st["consecutive_open"] = co
    st["status"] = "continue"
    dump(ps, st)
    print(f"G12: consecutive_open 现 {len(co)} 条（本轮新补 {added} 条，已入账的不重复累加）")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
