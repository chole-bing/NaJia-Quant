# -*- coding: utf-8 -*-
"""R20-05 复现 + 回归：同一交易日两份 orders 文件必须只扣一次现金。

判据（成对）：
  before —— 每份文件各自 load_state（旧行为）→ 第二份看不到第一份的扣款
  after  —— 同一份 state 跨文件复用（新行为）→ 现金 == 本金 − Σ(成交额 + 手续费)

跑法：.venv\\Scripts\\python.exe scripts/repro_r20_05.py    # rc=0 才算过
"""
from __future__ import annotations

import sys
import tempfile
from pathlib import Path

QUANT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(QUANT))

from e.ingest import paper  # noqa: E402
from e.ingest.account_state import empty_state, principal  # noqa: E402

HEAD = "date,strategy_id,symbol,side,qty,next_open,decision\n"


def _write(p: Path, rows: str) -> Path:
    p.write_text(HEAD + rows, encoding="utf-8")
    return p


def main() -> int:
    tmp = Path(tempfile.mkdtemp(prefix="r20_05_"))
    # 两份文件同一交易日、同一标的、各买 100 份，价格同 1.000（test fixture）
    _write(tmp / "orders_20260105_a.csv", "2026-01-05,S1,sh510300,buy,100,1.000,place\n")
    _write(tmp / "orders_20260105_b.csv", "2026-01-05,S1,sh510300,buy,100,1.000,place\n")

    cash0 = principal()
    book = paper.PriceBook(use_tdx=False, use_parquet=False)
    book.book_for = lambda s: ({}, "none")  # 只用 CSV 自带 next_open，不碰行情

    # ---------- before：旧行为（每文件各自 load_state = 各自一份空账本）----------
    before_paid = 0.0
    last_state = None
    for f in sorted(tmp.glob("orders_20260105_*.csv")):
        st = empty_state()          # 旧行为：每个文件独立 load_state
        fl, sk, tr = paper.simulate(paper.load_orders(f, "sim"), "sim", book, state=st)
        before_paid += sum(x["amount"] + x["fee"] for x in fl)
        last_state = st
    before_cash = last_state["cash"]  # 旧行为最终只反映最后一份文件的扣款
    before_pos = last_state["positions"].get("sh510300", 0.0)

    # ---------- after：新行为（paper.ingest 跨文件共用 state）----------
    out = paper.ingest("2026-01-05", "sim", d_out=tmp, book=book, db=tmp / "no_such.db")
    fills = out["fills"]
    paid = sum(x["amount"] + x["fee"] for x in fills)
    cash = out["state"]["cash"]
    pos = out["state"]["positions"].get("sh510300", 0.0)

    print(f"本金 cash0            = {cash0:.2f}")
    print(f"文件数 / 成交笔数      = {out['state']['n_files']} / {len(fills)}")
    print(f"旧行为（单文件各自算）= {before_cash:.2f}  （只扣了 1 笔）")
    print(f"新行为 cash           = {cash:.2f}")
    print(f"应扣 amount+fee 合计   = {paid:.2f}")
    print(f"持仓 sh510300         = {pos:.0f}")

    bad = []
    if len(fills) != 2:
        bad.append(f"成交笔数 {len(fills)} != 2")
    if abs(cash - (cash0 - paid)) > 0.011:
        bad.append(f"现金 {cash:.2f} != 本金−扣款 {cash0 - paid:.2f}（多扣/少扣）")
    if abs(pos - 200.0) > 1e-6:
        bad.append(f"持仓 {pos} != 200（重复加仓或漏加）")
    if fills and abs(before_cash - cash) < 0.011:
        bad.append("旧行为与新行为结果相同 → 用例没有覆盖到跨文件场景")

    if bad:
        print("[FAIL]", *bad, sep="\n  ")
        return 1
    print("[PASS] 同交易日两文件只扣一次现金、只加一次仓")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
