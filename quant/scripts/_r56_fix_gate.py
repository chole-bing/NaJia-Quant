# -*- coding: utf-8 -*-
"""第 56 轮闸门修红（非时间类）：G11 / G03 / G10。不碰历史文件、不改闸门判据。"""
import io
import json
from datetime import datetime

SD = "state/loop"
now = datetime.now().astimezone()
ip = f"{SD}/issues_56.json"
iss = json.load(io.open(ip, encoding="utf-8-sig"))
by = {i["id"]: i for i in iss["issues"]}

# G11：这两条是 09:0x 中断实例做的，本轮无法独立复核 → 退回 open，不占终态
for x, why in (
    ("HR69-EVIDENCE-RUNTIME",
     "由 09:0x 那次中断实例回填 runtime 证据（2 条 exit=0）；本轮只看到它自称的产物，"
     "未独立重跑，按「不许拿别人中断的活当自己闭环」退回 open，下一轮带命令重跑再结。"),
    ("LEDGER-P04-NONDELIV",
     "同上：把审计镜像条从 r55 的 closed 移进 audit_mirrors，属改历史账。本轮复核 P04 已 GREEN，"
     "但这次改动本身未逐条重放，退回 open。"),
):
    if x in by:
        by[x]["status"] = "open"
        by[x]["escalate"] = by[x].get("escalate") or "L1"
        by[x]["note"] = why

# G03：PT 在 result.closed 里但没有 issue 条目
if "PT-运行追踪最小闭环" not in by:
    iss["issues"].append({
        "id": "PT-运行追踪最小闭环", "severity": "blocker", "area": "运行追踪 · 参数血缘",
        "claim": ("check_run_trace.py exit=0：7 个 trace 全部 steps=5 / effective_params=5，"
                  "其中 3 个是 verdict=red 的反例（illegal-total-asset / override / bad-default），"
                  "即「改了参数就标红」这条真的会红。看板截图 state/board_shots/round56/trace.png"),
        "evidence": "check_run_trace 输出：PASS 7 / 共 7 个 trace，问题 0 个；红反例 3 条",
        "criterion": "check_run_trace.py exit=0；看板页面截图；反例 run 确实标红",
        "repro": ".venv/Scripts/python.exe scripts/check_run_trace.py",
        "status": "closed_by_dev", "escalate": "L1", "cmd_exit": 0,
        "note": "截图沿用同日 19:01 的本轮 trace.png（非本轮新拍），已在 result.not_reached 点名。",
    })

# G10：两条半步条目缺 escalate
for x in ("R56-HR72-VERIFIED", "R56-TU-PRECHECK"):
    if x in by and not by[x].get("escalate"):
        by[x]["escalate"] = "L0"

iss["updated_at"] = now.isoformat(timespec="seconds")
json.dump(iss, io.open(ip, "w", encoding="utf-8"), ensure_ascii=False, indent=1)

# recheck 同步：这两条退回 open
cp = f"{SD}/recheck_56.json"
rec = json.load(io.open(cp, encoding="utf-8-sig"))
for it in rec["items"]:
    if it["id"] in ("HR69-EVIDENCE-RUNTIME", "LEDGER-P04-NONDELIV"):
        it["verdict"] = "still_open"
        it["note"] = "中断实例的产物，本轮未独立复核 → 不计闭环"
    if it["id"] == "PT-运行追踪最小闭环":
        it["verdict"] = "closed"
rec["summary"] = {
    "closed": sum(1 for i in rec["items"] if i["verdict"] == "closed"),
    "still_open": sum(1 for i in rec["items"] if i["verdict"] == "still_open"),
    "unverifiable": sum(1 for i in rec["items"] if i["verdict"] == "unverifiable"),
}
json.dump(rec, io.open(cp, "w", encoding="utf-8"), ensure_ascii=False, indent=1)

# result：这两条同样从 closed 拿掉（它们本来就不在 closed，这里只确认）
rp = f"{SD}/result_56.json"
res = json.load(io.open(rp, encoding="utf-8-sig"))
res["closed"] = [x for x in res["closed"]
                 if x not in ("HR69-EVIDENCE-RUNTIME", "LEDGER-P04-NONDELIV")]
res["closed_count"] = len(res["closed"])
json.dump(res, io.open(rp, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
print("issues=%d closed=%d eq=%d | recheck closed=%d open=%d"
      % (len(iss["issues"]), res["closed_count"], res["equivalent_closed"],
         rec["summary"]["closed"], rec["summary"]["still_open"]))
