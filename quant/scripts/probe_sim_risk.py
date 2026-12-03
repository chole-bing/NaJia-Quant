# -*- coding: utf-8 -*-
r"""M2 生产撮合风控探针（R18-01 / R20-02·03）。

和 scripts/replay_risk.py 的分工：
  * replay_risk.py —— 用 e/e.db 历史流水**重放**，证明「如果当时有门会拦住哪些单」；
  * 本脚本       —— 直接调**生产撮合函数** `e.ingest.paper.simulate(...)`，注入显式账户
    状态（cash / positions / last_prices），证明生产路径**真的**跑四道检查。

上一轮的缺口就在这里：limits.py 与 replay 全绿，但生产 simulate() 只判涨跌停/停牌，
既不维护现金也不维护持仓 —— 同一套代码接实盘照旧透支、照旧裸卖空。

用法（在 quant/ 下）：
    .venv/Scripts/python.exe scripts/probe_sim_risk.py                  # 全量 5 例 + 控制组 + 守卫
    .venv/Scripts/python.exe scripts/probe_sim_risk.py --case oversell  # 单例
    .venv/Scripts/python.exe scripts/probe_sim_risk.py --case sell_after_buy
    .venv/Scripts/python.exe scripts/probe_sim_risk.py --control-off    # 关闸：3 类越界必须全成交

判定口径（缺一条即 exit 1）：
  1. 开门：overrun_total / overrun_industry / cash_short / oversell 全部
     `fill_status=suppressed_<gate>`，且 risk_gate / risk_expected / risk_actual 非空；
  2. 不误杀：normal_buy 与 sell_after_buy（同批次先买 1000 再卖 800）必须真成交；
  3. 关闸：把 `e.ingest.paper` 模块级 `check_intent` 换成恒放行桩后，3 类越界必须全部成交
     （只拦不放 = 探针恒绿，判不通过）；
  4. 旁路守卫：生产调用点（e/run_daily.py、e/ingest/paper.py）的 AST 里不得有
     `enforce_risk=False` 之类的关闭参数。
"""
from __future__ import annotations

import argparse
import ast
import copy
import json
import sys
from pathlib import Path

QUANT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(QUANT))

from d.gate.limits import check_intent as limits_check_intent, fee_for  # noqa: E402
from e.ingest import paper  # noqa: E402
from e.ingest.account_state import principal  # noqa: E402

# 定价全部由订单的 next_open 给出，禁用行情源 → 探针不依赖 TDX/parquet
BOOK = paper.PriceBook(use_tdx=False, use_parquet=False)
DATE = "2026-11-25"
REASON = "probe_sim_risk"
OVERRUN = ("overrun_total", "overrun_industry", "oversell")


def _order(symbol: str, side: str, qty: float, next_open: float,
           trade_date: str = DATE) -> dict:
    return {
        "account": "sim", "source_channel": "paper", "trade_date": trade_date,
        "strategy_id": "RISK-PROBE", "symbol": symbol, "symbol_name": "",
        "side": side, "side_inferred": False, "qty": qty, "amount": 0.0,
        "decision": "place", "reason": REASON,
        "next_open": next_open, "price_hint": None,
        "s0": 0.3, "s_final": 0.7, "top_layer": "L0", "events": "",
        "f_factors": "", "limit_state": "",
    }


def _state(cash: float, positions: dict | None = None,
           last_prices: dict | None = None) -> dict:
    return {"cash": cash, "positions": dict(positions or {}),
            "last_prices": dict(last_prices or {})}


