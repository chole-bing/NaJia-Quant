"""P-A · 22 个算子的向量化实现。

数据形状：所有变量都是宽表 DataFrame，index = 交易日（升序），columns = 标的代码。
  - ts_*   沿 axis=0（时间）滚动，按票独立计算
  - rank / zscore / min_max 沿 axis=1（同一天跨标的的截面）

NaN 语义（P-A 卡硬规定）：
  前 n / n-1 行的 NaN 一律保留到 evaluate.py 再统一处理，
  任何在算子内部补值的做法都会让「有效交易日」虚高 → 全部不 fillna。
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from .dsl import Call, Column, Const, Node


# ------------------------------------------------------------ 时序算子 ----

def ts_mean(x: pd.DataFrame, n: int) -> pd.DataFrame:
    return x.rolling(n, min_periods=n).mean()


def ts_std(x: pd.DataFrame, n: int) -> pd.DataFrame:
    return x.rolling(n, min_periods=n).std(ddof=1)


def ts_sum(x: pd.DataFrame, n: int) -> pd.DataFrame:
    return x.rolling(n, min_periods=n).sum()


def ts_min(x: pd.DataFrame, n: int) -> pd.DataFrame:
    return x.rolling(n, min_periods=n).min()


def ts_max(x: pd.DataFrame, n: int) -> pd.DataFrame:
    return x.rolling(n, min_periods=n).max()


def ts_delta(x: pd.DataFrame, n: int) -> pd.DataFrame:
    """x - x.shift(n)，绝对差。不是收益率 —— 收益率用 ts_pctchange。"""
    return x - x.shift(n)


def ts_pctchange(x: pd.DataFrame, n: int) -> pd.DataFrame:
    return x / x.shift(n) - 1.0


def ts_corr(x: pd.DataFrame, y: pd.DataFrame, n: int) -> pd.DataFrame:
    return x.rolling(n, min_periods=n).corr(y)


def ts_cov(x: pd.DataFrame, y: pd.DataFrame, n: int) -> pd.DataFrame:
    return x.rolling(n, min_periods=n).cov(y)


def _pct_of_last(a: np.ndarray) -> float:
    """窗口内最后一个值的百分位（并列取平均序），与 rank 的 0–1 量纲一致。"""
    m = len(a)
    last = a[-1]
    less = int(np.sum(a < last))
    eq = int(np.sum(a == last))
    return (less + (eq - 1) / 2.0) / (m - 1)


def ts_rank(x: pd.DataFrame, n: int) -> pd.DataFrame:
    return x.rolling(n, min_periods=n).apply(_pct_of_last, raw=True)


def ts_skew(x: pd.DataFrame, n: int) -> pd.DataFrame:
    return x.rolling(n, min_periods=n).skew()


def ts_kurt(x: pd.DataFrame, n: int) -> pd.DataFrame:
    return x.rolling(n, min_periods=n).kurt()


def ts_argmax(x: pd.DataFrame, n: int) -> pd.DataFrame:
    """窗口内最大值的位置，0 = 窗口最早，n-1 = 当日。"""
    return x.rolling(n, min_periods=n).apply(lambda a: float(np.argmax(a)), raw=True)


def ts_argmin(x: pd.DataFrame, n: int) -> pd.DataFrame:
    return x.rolling(n, min_periods=n).apply(lambda a: float(np.argmin(a)), raw=True)


def decay_linear(x: pd.DataFrame, n: int) -> pd.DataFrame:
    """线性衰减加权平均：越新权重越大，权重 1..n 归一化。"""
    w = np.arange(1, n + 1, dtype=float)
    w /= w.sum()
    return x.rolling(n, min_periods=n).apply(lambda a: float(np.dot(a, w)), raw=True)


# ------------------------------------------------------------ 截面算子 ----

def rank(x: pd.DataFrame) -> pd.DataFrame:
    """横截面升序百分位 (order-1)/(N-1)，并列取平均序，N=1 → 0.5。

    值域 0–1：最小值得 0.0、最大值得 1.0。绝不返回 1..N 的排名序号。
    """
    r = x.rank(axis=1, method="average")
    n = x.notna().sum(axis=1).astype(float)
    denom = (n - 1.0).replace(0.0, np.nan)
    out = r.sub(1.0, axis=0).div(denom, axis=0)
    single = n == 1.0
    if single.any():
        out = out.mask(single.loc[out.index] & x.notna(), 0.5)
    return out


def zscore(x: pd.DataFrame) -> pd.DataFrame:
    mu = x.mean(axis=1)
    sd = x.std(axis=1, ddof=0).replace(0.0, np.nan)
    return x.sub(mu, axis=0).div(sd, axis=0)


def min_max(x: pd.DataFrame) -> pd.DataFrame:
    lo = x.min(axis=1)
    hi = x.max(axis=1)
    rng = (hi - lo).replace(0.0, np.nan)
    return x.sub(lo, axis=0).div(rng, axis=0)


# ------------------------------------------------------------ 一元算子 ----

def log(x: pd.DataFrame) -> pd.DataFrame:
    return np.log(x.where(x > 0))


def abs_(x: pd.DataFrame) -> pd.DataFrame:
    return x.abs()


def sign(x: pd.DataFrame) -> pd.DataFrame:
    return np.sign(x)


# ------------------------------------------------------------ 三元算子 ----

def if_else(cond: pd.DataFrame, a: pd.DataFrame, b: pd.DataFrame) -> pd.DataFrame:
    """cond 非 0 且非 NaN 取 a，否则取 b。"""
    truth = cond.fillna(0.0) != 0.0
    return a.where(truth, b)


# ------------------------------------------------------------ 求值器 ----

_DISPATCH = {
    "ts_mean": ts_mean, "ts_std": ts_std, "ts_sum": ts_sum,
    "ts_min": ts_min, "ts_max": ts_max, "ts_delta": ts_delta,
    "ts_pctchange": ts_pctchange, "ts_corr": ts_corr, "ts_cov": ts_cov,
    "ts_rank": ts_rank, "ts_skew": ts_skew, "ts_kurt": ts_kurt,
    "ts_argmax": ts_argmax, "ts_argmin": ts_argmin, "decay_linear": decay_linear,
    "rank": rank, "zscore": zscore, "min_max": min_max,
    "log": log, "abs": abs_, "sign": sign, "if_else": if_else,
}


def evaluate(node: Node, data: dict[str, pd.DataFrame]) -> pd.DataFrame:
    """递归求值，返回宽表。data 的列必须已复权。"""
    if isinstance(node, Column):
        if node.name not in data:
            raise KeyError(f"列 {node.name!r} 不在面板中：{sorted(data)}")
        return data[node.name]
    if isinstance(node, Const):
        raise ValueError(f"常量 {node.value} 不能单独求值（只能是窗口参数）")
    if not isinstance(node, Call):
        raise TypeError(f"未知 AST 节点 {node!r}")

    fn = _DISPATCH.get(node.func)
    if fn is None:
        raise KeyError(f"未实现的算子 {node.func!r}")

    args = [evaluate(a, data) for a in node.args]
    if node.window is not None:
        return fn(*args, node.window)
    return fn(*args)
