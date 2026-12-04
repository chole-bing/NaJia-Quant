# -*- coding: utf-8 -*-
"""第 56 轮：NF89-HR-89 结案（r42/r43 等效回填复核）。"""
import io
import json
from datetime import datetime

SD = "state/loop"
now = datetime.now().astimezone()

ip = f"{SD}/issues_56.json"
iss = json.load(io.open(ip, encoding="utf-8-sig"))
if "NF89-HR-89" not in {i["id"] for i in iss["issues"]}:
    iss["issues"].append({
        "id": "NF89-HR-89", "severity": "blocker", "area": "账本 · HR-89 等效回填",
        "claim": (
            "HR-89 要求给 result_42/43 回填 equivalent_closed + equivalence_basis + "
            "equivalence_cmd，且「复算不同不许改数迁就」。核对现状：两文件三字段均在，"
            "值 10 / 6 与裁定基线一致；用 scripts/backfill_equiv_42_43.py --check 重算，"
            "扣减项逐条列名（r42 扣 8 条包线拆件加回 2 个不同包；r43 再扣 3 条跨轮重复），"
            "幂等复算结果仍 10 / 6"),
        "evidence": (
            "backfill_equiv_42_43.py --check exit=0；全文：r42 16−8+2−0−0=10（HR-89 基线 10）；"
            "r43 15−8+2−0−3=6（HR-89 基线 6）；[OK] 幂等"),
        "criterion": "result_42.equivalent_closed==10 且 result_43.equivalent_closed==6，两者都带 basis 与 cmd",
        "repro": ".venv/Scripts/python.exe scripts/backfill_equiv_42_43.py --check",
        "status": "closed_by_dev", "escalate": "L1", "cmd_exit": 0,
        "note": "只做复核，未改历史 result——回填 r42/r43 时就已按裁定算好，本轮补的是「有人真跑一遍复算」。",
    })
iss["carryover"] = [x for x in iss["carryover"] if x != "NF89-HR-89"]
iss["updated_at"] = now.isoformat(timespec="seconds")
json.dump(iss, io.open(ip, "w", encoding="utf-8"), ensure_ascii=False, indent=1)

rp = f"{SD}/result_56.json"
res = json.load(io.open(rp, encoding="utf-8-sig"))
if "NF89-HR-89" not in res["closed"]:
    res["closed"].append("NF89-HR-89")
res["closed_count"] = len(res["closed"])
res["equivalent_closed"] = 12
res["closed_breakdown"]["真交付"].append("NF89-HR-89")
res["must_carry"] = [x for x in res["must_carry"] if x != "NF89-HR-89"]
res["updated_at"] = now.isoformat(timespec="seconds")
json.dump(res, io.open(rp, "w", encoding="utf-8"), ensure_ascii=False, indent=1)

cp = f"{SD}/recheck_56.json"
rec = json.load(io.open(cp, encoding="utf-8-sig"))
hit = False
for it in rec["items"]:
    if it["id"] == "NF89-HR-89":
        it["verdict"] = "closed"
        it["note"] = "backfill_equiv_42_43 --check exit=0，10/6 与基线一致且幂等"
        hit = True
if not hit:
    rec["items"].append({"id": "NF89-HR-89", "verdict": "closed",
                         "note": "backfill_equiv_42_43 --check exit=0，10/6 与基线一致且幂等"})
rec["summary"] = {
    "closed": sum(1 for i in rec["items"] if i["verdict"] == "closed"),
    "still_open": sum(1 for i in rec["items"] if i["verdict"] == "still_open"),
    "unverifiable": sum(1 for i in rec["items"] if i["verdict"] == "unverifiable"),
}
json.dump(rec, io.open(cp, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
print("closed=%d eq=%d | recheck closed=%d open=%d"
      % (res["closed_count"], res["equivalent_closed"],
         rec["summary"]["closed"], rec["summary"]["still_open"]))
print("still_open:", [i["id"] for i in rec["items"] if i["verdict"] == "still_open"])
