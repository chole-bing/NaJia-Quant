# -*- coding: utf-8 -*-
"""M2 验收载体：用 e/e.db 的历史成交流水重放组合限额与持仓风控（R18-01 / R20-04）。

只读 e/e.db（duckdb read_only=True），绝不写入；不改 data/etf_daily*.parquet。

用法：
    .venv/Scripts/python.exe scripts/replay_risk.py --account sim
        重放 sim 账户 218 笔成交，套 max_total_pos / max_industry_pos /
        cash_after>=0 / qty_sell<=position 四道检查。
        stdout 打印 cash / exposure / negative_positions，并写 state/risk_replay/sim.json。

    .venv/Scripts/python.exe scripts/replay_risk.py --account sim --inject-overrun
        注入 3 类越界（超总仓 / 超行业 / 超卖），三类都必须被 suppressed 且原因非空。
        全部拦住 → exit 0；漏任何一类 → exit 1 并点名。

    --dry-run  只打印，不落盘。
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import duckdb

QUANT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(QUANT))

from d.gate.limits import check_intent, fee_for, industry_of, load_limits  # noqa: E402

DB = QUANT / "e" / "e.db"
OUT_DIR = QUANT / "state" / "risk_replay"


def _principal() -> float:
    """本金取 M1 唯一真源（不写死 100000）。"""
    import yaml
    doc = yaml.safe_load((QUANT / "accept" / "params.yaml").read_text(encoding="utf-8"))
    for row in doc.get("params") or []:
        if row.get("path") == "chain.total_asset":
            return float(row["value"])
    raise RuntimeError("accept/params.yaml 缺少 chain.total_asset")


def _load_trades(account: str) -> list[tuple]:
    if not DB.is_file():
        raise FileNotFoundError(f"找不到 {DB}")
    con = duckdb.connect(str(DB), read_only=True)   # 硬约束：只读
    try:
        # trade_id 必须带出来：风控结论要能落回具体那一行（v2.8.18 · R34-01）
        # 不带 id 时，重放只能报「有 151 笔被拦」，落库时却找不到是哪 151 行。
        #
        # 必须先去掉重复流水再判风控（2026-12-01 修正）：同一笔交易会有多个来源各记一条
        # （`dedup_status='shadowed'`），只有 `kept` 那条是成交。不去重就重放，会出现
        # 「kept 那条因超行业被拦、shadowed 那条反而放行」的自相矛盾 —— 实测未去重时
        # 放行 67 笔、去重后放行 69 笔，现金差 10 元，两边都能自圆其说，这叫两套口径。
        return con.execute(
            "select trade_id, trade_date, symbol, side, qty, price, amount, fee "
            "from trades where account = ? and dedup_status = 'kept' "
            "order by trade_date, trade_id",
            [account],
        ).fetchall()
    finally:
        con.close()


def _valuation(positions: dict[str, float], last: dict[str, float]) -> float:
    return sum(max(float(v), 0.0) * float(last.get(s, 0.0)) for s, v in positions.items())


def replay(account: str = "sim") -> dict:
    limits = load_limits()
    principal = _principal()
    rows = _load_trades(account)
    cash = principal
    positions: dict[str, float] = {}
    last: dict[str, float] = {}
    suppressed: list[dict] = []
    executed = 0

    for trade_id, trade_date, symbol, side, qty, price, amount, fee in rows:
        sup = check_intent(
            side=side, symbol=symbol, qty=qty, price=price, fee=fee,
            cash=cash, positions=positions, last_prices=last, limits=limits,
        )
        if sup is not None:
            sup["trade_id"] = str(trade_id)
            sup["trade_date"] = str(trade_date)
            suppressed.append(sup)
            continue
        side = str(side).lower()
        qty = float(qty)
        amount = float(amount)
        fee = float(fee)
        if side == "sell":
            cash += amount - fee
            positions[symbol] = positions.get(symbol, 0.0) - qty
        else:
            cash -= amount + fee
            positions[symbol] = positions.get(symbol, 0.0) + qty
        last[symbol] = float(price)
        executed += 1

    mv = _valuation(positions, last)
    equity = cash + mv
    negative = {s: v for s, v in positions.items() if v < -1e-9}

    by_gate: dict[str, int] = {}
    for s in suppressed:
        by_gate[s["gate"]] = by_gate.get(s["gate"], 0) + 1

    return {
        "account": account,
        "source": "e/e.db (read_only)",
        "trades_total": len(rows),
        "executed": executed,
        "suppressed_total": len(suppressed),
        "suppressed_by_gate": by_gate,
        "principal": principal,
        "cash": round(cash, 2),
        "market_value": round(mv, 2),
        "equity": round(equity, 2),
        "exposure": round(mv / equity, 6) if equity > 0 else None,
        "exposure_by_principal": round(mv / principal, 6),
        "negative_positions": negative,
        "limits": limits,
        "suppressed": suppressed,
    }


def inject_overrun() -> dict:
    """构造 3 类越界，走同一个 check_intent。三类都拦才退出 0。"""
    limits = load_limits()
    cases = []

    # 1) 超总仓：已满仓（市值 = 权益），再买 → 总权重 1.001 > 1.0
    cases.append(check_intent(
        side="buy", symbol="sh510300", qty=100, price=1.0, fee=fee_for(100.0),
        cash=0.0, positions={"sh510300": 100000.0}, last_prices={"sh510300": 1.0},
        limits=limits))
    # 2) 超行业：权益 10 万，股票类已 39%，再买 2% → 41% > 40%
    cases.append(check_intent(
        side="buy", symbol="sh510050", qty=2000, price=1.0, fee=fee_for(2000.0),
        cash=61000.0, positions={"sh510300": 39000.0}, last_prices={"sh510300": 1.0},
        limits=limits))
    # 3) 超卖：持仓 0，卖 800 份（历史 sh512880 裸卖）
    cases.append(check_intent(
        side="sell", symbol="sh512880", qty=800, price=0.979, fee=fee_for(800 * 0.979),
        cash=100000.0, positions={}, last_prices={}, limits=limits))

    expected = ["max_total_pos", "max_industry_pos", "oversell"]
    got, missing, empty = [], [], []
    for name, sup in zip(expected, cases):
        if sup is None:
            missing.append(name)
            continue
        got.append(sup["gate"])
        if not all(sup.get(k) not in (None, "") for k in ("gate", "expected", "actual", "symbol", "side", "qty")):
            empty.append(name)

    return {
        "injected": len(cases),
        "expected_gates": expected,
        "observed_gates": got,
        "all_suppressed": not missing and not empty and got == expected,
        "missing": missing,
        "empty_reason": empty,
        "details": cases,
    }


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="M2 组合限额与持仓风控重放器（只读 e/e.db）")
    ap.add_argument("--account", default="sim", help="账户名（默认 sim）")
    ap.add_argument("--inject-overrun", action="store_true", help="注入 3 类越界并断言全部被拦")
    ap.add_argument("--dry-run", action="store_true", help="只打印，不写 state/risk_replay/")
    a = ap.parse_args(argv)

    if a.inject_overrun:
        res = inject_overrun()
        print(json.dumps(res, ensure_ascii=False, indent=2))
        if res["all_suppressed"]:
            print(f"[OK] 3 类越界全部 suppressed：{res['observed_gates']}；reason 字段均非空")
            return 0
        print(f"[FAIL] 漏拦：missing={res['missing']} empty_reason={res['empty_reason']} "
              f"observed={res['observed_gates']}")
        return 1

    res = replay(a.account)
    print(f"account={res['account']} trades={res['trades_total']} executed={res['executed']} "
          f"suppressed={res['suppressed_total']} {res['suppressed_by_gate']}")
    print(f"cash={res['cash']} exposure={res['exposure']} "
          f"exposure_by_principal={res['exposure_by_principal']} "
          f"negative_positions={res['negative_positions']}")
    ok = res["cash"] >= 0 and res["exposure"] is not None and res["exposure"] <= 1.0 \
        and not res["negative_positions"]
    if not a.dry_run:
        OUT_DIR.mkdir(parents=True, exist_ok=True)
        path = OUT_DIR / f"{a.account}.json"
        path.write_text(json.dumps(res, ensure_ascii=False, indent=2), encoding="utf-8")
        print(f"写盘：{path}")
    print(f"[{'OK' if ok else 'FAIL'}] cash>=0={res['cash'] >= 0} "
          f"exposure<=1.0={res['exposure'] is not None and res['exposure'] <= 1.0} "
          f"negative_positions=[]={not res['negative_positions']}")
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
