# -*- coding: utf-8 -*-
"""绩效指标：净值 / 胜率 / 盈亏比 / MDD / 连亏 / 滚动 IR。

账户隔离（P-E §四）：本模块每个公开函数都**必须**传 `account`，进入函数先断言
输入里只有一个账户；跨账户数据在这里直接报错，不允许"先算完再筛"。
"""
from __future__ import annotations

import math
from collections import defaultdict

import pandas as pd

from e.config import CFG, DRIVING_CHANNELS

TRADING_DAYS = 252


# ---------------------------------------------------------------- 入参守卫
def _guard(trades: list[dict], account: str) -> list[dict]:
    if account not in CFG.ACCOUNTS:
        raise ValueError(f"非法 account：{account!r}")
    accts = {t.get("account") for t in trades}
    if accts - {account}:
        raise PermissionError(
            f"E_ACCOUNT_MIX_FORBIDDEN: 指标输入混入其他账户 {sorted(accts - {account})}")
    return trades


def _driving(trades: list[dict], include_audit: bool = False) -> list[dict]:
    """默认只用驱动层（paper / csv）；OCR 只做并列对比，不进指标（P-E §禁止清单 10）。"""
    ok = set(CFG.DRIVING_CHANNELS) if not include_audit else set(CFG.ALL_CHANNELS)
    return [t for t in trades if t.get("source_channel") in ok]


# ---------------------------------------------------------------- FIFO 平仓配对
def closed_trades(trades: list[dict]) -> list[dict]:
    """按 (strategy_id, symbol) 做 FIFO 配对，输出已平仓交易（含单笔 pnl）。"""
    books: dict[tuple, list] = defaultdict(list)
    out = []
    ordered = sorted(trades, key=lambda t: (t["trade_date"], t.get("trade_id", "")))
    for t in ordered:
        key = (t["strategy_id"], t["symbol"])
        qty = float(t["qty"])
        px = float(t["price"])
        fee = float(t.get("fee") or 0.0)
        fee_ps = fee / qty if qty else 0.0
        if t["side"] == "buy":
            books[key].append({"date": t["trade_date"], "qty": qty, "px": px,
                               "fee_ps": fee_ps, "channel": t["source_channel"],
                               "factor_ids": t.get("factor_ids") or ""})
            continue
        # sell：从最早的买入批次扣
        remain = qty
        lots = books[key]
        while remain > 1e-9 and lots:
            lot = lots[0]
            take = min(remain, lot["qty"])
            pnl = (px - lot["px"]) * take - (fee_ps + lot["fee_ps"]) * take
            out.append({
                "strategy_id": t["strategy_id"], "symbol": t["symbol"],
                "symbol_name": t.get("symbol_name", ""),
                "open_date": lot["date"], "close_date": t["trade_date"],
                "qty": round(take, 4), "buy_price": round(lot["px"], 4),
                "sell_price": round(px, 4), "pnl": round(pnl, 2),
                "pnl_pct": round(pnl / (lot["px"] * take), 6) if lot["px"] * take else 0.0,
                "holding_days": (pd.Timestamp(t["trade_date"]) -
                                 pd.Timestamp(lot["date"])).days,
                "settle_channel": t["source_channel"],
                "factor_ids": ",".join(sorted({
                    x for x in (f"{lot.get('factor_ids') or ''},{t.get('factor_ids') or ''}"
                                .replace(";", ",").split(",")) if x.strip()})),
            })
            lot["qty"] -= take
            remain -= take
            if lot["qty"] <= 1e-9:
                lots.pop(0)
    return sorted(out, key=lambda x: (x["close_date"], x["strategy_id"], x["symbol"]))


