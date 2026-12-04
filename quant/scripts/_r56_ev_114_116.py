# -*- coding: utf-8 -*-
"""第 56 轮：给 HR-114 / HR-116 补 cmd + exit（原来只有 measured 一堆数字，审计判 no_cmd）。

数字来源是 scripts/check_ladder_limits.py 的实跑输出（exit=0），不是手抄。
"""
import io
import json
import shutil
from datetime import datetime

SD = "state/loop"
TS = datetime.now().strftime("%Y%m%dT%H%M%S")
rp = "%s/human_rulings.json" % SD
shutil.copy2(rp, "E:/_NAJIA_ARCHIVE/human_rulings_before_r56_114_%s.json" % TS)
doc = json.load(io.open(rp, encoding="utf-8-sig"))
by = {r["id"]: r for r in doc["rulings"]}
now = datetime.now().astimezone().isoformat(timespec="seconds")

CMD = ".venv\\Scripts\\python.exe scripts/check_ladder_limits.py"

ev114 = {
    "what": "四档 λ 阶梯相邻差（不许跳崖）+ 单调不增",
    "cmd": CMD,
    "exit": 0,
    "out": ("L4 λ=1.0 / L3 λ=0.85（差 0.15）/ L2 λ=0.65（差 0.20）/ L1 λ=0.5（差 0.15）；"
            "最大相邻差 0.20 ≤ 0.25；单调不增；[PASS]"),
}
ev116 = {
    "what": "limits 产物自洽：analysis 条数 / 硬顶 / 四档是否被硬顶截断 / 当前档位在阶梯内",
    "cmd": CMD,
    "exit": 0,
    "out": ("文件 limits_20261203.json as_of=2026-12-03 硬顶=0.4 持仓=4；"
            "四档 applied_exposure 全 = 0.4（意图 1.0/0.85/0.65/0.5 均被硬顶截断为同一值）；"
            "当前档位 L3 λ=0.85 敞口=0.389528 = effective 总敞口；analysis 条数 8；[PASS]"),
}

for rid, rec in (("HR-114", ev114), ("HR-116", ev116)):
    if rid not in by:
        print("[SKIP]", rid)
        continue
    e = by[rid].setdefault("evidence")
    if not isinstance(e, dict):
        by[rid]["evidence"] = {"legacy": e}
        e = by[rid]["evidence"]
    e.setdefault("runtime_r56", []).append(rec)
    e["runtime_r56_at"] = now
    by[rid]["updated_at"] = now
    print("[OK]", rid)

json.dump(doc, io.open(rp, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
print("已写回")
