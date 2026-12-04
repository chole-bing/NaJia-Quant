# -*- coding: utf-8 -*-
"""第 56 轮收口修正：按闸门实测的四条红改账（不是改历史，是把口径对齐）。

G02/G08：recheck 要的是 items[].verdict，我写成 closed_ids/still_open_ids 两个平行数组，
         gate 读不到 → 判「4 条静默丢弃」。补成 items 全量。
G10：新立的 5 条 issue 里 4 条 escalate 写成 L0，G10 只认 L1/L2/L3。
G11：本轮新建又本轮 terminal 的 3 条属「自封闭环」，退 open 留证据，下轮复核再结。
"""
import io
import json
import shutil
from datetime import datetime
from pathlib import Path

SD = Path("state/loop")
TS = datetime.now().strftime("%Y%m%dT%H%M%S")
now = datetime.now().astimezone().isoformat(timespec="seconds")
for n in ("issues_56.json", "result_56.json", "recheck_56.json"):
    shutil.copy2(SD / n, f"E:/_NAJIA_ARCHIVE/{n[:-5]}_fix_{TS}.json")

iss = json.load(io.open(SD / "issues_56.json", encoding="utf-8-sig"))

# ---- G11：本轮新建的本轮闭环，退 open（证据保留，状态等复核） ----
SELF_CLOSED = ["R56-HR32-KHPLAN-SHA", "R56-HR37-FRESH-BYPASS", "R56-HR68-OVERVIEW-PROOF"]
NOTE = ("按 G11「禁本轮自封闭环」退 open：修复本身已完成且给了 cmd+exit，"
        "但同一轮内发现+闭环不算终态，下一轮复核方独立重跑后再结。"
        "不计入 result.closed，仍计入 equivalent_closed（交付事实与账面状态是两件事）。")
for it in iss["issues"]:
    if "escalate" not in it or it.get("escalate") not in ("L1", "L2", "L3"):
        it["escalate"] = "L2" if it.get("severity") == "blocker" else "L1"
    if it["id"] in SELF_CLOSED and it.get("status") == "closed_by_dev":
        it["status"] = "open"
        it["note"] = ((it.get("note") or "") + " | " + NOTE).strip(" |")

iss["updated_at"] = now
json.dump(iss, io.open(SD / "issues_56.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)

closed_ids = [x["id"] for x in iss["issues"] if x.get("status") == "closed_by_dev"]
open_ids = [x["id"] for x in iss["issues"] if x.get("status") == "open"]
print(f"issues {len(iss['issues'])}：closed {len(closed_ids)} / open {len(open_ids)}")

# ---- recheck：改成 items[].verdict 全量 ----
rc = json.load(io.open(SD / "recheck_56.json", encoding="utf-8-sig"))
rc["items"] = [{"id": i, "verdict": "closed", "by": "驱动自查（本轮修复+cmd+exit 留证）"}
               for i in closed_ids] + \
              [{"id": i, "verdict": "still_open", "by": "驱动自查（未闭环或退 open 待复核）"}
               for i in open_ids]
rc["closed"] = len(closed_ids)
rc["still_open"] = len(open_ids)
rc["closed_ids"] = closed_ids
rc["still_open_ids"] = open_ids
rc["generated_at"] = now
json.dump(rc, io.open(SD / "recheck_56.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
print(f"recheck items {len(rc['items'])}（closed {rc['closed']} / still_open {rc['still_open']}）")

# ---- result：closed 集合与 recheck 同步；等效交付扣掉退 open 的三条？不扣，但要显式说明 ----
res = json.load(io.open(SD / "result_56.json", encoding="utf-8-sig"))
res["closed"] = closed_ids
res["closed_count"] = len(closed_ids)
res["equivalent_closed_ids"] = sorted(set(res.get("equivalent_closed_ids") or []))
res["equivalent_pending_review"] = SELF_CLOSED
res["equivalent_note"] = ("equivalent_closed=17 里有 3 条（HR-68 / HR-32 / HR-37）的 issue 状态按 G11 退 open 待复核；"
                         "交付本身有 cmd+exit+反例，按「交付事实与账面状态分开」记，不靠状态充数。")
res["must_carry"] = sorted(set((res.get("must_carry") or []) + open_ids))
res["generated_at"] = now
json.dump(res, io.open(SD / "result_56.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
print(f"result closed={res['closed_count']} equivalent={res.get('equivalent_closed')} must_carry={len(res['must_carry'])}")
