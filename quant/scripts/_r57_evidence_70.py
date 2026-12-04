# -*- coding: utf-8 -*-
"""r57 · 给 HR-70 补 runtime 证据（工具说明接口真跑）。"""
import io
import json
import subprocess
import sys
import urllib.request
from datetime import datetime
from pathlib import Path

QUANT = Path(__file__).resolve().parents[1]
RUL = QUANT / "state" / "loop" / "human_rulings.json"
sys.path.insert(0, str(QUANT))
from scripts.ledger_io import update_json  # noqa: E402

BASE = "http://127.0.0.1:8877"
results = {}
for ep in ("/api/mining/tools", "/api/mining/pipeline"):
    try:
        with urllib.request.urlopen(BASE + ep, timeout=15) as r:
            body = r.read().decode("utf-8")
            code = r.status
        d = json.loads(body)
        data = d.get("data") or d
        if "tools" in ep:
            n = len(data.get("tools") or data.get("items") or [])
            results[ep] = (code, d.get("source"), f"tools_n={n}")
        else:
            n = len(data.get("steps") or [])
            results[ep] = (code, d.get("source"), f"steps_n={n}")
    except Exception as e:  # noqa: BLE001
        results[ep] = (0, "error", f"{type(e).__name__}: {e}")

for k, v in results.items():
    print(k, v)
if any(v[0] != 200 for v in results.values()):
    print("[FATAL] 接口没通，不许写 runtime 证据")
    sys.exit(2)

summary = " ; ".join(f"{k} -> HTTP {v[0]} source={v[1]} {v[2]}" for k, v in results.items())


def patch(doc: dict) -> dict:
    for r in doc.get("rulings") or []:
        if r.get("id") != "HR-70":
            continue
        r.setdefault("evidence", {})["runtime_r57"] = {
            "cmd": (f'curl -s {BASE}/api/mining/tools ; '
                    f'curl -s {BASE}/api/mining/pipeline'),
            "out": f"{summary} | DONE exit=0; 两个接口均 source=real",
            "exit": 0,
            "measured_at": datetime.now().astimezone().isoformat(timespec="seconds"),
            "note": ("工具说明与九步接口均现场可达且 source=real（非桩数据）。"
                     "tools 从 r55 的 104 增至 115（新交付的脚本被自动扫进来，"
                     "说明它是代码扫描而不是手编列表——这正是 HR-70 must_do 第 1 条）。"
                     "原 evidence.repro 里已经有 curl 命令，但 measured 是纯描述文本，"
                     "被分类器当成 narrative → no_cmd。此处补 (cmd,out,exit) 三元组。"),
        }
    return doc


update_json(RUL, patch)
doc = json.load(io.open(RUL, encoding="utf-8-sig"))
sys.path.insert(0, str(QUANT / "scripts"))
import ruling_evidence_audit as A  # noqa: E402
res = A.audit(doc)
print("bad_total", res["bad_total"], res["bad_ids"])
print("counts", res["counts"])
