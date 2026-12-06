# -*- coding: utf-8 -*-
"""R59-F4 诊断：post_cap 口径 F=0.9 传导被吃掉的逐票归因。

复用 check_f_apply_mode.run 的 monkey-patch 手法，只读不改生产文件。
用法：python scripts/_r59_f4_diag.py [YYYY-MM-DD]   （默认 2026-12-01）
"""
from __future__ import annotations

import sys
from pathlib import Path

QUANT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(QUANT))

import pandas as pd

import d.gate as G

DATE = sys.argv[1] if len(sys.argv) > 1 else "2026-12-01"


def run(f_total: float | None, mode: str | None) -> pd.DataFrame:
    orig_state = G._f_state
    cfg_path = QUANT / "d" / "config.yaml"
    txt = cfg_path.read_text(encoding="utf-8")
    try:
        if f_total is not None:
            def fake(cfg, as_of, _f=f_total):
                d = orig_state(cfg, as_of)
                d["f_total"] = _f
                return d
            G._f_state = fake
        if mode is not None:
            cfg_path.write_text(
                txt.replace("default: post_cap\n    range: [score, post_cap]",
                            f"default: {mode}\n    range: [score, post_cap]"),
                encoding="utf-8")
            G._CACHE.clear()
            G._VALUES_CACHE.clear()
        return G.run_day(as_of=DATE, write=False)["scores"]
    finally:
        G._f_state = orig_state
        cfg_path.write_text(txt, encoding="utf-8")
        G._CACHE.clear()
        G._VALUES_CACHE.clear()


def main() -> int:
    cfg = G.load_config()
    v = G.values(cfg)
    asset = float(v["chain.total_asset"])
    cash_budget = float(v["chain.cash_budget"])
    print(f"asset={asset:.0f}  cash_budget={cash_budget}  cash预算额={asset * cash_budget:.0f}")

    base = run(1.0, "post_cap")
    f09 = run(0.9, "post_cap")

    for tag, df in (("F=1.0", base), ("F=0.9", f09)):
        e = df[df["emitted"]]
        print(f"\n== {tag} 发单 {len(e)} 只 / {e['amount'].sum():.0f} 元 ==")
        for r in e.itertuples(index=False):
            print(f"  {r.code}  w_target={r.w_target:.4f}  w_capped={r.w_capped:.4f}  "
                  f"amount={r.amount:.0f}  cap_reason='{r.cap_reason}'  sup='{r.suppressed_reason}'")
        # 被压的票
        sup = df[(~df["emitted"]) & (df["suppressed_reason"] != "")]
        cs = sup["suppressed_reason"].value_counts()
        print("  抑制分布:", dict(cs))

    b_amt = base[base["emitted"]]["amount"].sum()
    f_amt = f09[f09["emitted"]]["amount"].sum()
    print(f"\n聚合 ratio = {f_amt / b_amt:.4f}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
