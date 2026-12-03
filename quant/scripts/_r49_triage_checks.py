# -*- coding: utf-8 -*-
"""一次性分诊：把 scripts/check_*.py 里没登记的 16 条逐个试跑，看哪些能进日常清单。

不靠猜：每条真跑一次（25 秒超时），记录退出码与最后一行输出。
判定规则：
  · exit 0 且耗时 <5s  → 可进日常清单（quick local）
  · exit 0 但耗时较长  → 进清单但标注 slow，或豁免
  · exit 2             → 缺前置数据，登记为 blocked_ok 或豁免
  · exit 1             → 它自己认为有问题，必须人工看，不许默默加进清单假装绿
"""
import json
import subprocess
import sys
import time
from pathlib import Path

QUANT = Path(__file__).resolve().parent.parent
PY = str(QUANT / ".venv" / "Scripts" / "python.exe")
NAMES = [
    "check_actions.py", "check_bars_cutoff.py", "check_denominators.py",
    "check_duplicate_closures.py", "check_f_apply_mode.py", "check_g8_evidence.py",
    "check_lineage_anchors.py", "check_lost_issues.py", "check_m1_acceptance.py",
    "check_pages_usable.py", "check_param_decision_basis.py", "check_param_docs_coverage.py",
    "check_param_page.py", "check_pkg_pool_duplicates.py", "check_rulings_freshness.py",
    "check_skip_log.py",
]

rows = []
for n in NAMES:
    t0 = time.time()
    try:
        p = subprocess.run([PY, "scripts/" + n], cwd=str(QUANT), capture_output=True,
                           text=True, encoding="utf-8", errors="replace", timeout=25)
        rc = p.returncode
        out = ((p.stdout or "") + (p.stderr or "")).strip().splitlines()
        tail = out[-1][:110] if out else ""
    except subprocess.TimeoutExpired:
        rc, tail = "TIMEOUT", ">25s"
    dt = round(time.time() - t0, 1)
    rows.append((n, rc, dt, tail))
    print("%-34s rc=%-7s %5.1fs  %s" % (n, rc, dt, tail))

print()
print("可进日常清单（rc=0 且 <5s）：")
for n, rc, dt, _t in rows:
    if rc == 0 and dt < 5:
        print("  " + n)
print()
print("需要人工看（rc=1）或另议：")
for n, rc, dt, _t in rows:
    if rc not in (0,) and rc != 0 and rc != 2:
        print("  %-34s rc=%s" % (n, rc))
print()
print("缺前置（rc=2）：")
for n, rc, dt, _t in rows:
    if rc == 2:
        print("  " + n)
