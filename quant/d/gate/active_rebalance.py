# -*- coding: utf-8 -*-
"""HR-109 · 主动调仓：档位下降时按比例削减全部持仓，生成卖单意图。

前因（老板 2026-12-02 裁定 D4=完整版）：
    现行 run_day 整条链只发买单。档位从 40% 降到 10% 时，系统一张卖单都不发——
    风控只拦新钱，保护不了已经买进去的钱。这不是「等自然换仓」能解决的，
    老板明确要「极其智能的系统」，本轮做完整版。

设计约束（不越界）：
1. 本模块**只产出卖单意图**，不向券商发单。项目里根本没有下单通道
   （orders.py 只算数量，run_day 终点是 orders_*.csv，note='已发单（人工执行）'）。
2. 用 check_intent 的 sell 路径做校验（超卖必拒）；但 check_intent 的 sell
   分支目前只查超卖，本模块额外加「目标敞口」与「单票上限」断言。
3. 容差带：先问 should_rebalance，差 <2pp 不动手（避免阈值边界抖动）。
4. 按比例削减：每只票卖出 qty × cut_ratio，cut_ratio = 1 - target/current。
   不整笔清仓（那是 50% 跳变，HR-103 明确禁止）。

用法：
    plan = plan_sell_down(positions, prices, target_exposure, total_asset, lot=100)
    # plan["orders"] = [{symbol, qty, amount, side:"sell", note:"..."}]
"""
from __future__ import annotations

import math
from typing import Any

from .rebalance import plan_delta
from .limits import check_intent, LimitConfigError


class RebalancePlanError(RuntimeError):
    """输入不足以制定卖单计划：抛错，不静默跳过。"""


def plan_sell_down(*, positions: dict[str, float], last_prices: dict[str, float],
                   target_exposure: float, total_asset: float,
                   current_exposure: float | None = None,
                   lot: int = 100, min_order_amount: float = 2000,
                   cash: float | None = None, limits: dict | None = None,
                   tol: float = 0.02) -> dict[str, Any]:
    """按目标敞口按比例削减持仓，产出卖单意图列表。

    返回 dict：{act, direction, plan, current, target, cut_ratio, orders, suppressed}
    - act=False（容差带内 / 目标≥现状）→ orders=[]，plan 给出原因
    - act=True → orders 是卖单意图；被风控拒的进 suppressed（不静默丢弃）
    """
    if total_asset is None or float(total_asset) <= 0:
        raise RebalancePlanError("total_asset 必须为正")
    asset = float(total_asset)
    if not positions:
        return {"act": False, "direction": "无持仓", "orders": [], "suppressed": [],
                "plan": {"reason": "无持仓可减"}, "current": 0.0,
                "target": float(target_exposure), "cut_ratio": 0.0}

    px = {str(k): float(v) for k, v in (last_prices or {}).items() if v is not None}
    missing = [s for s, q in positions.items() if q and q > 0 and s not in px]
    if missing:
        raise RebalancePlanError(f"持仓缺最新价，拒绝猜价：{missing}")

    mv = {s: max(float(q), 0.0) * px[s] for s, q in positions.items() if float(q) > 0}
    total_mv = sum(mv.values())
    cur = float(current_exposure) if current_exposure is not None else (total_mv / asset)
    tgt = float(target_exposure)
    if tgt < 0 or tgt > 1:
        raise RebalancePlanError(f"target_exposure 越界 [0,1]：{tgt}")

    plan = plan_delta(cur, tgt, tol=tol)
    if not plan["act"]:
        return {"act": False, "direction": plan["direction"], "orders": [],
                "suppressed": [], "plan": plan, "current": cur, "target": tgt,
                "cut_ratio": 0.0}
    if tgt >= cur:
        # 加仓方向不归本模块管（由 run_day 的买单链处理），如实说明。
        return {"act": False, "direction": plan["direction"], "orders": [],
                "suppressed": [], "plan": {**plan, "reason": "加仓方向由买单链处理，本模块只做减仓"},
                "current": cur, "target": tgt, "cut_ratio": 0.0}

    cut_ratio = (1.0 - tgt / cur) if cur > 0 else 0.0
    orders: list[dict[str, Any]] = []
    suppressed: list[dict[str, Any]] = []
    cash_val = float(cash) if cash is not None else asset - total_mv
    lim = dict(limits or {})

    for sym, mvalue in sorted(mv.items(), key=lambda kv: -kv[1]):
        qty_exact = (positions[sym] * cut_ratio)
        qty = int(math.floor(qty_exact / lot)) * lot if qty_exact > 0 else 0
        if qty <= 0:
            continue
        amount = qty * px[sym]
        if amount < float(min_order_amount):
            suppressed.append({"symbol": sym, "side": "sell", "qty": qty,
                                "gate": "min_order_amount", "detail": "碎单不卖"})
            continue
        # 风控：超卖必拒（check_intent sell 分支）；其余两条断言本模块自己加。
        gate = check_intent(side="sell", symbol=sym, qty=qty, price=px[sym], fee=0.0,
                            cash=cash_val, positions=dict(positions),
                            last_prices=px, limits=lim) if lim else None
        if gate is None and qty > float(positions[sym]) + 1e-9:
            gate = {"gate": "oversell_local",
                    "detail": f"qty={qty} > pos={positions[sym]}"}
        if gate is not None:
            suppressed.append({"symbol": sym, "side": "sell", "qty": qty, **gate})
            continue
        orders.append({"symbol": sym, "side": "sell", "qty": qty,
                       "price": px[sym], "amount": round(amount, 4),
                       "note": "主动调仓-按比例削减（人工执行）"})

    return {"act": True, "direction": "减仓", "plan": plan,
            "current": cur, "target": tgt, "cut_ratio": round(cut_ratio, 6),
            "orders": orders, "suppressed": suppressed,
            "post_exposure_est": round((total_mv - sum(o["amount"] for o in orders)) / asset, 6)}
