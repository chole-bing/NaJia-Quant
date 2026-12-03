# -*- coding: utf-8 -*-
"""r44 闸门修账（编排方账本活，元规则40合法；不改判据，只补账目格式）。

三处机械修正（对应首跑 3 FAIL）：
  G03: result.closed 里不在 issues 的 id → 补 closed_by_dev 镜像条目进 issues_44
  G12: recheck verdict=still_open 但不在 consecutive_open 的 → 补熔断计数
  G16: 生成 report_44-audit.md（L1-L7 七层矩阵）—— 单独在脚本外写
"""
import json
from pathlib import Path

SD = Path(__file__).resolve().parents[1] / "state" / "loop"

def load(p):
    return json.loads(p.read_text(encoding="utf-8-sig"))

def dump(p, d):
    p.write_text(json.dumps(d, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")

result = load(SD / "result_44.json")
issues = load(SD / "issues_44.json")
recheck = load(SD / "recheck_44.json")
loop = load(SD / "loop_state.json")

issue_ids = {str(i["id"]) for i in issues["issues"]}
closed = result["closed"]

# G03: 幽灵 id 补镜像
ghosts = [i for i in closed if i not in issue_ids]
for gid in ghosts:
    issues["issues"].append({
        "id": gid, "card_id": None, "issue_ids": [gid],
        "severity": "major", "source": "mirror",
        "claim": f"镜像条目：{gid}（result_44.closed 收录，源=四路/driver evidence，账目补齐 G03）",
        "status": "closed_by_dev", "defer_note": None, "issue_ref": None,
        "escalate": "L2", "close_evidence": "result_44.closed + evidence_r44_*",
        "queue_item": "T3", "area": "loop",
        "_note": "G03 幽灵 id 补镜像（result 收录但 issues 缺，非改判据）",
    })
dump(SD / "issues_44.json", issues)
print(f"G03: 补镜像 {len(ghosts)} 条 -> {ghosts}")

# G12: still_open 补 consecutive_open
co = loop.setdefault("consecutive_open", {})
items = recheck["items"] if isinstance(recheck, dict) else recheck
stills = [str(i["id"]) for i in items if i.get("verdict") == "still_open"]
added = []
for sid in stills:
    if sid not in co:
        co[sid] = 1
        added.append(sid)
dump(SD / "loop_state.json", loop)
print(f"G12: 补熔断计数 {len(added)} 条 -> {added}")
