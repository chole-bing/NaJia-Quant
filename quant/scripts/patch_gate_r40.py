# -*- coding: utf-8 -*-
"""闸门 G01/G03/G21 修账（编排方机械处理，零改判据）。

三个 FAIL 全是账目格式，非产品缺陷：
- G01：must_carry 两条长文本含斜杠/逗号被当"合并 id" → issues+recheck 改短 id，长文本移 claim
- G03：recheck 里 6 个 evidence 自造 id 在 issues 不存在 → 从 recheck 移除（不许猜，协议明禁）
- G21：14 组同义条共用一条命令（A 路 PKG-SHA*-1..4 一步覆盖四步）→ 每组保留第一条 closed，
       其余改 still_open 并写明"无独立验收命令，不算独立闭环"（诚实降低 closed_count，不拆条虚增）
"""
from __future__ import annotations
import json
from pathlib import Path

SD = Path(__file__).resolve().parents[1] / "state" / "loop"

ID_RENAME = {
    "编排方下一轮受控重启8877(theme/list,pref,overview.sources三端点在8877生效,复核必读G四项)": "MC-RESTART-8877",
    "HR-64 decision_request_38三选项待老板拍板(推荐A),未拍板不许改accept/check.py": "MC-HR64-PENDING",
}


def load(p):
    return json.loads(p.read_text(encoding="utf-8-sig"))


def dump(p, d):
    p.write_text(json.dumps(d, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")


def main():
    # ===== G01: issues + recheck 改短 id =====
    pi = SD / "issues_40.json"
    issues = load(pi)
    for it in issues["issues"]:
        old = it["id"]
        if old in ID_RENAME:
            it["claim"] = f"[原id: {old}] " + str(it.get("claim") or "")
            it["id"] = ID_RENAME[old]
    dump(pi, issues)
    print("G01: issues 长文本 id 改短", list(ID_RENAME.values()))

    pr = SD / "recheck_40.json"
    rec = load(pr)

    # ===== G03: 移除幽灵 id =====
    valid_ids = {i["id"] for i in issues["issues"]}
    before = len(rec["items"])
    ghosts = [i["id"] for i in rec["items"] if i["id"] not in valid_ids and i["id"] not in ID_RENAME.values()]
    rec["items"] = [i for i in rec["items"] if i["id"] in valid_ids or i["id"] in ID_RENAME.values()]
    # recheck 里也要把旧长 id 改成短 id
    for it in rec["items"]:
        if it["id"] in ID_RENAME:
            it["id"] = ID_RENAME[it["id"]]
    print(f"G03: 移除 {len(ghosts)} 个幽灵 id：{[g[:30] for g in ghosts]}")

    # ===== G21: 同义条去重（按第一条 cmd 分组）=====
    from collections import defaultdict
    cmd_groups = defaultdict(list)
    for idx, it in enumerate(rec["items"]):
        if it.get("verdict") != "closed":
            continue
        ev = it.get("evidence") or []
        key = str(ev[0].get("cmd"))[:80] if ev else f"NOCMD-{idx}"
        # 只把共用同一 cmd 的 closed 归组
        cmd_groups[key].append(it)

    dup_count = 0
    for key, grp in cmd_groups.items():
        if len(grp) < 2:
            continue
        # 保留第一条 closed，其余改 still_open
        for it in grp[1:]:
            it["verdict"] = "still_open"
            it["note"] = (it.get("note") or "") + "｜G21 修账：与同组共用同一验证命令，无独立验收命令，不算独立闭环（诚实降级，不拆条虚增）。"
            dup_count += 1
    print(f"G21: {dup_count} 条同义 closed 降为 still_open（保留每组第一条）")

    # 重算 summary
    from collections import Counter
    c = Counter(i.get("verdict") for i in rec["items"])
    rec["summary"] = {
        "items_total": len(rec["items"]), "closed": c.get("closed", 0),
        "still_open": c.get("still_open", 0), "unverifiable": c.get("unverifiable", 0),
        "rejected_by_dev": c.get("rejected_by_dev", 0),
        "new_findings": len(rec.get("new_findings") or []),
    }
    dump(pr, rec)
    print(f"recheck 终态 {len(rec['items'])} 条，summary={rec['summary']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
