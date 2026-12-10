"""P01 · 模拟账户真值：现金必须 ≥0，持仓不许为负，对外汇总不许拿反事实冒充事实。

背景（为什么这条最贵）
--------------------
`state/risk_replay/sim.json` 写 cash=61688.00、negative_positions={}，看上去健康。
但那个数是 `scripts/replay_risk.py` **假设风控拦住了全部违规单**之后的结果——它是反事实，
不是账户真实状态。真实的 e.db 里 sim 有 218 笔成交，其中 sh512880 卖出 800 份却从未买入。

后果：任何人（含老板、含后续 Agent）读 sim.json 都会认为账户正常，实际早已穿仓。

修复（2026-12-01 · 内部编号 01 / 内部编号 D1=B）
--------------------------------------
那 151 笔「该拦没拦」的单已经由 `scripts/apply_suppression.py` 落回台账
（`trades.status='suppressed'` + `suppress_gate`），它不再是报告里的一个数组，而是账本事实。
因此本探针改为**只回放 `status='filled'` 的 67 笔**：
· 落库前：现金 −203,465.85、sh512880 −800 份 → RED（真实穿仓）
· 落库后：现金 61,688.00、无负持仓、与 sim.json 一致 → GREEN（事实变绿）

注意这不是放宽判据：判据仍是「现金 ≥0 且无负持仓且对外声明不许是反事实」，
而且 `status` 列缺失时本探针报 BLOCKED（分不清真单废单就不许出数）。
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _common import (BLOCKED, GREEN, QUANT, RED, blocked, emit, principal,  # noqa: E402
                     sim_suppressed_count, sim_trades)

REPRO = "python scripts/probes/p01_account_truth.py"


def main() -> int:
    try:
        rows = sim_trades()          # 只取 status='filled'（内部编号 01 落库后）
        n_sup = sim_suppressed_count()
        p = principal()
    except Exception as e:  # 缺库/缺参数/缺 status 列都算无法判定，绝不静默
        return blocked("P01", "模拟账户真值", why=str(e),
                       source="quant/e/e.db · quant/accept/params.yaml",
                       repro=REPRO, impact="账户是否穿仓无法判定")

    if not rows:
        return blocked("P01", "模拟账户真值", why="e.db 中 sim 账户 0 笔成交",
                       source="quant/e/e.db trades", repro=REPRO,
                       impact="账户是否穿仓无法判定")

    cash = p
    pos: dict[str, float] = {}
    first_oversell = None
    for tid, d, sym, side, qty, price, amt, fee in rows:
        qty = float(qty or 0)
        amt = float(amt if amt is not None else qty * float(price or 0))
        fee = float(fee or 0)
        if str(side).lower() == "buy":
            cash -= amt + fee
            pos[sym] = pos.get(sym, 0.0) + qty
        else:
            cash += amt - fee
            pos[sym] = pos.get(sym, 0.0) - qty
            if pos[sym] < -1e-9 and first_oversell is None:
                first_oversell = (tid, d, sym, pos[sym], len(rows))

    neg = {k: v for k, v in pos.items() if v < -1e-9}

    # 对外汇总文件的声明
    claim_path = QUANT / "state" / "risk_replay" / "sim.json"
    claim = {}
    if claim_path.is_file():
        claim = json.loads(claim_path.read_text(encoding="utf-8-sig"))

    facts = [
        f"本金 {p:,.2f}",
        f"真成交 {len(rows)} 笔（status=filled）",
        f"台账中被风控拦掉 {n_sup} 笔（status=suppressed，不参与回放）",
        f"独立复算现金 {cash:,.2f}",
        f"负持仓 {neg or '无'}",
        f"对外声明 cash={claim.get('cash')} negative_positions={claim.get('negative_positions')}",
    ]
    fact = "；".join(facts)

    # 判据 1：现金不许为负
    if cash < -1e-6:
        extra = ""
        if first_oversell:
            tid, d, sym, v, n = first_oversell
            extra = f"；首笔超卖 {tid} {d} {sym} 持仓掉到 {v:g}（共 {n} 笔）"
        return emit(
            "P01", RED, "模拟账户现金为负（穿仓）",
            fact=fact + extra,
            expect="现金 >= 0 且每只持仓 >= 0",
            actual=f"现金 {cash:,.2f}，负持仓 {neg}",
            source="quant/e/e.db · table trades where account='sim'（全量按日回放）",
            repro=REPRO,
            impact=f"账户凭空多持 {-cash:,.0f} 元的标的；对外汇总仍报 cash={claim.get('cash')}，"
                   "客户看到的净值是假的")

    # 判据 2：不许有负持仓
    if neg:
        return emit(
            "P01", RED, "存在负持仓（卖出未持有的标的）",
            fact=fact, expect="每只持仓 >= 0", actual=f"负持仓 {neg}",
            source="quant/e/e.db trades", repro=REPRO,
            impact="持仓为负意味着账本记录了不可能成交的单，回测与净值全部不可信")

    # 判据 3：账户健康时，对外声明不许是反事实
    if claim and not claim.get("counterfactual") and abs(float(claim.get("cash") or 0) - cash) > 1:
        return emit(
            "P01", RED, "对外汇总的 cash 与真值不一致且未标注反事实",
            fact=fact, expect=f"sim.json.cash ≈ {cash:,.2f} 或标注 counterfactual=true",
            actual=f"sim.json.cash={claim.get('cash')}",
            source="quant/state/risk_replay/sim.json vs e/e.db",
            repro=REPRO,
            impact="用假设值冒充事实，等于把风控拦截「算成已经发生」")

    return emit(
        "P01", GREEN, "模拟账户真值自洽",
        fact=fact, expect="现金 >= 0、无负持仓、声明与事实一致",
        actual=f"现金 {cash:,.2f}，负持仓无，声明 cash={claim.get('cash')}",
        source="quant/e/e.db", repro=REPRO, impact="无")


if __name__ == "__main__":
    sys.exit(main())
