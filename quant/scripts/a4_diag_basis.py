#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""A4 根因诊断：RUN-001 的 trial 为什么在今日重算下对不上？

现象（accept/rerun.py 实测）：
  rank(ts_delta(close,5))  rank_ic_mean  -0.0012645230706032503 → -0.0015975740568283962
  rank(decay_linear(low,20)) rank_ic   +0.015684103727740296 → +0.016611475055370507

先排除「数据变了」：data/_manifest.json 里 etf_daily.parquet / etf_list.parquet /
etf_daily_full_archive.parquet 的 sha256 与磁盘现状**逐字节一致**（见本脚本第 1 段输出），
所以输入数据没变。

剩下的嫌疑是**代码版本**。engine/panel.py 的 docstring 自述：
  「2026-11-18 稽核修订：基期固定为上市首日，不再除以末日期因子」
  原公式 `price_adj = price * f / f.iloc[-1]`（把后复权因子又除成前复权）
  新公式 `price_adj = price * f`
而 RUN-001 的 98 条 trial 全部起跑于 2026-11-16 18:05（早于 11-18 修订）。

本脚本做的判定：
  用**同一份磁盘数据**、只把面板还原成旧公式（除以 f.iloc[-1]），重算同一表达式的
  日频 IC 序列，与 runs/RUN-001/ic/<trial_id>.parquet 逐元素比对。
  · 若 max|diff| == 0 → 根因**证实**：差异 100% 来自复权基期修订，不是随机性/数据变更。
  · 若不为 0     → 根因未证实，另有因素（须继续查）。

用法：
  .venv/Scripts/python.exe scripts/a4_diag_basis.py
