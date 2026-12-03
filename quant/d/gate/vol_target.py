# -*- coding: utf-8 -*-
"""HR-103 · 第一层：波动率目标（CloudQuant 双层模型的上层）。

为什么要有这一层
----------------
档位表（`exposure.py`）是**阶梯**：40/30/20/10/0，相邻 10pp。阶梯的问题是它在阈值上
翻转时敞口会跳一整格，而市场波动是连续的。所以上层先用「目标波动 ÷ 实际波动」把敞口
做成连续量，下层阶梯再在它上面做纪律约束，两层**相乘**——这是 HR-103 must_do 第 3 条
要求的「两层结构，不许只做一层就宣称完成」。

口径（写死在这，改动必须改这里，不许在调用点各写一份）
----
· 实际波动：过去 `WINDOW` 个交易日对数收益的标准差 × √252（年化）
· 目标敞口：`TARGET_VOL / 实际波动`，截断到 [`FLOOR`, `CAP`]
· `FLOOR=0.25`：HR-103 原文「截断下界不得低于 0.25，否则等于隐性清仓」
  —— 波动再大也不许把仓位压到 25% 以下，那是把风控做成了清仓开关。
· `CAP=1.0`：不许加杠杆，上层只负责「少买」，不负责「多买」。

数据缺失一律抛错
----------------
指数收盘价来自 `d/data/index_ext/<sym>.parquet`（akshare 缓存，含 sh000300 至 2026-12-01）。
拿不到就抛 `VolDataMissing`，不许默认按 1.0 放行——那等于「行情多差都满仓」，正是
P11 那次事故的同款形态。
"""
from __future__ import annotations

import math
from pathlib import Path

import pandas as pd

QUANT = Path(__file__).resolve().parents[2]
INDEX_DIR = QUANT / "d" / "data" / "index_ext"

WINDOW = 20          # 20 个交易日 ≈ 一个月，与常见的月度波动率目标口径一致
TARGET_VOL = 0.20    # 年化 20%：A 股宽基的长期中枢附近，不是优化出来的最优值
FLOOR = 0.25         # HR-103 原文下界
CAP = 1.0
TRADING_DAYS = 252


class VolDataMissing(RuntimeError):
    """指数序列缺失或不足，无法计算波动率。"""


def load_index_closes(symbol: str = "sh000300", path: Path | None = None) -> pd.DataFrame:
    """读指数收盘序列（date, close），按日期升序。缺文件/缺列 → 抛错。"""
    p = Path(path) if path else INDEX_DIR / f"{symbol}.parquet"
    if not p.is_file():
        raise VolDataMissing(f"缺指数缓存 {p}；波动率层无数据不许兜底")
    df = pd.read_parquet(p)
    need = {"date", "close"}
    if not need.issubset(df.columns):
        raise VolDataMissing(f"{p} 缺列 {sorted(need - set(df.columns))}")
    df = df[["date", "close"]].dropna().sort_values("date").reset_index(drop=True)
    if len(df) <= WINDOW:
        raise VolDataMissing(f"{p} 只有 {len(df)} 行，不足 {WINDOW + 1} 行无法算 {WINDOW} 日波动")
    return df


def realized_vol(closes: pd.Series, window: int = WINDOW) -> pd.Series:
    """滚动年化波动率。前 window 个点必为 NaN（不许用 expand 把它填满）。"""
    s = pd.Series(closes).astype(float)
    if (s <= 0).any():
        raise VolDataMissing("收盘价出现 ≤0 的值：对数收益无定义")
    ret = (s / s.shift(1)).apply(lambda x: math.log(x) if pd.notna(x) else x)
    return ret.rolling(window).std(ddof=1) * math.sqrt(TRADING_DAYS)


def vol_exposure(realized: float | None, *, target_vol: float = TARGET_VOL,
                 floor: float = FLOOR, cap: float = CAP) -> float:
    """目标波动 / 实际波动，截断到 [floor, cap]。"""
    if realized is None or not (realized > 0):
        raise VolDataMissing(f"实际波动不可用：{realized!r}（NaN/0 都不许当 1.0 处理）")
    if not (0 < floor <= cap):
        raise ValueError(f"截断区间非法：floor={floor} cap={cap}")
    raw = float(target_vol) / float(realized)
    return round(min(cap, max(floor, raw)), 6)


def combine(level_exposure: float, vol_exp: float) -> float:
    """两层相乘：阶梯管纪律，波动率管幅度。任一层为 None → 抛错（不许当成 1.0）。"""
    if level_exposure is None or vol_exp is None:
        raise VolDataMissing("两层相乘时任一层的值缺失：不许把缺层当 1.0 放行")
    return round(float(level_exposure) * float(vol_exp), 6)


def vol_exp_at(as_of: str, symbol: str = "sh000300") -> tuple[float, dict]:
    """取 `as_of` 当日（含）最近一个交易日的波动率敞口。

    返回 (敞口, 凭证)。凭证里带那一天的日期与实现波动——事后要能回答
    「为什么那天只给 27%」。样本不足或拿不到 ≤as_of 的行 → 抛错，不许取最后一行凑数。
    """
    df = load_index_closes(symbol)
    df = df[df["date"].astype(str).str[:10] <= str(as_of)[:10]]
    if len(df) <= WINDOW:
        raise VolDataMissing(f"{symbol} 在 {as_of} 之前只有 {len(df)} 行，不足 {WINDOW + 1} 行")
    vol = realized_vol(df["close"], WINDOW)
    last_vol = float(vol.iloc[-1])
    if not (last_vol > 0):
        raise VolDataMissing(f"{symbol} 在 {df['date'].iloc[-1]} 的 {WINDOW} 日波动不可用：{last_vol!r}")
    exp = vol_exposure(last_vol)
    return exp, {"symbol": symbol, "as_of_row": str(df["date"].iloc[-1])[:10],
                 "realized_vol": round(last_vol, 6), "vol_exp": exp,
                 "window": WINDOW, "target_vol": TARGET_VOL}
