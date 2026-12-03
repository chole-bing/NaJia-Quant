# -*- coding: utf-8 -*-
"""HR-103 · 再平衡容差带（CloudQuant 口径：≥2% 才动手）。

为什么需要
----------
档位由 `f_raw` 决定，而 `f_raw` 是连续量、按 0.05 阶梯取档。档位在阈值边界来回时，
目标敞口会「30% → 20% → 30% → 20%」每天翻转，每翻一次就整仓调一次，手续费与滑点
白送给券商，而风险并没有改善——这就是「抖动单」。容差带的作用是：目标与现状差
不足 2 个百分点时**不动手**，把噪声挡在交易之前。

这里只做判断，不碰选股、不碰下单。调用方拿到 `should_rebalance()` 的结论再决定
是否走 `d/gate/limits.cap_weight_proportional`。

为什么 `current_exposure=None` 要抛错而不是当 0：
    把「不知道现在多少仓」当成「空仓」会导致一次性满仓买入——这不是容差带的职责，
    是把一个未知量静默替换成一个致命默认值。缺数据就停，由调用方补齐再问。
"""
from __future__ import annotations

#: 2 个百分点。CloudQuant 实测口径，不是拍脑袋：低于它，调仓成本 > 风险改善。
REBALANCE_TOL = 0.02


class RebalanceInputError(ValueError):
    """容差判断的输入不合法（缺值 / 负数 / 非法容差）。"""


def _as_frac(value: float, name: str) -> float:
    """校验并归一到一个 [0,1] 的比例。超过 1 但 ≤100 视为百分数误传 → 报错不猜。"""
    if value is None:
        raise RebalanceInputError(f"{name} 缺失：容差判断不许拿未知量当 0")
    try:
        v = float(value)
    except (TypeError, ValueError) as exc:
        raise RebalanceInputError(f"{name} 不是数字：{value!r}（{exc}）") from exc
    if v < 0:
        raise RebalanceInputError(f"{name} 为负：{v}（敞口/目标不许是负数）")
    if v > 1.0:
        raise RebalanceInputError(
            f"{name}={v} 超出比例区间 [0,1]：这里收的是小数（0.30 = 30%），"
            f"传百分数会让容差判断整体失效")
    return v


def should_rebalance(current_exposure: float, target_exposure: float,
                     tol: float = REBALANCE_TOL) -> bool:
    """目标与现状差 ≥ tol 才动手；差 < tol 判定为噪声，不动。"""
    if tol is None or float(tol) <= 0:
        raise RebalanceInputError(f"tol 必须为正：{tol!r}（tol=0 等于关掉容差带）")
    cur = _as_frac(current_exposure, "current_exposure")
    tgt = _as_frac(target_exposure, "target_exposure")
    return abs(tgt - cur) >= float(tol) - 1e-12


def plan_delta(current_exposure: float, target_exposure: float,
               tol: float = REBALANCE_TOL) -> dict:
    """给调用方的可回读凭证：动不动、差多少、朝哪个方向。

    返回 dict 而不是 bool，因为「为什么今天没调仓」事后必须能回答；
    只返回 True/False 的话，日志里永远只有一个词。
    """
    cur = _as_frac(current_exposure, "current_exposure")
    tgt = _as_frac(target_exposure, "target_exposure")
    act = should_rebalance(cur, tgt, tol)
    return {"current": cur, "target": tgt, "gap": round(tgt - cur, 6),
            "abs_gap": round(abs(tgt - cur), 6), "tol": float(tol),
            "act": bool(act),
            "direction": ("加仓" if tgt > cur else ("减仓" if tgt < cur else "不变")),
            "reason": (f"差 {abs(tgt - cur):.2%} ≥ 容差 {float(tol):.2%} → 执行"
                       if act else
                       f"差 {abs(tgt - cur):.2%} < 容差 {float(tol):.2%} → 抖动，不执行")}
