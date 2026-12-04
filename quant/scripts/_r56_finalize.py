# -*- coding: utf-8 -*-
"""第 56 轮收尾：登记 G28 的自指时序问题 + 定稿 loop_state 备注。"""
import io
import json
import shutil
from datetime import datetime

SD = "state/loop/"
TS = datetime.now().strftime("%H%M%S")
now = datetime.now().astimezone().isoformat(timespec="seconds")

shutil.copy2(SD + "issues_56.json", "E:/_NAJIA_ARCHIVE/issues_56_bak_g28_%s.json" % TS)
d = json.load(io.open(SD + "issues_56.json", encoding="utf-8-sig"))

NEW = {
    "id": "R56-G28-SELFREF",
    "severity": "major",
    "area": "闸门 · G28 与 regate 写入顺序",
    "claim": ("G28 的判据是「有写入必有更晚的 regate」，但 regate 是由 close_round_postwrite.py "
              "在**跑完闸门之后**追加进 gate_56.json 的。于是出现自指：判 G28 的那一次运行里 "
              "regate 还不存在 → 必然判红；等脚本把 regate 写进去，判词已经定型。"
              "实测证据：gate_56.json 现在 regate 有 1 条（at=2026-12-04T10:12:59，exit_code=1），"
              "而文件内的 G28 判词写的是「无任何 regate 记录」。同一份文件自己打自己。"
              "另一个副作用：`_loop_gate.py --json gate_56.json` 每次运行都整文件覆盖，"
              "把上一轮追加的 regate 记录冲掉 —— 所以 regate 历史永远只有 0 或 1 条。"),
    "evidence": ("gate_56.json: regate=1 条 @10:12:59 / G28.detail=『gate_56.json 无任何 regate 记录』；"
                 "连续三次运行序列 10:10:48 regate → 10:12:48 闸门（regate 被冲掉，G28 红）→ "
                 "10:12:59 regate 重新追加（1 条）→ 现在文件里就有 1 条。"),
    "criterion": ("G28 不许自指：要么 regate 记录落进 loop_state（不被 gate_*.json 覆盖），"
                  "要么把「regate 写入」放在闸门计算之前（先登记本轮复跑意图再评估），"
                  "要么 G28 判词明确区分「无 regate」与「regate 早于最后一次写入」。"
                  "修完必须给控制组：有 regate 且晚于写 → PASS / 有 regate 但早于写 → FAIL / 无 regate → FAIL。"),
    "repro": (".venv\\Scripts\\python.exe scripts/close_round_postwrite.py --round 56 --regate; "
              ".venv\\Scripts\\python.exe accept/_loop_gate.py --round 56 --json state/loop/gate_56.json"),
    "cmd_exit": 1,
    "status": "open",
    "escalate": "L1",
    "note": ("本轮**不**为了把 G28 变绿而重跑闸门：重跑会冲掉刚写进去的 regate，"
             "等于用「抹掉证据」换绿灯（宪法第 7 条精神）。当前 gate_56.json 保留 1 条 regate + G28 判词，"
             "两者并存正是这条 issue 的证据。"),
}

ids = {x["id"] for x in d["issues"]}
if NEW["id"] in ids:
    for x in d["issues"]:
        if x["id"] == NEW["id"]:
            x.update(NEW)
else:
    d["issues"].append(NEW)
d["updated_at"] = now
json.dump(d, io.open(SD + "issues_56.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)

c = [x["id"] for x in d["issues"] if x.get("status") == "closed_by_dev"]
o = [x["id"] for x in d["issues"] if x.get("status") == "open"]

rc = json.load(io.open(SD + "recheck_56.json", encoding="utf-8-sig"))
rc["items"] = [{"id": i, "verdict": "closed"} for i in c] + \
              [{"id": i, "verdict": "still_open"} for i in o]
rc["closed"], rc["still_open"] = len(c), len(o)
rc["closed_ids"], rc["still_open_ids"] = c, o
rc["generated_at"] = now
json.dump(rc, io.open(SD + "recheck_56.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)

r = json.load(io.open(SD + "result_56.json", encoding="utf-8-sig"))
r["closed"], r["closed_count"], r["must_carry"] = c, len(c), sorted(o)
r["gate_verdict"] = "FAIL"
r["gate_summary"] = "PASS=28 WARN=0 FAIL=2（G26 blocker 未闭环 / G28 regate 时序自指）"
r["round_advance"] = False
r["round_advance_reason"] = ("闸门 exit=1。两条红：① G26 —— 卡上 blocker `NF56-HR-56` 要求连续 3 个交易日 9/9，"
                             "本轮只补到 1 天（12-03 的 7/9 + 12-04 的 6/9），物理上不可能一轮做完，原样带回下一轮；"
                             "② G28 —— regate 写入晚于 G28 计算的自指问题（R56-G28-SELFREF），"
                             "文件里 regate 与「无 regate」判词并存，是工具缺陷不是产物缺陷。")
r["generated_at"] = now
json.dump(r, io.open(SD + "result_56.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)

ls = json.load(io.open(SD + "loop_state.json", encoding="utf-8-sig"))
ls["round56_final"] = {
    "at": now,
    "gate": "FAIL PASS=28 WARN=0 FAIL=2 exit=1",
    "round_advance": False,
    "next_round": 56,
    "red": ["G26: 卡上 blocker NF56-HR-56 未闭环（需连续 3 交易日 9/9）",
            "G28: regate 写入晚于计算的自指（R56-G28-SELFREF，已有 1 条 regate @10:12:59）"],
    "probes": "31 条：RED 2（P06 今日 6/9 因开盘中源侧无数据 / P11 f_dry_run 配置与数据冲突 301 天）+ GREEN 29",
    "equivalent_closed": r.get("equivalent_closed"),
    "closed": len(c),
    "elapsed_min": r.get("round_elapsed_min"),
    "must_carry_total": len(o),
    "first_priority_next": ["NF56-HR-56（blocker，最高优先）", "R56-P11-F-DRY-HIST（先定 f_dry_run 列语义）",
                            "R56-G28-SELFREF（工具自指）", "R56-HR107-112-CONTRA（6 条自述待施，要么做要么撤）"],
}
ls["must_carry"] = sorted(o)
ls["must_carry_notes"] = ("第 56 轮 must_carry 全量 " + str(len(o)) + " 条；"
                          "最重的是 blocker NF56-HR-56（连续 3 个交易日 9/9，需真实交易日推进，不能一轮造）。")
ls["updated_at"] = now
json.dump(ls, io.open(SD + "loop_state.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)

print("issues %d：closed %d / open %d" % (len(d["issues"]), len(c), len(o)))
print("loop_state.round56_final 已写")
