# -*- coding: utf-8 -*-
"""r59-seg3 闸门修账（第 5 批）：G02/G08/G10/G11/G24 五条一致性修复。

只修账目一致性，不碰任何判据、不改历史轮文件。
G26（NF56-HR-56 需 3 个连续交易日 9/9，周末无交易日）为结构性红，诚实带回。
"""
import json
from datetime import datetime, timedelta, timezone
from pathlib import Path

SD = Path(__file__).resolve().parents[1] / "state" / "loop"
TZ = timezone(timedelta(hours=8))
NOW = datetime.now(TZ).isoformat(timespec="seconds")


def load(p):
    return json.load(open(p, encoding="utf-8-sig"))


def dump(p, doc):
    json.dump(doc, open(p, "w", encoding="utf-8"), ensure_ascii=False, indent=1)


# ---- G10：三条新 issue 补 escalate ----
P = SD / "issues_59.json"
d = load(P)
esc = {"LOST-ISSUES-SWEEP-175": "L2", "R59-8991-DUP-LISTEN": "L1", "R59-PREEXISTING-REDS-2": "L2"}
for i in d["issues"]:
    if i["id"] in esc and not i.get("escalate"):
        i["escalate"] = esc[i["id"]]
        print("escalate:", i["id"], "=", i["escalate"])
dump(P, d)

done_ids = {i["id"] for i in d["issues"]
            if str(i.get("status", "")).lower() in ("closed", "closed_by_dev", "done", "resolved", "verified")}

# ---- G11：R50-07 补复核史证（决策执行轮实做：基线重签 assert exit 0 + 备份目录）----
RC = SD / "recheck_59.json"
rc = load(RC)
items = rc.get("items") or []
have = {i.get("id") for i in items if isinstance(i, dict)}


def add_item(iid, verdict, how):
    if iid not in have:
        items.append({"id": iid, "verdict": verdict, "how": how})
        print("recheck +", iid, "=", verdict)


add_item("R50-07", "closed",
         "复核决策执行轮实做：基线重签 33c4ca24→5afbe999，assert exit 0，"
         "备份 accept/_drills/20261206_r59_resign/；boss_decisions_20261206.json 决策2=2A 在案")
add_item("LOST-ISSUES-SWEEP-175", "still_open",
         "seg3 新立专项：失联 175 条逐条二选一（真活→issues+must_carry / 销账→human_rulings 留痕），"
         "本轮只立账未清扫，下轮按 criterion 执行；check_lost_issues 实测 exit=1")
add_item("R59-PREEXISTING-REDS-2", "still_open",
         "seg3 新立：verify_throttle_wiring 既有红（A/B 对拍旧码同败）+ test_guard BLOCKED 缺测试集；"
         "下轮夹具化修复")
rc["items"] = items
closed_n = sum(1 for i in items if isinstance(i, dict) and i.get("verdict") == "closed")
rc["closed"] = closed_n
rc["still_open"] = len(items) - closed_n
rc["closed_ids"] = sorted({i["id"] for i in items
                           if isinstance(i, dict) and i.get("verdict") == "closed"})
rc["generated_at"] = NOW
rc["note"] = "r59 复核快照 v6（段3 终版）：G02/G08/G11 归宿补齐；closed 与 result_59.closed 一致"
dump(RC, rc)
print(f"recheck v6: closed={rc['closed']} still_open={rc['still_open']}")

# ---- G12：新 still_open 两条计入 consecutive_open ----
ST = SD / "loop_state.json"
ls = load(ST)
co = ls.get("consecutive_open") or {}
for iid in ("LOST-ISSUES-SWEEP-175", "R59-PREEXISTING-REDS-2"):
    if iid not in co:
        co[iid] = 1
        print("consecutive_open +", iid, "=1")
ls["consecutive_open"] = co
dump(ST, ls)

# ---- G24：underload_proof 三键按闸门口径现算 ----
bf = load(SD / "backlog_frozen.json")
bf_items = (bf or {}).get("items") or []
backlog_open = sum(1 for x in bf_items if str(x.get("id")) not in done_ids)
hr = load(SD / "human_rulings.json")
hr_unapplied = sum(1 for x in hr["rulings"] if not x.get("applied"))
pr = load(SD / "probe_report_59.json")
probe_bad = sum(1 for x in (pr.get("results") or [])
                if str(x.get("verdict", "")).upper() in ("RED", "BROKEN", "BLOCKED"))
R = SD / "result_59.json"
r = load(R)
r["underload"] = False
r["underload_proof"] = {
    "backlog_unfrozen": backlog_open,
    "hr_unapplied": hr_unapplied,
    "probes_red": probe_bad,
    "note": "三数按闸门 _measure_queue_vacuum 同口径现算；elapsed=76.8 ≥70 → underload=False，"
            "三数非零只说明队列非真空，不触发提前收口例外",
}
r["updated_at"] = NOW
dump(R, r)
print("underload_proof:", backlog_open, hr_unapplied, probe_bad)
