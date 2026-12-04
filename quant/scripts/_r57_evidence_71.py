# -*- coding: utf-8 -*-
"""r57 · HR-71 反向误报纠正：证据写「未动」，实际 7/7 已交付。

r57 上段给 HR-71 写的 evidence.measured 是：
    「未动。r57 交付 8 条全部在 UI/账本/探针接线，盘感转策略框架未开工。下轮优先。」

但当场实测：
    c/methods/ 已有 7 个 yaml（ma_cross / breakout / pool_rotation / volume_price /
    trend_structure + 第二批 chan_theory / elliott_wave）
    python -m c.methods_loader --check → 7/7 校验通过 exit=0

也就是说不是「overclaim」（做了说没做），而是**方向相反的错**：做完了、证据写成没做。
这类错同样有害 —— 它会让下一轮重复劳动，也让「未 applied」的账虚高。

本脚本只追加 evidence.runtime_r57，不改 applied、不删那句错误原文（原样留在历史里）。
"""
import io
import json
import subprocess
import sys
from datetime import datetime
from pathlib import Path

QUANT = Path(__file__).resolve().parents[1]
RUL = QUANT / "state" / "loop" / "human_rulings.json"
sys.path.insert(0, str(QUANT))
from scripts.ledger_io import update_json  # noqa: E402

CMD = '.venv/Scripts/python.exe -m c.methods_loader --check'
cp = subprocess.run([sys.executable, "-m", "c.methods_loader", "--check"],
                    cwd=str(QUANT), capture_output=True, text=True,
                    encoding="utf-8", errors="replace")
out = ((cp.stdout or "") + (cp.stderr or "")).strip()
tail = " | ".join([x for x in out.splitlines() if x.strip()][-3:])
print("rc", cp.returncode, "|", tail[:200])
if cp.returncode != 0:
    print("[FATAL] loader 校验未通过，不许写 runtime 证据")
    sys.exit(2)


def patch(doc: dict) -> dict:
    for r in doc.get("rulings") or []:
        if r.get("id") != "HR-71":
            continue
        r.setdefault("evidence", {})["runtime_r57"] = {
            "cmd": CMD,
            "out": f"{tail} | DONE exit={cp.returncode}; c/methods 7 份全过",
            "exit": cp.returncode,
            "measured_at": datetime.now().astimezone().isoformat(timespec="seconds"),
            "note": ("7 份方法论 yaml 齐备（首批 5：均线交叉/突破/池内轮动/量价关系/趋势结构；"
                     "第二批 2：缠论/波浪），字段集由 c/methods_loader.py 校验 7/7 通过。"
                     "原 evidence.measured 写「未动…盘感转策略框架未开工」是**写错了**——"
                     "做完了却记成没做，会让下一轮重复劳动。原文保留不改，此处补事实。"),
        }
    return doc


update_json(RUL, patch)
doc = json.load(io.open(RUL, encoding="utf-8-sig"))
h = next(r for r in doc["rulings"] if r.get("id") == "HR-71")
print("回读 runtime_r57.exit =", h["evidence"]["runtime_r57"]["exit"])
sys.path.insert(0, str(QUANT / "scripts"))
import ruling_evidence_audit as A  # noqa: E402
res = A.audit(doc)
print("bad_total", res["bad_total"], res["bad_ids"])
print("counts", res["counts"])