产物：accept/_tmp/a4_basis_diag.json（accept/_tmp 已在 .gitignore 惯例目录内）
"""
from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from engine import dsl, ops, evaluate              # noqa: E402
from engine.panel import Panel, load_panel, adjust_factor  # noqa: E402
from engine.runner import load_pool_mask            # noqa: E402

MANIFEST = ROOT / "data" / "_manifest.json"
POOL = ROOT / "runs" / "RUN-001" / "pool_snapshot.parquet"

CASES = [
    # (trial_id, expr)
    ("T-bf2d5e8a20f6", "rank(ts_delta(close, 5))"),
    ("T-ddda25f8aee5", "rank(decay_linear(low, 20))"),
]


def sha(p: Path) -> str:
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for c in iter(lambda: f.read(1 << 20), b""):
            h.update(c)
    return h.hexdigest()


def main() -> int:
    out = {"generated_at": pd.Timestamp.now().isoformat(timespec="seconds")}

    # ---- 1. 数据是否变了 ----
    man = json.loads(MANIFEST.read_text(encoding="utf-8"))
    rows = []
    for name, meta in man.get("files", {}).items():
        p = ROOT / "data" / name
        if not p.exists():
            continue
        actual = sha(p)
        exp = meta.get("sha256") if isinstance(meta, dict) else meta
        rows.append({"file": name, "actual": actual, "manifest": exp, "identical": actual == exp})
    out["data_manifest"] = rows
    print("== 1. 输入数据指纹（对照 data/_manifest.json）==")
    for r in rows:
        print(f"  {'同' if r['identical'] else '异'} {r['file']:34s} {r['actual'][:16]}…")

    # ---- 2. 两种复权基期各算一遍 ----
    etf = pd.read_parquet(ROOT / "data" / "etf_list.parquet")
    codes = etf.loc[(etf["category"] == "股票")
                    & (~etf["is_cross_border"].fillna(False).astype(bool)), "code"].tolist()
    print("\n加载面板（不复权，用于分别施新旧公式）…", flush=True)
    # 不能用 load_panel(apply_adj=False)：Panel.from_long 会无条件 pop 掉 adj_factor
    # （panel.py:80），而本诊断必须要它来还原旧公式。这里直接读长表自己拼宽表。
    dly = pd.read_parquet(
        ROOT / "data" / "etf_daily.parquet",
        columns=["date", "code", "open", "high", "low", "close", "preclose",
                 "volume", "amount", "turn", "pct_chg", "adj_factor"],
        filters=[("date", "<=", pd.Timestamp("2023-12-31").to_datetime64()),
                 ("date", ">=", pd.Timestamp("2019-01-01").to_datetime64())],
    )
    dly["date"] = pd.to_datetime(dly["date"])
    dly = dly[dly["code"].isin(set(codes))]
    dates = pd.DatetimeIndex(sorted(dly["date"].unique()))
    codes_sorted = sorted(dly["code"].unique())
    wide = dly.pivot(index="date", columns="code")
    p0_data = {c: wide[c].reindex(index=dates, columns=codes_sorted).astype("float64")
               for c in ("open", "high", "low", "close", "preclose",
                         "volume", "amount", "turn", "pct_chg", "adj_factor")
               if c in wide.columns.get_level_values(0)}
    p0 = Panel(dates=dates, codes=codes_sorted, data=p0_data)
    print(f"  {len(p0.dates)} 交易日 × {len(p0.codes)} 标的", flush=True)
    mask = load_pool_mask(POOL, p0)

    f = adjust_factor(p0.data["adj_factor"])
    price_cols = [c for c in ("open", "high", "low", "close", "preclose") if c in p0.data]

    def build(basis: str) -> Panel:
        cols = {}
        for c in price_cols:
            if basis == "new":
                cols[c] = p0.data[c] * f
            elif basis == "legacy":
                cols[c] = p0.data[c] * f / f.iloc[-1]
            else:
                raise ValueError(basis)
        for c in ("volume", "amount", "turn", "pct_chg"):
            if c in p0.data:
                cols[c] = p0.data[c]
        return Panel(dates=p0.dates, codes=p0.codes, data=cols)

    results = []
    for basis in ("new", "legacy"):
        panel = build(basis)
        for tid, expr in CASES:
            ast = dsl.compile_expr(expr, n_codes=len(panel.codes))
            fac = ops.evaluate(ast, panel.data)
            fac = fac.where(mask.reindex_like(fac).fillna(False).astype(bool))
            ret = evaluate.forward_return(panel["open"])
            ric = evaluate.rank_ic_series(fac, ret)
            ref_p = ROOT / "runs" / "RUN-001" / "ic" / f"{tid}.parquet"
            ref = pd.read_parquet(ref_p)
            ref = ref.set_index(pd.to_datetime(ref["date"]))["rank_ic"]
            j = pd.concat([ref.rename("ref"), ric.rename("got")], axis=1).dropna()
            both_nan = int((ref.isna() & ric.reindex(ref.index).isna()).sum())
            d = (j["ref"] - j["got"]).abs()
            rec = {
                "basis": basis,
                "trial_id": tid,
                "expr": expr,
                "n_overlap": int(len(j)),
                "max_abs_diff": float(d.max()) if len(j) else None,
                "n_nonzero": int((d > 1e-12).sum()),
                "ref_rank_ic_mean": float(ref.mean()),
                "got_rank_ic_mean": float(ric.mean()),
                "mean_abs_diff": float(d.mean()) if len(j) else None,
                "both_nan_rows": both_nan,
            }
            results.append(rec)
            print(f"  [{basis:6s}] {tid} {expr:26s} 重合 {rec['n_overlap']} 天  "
                  f"max|Δrank_ic|={rec['max_abs_diff']:.3e}  非零 {rec['n_nonzero']}")
            print(f"           ref_mean={rec['ref_rank_ic_mean']:+.16f}  got_mean={rec['got_rank_ic_mean']:+.16f}")

    out["recompute"] = results
    ok = all(r["max_abs_diff"] == 0.0 for r in results if r["basis"] == "legacy")
    out["hypothesis_legacy_basis_reproduces_run001"] = bool(ok)
    print(f"\n{'证实' if ok else '未证实'}：旧公式（除以 f.iloc[-1]）能逐元素复现 RUN-001 的日频 rank_ic 序列")

    tmp = ROOT / "accept" / "_tmp"
    tmp.mkdir(parents=True, exist_ok=True)
    (tmp / "a4_basis_diag.json").write_text(
        json.dumps(out, ensure_ascii=False, indent=2), encoding="utf-8")
    print("结果 → accept/_tmp/a4_basis_diag.json")
    return 0 if ok else 1


if __name__ == "__main__":
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass
    sys.exit(main())
