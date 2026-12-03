# coding: utf-8
"""R1-04 复现/回归：G5 的方差项必须真的来自 trial Sharpe 分布。

修前：engine/runner.py 构造 GateContext 时不传 trial_sharpes → gates._g5 走 else 0.0
      → var_sr 恒 0 → sr0 只随 n_trials 变，方差项整块消失；N 取不同值也几乎不影响结果。
修后：轮末用本轮全部 trial 的日频 Sharpe 重算 G5（gates.g5_recompute），与离线
      scripts/pa4_regrade.py 的 sr_arr 同口径。

本脚本的断言是**能失败的**：把 runner 里那段 g5_recompute 回滚，第 3 条会直接报红。
"""
from __future__ import annotations

import io
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from engine import gates  # noqa: E402

fail = 0


def check(name, ok, detail=""):
    global fail
    print(f"{'PASS' if ok else 'FAIL'} {name}" + (f"  | {detail}" if detail else ""))
    if not ok:
        fail += 1


rng = np.random.default_rng(20261124)
idx = pd.bdate_range("2020-01-01", periods=250)
dn = pd.Series(rng.normal(loc=0.0008, scale=0.01, size=250), index=idx)

# 三组 trial Sharpe 分布：窄 / 宽 / 单点（等价 var=0）
sr_narrow = np.array([0.05, 0.06, 0.07, 0.08, 0.055, 0.065])
sr_wide = np.array([-0.40, -0.10, 0.05, 0.30, 0.60, 0.90])
sr_none = np.array([])

r_none = gates.g5_recompute(dn, sr_none, 30)
r_narrow = gates.g5_recompute(dn, sr_narrow, 30)
r_wide = gates.g5_recompute(dn, sr_wide, 30)

print(f"无 Sharpe 分布(var_sr=0)      DSR = {float(r_none.value):.6f}")
print(f"窄分布 var_sr={float(np.var(sr_narrow, ddof=1)):.6f}  DSR = {float(r_narrow.value):.6f}")
print(f"宽分布 var_sr={float(np.var(sr_wide, ddof=1)):.6f}  DSR = {float(r_wide.value):.6f}")

# 1) 方差项进得去：分布不同 → DSR 必须不同（旧实现三行全等）
check("不同 trial Sharpe 分布给出不同 DSR",
      abs(float(r_narrow.value) - float(r_wide.value)) > 1e-9,
      f"|Δ|={abs(float(r_narrow.value) - float(r_wide.value)):.3e}")

# 2) 方向正确：记假说越多（方差越大）→ sr0 越大 → DSR 越小
check("方差越大 DSR 越小（sr0 单调）",
      float(r_wide.value) < float(r_narrow.value) < float(r_none.value),
      f"{float(r_wide.value):.4f} < {float(r_narrow.value):.4f} < {float(r_none.value):.4f}")

# 3) N 取不同值结果必须不同
r_n5 = gates.g5_recompute(dn, sr_narrow, 5)
check("n_trials=5 与 30 结果不同", abs(float(r_n5.value) - float(r_narrow.value)) > 1e-12,
      f"{float(r_n5.value):.6f} vs {float(r_narrow.value):.6f}")

# 4) 接线：runner 轮末必须真的调用 g5_recompute（回滚这段代码 → 本条红）
src = io.open(ROOT / "engine" / "runner.py", encoding="utf-8").read()
check("runner 轮末调用 g5_recompute", "g5_recompute" in src)
check("runner 轮末把 trial Sharpe 数组传入",
      "sr_arr" in src and "gates.g5_recompute(o.daily_net, sr_arr, n_tr)" in src)

print(f"\n{'OK' if fail == 0 else 'FAILED'} (fail={fail})")
sys.exit(1 if fail else 0)
