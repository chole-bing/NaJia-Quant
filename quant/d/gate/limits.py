# -*- coding: utf-8 -*-
"""M2 · 组合限额与持仓风控（R18-01 / R20-01~04）。

四道拦截，全部在「指令进撮合之前」：
  1. max_total_pos      持仓市值 / 账户权益 > 上限 → 拒单（默认 1.0，不许加杠杆）
  2. max_industry_pos   **全部持仓**市值之和 / 账户权益 > 上限 → 拒单（默认 0.40）
  3. cash_after = cash - qty*price - fee < 0 → 拒单
  4. qty_sell > position[symbol] → 拒单

⚠ 口径变更（DR23-01 = B，2026-11-26）：`max_industry_pos` 原本只累加「与当前
symbol 同 category 桶」的持仓，导致不同桶可各自顶到 40%（实测股票类可到 78%）。
现改为**全局累计口径**：**所有持仓不分桶合计**权重 ≤ `max_industry_pos`。
**这是「总敞口门」，不是「行业分散门」**——本模块仍用 category 作行业代理，
但只用于「查不到标的即拒单」的保守分支（industry_unknown），不再按桶分别限额。
真正的行业分散（按 index_name 细分）尚未实现，M2 的行业分散能力按整改单如实
标注为 partial。

参数唯一来源：accept/params.yaml（M1 唯一真源，由 d/config.yaml 机械生成）。
本模块不写死任何限额数值；读不到就抛错，不兜底。

拒单统一写成 suppressed 结构（M2 做什么 4）：
    {"gate": "max_total_pos", "expected": 1.0, "actual": 1.021,
     "symbol": "sh510300", "side": "buy", "qty": 100}
行业口径：data/etf_list.parquet 的 category 字段（股票/债券/商品/可转债/其他），
即 R20-01 方案 A 的代理口径；标的查不到时记 industry_unknown 并拒单（方案 C 的
保守分支，绝不静默放行）。**DR23-01 = B（2026-11-26）起，限额按全局累计口径判定
（所有持仓合计 ≤ max_industry_pos），不再是按 category 分桶各限 40%。**
该口径的裁定与执行记录见 state/loop/result_23.json（decision R23-01）与
_AGENT-LOOP/04-回馈与整改单-20261126.md §整改 1。
"""
from __future__ import annotations

from functools import lru_cache
from pathlib import Path

import pandas as pd
import yaml

QUANT = Path(__file__).resolve().parents[2]
PARAMS = QUANT / "accept" / "params.yaml"
ETF_LIST = QUANT / "data" / "etf_list.parquet"

# v2.8.31 / HR-117（老板 2026-12-04）：单票硬顶 40% 升级为 M2 第三道门，
# 与总敞口门、禁杠杆门同源同审——缺一道都算配置残缺，直接抛错。
LIMIT_KEYS = ("chain.max_total_pos", "chain.max_industry_pos", "chain.max_symbol_pos")
EPS = 1e-9


class LimitConfigError(RuntimeError):
    pass


def load_limits(path: str | Path | None = None) -> dict:
    """从 accept/params.yaml 读三道组合限额（禁杠杆/总敞口/单票硬顶）。
    缺项/类型错 → 抛错，绝不回落到常量。"""
    p = Path(path) if path else PARAMS
    if not p.is_file():
        raise LimitConfigError(f"唯一真源不存在：{p}")
    doc = yaml.safe_load(p.read_text(encoding="utf-8")) or {}
    idx = {row.get("path"): row.get("value") for row in (doc.get("params") or [])}
    out = {}
    for key in LIMIT_KEYS:
        if key not in idx:
            raise LimitConfigError(f"{p} 缺少参数 {key}（M2 三道门必须从真源读数）")
        try:
            out[key.split(".", 1)[1]] = float(idx[key])
        except (TypeError, ValueError) as e:
            raise LimitConfigError(f"{key} 的值不是数值：{idx[key]!r}") from e
    return out


@lru_cache(maxsize=1)
def _industry_map() -> dict[str, str]:
    if not ETF_LIST.is_file():
        return {}
    df = pd.read_parquet(ETF_LIST, columns=["code", "category"])
    return {str(c): str(k or "unknown") for c, k in zip(df["code"], df["category"])}


