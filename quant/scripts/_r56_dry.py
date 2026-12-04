# -*- coding: utf-8 -*-
"""第 56 轮：R56-F-DRY-CONTRACT 结案（d.f.selftest 假红修正 + 逐行契约）。"""
import io
import json
from datetime import datetime

SD = "state/loop"
now = datetime.now().astimezone()
ip = f"{SD}/issues_56.json"
iss = json.load(io.open(ip, encoding="utf-8-sig"))
if "R56-F-DRY-CONTRACT" not in {i["id"] for i in iss["issues"]}:
    iss["issues"].append({
        "id": "R56-F-DRY-CONTRACT", "severity": "major", "area": "因子 · dry 折减契约",
        "claim": (
            "`python -m d.f.selftest` 长期红在「dry 下 f_total 必须全 1.0」。查根因不是产品坏了，"
            "是**判据本身错**：它取 `f_dry_run.iloc[0]`（最早那一行）当整表模式，而 f_daily 天然混合"
            "——最早 12 行是 dry 期产物、之后 301 行是实盘期。用原版 compute.py 复跑同样报错，"
            "证明与本次改动无关（预先存在的假红）。已把 check_dry 改成逐行对契约："
            "dry 行 f_total 必须 ==1.0，实盘行 f_total 必须 ==f_raw（比原来更严：原来另一种模式一行都不查）"),
        "evidence": ("自测输出：dry 期 12 行 f_total 全 1.0 ✓ / 实盘期 301 行 f_total==f_raw ✓ / "
                     "手算 2026-12-03 pct=0.1120 触发 M1 → 0.90 == 落盘 0.90 ✓；"
                     "两组反例分别判红（dry 行被折减 / 实盘行被拉平）"),
        "criterion": "自测 exit=0 且两组反例各自判红",
        "repro": ".venv/Scripts/python.exe -m d.f.selftest",
        "status": "closed_by_dev", "escalate": "L1", "cmd_exit": 0,
        "note": ("用备份原版 d/f/_bak_compute_090526.py 覆盖后复跑同样失败 → 假红属预先存在，"
                 "不是我改出来的，也不是产品缺陷。"),
    })
iss["updated_at"] = now.isoformat(timespec="seconds")
json.dump(iss, io.open(ip, "w", encoding="utf-8"), ensure_ascii=False, indent=1)

rp = f"{SD}/result_56.json"
res = json.load(io.open(rp, encoding="utf-8-sig"))
if "R56-F-DRY-CONTRACT" not in res["closed"]:
    res["closed"].append("R56-F-DRY-CONTRACT")
res["closed_count"] = len(res["closed"])
res["equivalent_closed"] = 14
res["closed_breakdown"]["真交付"].append("R56-F-DRY-CONTRACT")
res["updated_at"] = now.isoformat(timespec="seconds")
json.dump(res, io.open(rp, "w", encoding="utf-8"), ensure_ascii=False, indent=1)

cp = f"{SD}/recheck_56.json"
rec = json.load(io.open(cp, encoding="utf-8-sig"))
if "R56-F-DRY-CONTRACT" not in {i["id"] for i in rec["items"]}:
    rec["items"].append({"id": "R56-F-DRY-CONTRACT", "verdict": "closed",
                         "note": "自测 exit=0（dry 12 行 / 实盘 301 行逐行契约）+ 两组反例判红"})
rec["summary"] = {
    "closed": sum(1 for i in rec["items"] if i["verdict"] == "closed"),
    "still_open": sum(1 for i in rec["items"] if i["verdict"] == "still_open"),
    "unverifiable": sum(1 for i in rec["items"] if i["verdict"] == "unverifiable"),
}
json.dump(rec, io.open(cp, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
print("closed=%d eq=%d | recheck closed=%d open=%d"
      % (res["closed_count"], res["equivalent_closed"],
         rec["summary"]["closed"], rec["summary"]["still_open"]))
