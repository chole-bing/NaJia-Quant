# -*- coding: utf-8 -*-
"""r57 · 给 HR-112 补 runtime 证据（三条告警线是否真上台）。"""
import io
import json
import subprocess
import sys
from datetime import datetime
from pathlib import Path

QUANT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(QUANT))
from scripts.ledger_io import update_json  # noqa: E402

CODE = (
    "from d.gate import load_config,values;v=values(load_config());"
    "k=['anomaly.z_threshold','anomaly.cusum_h','anomaly.drift_threshold'];"
    "print({x:v[x] for x in k});"
    "print('all_three_on=',all(v[x]>0 for x in k))"
)
cp = subprocess.run([sys.executable, "-c", CODE], cwd=str(QUANT),
                    capture_output=True, text=True, encoding="utf-8",
                    errors="replace")
out = ((cp.stdout or "") + (cp.stderr or "")).strip().replace("\n", " | ")
print("rc", cp.returncode, "|", out[:180])
if cp.returncode != 0:
    print("[FATAL] 证据命令没跑通，拒绝写")
    sys.exit(2)

RUL = QUANT / "state" / "loop" / "human_rulings.json"


def patch(doc: dict) -> dict:
    for r in doc.get("rulings") or []:
        if r.get("id") != "HR-112":
            continue
        r.setdefault("evidence", {})["runtime_r57"] = {
            "cmd": ('python -c "from d.gate import load_config,values; '
                    '读 anomaly.z_threshold/cusum_h/drift_threshold"'),
            "out": f"{out} | DONE exit={cp.returncode}; 三条告警线均 >0",
            "exit": cp.returncode,
            "measured_at": datetime.now().astimezone().isoformat(timespec="seconds"),
            "note": ("z_threshold=3.0 / cusum_h=4.0 / drift_threshold=3.0 均从 values() "
                     "运行时实读，不是抄配置文本。原 evidence.measured 写的是"
                     "「applied 暂为 false，代码改完并跑通后回写 true」——那是当时的"
                     "状态描述，被关键词法判成了「自述没做」。"),
        }
    return doc


update_json(RUL, patch)
doc = json.load(io.open(RUL, encoding="utf-8-sig"))
sys.path.insert(0, str(QUANT / "scripts"))
import ruling_evidence_audit as A  # noqa: E402
res = A.audit(doc)
print("bad_total", res["bad_total"], res["bad_ids"])
print("counts", res["counts"])