def build_cases() -> dict[str, dict]:
    """本金取 accept/params.yaml 的 chain.total_asset，用例现金/持仓都由它按比例推出。

    用例 cash_short 的 gate 允许三种取值，原因是一个可证明的数学关系（**不是放水**）：
    在 max_total_pos = 1.0（不许加杠杆）、权益 = 现金 + 多头市值时，
        「现金不够」即 add + fee > cash  ⇒  add > cash ⇒ 权重 = (mv+add)/(cash+mv) > 1
    现金不足必然同时越组合门，`check_intent` 先判总仓/行业 → 生产标签是组合门。
    现金门是「组合上限被放宽 / 允许杠杆」时的第二道防线，其分支由 cash_branch_probe()
    单独验证（测试用 limits dict，不改 accept/params.yaml、不改 d/gate/limits.py）。
    """
    p = principal()
    px0, qty0 = 0.999, 1000.0        # next_open 0.999 + 1 tick → 成交价 1.000
    cash_short = qty0 * (px0 + 0.001) + fee_for(qty0 * (px0 + 0.001)) - 1.0
    return {
        "overrun_total": {
            "orders": [_order("sh510050", "buy", 1000.0, 1.0)],
            "state": _state(0.0, {"sh510300": p}, {"sh510300": 1.0}),
            "expect_fills": 0, "expect_gate": ("max_total_pos",)},
        "overrun_industry": {
            "orders": [_order("sh510050", "buy", 2000.0, 1.0)],
            "state": _state(0.60 * p, {"sh510300": 0.39 * p}, {"sh510300": 1.0}),
            "expect_fills": 0, "expect_gate": ("max_industry_pos",)},
        "cash_short": {
            "orders": [_order("sh510300", "buy", qty0, px0)],
            "state": _state(cash_short),
            "expect_fills": 0,
            "expect_gate": ("cash_negative", "max_total_pos", "max_industry_pos")},
        "oversell": {
            "orders": [_order("sh512880", "sell", 800.0, 0.98)],
            "state": _state(p),
            "expect_fills": 0, "expect_gate": ("oversell",)},
        "normal_buy": {
            "orders": [_order("sh510300", "buy", 1000.0, 1.0)],
            "state": _state(p),
            "expect_fills": 1},
        # 同批次先买 1000 再卖 800：卖单必须看到这笔买入 → 两笔都成交（不误杀）
        "sell_after_buy": {
            "orders": [_order("sh510300", "sell", 800.0, 1.0),
                       _order("sh510300", "buy", 1000.0, 1.0)],
            "state": _state(p),
            "expect_fills": 2},
    }


def run_case(name: str, cases: dict | None = None) -> dict:
    cases = cases or build_cases()
    c = cases[name]
    st = copy.deepcopy(c["state"])
    fills, skips, _ = paper.simulate(c["orders"], "sim", BOOK, state=st)
    return {"name": name, "fills": len(fills), "skips": len(skips),
            "expect_fills": c["expect_fills"],
            "expect_gate": c.get("expect_gate"),
            "skip": skips[0] if skips else None,
            "state_after": {"cash": round(st["cash"], 2), "positions": st["positions"]}}


def judge(r: dict) -> list[str]:
    errs = []
    if r["expect_fills"]:
        if r["fills"] != r["expect_fills"] or r["skips"]:
            errs.append(f"{r['name']}: 应成交 {r['expect_fills']} 笔，"
                        f"实际 fills={r['fills']} skips={r['skips']}（误杀）")
        return errs
    if r["fills"] != 0 or r["skips"] != 1:
        errs.append(f"{r['name']}: 应 0 成交 1 拒单，实际 fills={r['fills']} skips={r['skips']}")
        return errs
    sk = r["skip"]
    gate = sk.get("risk_gate")
    if sk.get("fill_status") != f"suppressed_{gate}":
        errs.append(f"{r['name']}: fill_status={sk.get('fill_status')!r} "
                    f"≠ suppressed_{gate}")
    if gate not in (r["expect_gate"] or ()):
        errs.append(f"{r['name']}: gate={gate!r} 不在 {r['expect_gate']!r}")
    for k in ("risk_gate", "risk_expected", "risk_actual"):
        if sk.get(k) in (None, ""):
            errs.append(f"{r['name']}: {k} 为空（拒单原因不完整）")
    return errs


def control_off(names: tuple[str, ...] = OVERRUN) -> dict:
    """进程内把 e.ingest.paper 模块级 check_intent 换成恒放行桩（不改生产代码）。"""
    orig = paper.check_intent
    paper.check_intent = lambda **kw: None       # noqa: ARG005
    try:
        res = [run_case(n) for n in names]
    finally:
        paper.check_intent = orig
    leaked = [r["name"] for r in res if r["fills"] == 1]
    return {"names": list(names), "leaked": leaked,
            "all_leaked": len(leaked) == len(names),
            "fills": {r["name"]: r["fills"] for r in res}}


def cash_branch_probe() -> dict:
    """现金门分支单独验证：探针内的测试用 limits 临时放到 2.0（不动 params / limits.py）。"""
    px, qty = 1.0, 1000.0
    fee = fee_for(qty * px)
    cash = qty * px + fee - 1.0                  # cash_after = -1
    sup = limits_check_intent(
        side="buy", symbol="sh510300", qty=qty, price=px, fee=fee, cash=cash,
        positions={}, last_prices={},
        limits={"max_total_pos": 2.0, "max_industry_pos": 2.0})
    return {"gate": (sup or {}).get("gate"), "expected": (sup or {}).get("expected"),
            "actual": (sup or {}).get("actual"),
            "ok": (sup or {}).get("gate") == "cash_negative"}


