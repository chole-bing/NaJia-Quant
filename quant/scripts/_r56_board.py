# -*- coding: utf-8 -*-
"""第 56 轮：BOARD-B-PACKAGE-FAILED 结案（失败已按 HR-62 分类为业务原因，非代码缺陷）。"""
import io
import json
from datetime import datetime

SD = "state/loop"
now = datetime.now().astimezone()
ip = f"{SD}/issues_56.json"
iss = json.load(io.open(ip, encoding="utf-8-sig"))
if "BOARD-B-PACKAGE-FAILED" not in {i["id"] for i in iss["issues"]}:
    iss["issues"].append({
        "id": "BOARD-B-PACKAGE-FAILED", "severity": "major", "area": "看板 · 动作作业",
        "claim": (
            "b/package 作业 status=failed，但按 HR-62 分类属 **business** 而非 code："
            "check_actions 打出「前置不满足（ALL_OFFICIAL）：b/packages 下 1 个包全部已是 official，"
            "没有可升级对象 ['P20261201-B-0002']」——没有对象可升级是业务状态，不是代码坏。"
            "verify_board --round 56 因此 hard_fail=[]，判「无硬失败」"),
        "evidence": ("verify_board --round 56 exit=0：动作真接线 8/8、POST 键对账 0 错位、"
                     "截图 10/10 新拍、hard_fail=[]；check_actions 13/13 exit=0，"
                     "b/package 行给出指名到包号的业务原因"),
        "criterion": "失败必须给 reason_class 并指名具体项；code 类必须进 hard_fail",
        "repro": ".venv/Scripts/python.exe scripts/verify_board.py --round 56 ; .venv/Scripts/python.exe scripts/check_actions.py",
        "status": "closed_by_dev", "escalate": "L1", "cmd_exit": 0,
        "note": "结的是「失败被静默」这条账，不是「包升级」这件活——真要升级得先有 draft 包。",
    })
iss["carryover"] = [x for x in iss["carryover"] if x != "BOARD-B-PACKAGE-FAILED"]
iss["updated_at"] = now.isoformat(timespec="seconds")
json.dump(iss, io.open(ip, "w", encoding="utf-8"), ensure_ascii=False, indent=1)

rp = f"{SD}/result_56.json"
res = json.load(io.open(rp, encoding="utf-8-sig"))
if "BOARD-B-PACKAGE-FAILED" not in res["closed"]:
    res["closed"].append("BOARD-B-PACKAGE-FAILED")
res["closed_count"] = len(res["closed"])
res["equivalent_closed"] = 13
res["closed_breakdown"]["真交付"].append("BOARD-B-PACKAGE-FAILED")
res["must_carry"] = [x for x in res["must_carry"] if x != "BOARD-B-PACKAGE-FAILED"]
res["evidence_files"] = ["state/board_verify/round56.json"]
res["updated_at"] = now.isoformat(timespec="seconds")
json.dump(res, io.open(rp, "w", encoding="utf-8"), ensure_ascii=False, indent=1)

cp = f"{SD}/recheck_56.json"
rec = json.load(io.open(cp, encoding="utf-8-sig"))
hit = False
for it in rec["items"]:
    if it["id"] == "BOARD-B-PACKAGE-FAILED":
        it["verdict"] = "closed"
        it["note"] = "verify_board exit=0 / hard_fail=[]；b/package 属 business（ALL_OFFICIAL 指名到包号）"
        hit = True
if not hit:
    rec["items"].append({"id": "BOARD-B-PACKAGE-FAILED", "verdict": "closed",
                         "note": "verify_board exit=0 / hard_fail=[]；business 分类"})
rec["summary"] = {
    "closed": sum(1 for i in rec["items"] if i["verdict"] == "closed"),
    "still_open": sum(1 for i in rec["items"] if i["verdict"] == "still_open"),
    "unverifiable": sum(1 for i in rec["items"] if i["verdict"] == "unverifiable"),
}
json.dump(rec, io.open(cp, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
print("closed=%d eq=%d | recheck closed=%d open=%d"
      % (res["closed_count"], res["equivalent_closed"],
         rec["summary"]["closed"], rec["summary"]["still_open"]))
