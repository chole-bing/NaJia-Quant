# -*- coding: utf-8 -*-
"""成交入库幂等守卫（P48 根因的一半；内部编号 交付模块，**尚未接线**）。

问题（e/e.db 实测，2026-12-10）
------------------------------
`live` 账户有两组同键成交各写了两行（sh510300 200@4.126、sh510500 300@6.665），
两行时间戳相差 1 秒；`sh512880` 更严重：同一笔 sell 800 一行 `filled`、一行
`suppressed(oversell)`，而该标的**所有 buy 都是 skip**，于是持仓变成 -800。

三条独立的病：
  1. 去重键缺失/失效 —— `trades.deal_no` 为 NULL 时无法标识「同一笔」；
  2. 重复 ingest 无守卫 —— 同一 (account, trade_date, symbol, side, qty, price) 可以进多行；
  3. 库存无前置校验 —— 卖出不受持仓约束，`oversell` 只是**事后标注**，成交已经落账。

本模块只解决 1 与 2（纯函数、可测）；3 需要动成交主链路，另立账。
接口设计成「给定已有行 + 待入库行 → 返回该留哪些」，故与存储实现解耦，好接线也好测。

⚠ 元规则 45：模块存在 ≠ 已接线。本模块当前**没有**任何调用方，
   `内部编号 TRADE-DEDUP-GUARD` 因此记 doing，不计闭环。
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Iterable, Sequence

KEY_FIELDS = ("account", "trade_date", "symbol", "side", "qty", "price")
SUPPRESSED = "suppressed"


class TradeIdentityError(Exception):
    """成交身份不合格（filled 却没有 deal_no）。"""


@dataclass
class DedupReport:
    keep: list[dict]
    dropped: list[dict]
    reasons: list[str]

    @property
    def ok(self) -> bool:
        return not self.dropped


def _qty(v: Any) -> float:
    try:
        return round(float(v), 6)
    except (TypeError, ValueError):
        return 0.0


def _px(v: Any) -> float:
    try:
        return round(float(v), 6)
    except (TypeError, ValueError):
        return 0.0


def identity_key(row: dict) -> tuple:
    """成交的业务身份键。数值做归一化，避免 200 与 200.0 被当成两笔。"""
    return (str(row.get("account") or "").strip(),
            str(row.get("trade_date") or "").strip(),
            str(row.get("symbol") or "").strip(),
            str(row.get("side") or "").strip(),
            _qty(row.get("qty")),
            _px(row.get("price")))


def require_deal_no(rows: Iterable[dict]) -> None:
    """已成交的必须有成交编号；空编号无法对账、无法去重，直接拒绝（不许静默降级）。"""
    bad = [r for r in rows
           if str(r.get("status") or "") == "filled"
           and not str(r.get("deal_no") or "").strip()]
    if bad:
        raise TradeIdentityError(
            f"{len(bad)} 条 filled 成交缺 deal_no，拒绝入库："
            + "；".join(f"{r.get('trade_date')}/{r.get('symbol')}/{r.get('side')}"
                        f"/{_qty(r.get('qty'))}" for r in bad[:5]))


def dedup_new_trades(existing: Sequence[dict], incoming: Sequence[dict], *,
                     allow_suppressed_coexist: bool = True) -> DedupReport:
    """把 `incoming` 里「已经在 existing 里」或「自己内部重复」的行剔掉。

    `allow_suppressed_coexist=True`（默认）时，`suppressed` 行与 `filled` 行**可以同键共存**——
    那是「同一笔被拦下」的正常痕迹，删掉就等于抹掉风控证据。
    该参数置 False 时同键一律只留一条，用于证明判据有区分力（控制组 C5）。
    """
    seen: dict[tuple, dict] = {}
    if allow_suppressed_coexist:
        for r in existing:
            if str(r.get("status") or "") != SUPPRESSED:
                seen[identity_key(r)] = r
    else:
        for r in existing:
            seen[identity_key(r)] = r

    keep, dropped, reasons = [], [], []
    for r in incoming:
        k = identity_key(r)
        sup = str(r.get("status") or "") == SUPPRESSED
        if k in seen:
            prev = seen[k]
            # suppressed 与 filled 同键：允许并存（拦下痕迹），但同状态的第二条仍算重复
            if allow_suppressed_coexist and sup != (str(prev.get("status") or "") == SUPPRESSED):
                keep.append(r)
                reasons.append(f"同键异状态并存（保留风控痕迹）：{k[2]}/{k[3]}")
                continue
            dropped.append(r)
            reasons.append(f"同键重复：{k[2]}/{k[3]}/{k[4]:g}@{k[5]:g}"
                           f"（已在库 {prev.get('status')}，本条 {r.get('status')}）")
            continue
        seen[k] = r
        keep.append(r)
    return DedupReport(keep=keep, dropped=dropped, reasons=reasons)


# ------------------------------------------------- 内部编号：接线守卫（只读检测，不改账本）
def guard_physics(existing: Sequence[dict], incoming: Sequence[dict], *,
                  account: str | None = None) -> dict:
    """成交物理守卫：**只读检测**，把三类病变成可观测的机读报告。

    为什么只读（内部编号 裁定）：
      * `require_deal_no` 会误杀 OCR/csv 软通道的合法无单号成交（那些通道当前
        **没有** order_id/deal_no 来源，是约定允许的，见 order_contract.内部编号 02）；
      * 直接改 e.db 成交真值属 L3 人工裁决区，无人值守不得擅改；
      * 元规则 47「模块存在 ≠ 已接线」的真修是**给它一个调用方**，而不是把它
        变成会误伤正常流程的硬拦。故本函数只检测 + 落盘，hard_block 留给人工确认。

    检测三项（与 P48 探针同口径）：
      1. 负持仓：按 account 汇总 (buy - sell)，报告 < 0 的标的；
      2. 缺 deal_no：filled 且 deal_no 为空的行；
      3. 重复 ingest：同键非 suppressed 且多于一条（库内 + 批内）。

    返回 dict：`ok`（三项全清）、`negative`、`null_deal_no`、`duplicates`、`stats`。
    """
    def _acct(r: dict) -> str:
        return str(r.get("account") or account or "")

    rows = [dict(r) for r in existing] + [dict(r) for r in incoming]
    if account:
        rows = [r for r in rows if _acct(r) == account]

    # 1. 负持仓（只算真成交：filled 或 dedup_status=kept，排除 suppressed / shadowed）
    net: dict[str, float] = {}
    for r in rows:
        st = str(r.get("status") or "")
        ds = str(r.get("dedup_status") or "")
        if st == SUPPRESSED or ds == "shadowed":
            continue
        sym = str(r.get("symbol") or "")
        q = _qty(r.get("qty"))
        net[sym] = net.get(sym, 0.0) + (q if str(r.get("side") or "") == "buy" else -q)
    negative = [f"{s}={v:+.0f}" for s, v in sorted(net.items()) if v < -1e-6]

    # 2. 缺 deal_no
    nulls = [f"{r.get('trade_date')}/{r.get('symbol')}/{r.get('side')}"
             for r in rows
             if str(r.get("status") or "") == "filled"
             and not str(r.get("deal_no") or "").strip()]

    # 3. 重复 ingest（同键非 suppressed，跨库 + 批内）
    seen: dict[tuple, int] = {}
    dups: list[str] = []
    for r in rows:
        if str(r.get("status") or "") == SUPPRESSED:
            continue
        k = identity_key(r)
        seen[k] = seen.get(k, 0) + 1
        if seen[k] == 2:
            dups.append(f"{k[0]}/{k[1]}/{k[2]}/{k[3]}/{k[4]:g}@{k[5]:g}×2")

    return {
        "ok": not (negative or nulls or dups),
        "negative": negative,
        "null_deal_no": nulls,
        "duplicates": dups,
        "stats": {"rows": len(rows), "symbols": len(net)},
    }