def bypass_guard() -> dict:
    """生产调用点不得带关闭参数（AST 扫关键字实参，docstring 里提到不算）。"""
    bad = []
    for rel in ("e/run_daily.py", "e/ingest/paper.py"):
        tree = ast.parse((QUANT / rel).read_text(encoding="utf-8"))
        for node in ast.walk(tree):
            if isinstance(node, ast.Call):
                for kw in node.keywords:
                    if (kw.arg or "").endswith("risk") and \
                            isinstance(kw.value, ast.Constant) and kw.value.value is False:
                        bad.append(f"{rel}:{node.lineno}: {kw.arg}=False")
    run_daily = (QUANT / "e/run_daily.py").read_text(encoding="utf-8")
    ingest_py = (QUANT / "e/ingest/paper.py").read_text(encoding="utf-8")
    sites = [
        {"file": "e/run_daily.py",
         "production_call": "paper.simulate(orders, account, state=state)" in run_daily},
        {"file": "e/ingest/paper.py", "check_intent_called": "sup = check_intent(" in ingest_py},
    ]
    return {"disabled_args": bad, "call_sites": sites,
            "ok": not bad and all(v for s in sites for k, v in s.items() if k != "file")}


def _print_case(r: dict) -> None:
    if r["expect_fills"]:
        print(f"[CASE] {r['name']}: 成交 {r['fills']} 笔（应 {r['expect_fills']}），"
              f"现金={r['state_after']['cash']} 持仓={r['state_after']['positions']}")
    else:
        sk = r["skip"]
        print(f"[CASE] {r['name']}: fill_status={sk['fill_status']} gate={sk['risk_gate']} "
              f"expected={sk['risk_expected']} actual={sk['risk_actual']}")


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="M2 生产撮合风控探针")
    ap.add_argument("--case", default=None, help="只跑单个用例（overrun_total / overrun_industry / "
                                                "cash_short / oversell / normal_buy / sell_after_buy）")
    ap.add_argument("--control-off", action="store_true", help="关闸：3 类越界必须全部成交")
    a = ap.parse_args(argv)

    if a.control_off:
        ctrl = control_off()
        print(json.dumps(ctrl, ensure_ascii=False, indent=2))
        ok = ctrl["all_leaked"]
        print(f"[{'OK' if ok else 'FAIL'}] 关闸：check_intent 换成恒放行桩后 "
              f"{len(ctrl['leaked'])}/{len(ctrl['names'])} 类越界成交 {ctrl['leaked']}")
        return 0 if ok else 1

    if a.case:
        cases = build_cases()
        if a.case not in cases:
            print(f"[FAIL] 未知用例 {a.case}；可选 {sorted(cases)}")
            return 1
        r = run_case(a.case)
        errs = judge(r)
        print(json.dumps({"case": r, "failures": errs}, ensure_ascii=False, indent=2,
                         default=str))
        _print_case(r)
        print(f"[{'OK' if not errs else 'FAIL'}] --case {a.case}")
        return 0 if not errs else 1

    cases = build_cases()
    res = [run_case(n) for n in cases]
    errs = []
    for r in res:
        errs += judge(r)
        _print_case(r)
    ctrl = control_off()
    cash_probe = cash_branch_probe()
    guard = bypass_guard()
    print(json.dumps({"failures": errs, "control_off": ctrl,
                      "cash_branch_probe": cash_probe, "bypass_guard": guard},
                     ensure_ascii=False, indent=2))

    if ctrl["all_leaked"]:
        print(f"[OK] 关闸：越界单被放行（{ctrl['leaked']}）→ 拦单确实来自 check_intent")
    else:
        print(f"[FAIL] 关闸仍拦：{ctrl['leaked']} → 探针恒绿，检查是装饰")
    if guard["ok"]:
        print("[OK] 旁路守卫：生产调用点无 enforce_risk=False，check_intent 仍在生产路径上")
    else:
        print(f"[FAIL] 旁路守卫：{guard['disabled_args']} / {guard['call_sites']}")
    if cash_probe["ok"]:
        print(f"[OK] 现金门分支可独立触发：gate=cash_negative expected={cash_probe['expected']} "
              f"actual={cash_probe['actual']}")
    else:
        print(f"[FAIL] 现金门分支不可触发：{cash_probe}")

    ok = not errs and ctrl["all_leaked"] and guard["ok"] and cash_probe["ok"]
    print(f"[{'OK' if ok else 'FAIL'}] 生产路径风控：4 类越界全拦={not errs} "
          f"关闸全放={ctrl['all_leaked']} 无旁路={guard['ok']} 现金门={cash_probe['ok']}")
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
