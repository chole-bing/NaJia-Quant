"""RAISE-11 取证：成交额单位核验 + 不同流动性门槛下的池宽敏感性。只读，不写产物。"""
import sys
import numpy as np
import pandas as pd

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

# ---- 单位核验：2017 年 top10 日均成交额 ----
w = dly[(dly["date"].dt.year == 2017)]
top = w.groupby("code")["amount"].agg(["mean", "count"]).sort_values("mean", ascending=False).head(10)
name = meta.set_index("code")["name"]
top["name"] = name.reindex(top.index)
print("=== 2017 年 日均成交额 Top10（元） ===")
print(top.to_string())
print("\n510300 2017 日均成交额:", float(w[w.code == "sh510300"]["amount"].mean()))

# ---- 敏感性：不同门槛 × 池宽 ----
print("\n=== 池宽敏感性（上市满250日 + volume>0 已固定） ===")
print(f"{'门槛(万)':>10} {'q25':>6} {'q50':>6} {'q75':>6} {'2017中位':>9} {'2023中位':>9}")
for thr in [5e7, 3e7, 2e7, 1e7, 5e6, 0.0]:
    ma = (dly.groupby("code", sort=False)["amount"]
             .rolling(250, min_periods=250).mean().reset_index(level=0, drop=True))
    ok = (dly["date"] >= dly["eligible_from"]) & (dly["volume"] > 0) & (ma > thr)
    s = dly.assign(ok=ok.fillna(False).astype(bool))
    s = s[(s["date"] >= OUT_START) & (s["date"] <= OUT_END)]
    wd = s.groupby("date")["ok"].sum()
    y17 = wd[wd.index.year == 2017].median()
    y23 = wd[wd.index.year == 2023].median()
    print(f"{thr/1e4:>10.0f} {wd.quantile(.25):>6.0f} {wd.quantile(.5):>6.0f} {wd.quantile(.75):>6.0f} {y17:>9.0f} {y23:>9.0f}")

# ---- 2017 年逐月池宽（看是不是首月预热造成的） ----
ma = (dly.groupby("code", sort=False)["amount"].rolling(250, min_periods=250).mean()
         .reset_index(level=0, drop=True))
ok = (dly["date"] >= dly["eligible_from"]) & (dly["volume"] > 0) & (ma > 5e7)
s = dly.assign(ok=ok.fillna(False).astype(bool))
s = s[(s["date"] >= OUT_START) & (s["date"] <= OUT_END)]
wd = s.groupby("date")["ok"].sum()
print("\n=== 2017 年逐季池宽中位数（5000万门槛） ===")
print(wd[wd.index.year == 2017].groupby(wd[wd.index.year == 2017].index.quarter).median().to_string())
print("\n2017-01 首 10 日池宽:", wd[wd.index.year == 2017].head(10).astype(int).tolist())

# ---- 2017 年「上市满250日」可入池票 vs 实际入池 ----
d17 = dly[(dly["date"].dt.year == 2017) & (dly["date"] >= dly["eligible_from"]) & (dly["volume"] > 0)]
print("\n2017 年上市满250且有成交的票数:", d17["code"].nunique())
