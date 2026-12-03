"""RAISE-11 补充取证：不同门槛 × 起始年对「有效交易日（池宽>=20）」与 G2 的影响。只读。"""
import numpy as np
import pandas as pd
import sys

sys.path.insert(0, ".")
from engine.pool import load_inputs, eligible_date_map, OUT_START, OUT_END

etf, dly = load_inputs(OUT_END)
cb = etf["is_cross_border"].fillna(False).astype(bool)
meta = etf[(etf["category"] == "股票") & (~cb)].copy()
codes = set(meta["code"])
dly = dly[dly["code"].isin(codes)].copy()
calendar = pd.DatetimeIndex(sorted(dly["date"].unique()))
dly = dly.sort_values(["code", "date"], kind="mergesort").reset_index(drop=True)
first_trade = dly.groupby("code")["date"].min()
list_date = pd.to_datetime(meta.set_index("code")["list_date"].reindex(first_trade.index)).fillna(first_trade)
elig = eligible_date_map(list_date, calendar)
dly["eligible_from"] = dly["code"].map(elig)
ma = (dly.groupby("code", sort=False)["amount"].rolling(250, min_periods=250).mean()
         .reset_index(level=0, drop=True))
dly["ma250"] = ma

print("门槛(万) | 起始年 | 交易日数 | 池宽中位 | 池宽>=20天数 | 占比 | 若G2需>=1600")
print("-" * 86)
for thr in [5e7, 3e7, 2e7, 1e7]:
    ok = (dly["date"] >= dly["eligible_from"]) & (dly["volume"] > 0) & (dly["ma250"] > thr)
    s = dly.assign(ok=ok.fillna(False).astype(bool))
    for y0 in [2017, 2019, 2020, 2021]:
        st = pd.Timestamp(f"{y0}-01-01")
        q = s[(s["date"] >= st) & (s["date"] <= OUT_END)]
        wd = q.groupby("date")["ok"].sum()
        n20 = int((wd >= 20).sum())
        flag = "PASS" if n20 >= 1600 else "FAIL"
        print(f"{thr/1e4:>8.0f} | {y0:>6} | {len(wd):>8} | {wd.median():>8.0f} | {n20:>12} | {n20/len(wd):>5.1%} | {flag}")

print("\n=== 池宽>=20 的连续区间（5000万门槛, 2017起） ===")
ok = (dly["date"] >= dly["eligible_from"]) & (dly["volume"] > 0) & (dly["ma250"] > 5e7)
s = dly.assign(ok=ok.fillna(False).astype(bool))
s = s[(s["date"] >= OUT_START) & (s["date"] <= OUT_END)]
wd = s.groupby("date")["ok"].sum().sort_index()
good = (wd >= 20)
first_good = good[good].index.min()
print("首次池宽>=20:", first_good.date() if pd.notna(first_good) else "never")
print("此后池宽<20 的天数:", int((~good[good.index >= first_good]).sum()))
