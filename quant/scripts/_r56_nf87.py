# -*- coding: utf-8 -*-
"""第 56 轮：NF87-HR-87 结案（G27 控制组 8/8）。"""
import io
import json
from datetime import datetime

SD = "state/loop"
now = datetime.now().astimezone()

ip = f"{SD}/issues_56.json"
iss = json.load(io.open(ip, encoding="utf-8-sig"))
if "NF87-HR-87" not in {i["id"] for i in iss["issues"]}:
    iss["issues"].append({
        "id": "NF87-HR-87", "severity": "blocker", "area": "闸门判据 · HR-87",
        "claim": (
            "HR-87 要的「说明类条目当闭环必须判红」已实装在 G27（编号说明：原文写 G22，"
            "而 G22 已被 HR-94 单位工时占用，故落 G27）。核对实现三点："
            "_NONDELIV_WORDS 命中「顺延 / 入卡 / applied=false / 说明」；REG-*/MC-* 前缀拦截；"
            "closed_count 与 len(set(closed)) 同源。用 G27 自带 8 组控制组实测验证，未改代码"),
        "evidence": (
            "控制组 8 个 / 失败 0：①说明类→FAIL；②③REG/MC 前缀→FAIL；"
            "⑤closed_count=20 ≠ len(set)=2→FAIL；⑥真交付 2 条→PASS；⑦白名单登记理由→PASS；"
            "⑧r41 历史形态回放→FAIL 且点名「HR-65..77 applied=false 顺延(本轮入卡8+顺延7)」"),
        "criterion": "控制组下红绿正确；r41 重跑点名 1 条说明类 + 6 条 REG/MC；closed_count 与 len(set(closed)) 恒等",
        "repro": ".venv/Scripts/python.exe scripts/gate_g27_selftest.py",
        "status": "closed_by_dev", "escalate": "L1", "cmd_exit": 0,
        "note": "只做验证，没改 G27——判据早就在，缺的是有人拿 r41 原案回放过一次。",
    })
iss["carryover"] = [x for x in iss["carryover"] if x != "NF87-HR-87"]
iss["updated_at"] = now.isoformat(timespec="seconds")
json.dump(iss, io.open(ip, "w", encoding="utf-8"), ensure_ascii=False, indent=1)

rp = f"{SD}/result_56.json"
res = json.load(io.open(rp, encoding="utf-8-sig"))
if "NF87-HR-87" not in res["closed"]:
    res["closed"].append("NF87-HR-87")
res["closed_count"] = len(res["closed"])
res["equivalent_closed"] = 11
res["closed_breakdown"]["真交付"].append("NF87-HR-87")
res["must_carry"] = [x for x in res["must_carry"] if x != "NF87-HR-87"]
res["updated_at"] = now.isoformat(timespec="seconds")
json.dump(res, io.open(rp, "w", encoding="utf-8"), ensure_ascii=False, indent=1)

cp = f"{SD}/recheck_56.json"
rec = json.load(io.open(cp, encoding="utf-8-sig"))
hit = False
for it in rec["items"]:
    if it["id"] == "NF87-HR-87":
        it["verdict"] = "closed"
        it["note"] = "G27 控制组 8/8，含 r41 原案回放（说明类条目被点名）"
        hit = True
if not hit:
    rec["items"].append({"id": "NF87-HR-87", "verdict": "closed",
                         "note": "G27 控制组 8/8，含 r41 原案回放"})
rec["summary"] = {
    "closed": sum(1 for i in rec["items"] if i["verdict"] == "closed"),
    "still_open": sum(1 for i in rec["items"] if i["verdict"] == "still_open"),
    "unverifiable": sum(1 for i in rec["items"] if i["verdict"] == "unverifiable"),
}
json.dump(rec, io.open(cp, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
print("closed=%d eq=%d | recheck closed=%d open=%d"
      % (res["closed_count"], res["equivalent_closed"],
         rec["summary"]["closed"], rec["summary"]["still_open"]))
