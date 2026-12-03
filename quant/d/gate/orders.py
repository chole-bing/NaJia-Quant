# -*- coding: utf-8 -*-
"""九步传导链第 8–9 步：w_capped → qty → amount → 发单/压单（P-D §七 / §二·B）。

签名照抄 P-D §二·B：

    def order_layer(w_capped, total_asset, price,
                    lot=100, min_order_amount=2000) -> dict

两条硬约束：
  1. **只用 w_capped**。函数签名里根本没有 w_target —— 这是物理隔离，不是纪律要求
     （金标准 F3 的 guard：误用 w_target 会把 4800 份算成 9800 份，反推隐含权重 0.4 > 0.20）。
  2. **min_order_amount 只过滤碎单，不是仓位地板**。2 万元级别的小仓只要成交金额
     ≥ 2000 元就照常发单（金标准 F5：7.2% 小仓 = 6941.10 元照发，是预期行为）。

第 8 步：qty = floor(w_capped × 总资产 / price / lot) × lot
第 9 步：amount = qty × price；amount ≥ min_order_amount ? 发单 : 记 suppressed

未发单原因（orders_*.csv 的 suppressed_reason，空串 = 已发单；P-D §八 第 11 条禁止省略）：
  zero_weight            w_capped = 0（多为 t_low 未过）
  qty_below_lot          不足一手（w_capped × 总资产 < price × lot）
  below_min_order_amount 一手以上但金额不足 min_order_amount（碎单）
  cash_exhausted         账户剩余 < min_order_amount（由 gate 端到端补，不进本函数）
"""
from __future__ import annotations

import math

# 宪法锁定值（P0 第 10 项），仅作签名默认值；生效值由调用方从 d/config.yaml 传入。
LOT = 100
MIN_ORDER_AMOUNT = 2000.0


def order_layer(w_capped: float, total_asset: float, price: float,
                lot: int = 100, min_order_amount: float = 2000) -> dict:
    """第 8–9 步。返回 {'qty': int, 'amount': float, 'emitted': bool} 及明细。

    硬约束：只用 w_capped（禁 w_target）；min_order_amount 只过滤碎单，不是仓位地板。
    """
    if w_capped is None:
        raise TypeError("order_layer 必须收到 w_capped（第 7 步结果），不接受 None")
    w = float(w_capped)
    if w < 0:
        raise ValueError(f"w_capped 不能为负：{w}")
    asset = float(total_asset)
    px = float(price)
    lot = int(lot)
    floor_amt = float(min_order_amount)

    if asset <= 0:
        raise ValueError(f"total_asset 必须为正：{asset}")
    if px <= 0:
        raise ValueError(f"price 必须为正：{px}")
    if lot <= 0:
        raise ValueError(f"lot 必须为正：{lot}")

    # ---- 第 8 步：整手取整（只吃 w_capped）
    target_amount = w * asset
    qty = int(math.floor(target_amount / px / lot)) * lot if w > 0 else 0
    amount = qty * px

    # ---- 第 9 步：碎单门槛（不是仓位地板）
    emitted = bool(qty > 0 and amount >= floor_amt)

    if emitted:
        reason = ""
    elif w <= 0:
        reason = "zero_weight"
    elif qty <= 0:
        reason = "qty_below_lot"
    else:
        reason = "below_min_order_amount"

    return {
        "qty": qty,
        "amount": amount,
        "emitted": emitted,
        "order_count": 1 if emitted else 0,
        "suppressed_reason": reason,
        # 审计字段：把「用了哪个权重」明写出来，方便一眼证伪 w_target 混入
        "w_capped_used": w,
        "target_amount": target_amount,
        "min_order_amount": floor_amt,
        "lot": lot,
        "residual_amount": target_amount - amount,
    }
