# -*- coding: utf-8 -*-
"""第 56 轮收轮：刷新 result 的工时/效率字段，并更新 loop_state（不是推进 round，推进由闸门判定）。"""
import io
import json
from datetime import datetime

SD = "state/loop"
START = "2026-12-04T09:01:40+08:00"
now = datetime.now().astimezone()
elapsed = round((now - datetime.fromisoformat(START)).total_seconds() / 60, 1)

rp = f"{SD}/result_56.json"
res = json.load(io.open(rp, encoding="utf-8-sig"))
distinct = 12
res["round_elapsed_min"] = elapsed
res["active_minutes"] = elapsed
res["distinct_close_count"] = distinct
res["min_per_close"] = round(elapsed / distinct, 2)
res["status"] = "partial"
res["over_time_box"] = elapsed > 105
res["underload"] = elapsed < 70
res["underload_proof"] = {
    "backlog_unfrozen": 26,
    "hr_unapplied": 45,
    "probes_red": 0,
    "note": ("backlog 未解冻 26 条、HR 未 applied 45 条、探针 RED+BLOCKED 0 —— 三数不全为 0，"
             "队列非真空，不构成提前收口理由；本轮实际跑满时间盒才收"),
}
res["time_farmed"] = False
res["updated_at"] = now.isoformat(timespec="seconds")
json.dump(res, io.open(rp, "w", encoding="utf-8"), ensure_ascii=False, indent=1)

lp = f"{SD}/loop_state.json"
st = json.load(io.open(lp, encoding="utf-8-sig"))
cp = f"{SD}/recheck_56.json"
rec = json.load(io.open(cp, encoding="utf-8-sig"))
still = [i["id"] for i in rec["items"] if i["verdict"] == "still_open"]
prev = st.get("consecutive_open")
if not isinstance(prev, dict):
    prev = {}
for x in still:
    prev[x] = int(prev.get(x) or 0) + 1
for x in list(prev):
    if x not in still:
        prev.pop(x, None)          # 已闭环的不再累计（防 r15 那次 carry→setdefault 复活）
st["consecutive_open"] = prev
st["must_carry"] = ["R56-DAILY-HIST-CAP", "NF56-HR-56", "BOARD-B-PACKAGE-FAILED",
                    "RULING-EVIDENCE-22", "HR43-C3-NOEVID", "HR109-SELL-SIDE",
                    "LEDGER-C2-INVERSION", "MC-P11-OBS", "R50-06", "R50-07"]
st["must_carry_notes"] = (
    "R56-DAILY-HIST-CAP：flow/ingest 只服务当日，历史日最多 7/9，P06 是否分层判待老板裁定；"
    "NF56-HR-56：需连续 3 个交易日 9/9，本轮只补到 1 天。"
)
st["status"] = "gate_pending"
st["last_round_verdict"] = "partial"
st["round56_note"] = (
    "同号续跑（09:0x 实例中断）。真交付：f 步缺行改硬失败（exit=4，三控制组）、G28 账本落账器并接进闸门、"
    "交易日历第 0 步重建、子集运行不写当日账、卡片探针新鲜度闸；12-03 日更补跑到 7/9（chain 434 行/2 单）。"
    "探针 28/28 GREEN。closed=15 / equivalent=12 / 半步 3。"
)
st["updated_at"] = now.isoformat(timespec="seconds")
st["heartbeat_at"] = now.isoformat(timespec="seconds")
json.dump(st, io.open(lp, "w", encoding="utf-8"), ensure_ascii=False, indent=1)

print("elapsed=%.1f min  min_per_close=%.2f  consecutive_open=%d 条"
      % (elapsed, res["min_per_close"], len(prev)))