# ---------------------------------------------------------------- 净值曲线
def equity_curve(trades: list[dict], init_capital: float | None = None) -> list[dict]:
    """日净值 = 现金 + 持仓按最近成交价估值（mark-to-last，确定性、可离线复算）。"""
    cap = float(CFG.INIT_CAPITAL if init_capital is None else init_capital)
    ordered = sorted(trades, key=lambda t: (t["trade_date"], t.get("trade_id", "")))
    if not ordered:
        return [{"date": None, "equity": cap, "cash": cap, "position_value": 0.0,
                 "exposure": 0.0, "realized_pnl": 0.0, "fee": 0.0}]
    cash = cap
    pos: dict[tuple, list] = defaultdict(list)   # (strat, symbol) -> [{qty, px}]
    last_px: dict[tuple, float] = {}
    realized = 0.0
    fee_sum = 0.0
    by_date: dict[str, list[dict]] = defaultdict(list)
    for t in ordered:
        by_date[t["trade_date"]].append(t)
    curve = []
    for d in sorted(by_date):
        for t in by_date[d]:
            key = (t["strategy_id"], t["symbol"])
            qty, px = float(t["qty"]), float(t["price"])
            fee = float(t.get("fee") or 0.0)
            fee_sum += fee
            if t["side"] == "buy":
                cash -= qty * px + fee
                realized -= fee          # 已实现盈亏按「含手续费」口径，与 total_pnl 对齐
                pos[key].append({"qty": qty, "px": px})
            else:
                cash += qty * px - fee
                last_px[key] = px
                remain = qty
                lots = pos[key]
                while remain > 1e-9 and lots:
                    lot = lots[0]
                    take = min(remain, lot["qty"])
                    realized += (px - lot["px"]) * take
                    lot["qty"] -= take
                    remain -= take
                    if lot["qty"] <= 1e-9:
                        lots.pop(0)
                realized -= fee
            last_px[key] = px
        pv = 0.0
        for key, lots in pos.items():
            if not lots:
                continue
            mark = last_px.get(key, lots[-1]["px"])
            pv += sum(l["qty"] for l in lots) * mark
        equity = cash + pv
        curve.append({"date": d, "equity": round(equity, 2), "cash": round(cash, 2),
                      "position_value": round(pv, 2),
                      "exposure": round(pv / equity, 4) if equity else 0.0,
                      "realized_pnl": round(realized, 2), "fee": round(fee_sum, 2)})
    return curve


def daily_returns(curve: list[dict]) -> pd.Series:
    eq = pd.Series({c["date"]: c["equity"] for c in curve if c["date"]}).sort_index()
    return eq.pct_change().dropna()


def max_drawdown(equity: list[float]) -> float:
    peak, mdd = -math.inf, 0.0
    for v in equity:
        peak = max(peak, v)
        if peak > 0:
            mdd = min(mdd, v / peak - 1)
    return round(mdd, 6)


def window_mdd(curve: list[dict], lookback: int = 60) -> float:
    tail = [c["equity"] for c in curve[-lookback:]]
    return max_drawdown(tail) if tail else 0.0


def rolling_ir(returns: pd.Series, window: int) -> float | None:
    """滚动 IR（日收益 Sharpe 年化）。样本 <2 返回 None —— 冷启动判定交给 health.py。"""
    if returns is None or len(returns) < 2:
        return None
    tail = returns.tail(window)
    if len(tail) < 2:
        return None
    sd = float(tail.std(ddof=1))
    if sd == 0 or math.isnan(sd):
        return 0.0 if float(tail.mean()) == 0 else None
    return round(float(tail.mean()) / sd * math.sqrt(TRADING_DAYS), 4)


def ir_slope(returns: pd.Series, window: int | None = None) -> float | None:
    """最近 window 的 IR 减前一个 window 的 IR（判「IR 下滑」）。"""
    w = window or CFG.IR_WINDOW_FAR
    if returns is None or len(returns) < 2 * w:
        return None
    now = rolling_ir(returns.tail(w), w)
    prev = rolling_ir(returns.tail(2 * w).head(w), w)
    if now is None or prev is None:
        return None
    return round(now - prev, 4)


def consecutive_losses(closed: list[dict]) -> int:
    """当前连亏笔数（按平仓时间倒序数连续 pnl<0）。"""
    n = 0
    for c in reversed(sorted(closed, key=lambda x: x["close_date"])):
        if c["pnl"] < 0:
            n += 1
        else:
            break
    return n


def win_rate(closed: list[dict]) -> float:
    if not closed:
        return 0.0
    return round(sum(1 for c in closed if c["pnl"] > 0) / len(closed), 4)


def profit_factor(closed: list[dict]) -> float | None:
    win = sum(c["pnl"] for c in closed if c["pnl"] > 0)
    loss = -sum(c["pnl"] for c in closed if c["pnl"] < 0)
    if loss == 0:
        return None if win > 0 else 0.0
    return round(win / loss, 4)


