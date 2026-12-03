"""P-A 前置勘查：数据规模 / 池子随年份的可用性。不写任何产物。"""
import pandas as pd

DATA = "quant/data"

etf = pd.read_parquet(f"{DATA}/etf_list.parquet")
dly = pd.read_parquet(f"{DATA}/etf_daily.parquet", columns=["date", "code", "amount", "volume"])

print("=== etf_list ===")
print("行数", len(etf), "列", list(etf.columns))
print("\ncategory 分布:")
print(etf["category"].fillna("<NA>").value_counts().to_string())
print("\nis_cross_border 分布:")
print(etf["is_cross_border"].value_counts(dropna=False).to_string())
print("\nlist_date 非空率", round(etf["list_date"].notna().mean(), 4))

etf["list_year"] = pd.to_datetime(etf["list_date"]).dt.year
print("\n按 list_year 计数:")
print(etf["list_year"].value_counts().sort_index().to_string())

print("\n=== etf_daily ===")
print("行数", len(dly), "标的", dly["code"].nunique())
dly["date"] = pd.to_datetime(dly["date"])
dly["year"] = dly["date"].dt.year
print("\n每年行数 / 标的数:")
g = dly.groupby("year").agg(rows=("code", "size"), codes=("code", "nunique"))
print(g.to_string())

# 近似池子规模：只看「股票型 & 非跨境」，2017-2023 每年末仍在交易的
sock = set(etf.loc[(etf["category"] == "股票") & (~etf["is_cross_border"].fillna(False).astype(bool)), "code"])
print("\n股票型非跨境标的数:", len(sock))

sub = dly[dly["code"].isin(sock)]
for y in range(2016, 2027):
    s = sub[(sub["year"] == y) & (sub["volume"] > 0)]
    print(f"  {y}: 有成交标的={s['code'].nunique()}")
