"""P-A · 单因子截面回测（T+1 开盘口径）。

口径（P-A 卡 §三 P-A.3）：
  信号   t 日收盘后用 t 日及之前数据算出
  成交   t+1 日开盘价
  持仓   1 日，每日重算
  收益   open[t+2]/open[t+1] - 1（不用 close，避免收盘撮合失真）
  成本   单边换手 × 单次成本；单次成本 = 佣金万 2.5（单边）+ 滑点 1 tick = 0.001 元（折成价格比例）
         【HR-08 口径】换手率本身是单边口径（两期持仓重合度），买卖各一次已含在其中，
         所以成本只能乘 1 次。不许再出现 ×2。
  涨跌停 t+1 开盘涨幅 >= 9.8% 买不进 → 该标的当日剔除，不顺延
  停牌   停牌日不计入
"""
from __future__ import annotations

import numpy as np
import pandas as pd

COMMISSION = 0.00025      # 佣金 万 2.5（单边）
SLIPPAGE_TICK = 0.001     # ETF 最小变动 1 tick
LIMIT_UP_OPEN = 0.098     # t+1 开盘涨幅 >= 9.8% 视为买不进
MIN_CROSS_SECTION = 20


def build_tradable(panel) -> tuple[pd.DataFrame, pd.DataFrame]:
    """返回 (entry_open, tradable)：

    entry_open[t] = t+1 日开盘价（t 日信号对应的成交价）
    tradable[t]   = t+1 日能否买入（有量、非涨停、t+2 有开盘可卖）
    """
    open_ = panel["open"]
    pre = panel["preclose"]
    vol = panel["volume"]

    entry = open_.shift(-1)
    exit_ = open_.shift(-2)
    pre_next = pre.shift(-1)
    vol_next = vol.shift(-1)

    limit_up = (entry / pre_next.replace(0.0, np.nan) - 1.0) >= LIMIT_UP_OPEN
    tradable = (
        (vol_next > 0)
        & entry.notna()
        & exit_.notna()
        & (~limit_up.fillna(True))
    )
    return entry, tradable


def run_portfolio(
    factor: pd.DataFrame,
    panel,
    top_n: int = 5,
    min_n: int = MIN_CROSS_SECTION,
    mask: pd.DataFrame | None = None,
    commission: float = COMMISSION,
    slippage: float = SLIPPAGE_TICK,
) -> dict:
    """每日按因子值取 Top-N 等权，持有 1 日。返回净值与指标。"""
    if mask is not None:
        factor = factor.where(mask.reindex_like(factor).fillna(False).astype(bool))

    entry, tradable = build_tradable(panel)
    # 滑点/成本用**原始不复权价**算占比（factor 层用的是后复权价，量纲已被放大，
    # 拿它算「1 tick 占价格多少」会系统性低估滑点）。收益率仍用复权价，见 entry。
    open_raw = panel.raw_price("open")
    ret = entry.shift(-1) / entry - 1.0  # 即 open[t+2]/open[t+1]-1

    dates = factor.index
    gross = pd.Series(np.nan, index=dates, dtype=float)
    cost = pd.Series(0.0, index=dates, dtype=float)
    turn = pd.Series(np.nan, index=dates, dtype=float)
    n_trades = 0.0
    prev: set[str] = set()

    for t in dates:
        row = factor.loc[t].where(tradable.loc[t])
        row = row.dropna()
        if len(row) < min_n:
            continue
        picks = list(row.nlargest(top_n).index)
        cur = set(picks)
        r = ret.loc[t, picks]
        if r.notna().sum() == 0:
            continue
        gross.loc[t] = float(r.mean())

        # 单边换手率（首日视为全建仓）
        u = 1.0 if not prev else 1.0 - len(prev & cur) / max(len(prev | cur), 1)
        px = float(open_raw.loc[t, picks].mean())
        px = px if px > 0 else 1.0
        # 【HR-08】单边换手 u × 单次成本（1×佣金 + 1×滑点）。
        # u 已是单边换手（两期持仓重合度），买卖各一次已体现在 u 里，不得再乘 2。
        cost.loc[t] = u * (commission + slippage / px)
        turn.loc[t] = u
        n_trades += u * len(cur)
        prev = cur

    # R1-09（2026-11-24 修）：空仓日的真实日收益是 0，必须计入再年化。
    # 旧写法 (gross - cost).dropna() 把不持仓的日子整行丢掉，mean/std 只按「有仓日」
    # 算完再乘 sqrt(252) —— 等于假装全年 252 天都在场，持仓比例越低夏普被抬得越高。
    # 现在按回测样本的完整交易日历铺开，空仓日填 0；有仓日集合单独留一份给 n_days。
    net_active = (gross - cost).dropna()
    net = gross.fillna(0.0) - cost.reindex(dates).fillna(0.0)
    gross_ = gross.dropna()

    equity = (1.0 + net).cumprod()
    equity_g = (1.0 + gross_).cumprod()
    mdd = float((equity / equity.cummax() - 1.0).min()) if len(equity) else float("nan")
    sharpe = (float(net.mean() / net.std(ddof=1) * np.sqrt(252))
              if len(net) > 1 and net.std(ddof=1) > 0 else float("nan"))

    return {
        "n_days": int(len(net_active)),
        "n_days_span": int(len(net)),
        "gross_ret": float(equity_g.iloc[-1] - 1.0) if len(equity_g) else float("nan"),
        "cost": float(cost.sum()),
        "cost_adj_ret": float(equity.iloc[-1] - 1.0) if len(equity) else float("nan"),
        "equity_final": float(equity.iloc[-1]) if len(equity) else float("nan"),
        "sharpe": sharpe,
        "mdd": mdd,
        "trades": float(n_trades),
        # R6-02（2026-11-24 裁 A）：换手率与夏普同分母 —— 累计换手按**全样本**交易日
        # 摊开（空仓日计 0 换手但计入分母），不再只除以有仓日。唯一对外口径。
        # turnover_sum 是累计单边换手的原始量，供复算/对拍；它不是一个并列口径。
        "turnover_sum": float(turn.sum()) if turn.notna().any() else float("nan"),
        "turnover_mean": (float(turn.sum() / max(len(net), 1))
                          if turn.notna().any() else float("nan")),
        "daily_net": net,
        "daily_gross": gross_,
        "cost_to_gross": float(cost.sum() / gross_.sum()) if gross_.sum() != 0 else float("nan"),
    }
