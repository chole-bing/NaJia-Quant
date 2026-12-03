# coding: utf-8
"""第 13 轮 evidence 采集：一次跑完，所有输出原样落 evidence 用。

    .venv\\Scripts\\python.exe scripts\\collect_r13_evidence.py > logs\\loop\\r13_collect.log
"""
from __future__ import annotations

import csv
import glob
import io
import json
import re
import sys
from pathlib import Path

QUANT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(QUANT))
import duckdb  # noqa: E402

# 直接写 UTF-8 文件：PowerShell 重定向会把 Python 的 UTF-8 stdout 按 GBK 解码，日志全变乱码。
_OUT = io.open(QUANT / "logs/loop/r13_collect.log", "w", encoding="utf-8")


def print(*a, **kw):          # noqa: A001  本脚本的唯一用途就是落这份日志
    kw["file"] = _OUT
    return builtins.print(*a, **kw)


import builtins  # noqa: E402


def sec(t):
    print("\n" + "=" * 70)
    print(t)
    print("=" * 70)


sec("A. runs.csv 现状（HR-02）")
rows = list(csv.DictReader(io.open(QUANT / "b/_ledger/runs.csv", encoding="utf-8-sig")))
print(f"rows={len(rows)}")
for r in rows[-3:]:
    print(f"  {r['run_id'][:34]:<34} {r['started_at']} exit={r['exit_code']} exec={r['executor']}")
print("executors=", sorted({r['executor'] for r in rows}))
dailies = [r for r in rows if r["executor"] == "e.run_daily"]
print(f"daily_rows={len(dailies)} dates={[r['started_at'][:10] for r in dailies]}")

sec("B. HR-06 包内绝对路径")
hits = []
for p in sorted(glob.glob(str(QUANT / "c/**/run.kh"), recursive=True)
                + glob.glob(str(QUANT / "c/**/run.kh"), recursive=True)):
    txt = io.open(p, encoding="utf-8", errors="replace").read()
    bad = [ln.strip() for ln in txt.splitlines()
           if re.search(r"[A-Za-z]:\\\\|[A-Za-z]:\\", ln)]
    if bad:
        hits.append((p, bad))
print(f"run.kh with abs path = {len(hits)}")
for p, bad in hits[:4]:
    print(" ", Path(p).relative_to(QUANT))
    for b in bad[:2]:
        print("   ", b[:150])
mf = QUANT / "reports/kh_fills_manifest.json"
if mf.exists():
    d = json.load(io.open(mf, encoding="utf-8"))
    print("manifest.source_file=", d.get("source_file"))

sec("C. HR-03 参数血缘 6 条 basis")
pl = json.load(io.open(QUANT / "state/params_lineage.json", encoding="utf-8"))
for p in pl["params"]:
    if "P0 §2 决策" in str(p.get("basis", "")):
        print(f"  {p['name']:<28} {p['basis']}")

sec("D. P0 §2 决策表行号")
p0 = QUANT.parent / "_AGENT-LOOP/contracts/05-提示词/P0-公共宪法.md"
if not p0.exists():
    p0 = QUANT.parent / "交付包/W0-主控/01-P0-公共宪法.md"
for i, ln in enumerate(io.open(p0, encoding="utf-8").read().splitlines(), 1):
    if "gate_t" in ln or "gate_dsr" in ln or "gate_pbo" in ln or "gate_corr" in ln or "gate_segment" in ln:
        print(f"  L{i}: {ln.strip()[:110]}")

sec("E. R11-02 / R13-02 账本门覆盖与同值")
con = duckdb.connect(str(QUANT / "ledger.duckdb"), read_only=True)
print(con.execute("select gate_id,count(*) from verdicts group by 1 order by 1").fetchall())
q = ("select trial_id,gate_id,value,compared_factor_id from verdicts "
     "where gate_id in ('G5','G6','G7','G8') and trial_id in "
     "('T-a584ba37a787','T-b1d321947066') order by trial_id,gate_id")
for r in con.execute(q).fetchall():
    print(" ", r)
con.close()

sec("F. R13-01 baseline")
bl = json.load(io.open(QUANT / "state/loop/baseline.json", encoding="utf-8"))
print("selftest=", bl.get("selftest"))
print("selftest_source=", str(bl.get("selftest_source"))[:90])
print("self_check=", str(bl.get("self_check"))[:110])
print("baseline_shift=", bl.get("baseline_shift"))

sec("G. R13-03 核对样本")
k = QUANT / "reports/kh_fills_check.csv"
if k.exists():
    rs = list(csv.DictReader(io.open(k, encoding="utf-8-sig")))
    from collections import Counter
    print(f"n={len(rs)} codes={Counter(x['code'] for x in rs)}")
    print(f"side={Counter(x['side'] for x in rs)}")
