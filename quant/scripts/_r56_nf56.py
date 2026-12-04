# -*- coding: utf-8 -*-
"""第 56 轮：补 NF56-HR-56 进 issues（它一直是 must_carry，但卡片之外没有条目）。"""
import io
import json
from datetime import datetime

SD = "state/loop"
now = datetime.now().astimezone()
ip = f"{SD}/issues_56.json"
iss = json.load(io.open(ip, encoding="utf-8-sig"))
if "NF56-HR-56" not in {i["id"] for i in iss["issues"]}:
    iss["issues"].append({
        "id": "NF56-HR-56", "severity": "blocker", "area": "日更九步 · 连续达标",
        "claim": (
            "HR-56 要「日更九步连续 3 个交易日 status==ok 的实测输出」+「P06 同时给历史缺口与"
            "当前连续两个数」。本轮只做到前半：12-03 补跑到 ok=7/skipped=2 并按口径登记；"
            "P06 已同时输出「历史缺口 5 / 当前连续 0」；**连续 3 天这件事本轮结构上做不到**——"
            "需要 3 个自然日各跑一次全量，一轮只能覆盖 1 天"),
        "evidence": ("P06 实测输出：历史缺口 5 天（其中已登记接受 5 天）/ 当前连续 0 天九步全 ok"
                     "（基准日 2026-12-03）；12-03 明细 ok=7 skipped=['flow','ingest']"),
        "criterion": "连续 3 个交易日 9/9 + P06 双数输出 + 改判据须老板勾选",
        "repro": ".venv/Scripts/python.exe scripts/probes/p06_pipeline_state_integrity.py",
        "status": "open", "escalate": "L2", "cmd_exit": 0,
        "note": ("为什么本轮不结：不是挑软柿子，是这条要求天然跨 3 天。"
                 "另：P06 判据是否该分「当日 9/9」与「历史日 7/7」需老板在确认牌上单列（HR-56 明文），"
                 "本轮已立 R56-DAILY-HIST-CAP 承接这一半。"),
    })
iss["updated_at"] = now.isoformat(timespec="seconds")
json.dump(iss, io.open(ip, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
print("issues", len(iss["issues"]))
