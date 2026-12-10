# -*- coding: utf-8 -*-
"""F 因子自证：dry 强制、NULL 契约、手算复现。

审计验收三件事：
  1. dry 模式下 f_total 全 1.0，而 f_raw 必须有非 1.0
  2. 关闭因子（13 个）在 f_daily 里全是 NULL，不是 0
  3. 抽一天，用原始数据独立手算 F_volume 的 250 日分位，与落盘值对上

用法：python -m d.f.selftest
"""
from __future__ import annotations

import sys

import numpy as np
import pandas as pd

from .compute import FACTOR_COLS, OUT, build_market_frame, load_cfg, enabled_ids
from .backfill_tdx import last_n_trading_days


def check_dry(df: pd.DataFrame, dry: bool | None = None) -> list[str]:
    """dry 契约**逐行**校验，不整表一刀切。

    2026-12-04 实测的假红：原来只取 `df["f_dry_run"].iloc[0]` 当作整表的模式，
    而这个文件天然是混合的——最早 12 行是 dry 期产物（f_dry_run=True），
    之后 301 行是实盘期（False）。iloc[0] 恰好是 dry 行，于是整表被要求
    「f_total 全 1.0」，落在实盘行上必然失败，自测永远红。

    判据改成按行对契约：
      · f_dry_run=True  的行 → f_total 必须 == 1.0（dry 期不许把折减传下去）
      · f_dry_run=False 的行 → f_total 必须 == f_raw（实盘期不许被强行拉平）
    这比原来更严：原来只看一种模式，另一种模式一行都不查。
    """
    msgs = []
    if df.empty:
        raise AssertionError("f_daily 是空表，dry 契约无从校验")
    flag = df["f_dry_run"].astype("boolean")
    dry_rows = df[flag.fillna(False).astype(bool)]
    live_rows = df[~flag.fillna(False).astype(bool)]

    if len(dry_rows):
        bad = dry_rows[(dry_rows["f_total"] - 1.0).abs() > 1e-12]
        if len(bad):
            raise AssertionError(
                f"dry 期 {len(bad)} 行 f_total ≠ 1.0（例：{bad[['date', 'f_total']].head(3).to_dict('records')}）")
        msgs.append(f"dry 期 {len(dry_rows)} 行：f_total 全 1.0 ✓")
    if len(live_rows):
        diff = (live_rows["f_total"] - live_rows["f_raw"]).abs()
        bad = live_rows[diff > 1e-12]
        if len(bad):
            raise AssertionError(
                f"实盘期 {len(bad)} 行 f_total ≠ f_raw（例："
                f"{bad[['date', 'f_total', 'f_raw']].head(3).to_dict('records')}）")
        msgs.append(f"实盘期 {len(live_rows)} 行：f_total == f_raw ✓")
    assert len(dry_rows) or len(live_rows), "f_dry_run 列全空，无法判定契约"

    ratio = float((df["f_raw"] < 1.0).mean()) if df["f_raw"].notna().any() else 0.0
    assert (df["f_raw"] < 1.0).any(), "f_raw 全 1.0，等于因子从没触发过，可疑"
    msgs.append(f"f_raw 有非 1.0：{int((df['f_raw'] < 1.0).sum())}/{len(df)} 行"
                f"（{ratio:.0%}），min={df['f_raw'].min()}")
    return msgs


def check_null(df: pd.DataFrame, on: list[str]) -> list[str]:
    off = [c for c in FACTOR_COLS if c not in on]
    bad = [(c, int(df[c].notna().sum())) for c in off if df[c].notna().any()]
    assert not bad, f"关闭因子出现非 NULL 值：{bad}"
    zeros = [(c, int((df[c] == 0).sum())) for c in off if (df[c] == 0).any()]
    assert not zeros, f"关闭因子被写成 0（应为 NULL）：{zeros}"
    return [f"关闭因子 {len(off)} 个全 NULL ✓（{len(df)} 行 × {len(off)} 列）"]


def check_hand_calc(df: pd.DataFrame, day: str | None = None) -> list[str]:
    """独立重取数据，手算当日 F_volume 的四个子判定，与落盘对比。"""
    cfg = load_cfg()
    p = {k: v["value"] for k, v in
         next(f for f in cfg["factors"] if f["id"] == "F_volume")["params"].items()}
    day = day or str(df["date"].iloc[-1])

    window = last_n_trading_days(260, day)
    m = build_market_frame(window[0], day)
    m = m[m["date"] <= day].reset_index(drop=True)
    amt = m["amount"].astype(float).values
    idx = m["index_close"].astype(float)

    pct = float((amt[-250:] <= amt[-1]).sum()) / 250
    ma5, ma20 = float(amt[-5:].mean()), float(amt[-20:].mean())
    chg = ma5 / ma20 - 1
    ret20 = float(idx.iloc[-1] / idx.iloc[-21] - 1)
    ret5 = float(idx.iloc[-1] / idx.iloc[-6] - 1)

    m1 = pct < p["vol_pct"]
    m2 = chg < p["vol_drop"]
    m3 = (chg > p["vol_diverge"]) and (ret20 < 0)
    m4 = (pct > p["vol_panic_pct"]) and (ret5 < p["vol_panic_drop"])
    cut = min([v for flag, v in ((m1, 0.90), (m2, 0.85), (m3, 0.85), (m4, 0.80)) if flag] or [1.0])

    row = df[df["date"].astype(str) == day]
    assert len(row) == 1, f"f_daily 里没有 {day}"
    stored = float(row["F_volume"].iloc[0])
    assert abs(stored - cut) < 1e-9, f"手算 {cut} ≠ 落盘 {stored}"

    lines = [f"手算 {day}: pct={pct:.4f} ma5={ma5/1e8:.0f}亿 ma20={ma20/1e8:.0f}亿 "
             f"chg={chg:+.2%} ret20={ret20:+.2%} ret5={ret5:+.2%}",
             f"  触发={[n for n, f in (('M1', m1), ('M2', m2), ('M3', m3), ('M4', m4)) if f]} "
             f"→ 手算 {cut:.2f} == 落盘 {stored:.2f} ✓",
             f"  两市成交额={amt[-1]/1e8:,.0f} 亿（锚 sh000001+sz399106）"]
    return lines


def main() -> int:
    if not OUT.exists():
        print(f"没有 {OUT}，先跑 python -m d.f.compute")
        return 1
    df = pd.read_parquet(OUT)
    cfg = load_cfg()
    on = enabled_ids(cfg)
    dry = bool(df["f_dry_run"].iloc[0])

    print(f"f_daily: {len(df)} 行，{df['date'].iloc[0]} ~ {df['date'].iloc[-1]}，启用 {on}")
    for line in check_dry(df, dry) + check_null(df, on):
        print("  " + line)
    for line in check_hand_calc(df):
        print("  " + line)
    print("自证通过")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
