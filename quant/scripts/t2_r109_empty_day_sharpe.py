"""R1-09 复现：空仓日被 dropna 剔除后仍按 sqrt(252) 年化 → 夏普被系统性抬高。

构造：120 个交易日，策略只在其中 60 天有持仓（另 60 天天因子全 NaN = 空仓）。
空仓日真实日收益是 0，应计入日收益序列；旧实现把它们 dropna 掉，
于是 mean/std 只按「有仓的 60 天」算，再乘 sqrt(252)，等于假装全年 252 天都在场。

判据：修复后 sharpe_实算 == 手算(全样本含 0 收益日)，且 空仓日数 > 0。
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import numpy as np
import pandas as pd

from engine._selftest import make_panel
from engine.backtest import run_portfolio

class _Panel:
    """最小面板包装：run_portfolio 只用到 __getitem__ 与 raw_price。"""

    def __init__(self, d):
        self._d = d

    def __getitem__(self, k):
        return self._d[k]

    def raw_price(self, k):
        return self._d[k]


data = _Panel(make_panel(n_days=120, n_codes=10, seed=7, drift=0.0012, vol=0.012))
close = data["close"]
factor = close.pct_change(5)  # 任一连续因子即可，只关心「有仓/空仓」的天数结构
dates = factor.index
# 前 60 天有仓、后 60 天全 NaN（= 空仓）
factor = factor.copy()
factor.iloc[60:] = np.nan

res = run_portfolio(factor, data, top_n=3, min_n=5)
net = res["daily_net"]
print("空仓日（因子全 NaN 的交易日）应计 0 收益")
print("总交易日 =", len(dates), " 有仓日 =", res["n_days"], " 净收益序列长度 =", len(net))

# 手算：把全样本日历铺开，空仓日填 0，再按 252 年化
net_full = net.reindex(dates).fillna(0.0)
manual = float(net_full.mean() / net_full.std(ddof=1) * np.sqrt(252)) if net_full.std(ddof=1) > 0 else float("nan")
# 旧口径：分子只累在有仓日、分母也只数有仓日（R6-03：这里必须用**另一个序列**，
# 用修复后的全样本序列算出来的三行会完全相等，等于没有对照）
active_mask = factor.notna().any(axis=1).reindex(net.index).fillna(False)
net_active = net[active_mask]
print("run_portfolio 返回 sharpe = %.6f" % res["sharpe"])
print("含空仓日手算 sharpe     = %.6f" % manual)
print("仅按有仓日年化（旧口径） = %.6f  （有仓日 %d 天，分母差 %d 天）"
      % (float(net_active.mean() / net_active.std(ddof=1) * np.sqrt(252)),
         len(net_active), len(dates) - len(net_active)))

assert len(net) == len(dates), f"净收益序列长度 {len(net)} != 交易日数 {len(dates)}：空仓日被丢弃"
assert abs(res["sharpe"] - manual) < 1e-9, "sharpe 与「含空仓日按 252 年化」不一致"
assert len(net_active) == res["n_days"], (
    f"有仓日序列长度 {len(net_active)} != run_portfolio 报的 n_days {res['n_days']}")
_old = float(net_active.mean() / net_active.std(ddof=1) * np.sqrt(252))
assert abs(_old - float(res["sharpe"])) > 1e-6, (
    "新旧口径给出同一个数 → 对照臂失效（旧口径又用了全样本序列）")
print("OK: 空仓日按 0 收益计入，年化分母为全样本交易日")
print("OK: 旧口径（%0.6f）与新口径（%0.6f）已分离，差值 = 修复量" % (_old, float(res["sharpe"])))
