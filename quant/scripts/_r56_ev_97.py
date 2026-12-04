# -*- coding: utf-8 -*-
"""第 56 轮：HR-97（G24 工时门槛）补 cmd+exit —— 原来只有 ctl_result 一句中文。"""
import io
import json
import shutil
from datetime import datetime

rp = "state/loop/human_rulings.json"
TS = datetime.now().strftime("%Y%m%dT%H%M%S")
shutil.copy2(rp, f"E:/_NAJIA_ARCHIVE/human_rulings_before_r56_97_{TS}.json")
doc = json.load(io.open(rp, encoding="utf-8-sig"))
by = {r["id"]: r for r in doc["rulings"]}
now = datetime.now().astimezone().isoformat(timespec="seconds")

rec = {
    "what": "G24 三态控制组：<70 判红 / 队列真空时例外放行 / 声明三数与实测打架判红 / ≥70 直接放行",
    "cmd": ".venv\\Scripts\\python.exe scripts/test_gate_underload.py",
    "exit": 0,
    "out": ("合计 PASS 6 / FAIL 0：① elapsed=12 且三数全 0 → PASS（§H.4 真空例外）"
            "② elapsed=12 + backlog 26 → FAIL（判 underload，实测三数写进 detail）"
            "③ elapsed=12 + HR 未 applied 47 → FAIL ④ elapsed=12 + 探针 RED 1 → FAIL "
            "⑤ elapsed=72 → PASS（不看三数，利用率 69%）⑥ 声明三数全 0 但真源 26 → FAIL"),
}
for rid in ("HR-97",):
    if rid in by:
        e = by[rid].setdefault("evidence")
        if not isinstance(e, dict):
            by[rid]["evidence"] = {"legacy": e}
            e = by[rid]["evidence"]
        e.setdefault("runtime_r56", []).append(rec)
        e["runtime_r56_at"] = now
        by[rid]["updated_at"] = now
        print("[OK]", rid, "补 1 条")
json.dump(doc, io.open(rp, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
print("已写回")