def industry_of(symbol: str) -> str:
    """行业代理：etf_list.category；查不到返回 unknown（调用方必须拒单并留痕）。"""
    return _industry_map().get(str(symbol), "unknown")


def suppressed(gate: str, expected, actual, symbol: str, side: str, qty) -> dict:
    """M2 做什么 4 的统一拒单结构，不允许静默丢弃。"""
    return {
        "gate": gate,
        "expected": expected,
        "actual": actual,
        "symbol": str(symbol),
        "side": str(side),
        "qty": qty,
    }


def cap_weight(w: float, *, industry: str, total_used: float,
               industry_used: float, limits: dict) -> tuple[float, dict | None]:
    """第 7 步分配环节：给出这笔目标权重能占多少。越界返回 (0.0, suppressed)。

    完全拒单（不部分成交），与 replay 的拒单口径保持一致。

    DR23-01 = B：`industry_used` 的语义已改为「**全部已用权重**」（不再只是同桶），
    因此这道门是总敞口门。调用方传 `industry_used=total_used` 即可与本模块口径一致；
    若仍传同桶权重，本函数会按传入值判定（向后兼容），但**门名与语义已固定为总敞口**。
    """
    if w <= 0:
        return 0.0, None
    max_total = float(limits["max_total_pos"])
    max_ind = float(limits["max_industry_pos"])
    if total_used + w > max_total + EPS:
        return 0.0, suppressed("max_total_pos", max_total, round(total_used + w, 6),
                               "", "buy", None)
    if industry == "unknown":
        return 0.0, suppressed("industry_unknown", "known", "unknown", "", "buy", None)
    if industry_used + w > max_ind + EPS:
        return 0.0, suppressed("max_industry_pos", max_ind, round(industry_used + w, 6),
                               "", "buy", None)
    return w, None


# ─────────────────────────────────────────────────────────────────────────────
# HR-103（2026-12-02）· 比例削减路径
#
# 上面 cap_weight 是**整笔拒单**（离散）。离散的后果实测：目标从 40% 降到 36%，
# 因为单票上限 0.20、只有 2 个持仓名额，第二笔被整笔拒掉 → 敞口直接掉到 20%，
# 「减 10%」变成「减 50%」。所以任何连续系数传到执行层都会变成跳变。
#
# 下面这条路径按 QuantConnect Lean `MaximumDrawdownPercentPortfolio` 的口径：
# **触发后按剩余额度比例削减本笔权重**，权重削减到 0 才算拒单。
#
# 两条路径的优先级与互斥（写死，有单测断言）：
#   1. max_total_pos         硬顶（不加杠杆）→ 永远整笔拒，两条路径都一样，不许削减
#   2. industry == unknown   无法判行业      → 永远整笔拒（保守分支，不许削减放行）
#   3. 总敞口门              → reject 路径整笔拒 / trim 路径按剩余 room 削减
# 互斥：一次调用只能走一条；trim 路径的 `target_exposure` 为 None 时**退化为** reject
# 路径（同一个函数、同一组判据），不存在「两条都生效」的第三种状态。
# ─────────────────────────────────────────────────────────────────────────────

TRIM_KIND = "trim"
REJECT_KIND = "reject"


def exposure_room(target_exposure: float, total_used: float) -> float:
    """目标敞口还剩下多少可以给下一笔。room < 0 视为 0（不反向腾挪已有仓位）。"""
    return max(float(target_exposure) - float(total_used), 0.0)


