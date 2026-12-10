"""P-A · 单因子评价：IC / RankIC / ICIR / 分层 / 换手。

口径（P-A 卡 §三 P-A.3，不得自己优化）：
  信号 t 日收盘后 → t+1 开盘买 → t+2 开盘卖，收益 = open[t+2]/open[t+1] - 1
  因子值先按日截面 1%/99% winsorize，再算 RankIC
  当日有效截面 < 20 只 → 该日跳过，不计入 IC
  IC 用 Pearson，RankIC 用 Spearman
"""
from __future__ import annotations

import numpy as np
import pandas as pd
from scipy import stats

MIN_CROSS_SECTION = 20


def forward_return(open_adj: pd.DataFrame) -> pd.DataFrame:
    """ret[t] = open[t+2] / open[t+1] - 1，记在信号日 t 上。"""
    return open_adj.shift(-2) / open_adj.shift(-1) - 1.0


def winsorize(x: pd.DataFrame, lower: float = 0.01, upper: float = 0.99) -> pd.DataFrame:
    """按日截面缩尾。"""
    lo = x.quantile(lower, axis=1)
    hi = x.quantile(upper, axis=1)
    return x.clip(lower=lo, upper=hi, axis=0)


def _daily_corr(f: pd.DataFrame, r: pd.DataFrame, method: str,
                min_n: int = MIN_CROSS_SECTION) -> pd.Series:
    """逐日截面相关系数；有效标的数 < min_n 的日期跳过（记 NaN）。"""
    out = pd.Series(np.nan, index=f.index, dtype=float)
    fv = f.to_numpy(dtype=float)
    rv = r.to_numpy(dtype=float)
    for i in range(len(f.index)):
        a, b = fv[i], rv[i]
        m = ~np.isnan(a) & ~np.isnan(b)
        if m.sum() < min_n:
            continue
        aa, bb = a[m], b[m]
        if np.std(aa) == 0 or np.std(bb) == 0:
            continue
        out.iloc[i] = stats.pearsonr(aa, bb)[0] if method == "pearson" else stats.spearmanr(aa, bb)[0]
    return out


def ic_series(factor: pd.DataFrame, ret: pd.DataFrame,
              min_n: int = MIN_CROSS_SECTION) -> pd.Series:
    return _daily_corr(winsorize(factor), ret, "pearson", min_n)


def rank_ic_series(factor: pd.DataFrame, ret: pd.DataFrame,
                   min_n: int = MIN_CROSS_SECTION) -> pd.Series:
    return _daily_corr(winsorize(factor), ret, "spearman", min_n)


def icir(ic: pd.Series) -> float:
    s = ic.dropna()
    if len(s) < 2 or s.std(ddof=1) == 0:
        return float("nan")
    return float(s.mean() / s.std(ddof=1))


def layer_returns(factor: pd.DataFrame, ret: pd.DataFrame, n_layers: int = 5,
                  min_n: int = MIN_CROSS_SECTION) -> pd.DataFrame:
    """按因子值分 n_layers 组（1 = 因子最小），返回每组每日等权收益。"""
    f = winsorize(factor)
    rows = {}
    for t in f.index:
        a = f.loc[t].to_numpy(dtype=float)
        b = ret.loc[t].to_numpy(dtype=float) if t in ret.index else np.full(len(a), np.nan)
        m = ~np.isnan(a) & ~np.isnan(b)
        if m.sum() < min_n:
            continue
        idx = np.where(m)[0]
        order = idx[np.argsort(a[m], kind="mergesort")]
        groups = np.array_split(order, n_layers)
        rows[t] = {f"L{k + 1}": float(np.nanmean(b[g])) if len(g) else np.nan
                   for k, g in enumerate(groups)}
    return pd.DataFrame.from_dict(rows, orient="index").sort_index()


def top_set(factor: pd.DataFrame, t: pd.Timestamp, top_n: int) -> list[str]:
    row = factor.loc[t].dropna()
    if len(row) == 0:
        return []
    return list(row.nlargest(top_n).index)


def turnover(factor: pd.DataFrame, top_n: int = 5) -> pd.Series:
    """相邻两日 Top-N 组合的单边换手率。"""
    dates = factor.index
    out = pd.Series(np.nan, index=dates, dtype=float)
    prev: set[str] | None = None
    for t in dates:
        cur = set(top_set(factor, t, top_n))
        if prev is not None and (prev or cur):
            out.loc[t] = 1.0 - len(prev & cur) / max(len(prev | cur), 1)
        prev = cur
    return out


def evaluate_factor(factor: pd.DataFrame, panel, mask: pd.DataFrame | None = None,
                    top_n: int = 5, min_n: int = MIN_CROSS_SECTION) -> dict:
    """一体化评价。返回全部指标 + 序列（模型只读，不算）。"""
    fac = factor
    if mask is not None:
        fac = fac.where(mask.reindex_like(fac).fillna(False).astype(bool))
    ret = forward_return(panel["open"])
    ic = ic_series(fac, ret, min_n)
    ric = rank_ic_series(fac, ret, min_n)
    from .backtest import run_portfolio

    bt = run_portfolio(fac, panel, top_n=top_n, min_n=min_n)
    return {
        "factor": fac,
        "ret": ret,
        "ic": ic,
        "rank_ic": ric,
        "n_days": int(ric.notna().sum()),
        "ic_mean": float(ic.mean()),
        "rank_ic_mean": float(ric.mean()),
        "ic_std": float(ic.std(ddof=1)),
        "icir": icir(ic),
        "rank_icir": icir(ric),
        "t_stat": float(ric.mean() / (ric.std(ddof=1) / np.sqrt(ric.notna().sum())))
        if ric.notna().sum() > 1 and ric.std(ddof=1) > 0 else float("nan"),
        "layer": layer_returns(fac, ret, min_n=min_n),
        "turnover": turnover(fac, top_n),
        "backtest": bt,
    }