# ---------------------------------------------------------------- 汇总
def metrics(trades: list[dict], account: str, strategy_id: str | None = None,
            init_capital: float | None = None, include_audit: bool = False) -> dict:
    """一个账户（或其中一个策略）的全套指标。"""
    trades = _guard(trades, account)
    if strategy_id:
        trades = [t for t in trades if t["strategy_id"] == strategy_id]
    trades = _driving(trades, include_audit=include_audit)
    closed = closed_trades(trades)
    curve = equity_curve(trades, init_capital)
    rets = daily_returns(curve)
    eq = [c["equity"] for c in curve]
    return {
        "account": account,
        "strategy_id": strategy_id,
        "trades": len(trades),
        "closed_trades": len(closed),
        "win_rate": win_rate(closed),
        "profit_factor": profit_factor(closed),
        "total_pnl": round(sum(c["pnl"] for c in closed), 2),
        "realized_pnl": round(curve[-1]["realized_pnl"], 2) if curve else 0.0,
        "fee_total": round(curve[-1]["fee"], 2) if curve else 0.0,
        "equity_end": round(eq[-1], 2) if eq else float(CFG.INIT_CAPITAL),
        "mdd": window_mdd(curve, 10_000),
        "mdd_60d": window_mdd(curve, 60),
        "rolling_ir_20d": rolling_ir(rets, CFG.IR_WINDOW_NEAR),
        "rolling_ir_60d": rolling_ir(rets, CFG.IR_WINDOW_FAR),
        "ir_slope": ir_slope(rets),
        "consecutive_losses": consecutive_losses(closed),
        "cluster": _bucket(closed),
        "trading_days": len([c for c in curve if c["date"]]),
        "first_trade_date": min((t["trade_date"] for t in trades), default=None),
        "last_trade_date": max((t["trade_date"] for t in trades), default=None),
        "equity_curve": curve,
        "closed": closed,
    }


def _bucket(closed: list[dict]) -> dict:
    """按平仓月份汇总，供复盘看一致性。"""
    out: dict[str, dict] = {}
    for c in closed:
        m = c["close_date"][:7]
        b = out.setdefault(m, {"pnl": 0.0, "n": 0})
        b["pnl"] = round(b["pnl"] + c["pnl"], 2)
        b["n"] += 1
    return dict(sorted(out.items()))


def trading_days_between(dates: list[str], start: str, end: str) -> int:
    return len({d for d in dates if start <= d <= end})


def reconcile_rate(paper_trades: list[dict], csv_trades: list[dict]) -> dict:
    """每周强制对账（P-E §五 T-17）：Σ|qty_paper − qty_csv| / Σqty_csv。

    * 两侧都按标的取**净持仓**（买 − 卖）；
    * csv 侧要传**全部**交割单（含被 dedup 标 shadowed 的行）——对账看的是真实持仓，
      不是「去重后用于算指标」的那份；
    * 差异率 > RECONCILE_TOL → 暂停自动干预（用漂移的持仓去降权，等于用假数据动真钱）。
    """
    def net(trades: list[dict]) -> dict[str, float]:
        out: dict[str, float] = {}
        for t in trades:
            sign = 1.0 if t["side"] == "buy" else -1.0
            out[t["symbol"]] = out.get(t["symbol"], 0.0) + sign * float(t["qty"])
        return out

    p, c = net(paper_trades), net(csv_trades)
    syms = set(p) | set(c)
    num = sum(abs(p.get(s, 0.0) - c.get(s, 0.0)) for s in syms)
    den = sum(abs(c.get(s, 0.0)) for s in syms)
    rate = (num / den) if den else 0.0
    return {
        "rate": round(rate, 6),
        "numerator": round(num, 4),
        "denominator": round(den, 4),
        "paper_qty": p, "csv_qty": c,
        "tolerance": CFG.RECONCILE_TOL,
        "ok": (rate <= CFG.RECONCILE_TOL) if den else True,
        "note": "rate = Σ|paper−csv| / Σcsv；csv 为全部明细（含 shadowed）",
    }


def baseline_return(symbol: str | None = None, start: str | None = None,
                    end: str | None = None) -> float | None:
    """基准收益（沪深 300 ETF），优先 TDX 盘后包，其次训练段 parquet。"""
    from e.ingest.paper import PriceBook

    sym = symbol or CFG.BASELINE_SYMBOL
    series, _ = PriceBook().book_for(sym)
    if not series:
        return None
    days = sorted(d for d in series if (not start or d >= start) and (not end or d <= end))
    if len(days) < 2:
        return None
    a = float(series[days[0]]["open"])
    b = float(series[days[-1]]["close"])
    return round(b / a - 1, 6)
