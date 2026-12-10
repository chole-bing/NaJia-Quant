# -*- coding: utf-8 -*-
"""账户状态（现金 / 持仓 / 最新价）的**只读**推导，供撮合前的风控使用（M2 / 内部编号 02·03）。

为什么要有这个模块：`d/gate/limits.check_intent` 需要 `cash / positions / last_prices`
才能判「现金不足」「裸卖空」「总仓 / 单行业超限」。如果这三个数由调用方随手编，
风控就只是摆设——同一套代码接实盘仍会透支。所以这三个数只有一个来源：

    e/e.db 的 trades 表（只读，sqlite3 `mode=ro`）

推导口径（与 scripts/replay_risk.py 的现金流口径一致）：
    cash      = chain.total_asset + Σ(sell: amount - fee) - Σ(buy: amount + fee)
    positions = Σ(buy: +qty) - Σ(sell: qty)
    last_prices[symbol] = 该 symbol 最近一笔成交价（无成交则缺省，由调用方按本单价格兜底）

账本为空（新账户）→ 现金取 `accept/params.yaml` 的 `chain.total_asset`、空持仓。
**任何情况下都不写死金额**：params.yaml 缺该参数 → 抛错，不兜底。

只给 `dedup_status='kept'` 的行计数：shadowed 行是同一笔成交的重复来源，
计入会重复扣现金（第 内部轮次实测 218 笔里含 shadowed）。
"""
from __future__ import annotations

import sqlite3
from pathlib import Path

import yaml

from e.config import CFG

PARAMS = Path(__file__).resolve().parents[2] / "accept" / "params.yaml"


def principal() -> float:
    """本金：唯一真源 accept/params.yaml 的 chain.total_asset（缺项即抛错）。"""
    if not PARAMS.is_file():
        raise FileNotFoundError(f"参数真源不存在：{PARAMS}")
    doc = yaml.safe_load(PARAMS.read_text(encoding="utf-8")) or {}
    for row in doc.get("params") or []:
        if row.get("path") == "chain.total_asset":
            return float(row["value"])
    raise KeyError("accept/params.yaml 缺少 chain.total_asset（不许写死本金）")


def empty_state(principal_value: float | None = None) -> dict:
    return {
        "cash": float(principal() if principal_value is None else principal_value),
        "positions": {},
        "last_prices": {},
        "n_trades": 0,
        "source": "accept/params.yaml:chain.total_asset（账本为空）",
    }


def load_state(account: str, db: str | Path | None = None) -> dict:
    """从账本只读推导账户状态。账本不存在/表为空 → 初始现金 = total_asset、空持仓。"""
    path = Path(db or CFG.DB_PATH)
    if not path.is_file():
        return empty_state()
    p = path.as_posix()
    con = sqlite3.connect(f"file:{p}?mode=ro", uri=True)
    try:
        # 内部编号 01（2026-12-01）：台账里 status='suppressed' 的单是**风控该拦没拦**的废单，
        # 不是成交。不过滤它们，账户态就是穿仓（现金 −203,465.85、sh512880 −800 份）。
        # 分不清真单废单时**必须抛错**，不许拿全量流水硬算出一个假净值。
        cols = {r[1] for r in con.execute("PRAGMA table_info(trades)")}
        if "status" not in cols:
            raise RuntimeError(
                f"{path.name} 的 trades 表没有 status 列：无法区分真成交与被风控拦掉的单。"
                "先跑 scripts/apply_suppression.py --write 落库，再算账户态。")
        try:
            rows = con.execute(
                "SELECT trade_date, symbol, side, qty, price, amount, fee FROM trades "
                "WHERE account = ? AND dedup_status = 'kept' AND status = 'filled' "
                "ORDER BY trade_date, trade_id",
                (account,),
            ).fetchall()
        except sqlite3.OperationalError as e:      # 空库 / 旧库无 trades 表 → 视为无成交
            return {**empty_state(), "source": f"{path.name}:无 trades 表（{e}）"}
    finally:
        con.close()

    if not rows:
        return {**empty_state(), "source": f"{path.name}:账本为空"}

    cash = principal()
    positions: dict[str, float] = {}
    last: dict[str, float] = {}
    for _d, symbol, side, qty, price, amount, fee in rows:
        qty = float(qty or 0.0)
        px = float(price or 0.0)
        amt = float(amount or 0.0) or qty * px
        f = float(fee or 0.0)
        if str(side).lower() == "sell":
            cash += amt - f
            positions[symbol] = positions.get(symbol, 0.0) - qty
        else:
            cash -= amt + f
            positions[symbol] = positions.get(symbol, 0.0) + qty
        last[symbol] = px
    return {
        "cash": cash,
        "positions": positions,
        "last_prices": last,
        "n_trades": len(rows),
        "source": f"{path.name}:trades({len(rows)} 笔, 只读)",
    }
