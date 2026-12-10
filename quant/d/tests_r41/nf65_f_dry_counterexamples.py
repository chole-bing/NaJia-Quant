"""NF65-内部编号 · P11 F 折减超期反例自测（dev-B41 / 内部编号）。

在 tempfile 临时目录合成 f_daily.parquet，用 NAJIA_FDAILY 覆盖探针输入，
真实子进程调用 p11_f_dry_expiry.py，打印每条的 cmd + 探针原文 + exit。
绝不碰生产 d/out/f_daily.parquet，临时目录自动清理。

  · dry=180（= 校准期60×3）→ 边界含，期望 GREEN/0
  · dry=181（> 180）       → 期望 RED/1
"""
from __future__ import annotations

import os
import subprocess
import sys
import tempfile
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
PY = ROOT / ".venv" / "Scripts" / "python.exe"
PROBE = ROOT / "scripts" / "probes" / "p11_f_dry_expiry.py"


def run_case(n: int, expect: int) -> bool:
    with tempfile.TemporaryDirectory(prefix="r41_nf65_") as td:
        p = Path(td) / f"f_dry_{n}.parquet"
        pd.DataFrame({
            "f_dry_run": [True] * n,
            "f_raw": [0.9] * n,
            "f_total": [1.0] * n,
        }).to_parquet(p)
        env = dict(os.environ, NAJIA_FDAILY=str(p))
        cp = subprocess.run(
            [str(PY), str(PROBE)], capture_output=True, text=True,
            env=env, cwd=str(ROOT),
        )
        print(f"=== 场景 dry={n} ===")
        print(f"cmd: NAJIA_FDAILY={p} {PY} scripts/probes/p11_f_dry_expiry.py")
        print(cp.stdout.strip())
        print(f"exit={cp.returncode} 期望={expect} -> "
              f"{'OK' if cp.returncode == expect else 'FAIL'}")
        return cp.returncode == expect


def main() -> int:
    results = [run_case(180, 0), run_case(181, 1)]
    print(f"RESULT {sum(results)}/{len(results)} 场景符合期望")
    return 0 if all(results) else 1


if __name__ == "__main__":
    sys.exit(main())
