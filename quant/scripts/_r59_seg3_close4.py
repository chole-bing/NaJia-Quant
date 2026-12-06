# -*- coding: utf-8 -*-
"""r59-seg3 落账（第 6 批）：R59-P12-GLOB-BAK 立账闭环。"""
import json
from datetime import datetime, timedelta, timezone
from pathlib import Path

SD = Path(__file__).resolve().parents[1] / "state" / "loop"
TZ = timezone(timedelta(hours=8))
NOW = datetime.now(TZ).isoformat(timespec="seconds")

P = SD / "issues_59.json"
d = json.load(open(P, encoding="utf-8-sig"))
nid = "R59-P12-GLOB-BAK"
if nid not in [i["id"] for i in d["issues"]]:
    d["issues"].append({
        "id": nid, "severity": "minor", "area": "探针卫生", "escalate": "L3",
        "claim": ("p12_must_carry_wiring.py 的 glob(\"issues_*.json\") 把备份 "
                  "issues_59_bak_dec_210758.json 排在 issues_59.json 之后当最新（[-1] 取尾），"
                  "备份里没有新立条目 → must_carry 兑现检查假红。"),
        "fix": "探针加 iss_files 过滤：只认 issues_<纯数字>.json（正则 issues_\\d+\\.json$）。",
        "evidence": [
            "修前实跑：p12 → RED miss=[LOST-ISSUES-SWEEP-175]（实况抓到，非构造）",
            "修后实跑：p12 → GREEN 8 条全兑现 消费者兼容 2/2",
        ],
        "status": "closed_by_dev", "created_in": "r59", "fixed_in": "r59-seg3",
        "closed_at": NOW,
    })
json.dump(d, open(P, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
print("issues +", nid)

R = SD / "result_59.json"
r = json.load(open(R, encoding="utf-8-sig"))
if nid not in r["closed"]:
    r["closed"].append(nid)
r["closed_count"] = len(r["closed"])
r["equivalent_closed"] = len(r["closed"])
r["min_per_close"] = round(r["round_elapsed_min"] / max(len(r["closed"]), 1), 2)
json.dump(r, open(R, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
print("result.closed =", r["closed_count"])

RC = SD / "recheck_59.json"
rc = json.load(open(RC, encoding="utf-8-sig"))
if nid not in [i.get("id") for i in rc["items"]]:
    rc["items"].append({"id": nid, "verdict": "closed",
                        "how": "修前 RED（实况）→ 修后 GREEN（8 条全兑现）；探针文件筛选修复"})
rc["closed"] = sum(1 for i in rc["items"] if i.get("verdict") == "closed")
rc["still_open"] = len(rc["items"]) - rc["closed"]
rc["closed_ids"] = sorted({i["id"] for i in rc["items"] if i.get("verdict") == "closed"})
json.dump(rc, open(RC, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
print("recheck closed =", rc["closed"], "still_open =", rc["still_open"])
