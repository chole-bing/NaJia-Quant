# coding: utf-8
"""R45 · 采集本轮闭环证据（每条：cmd + 原样输出尾部 + 退出码）。

为什么要脚本采集而不是手写：v2.8.24 抓到 r44 的 must_carry 与证据都是人写的，
PASS 验的是已不存在的快照。证据必须现跑现落盘，绝不允许事后补。

产物：state/loop/evidence_r45.json
"""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

QUANT = Path(__file__).resolve().parents[1]
PY = str(QUANT / ".venv" / "Scripts" / "python.exe")
OUT = QUANT / "state" / "loop" / "evidence_r45.json"

CASES = [
    ("PKG-SHA10", [PY, "-m", "c.verify_pkg", "--index", "10"], 60),
    ("PKG-SHA11", [PY, "-m", "c.verify_pkg", "--index", "11"], 60),
    ("PKG-SHA12", [PY, "-m", "c.verify_pkg", "--index", "12"], 60),
    ("PKG-MATRIX", [PY, "-m", "c.verify_pkg", "--all"], 120),
    ("PKG-VERIFIER-SELFTEST", [PY, "-m", "c.verify_pkg", "--selftest"], 90),
    ("PROBE-P04", [PY, "scripts/probes/p04_ledger_reconcile.py"], 60),
    ("P04-FIX", [PY, "scripts/fix_issues_44_ledger.py"], 60),
    ("B-PICK", [PY, "scripts/selftest_b_package_pick.py"], 60),
    ("PKG-GATE-JS", ["node", "scripts/selftest_pkg_gate.mjs"], 60),
    ("PT-COUNTEREXAMPLE", [PY, "scripts/pt_counterexample.py"], 300),
    ("PT-TRACE-CHECK", [PY, "scripts/check_run_trace.py"], 60),
    ("PROBE-P14", [PY, "scripts/probes/p14_board_pnl_vs_filled.py"], 90),
    ("PROBE-P14-INJECT", [PY, "scripts/probes/p14_board_pnl_vs_filled.py",
                          "--inject-all-trades"], 90),
    ("PROBE-P15", [PY, "scripts/probes/p15_f_failure_attribution.py"], 120),
    ("VERIFY-BOARD", [PY, "scripts/verify_board.py", "--round", "45"], 300),
]


def main() -> int:
    rows = []
    for name, argv, timeout in CASES:
        try:
            r = subprocess.run(argv, cwd=str(QUANT), capture_output=True, text=True,
                               encoding="utf-8", errors="replace", timeout=timeout)
            out = (r.stdout + r.stderr).strip()
            rc = r.returncode
        except subprocess.TimeoutExpired:
            out, rc = f"TIMEOUT>{timeout}s", 124
        except Exception as exc:
            out, rc = f"{type(exc).__name__}: {exc}", 125
        tail = "\n".join(out.splitlines()[-12:])
        rows.append({"id": name, "cmd": " ".join(argv), "exit": rc, "out": tail})
        print(f"{name:<22} exit={rc}  {tail.splitlines()[-1][:80] if tail else ''}")
    OUT.write_text(json.dumps({"round": 45, "items": rows}, ensure_ascii=False, indent=1),
                   encoding="utf-8")
    print(f"\n已写 {OUT}（{len(rows)} 条）")
    return 0


if __name__ == "__main__":
    sys.exit(main())
