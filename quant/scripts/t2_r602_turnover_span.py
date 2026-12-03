"""R6-02 复现/回归：年化换手的分母必须是全样本交易日（含空仓日），不是有仓日。

裁定 DR6-02 = A：turnover_mean = sum(turn)/len(span)，annual_turnover = turnover_mean×252。
旧实现 turnover_mean = turn.dropna().mean()（只除以有仓日），年化因此放大 1/持仓比例。

跑法：cd quant; .venv\\Scripts\\python.exe scripts\\t2_r602_turnover_span.py
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import numpy as np
import pandas as pd  # noqa: F401  （make_panel 返回 DataFrame 结构，保持依赖显式）

from engine._selftest import make_panel
from engine.backtest import run_portfolio

fails: list[str] = []


def check(name: str, cond: bool, detail: str = "") -> None:
    print(f"{'PASS' if cond else 'FAIL'} {name}" + (f"  [{detail}]" if detail and not cond else ""))
    if not cond:
        fails.append(name)


class _Panel:
    def __init__(self, d):
        self._d = d

    def __getitem__(self, k):
        return self._d[k]

    def raw_price(self, k):
        return self._d[k]


data = _Panel(make_panel(n_days=120, n_codes=10, seed=7, drift=0.0012, vol=0.012))
close = data["close"]
factor = close.pct_change(5)
factor = factor.copy()
factor.iloc[60:] = np.nan                 # 后 60 天空仓

res = run_portfolio(factor, data, top_n=3, min_n=5)
span = res["n_days_span"]
active = res["n_days"]
tot = res["turnover_sum"]
new = res["turnover_mean"]
print(f"总交易日 span={span} 有仓日 active={active} 累计换手 sum={tot:.6f}")
print(f"新口径 turnover_mean = {new:.6f}  annual={new * 252:.6f}")
old = tot / active
print(f"旧口径（有仓日均值）     = {old:.6f}  annual={old * 252:.6f}"
      f"  放大 {old / new:.4f} 倍")

check("span 等于全样本交易日 120", span == 120, str(span))
check("有仓日 < 全样本日（场景确有空仓日）", active < span, f"{active}/{span}")
check("turnover_mean = sum/span", abs(new - tot / span) < 1e-12, f"{new} vs {tot / span}")
check("旧口径确实更大（修复前会读成旧值）", old > new * 1.5, f"old/new={old / new:.4f}")
check("放大幅度 = span/active", abs(old / new - span / active) < 1e-9,
      f"{old / new:.6f} vs {span / active:.6f}")
check("annual_turnover = turnover_mean×252", abs(new * 252 - (tot / span) * 252) < 1e-12)
check("源码 annual 仍 ×252（唯一口径）",
      '"annual_turnover": float(bt["turnover_mean"] * 252)' in
      Path("scripts/pa4_four_tables.py").read_text(encoding="utf-8"))

print(f"\n{'OK' if not fails else 'FAILED'}: {len(fails)} 条断言未通过")
sys.exit(0 if not fails else 1)