def cap_weight_proportional(w: float, *, industry: str, total_used: float,
                            industry_used: float, limits: dict,
                            target_exposure: float | None = None
                            ) -> tuple[float, dict | None]:
    """比例削减版 cap_weight：总敞口门按剩余额度削减，而不是整笔拒。

    返回值 (granted, note)：
      note is None                      → 完全放行，granted == w
      note["kind"] == "trim"            → 部分削减，granted ∈ (0, w)
      note["kind"] == "reject"          → 整笔拒，granted == 0.0

    与 cap_weight 的唯一语义差别在第 3 道门；前两道门（杠杆硬顶 / 行业未知）
    仍然整笔拒 —— 那两道是合规底线，不是风险调节，削一半仓位不能让未知行业的
    标的变得可知。
    """
    if w <= 0:
        return 0.0, None
    max_total = float(limits["max_total_pos"])
    max_ind = float(limits["max_industry_pos"])
    target = max_ind if target_exposure is None else float(target_exposure)

    # 第 1 道：杠杆硬顶。两条路径都整笔拒。
    if total_used + w > max_total + EPS:
        note = suppressed("max_total_pos", max_total, round(total_used + w, 6), "", "buy", None)
        note["kind"] = REJECT_KIND
        return 0.0, note

    # 第 2 道：行业未知。两条路径都整笔拒。
    if industry == "unknown":
        note = suppressed("industry_unknown", "known", "unknown", "", "buy", None)
        note["kind"] = REJECT_KIND
        return 0.0, note

    # 第 3 道：总敞口门。reject 路径（target_exposure=None 且未超限）与原实现完全一致。
    if total_used + w <= target + EPS:
        return w, None

    room = exposure_room(target, total_used)
    if target_exposure is None:
        # 退化为原整笔拒单口径 —— 这就是「互斥」的实现：不传目标就没有削减。
        note = suppressed("max_industry_pos", max_ind, round(total_used + w, 6), "", "buy", None)
        note["kind"] = REJECT_KIND
        return 0.0, note

    if room <= EPS:
        note = suppressed("max_industry_pos", target, round(total_used + w, 6), "", "buy", None)
        note["kind"] = REJECT_KIND
        note["room"] = 0.0
        return 0.0, note

    note = suppressed("max_industry_pos", target, round(total_used + w, 6), "", "buy", None)
    note["kind"] = TRIM_KIND
    note["requested"] = round(w, 6)
    note["granted"] = round(room, 6)
    note["room"] = round(room, 6)
    return room, note


def fee_for(amount: float, rate: float = 0.0003, minimum: float = 5.0) -> float:
    return max(float(amount) * float(rate), float(minimum))


def check_intent(*, side: str, symbol: str, qty: float, price: float, fee: float,
                 cash: float, positions: dict, last_prices: dict,
                 limits: dict, industry: str | None = None) -> dict | None:
    """重放/撮合前的四道检查。返回 None = 放行，否则返回 suppressed 结构。

    权重一律用「持仓市值 / 账户权益（cash + 多头市值）」，与 M2 的敞口口径一致。
    """
    side = str(side).lower()
    qty = float(qty)
    price = float(price)
    pos = float(positions.get(symbol, 0.0))

    if side == "sell":
        if qty > pos + EPS:
            return suppressed("oversell", round(pos, 6), round(qty, 6), symbol, side, qty)
        return None
    if side != "buy":
        return suppressed("unknown_side", "buy|sell", side, symbol, side, qty)

    add = qty * price
    mv = sum(max(float(v), 0.0) * float(last_prices.get(s, price)) for s, v in positions.items())
    equity = float(cash) + mv
    if equity <= 0:
        return suppressed("cash_negative", "equity>0", round(equity, 2), symbol, side, qty)

    total_after = (mv + add) / equity
    if total_after > float(limits["max_total_pos"]) + EPS:
        return suppressed("max_total_pos", float(limits["max_total_pos"]),
                          round(total_after, 6), symbol, side, qty)

    ind = industry if industry is not None else industry_of(symbol)
    if ind == "unknown":
        return suppressed("industry_unknown", "known", "unknown", symbol, side, qty)
    # DR23-01 = B：全局累计口径 —— 所有持仓（不分桶）合计市值进这道门。
    # 这是总敞口门，不是行业分散门；`ind` 仅用于上面的 unknown 保守分支。
    ind_mv = mv
    ind_after = (ind_mv + add) / equity
    if ind_after > float(limits["max_industry_pos"]) + EPS:
        return suppressed("max_industry_pos", float(limits["max_industry_pos"]),
                          round(ind_after, 6), symbol, side, qty)

    cash_after = float(cash) - add - float(fee)
    if cash_after < 0:
        return suppressed("cash_negative", 0.0, round(cash_after, 2), symbol, side, qty)
    return None
