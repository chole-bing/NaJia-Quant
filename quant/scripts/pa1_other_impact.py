"""量化 category='其他' 对 2017-2023 池子的实际影响。只读。"""
import pandas as pd

etf = pd.read_parquet("data/etf_list.parquet")
im = pd.read_parquet("data/index_map.parquet")
print("index_map 列:", list(im.columns))
print(im.head(3).to_string())

dly = pd.read_parquet("data/etf_daily.parquet", columns=["date", "code", "amount", "volume"],
                      filters=[("date", "<=", pd.Timestamp("2023-12-29").to_datetime64())])
dly["date"] = pd.to_datetime(dly["date"])
dly = dly[dly["volume"] > 0]

oth = set(etf.loc[etf["category"] == "其他", "code"])
print("\n'其他' 类中，2023 年底前有成交的标的数:", dly.loc[dly["code"].isin(oth), "code"].nunique())

# 每年「其他」类有成交的标的数
dly["year"] = dly["date"].dt.year
g = dly.groupby("year")["code"].nunique()
o = dly[dly["code"].isin(oth)].groupby("year")["code"].nunique()
print("\n年份  | 全体有成交 | '其他'类 | 其中2017前上市")
for y in range(2017, 2024):
    print(f"{y}  | {g.get(y,0):>10} | {o.get(y,0):>8}")

# 2017 年「其他」类有成交且日均成交额 > 5000 万的
d17 = dly[(dly["date"].dt.year == 2017) & (dly["code"].isin(oth))]
agg = d17.groupby("code")["amount"].agg(["mean", "count"])
big = agg[(agg["mean"] > 5e7) & (agg["count"] >= 200)]
print(f"\n2017 年 '其他' 类中 日均成交额>5000万 且 >=200 交易日的标的: {len(big)}")
nm = etf.set_index("code")["name"]
for c, r in big.sort_values("mean", ascending=False).head(10).iterrows():
    print(f"   {c}  {nm.get(c,'')}  {r['mean']/1e4:.0f} 万/日")

# 上市年份分布
oth_df = etf[etf["category"] == "其他"].copy()
oth_df["ly"] = pd.to_datetime(oth_df["list_date"]).dt.year
print("\n'其他' 类上市年份分布:")
print(oth_df["ly"].value_counts().sort_index().to_string())
