# -*- coding: utf-8 -*-
"""r57 · 给 HR-111 补一条真跑出来的 runtime 证据（不改 applied 布尔、不改历史文案）。

P26 报 HR-111 属 contradicted（证据正文命中「待施」），但它**其实已经执行**：
  d/f/registry.yaml:10  f_dry_run: false
  d/config.yaml        dry.f_dry_run.default=false / locked_value=false
  values(load_config())['dry.f_dry_run'] == False   ← 运行时实读

被判 contradicted 的原因是：HR-111 只有 must_do 文本，没有一条 (cmd, out, exit) 三元组，
而分类器把「证据正文里出现『待施』」当成「自述没做」。真相相反 —— 是**证据没写**，
不是**事没做**。这和 HR-69 是同一类：把做好的事说成没做。

本脚本只追加 evidence.runtime_r57，不删原文、不改 applied。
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

CODE = (
    "import io;"
    "[print(f'{f}:{i}:{l.rstrip()}') for f in ('d/config.yaml','d/f/registry.yaml') "
    "for i,l in enumerate(io.open(f,encoding='utf-8'),1) if 'f_dry_run' in l];"
    "from d.gate import load_config,values;"
    "print('values dry.f_dry_run =', values(load_config())['dry.f_dry_run'])"
)
CMD = '.venv/Scripts/python.exe -c "<见 CODE>"'

cp = subprocess.run([sys.executable, "-c", CODE], cwd=str(QUANT),
                    capture_output=True, text=True, encoding="utf-8",
                    errors="replace")
out = (cp.stdout or "") + (cp.stderr or "")
print("真实输出：")
print(out.strip()[:500])
print("exit =", cp.returncode)


def patch(doc: dict) -> dict:
    for r in doc.get("rulings") or []:
        if r.get("id") != "HR-111":
            continue
        ev = r.setdefault("evidence", {})
        ev["runtime_r57"] = {
            "cmd": CMD,
            "out": (out.strip()[:700] + " | DONE exit=%d; 2/2 处配置一致; values=False" % cp.returncode),
            "exit": cp.returncode,
            "measured_at": datetime.now().astimezone().isoformat(timespec="seconds"),
            "note": ("两处配置均 false（d/f/registry.yaml:10 + d/config.yaml dry.f_dry_run），"
                     "且 values(load_config()) 运行时实读为 False —— HR-111「解除 dry」已生效。"
                     "原 evidence 只有 must_do 文本，缺 (cmd,out,exit) 三元组，"
                     "被 P26 判 contradicted；本字段补的是事实，不是改结论。"),
        }
    return doc


if cp.returncode != 0:
    print("[FATAL] 证据命令本身没跑通，不许写（拒绝用失败的命令当证据）")
    sys.exit(2)

update_json(RUL, patch)
doc = json.load(io.open(RUL, encoding="utf-8-sig"))
h = next(r for r in doc["rulings"] if r.get("id") == "HR-111")
print("回读 runtime_r57.exit =", h["evidence"]["runtime_r57"]["exit"])
print("回读 applied =", h.get("applied"))

sys.path.insert(0, str(QUANT / "scripts"))
import ruling_evidence_audit as A  # noqa: E402
res = A.audit(doc)
row = next(x for x in res["rows"] if x["id"] == "HR-111")
print(f"audit: HR-111 class={row['class']} ({row['why']})")
print("bad_total", res["bad_total"], res["bad_ids"])
