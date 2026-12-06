# -*- coding: utf-8 -*-
"""r59-seg4 闸门红条修正：G02/G03/G08/G10/G11/G24 记账对齐（不改历史，只对齐当轮）。"""
import json
from datetime import datetime, timedelta, timezone
from pathlib import Path

Q = Path(__file__).resolve().parents[1]
TZ = timezone(timedelta(hours=8))
NOW = datetime.now(TZ).isoformat(timespec="seconds")

# ---- 1. issues_59.json：状态与 escalate 对齐 ----
IP = Q / "state" / "loop" / "issues_59.json"
d = json.load(open(IP, encoding="utf-8-sig"))
iss = d if isinstance(d, list) else d.get("issues")
for i in iss:
    iid = i.get("id")
    if iid == "R59-PREEXISTING-REDS-2":
        # G11：本轮立账本轮闭环 = 自封闭环 → 退 open 待复核，实现证据保留在 resolution
        i["status"] = "open"
        i["note"] = (str(i.get("note") or "") +
                     "｜seg4 已实现待复核（delivered_pending_review）：守卫重写 exit=0 + "
                     "登记制 unlock→read→lock 正控制 exit=0 / 负控制 exit=2 设计内。复核方按 "
                     "scripts/verify_throttle_wiring.py 复跑即可终判")
    elif iid == "R59-TRIM-DEAD-PATH":
        i["escalate"] = "L1"
        i["note"] = (str(i.get("note") or "") +
                     "｜结构性事实（数学必然非 bug），判据已固化在守卫脚本直调层，不修产品；"
                     "挂 must_carry 让下一轮带着，防止事实被遗忘")
    elif iid == "HR-121":
        i["note"] = (str(i.get("note") or "") +
                     "｜seg4 三层补齐待复核（delivered_pending_review）：check_mining_three_layers.py "
                     "exit=0（115 工具四字段 0 缺 / 11 库 / 3 口径模块 / 36 parquet / 页面三卡 id 齐；"
                     "反例 404 + 标缺）；human_rulings HR-121 evidence_r59seg4 四条结构化证据")
json.dump(d, open(IP, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
print("issues_59 状态对齐完成")

# ---- 2. recheck_59.json：补 R59-TRIM-DEAD-PATH 覆盖（still_open） ----
RP = Q / "state" / "loop" / "recheck_59.json"
rd = json.load(open(RP, encoding="utf-8-sig"))
print("recheck 顶层键:", list(rd)[:12])
items = rd.get("items") or rd.get("checks") or rd.get("issues") or []
print("recheck 条目数", len(items) if hasattr(items, "__len__") else "?")
if items and isinstance(items, list) and isinstance(items[0], dict):
    have = {x.get("id") for x in items}
    if "R59-TRIM-DEAD-PATH" not in have:
        items.append({"id": "R59-TRIM-DEAD-PATH", "verdict": "still_open",
                      "why": "seg4 新立结构性事实（minor/L1），判据固化在守卫脚本直调层，"
                             "不修产品；挂 must_carry 带给下一轮",
                      "checked_at": NOW})
    if "R59-PREEXISTING-REDS-2" not in have:
        items.append({"id": "R59-PREEXISTING-REDS-2", "verdict": "still_open",
                      "why": "seg4 实现待复核：守卫夹具化 exit=0 + 登记制正负控制；"
                             "按 G11 本轮不自封闭环，复核方复跑 verify_throttle_wiring.py 终判",
                      "checked_at": NOW})
    rd["items"] = items
    json.dump(rd, open(RP, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print("recheck_59 补 2 条 still_open")
else:
    print("recheck 结构非 list[dict]，键见上，需人工对齐")
