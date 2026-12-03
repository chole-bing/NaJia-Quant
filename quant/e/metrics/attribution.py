# -*- coding: utf-8 -*-
"""归因：按策略 / 因子 / 标的三个维度拆解盈亏（P-E §三）。

口径：
  * 只对**已平仓**交易归因（未平仓的浮盈亏属于估值噪声，不进归因表）；
  * 因子维度按交易上标注的 `factor_ids` **等权分摊**（D 只给「哪些因子起了作用」，
    不给每因子权重；等权是唯一无偏的可复算口径，擅自定义权重等于编数据）；
  * 没有因子标注的交易进 `UNATTRIBUTED` 桶，并在返回里给出覆盖率——覆盖率低时
    因子归因不可用，必须让人看得见，不许静默用 0 填。
"""
from __future__ import annotations

from collections import defaultdict

from e.config import CFG
from e.metrics.perf import _driving, _guard, closed_trades


def _rows(bucket: dict) -> list[dict]:
    out = []
    for k, v in bucket.items():
        n = v["n"]
        out.append({
            "key": k, "n": n, "pnl": round(v["pnl"], 2),
            "avg_pnl": round(v["pnl"] / n, 2) if n else 0.0,
            "win_rate": round(v["win"] / n, 4) if n else 0.0,
        })
    return sorted(out, key=lambda r: -abs(r["pnl"]))


def _accumulate(closed: list[dict], keyfn) -> dict:
    acc: dict = defaultdict(lambda: {"pnl": 0.0, "n": 0, "win": 0})
    for c in closed:
        for k in keyfn(c):
            acc[k]["pnl"] += c["pnl"]
            acc[k]["n"] += 1
            acc[k]["win"] += 1 if c["pnl"] > 0 else 0
    return dict(acc)


def _factors(c: dict) -> list[str]:
    raw = c.get("factor_ids") or ""
    ids = [x.strip() for x in str(raw).replace(";", ",").replace("|", ",").split(",") if x.strip()]
    return ids or ["UNATTRIBUTED"]


def attribute(trades: list[dict], account: str, include_audit: bool = False) -> dict:
    trades = _guard(trades, account)
    trades = _driving(trades, include_audit=include_audit)
    closed = closed_trades(trades)
    for c in closed:
        # factor_ids 由成交记录带下来（store 字段名一致）
        pass
    by_strategy = _accumulate(closed, lambda c: [c["strategy_id"]])
    by_symbol = _accumulate(closed, lambda c: [c["symbol"]])
    # 因子：等权分摊，逐个因子记 1/n 的笔数与 pnl
    fac: dict = defaultdict(lambda: {"pnl": 0.0, "n": 0, "win": 0})
    total = 0
    covered = 0
    for c in closed:
        ids = _factors(c)
        total += 1
        if ids != ["UNATTRIBUTED"]:
            covered += 1
        w = 1.0 / len(ids)
        for fid in ids:
            fac[fid]["pnl"] += c["pnl"] * w
            fac[fid]["n"] += 1
            fac[fid]["win"] += 1 if c["pnl"] > 0 else 0
    return {
        "account": account,
        "by_strategy": _rows(by_strategy),
        "by_symbol": _rows(by_symbol),
        "by_factor": _rows(dict(fac)),
        "factor_coverage": round(covered / total, 4) if total else 0.0,
        "closed_trades": len(closed),
        "note": "因子维度为等权分摊；UNATTRIBUTED = D 未给因子标注",
    }


def summary_line(attr: dict, top: int = 3) -> str:
    if not attr["by_strategy"]:
        return "归因：无已平仓交易（今日只有未平仓持仓）"
    parts = [f"{r['key']} {r['pnl']:+.2f}元/{r['n']}笔"
             for r in attr["by_strategy"][:top]]
    cov = attr["factor_coverage"]
    return ("策略归因：" + "、".join(parts) +
            f"；因子标注覆盖率 {cov:.0%}" + ("" if cov > 0 else "（因子归因不可用）"))
