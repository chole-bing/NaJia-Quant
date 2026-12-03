"""核查 category='其他' 的 ETF 是否混入股票型（影响池子规模的根因判断）。只读。"""
import pandas as pd

etf = pd.read_parquet("data/etf_list.parquet")
print("=== category 分布 ===")
print(etf["category"].fillna("<NA>").value_counts().to_string())

oth = etf[etf["category"] == "其他"]
print(f"\n=== '其他' 共 {len(oth)} 只，名称样本 ===")
for n in oth["name"].dropna().head(40).tolist():
    print("  ", n)

kw = ["300", "500", "50", "科创", "创业", "科技", "证券", "银行", "医药", "消费", "芯片",
      "军工", "新能源", "光伏", "有色", "红利", "价值", "成长", "A50", "A100", "A500", "中证", "深证", "上证"]
def looks_equity(s: str) -> bool:
    return any(k in str(s) for k in kw)

oth2 = oth.copy()
oth2["looks_equity"] = oth2["name"].map(looks_equity)
print(f"\n'其他' 中名称看起来像股票型宽基/行业主题的：{int(oth2['looks_equity'].sum())} 只")
print(oth2.loc[oth2["looks_equity"], ["code", "name", "list_date"]].head(25).to_string(index=False))

# 交叉验证：索引是否在 index_map 里（股票 ETF 通常有跟踪指数）
im = pd.read_parquet("data/index_map.parquet")
oth3 = oth.merge(im[["code", "index_code", "index_name", "source"]], on="code", how="left")
print(f"\n'其他' 中有 index_code 的：{oth3['index_code'].notna().sum()} / {len(oth3)}")

# 2017 年这些「其他」的成交额规模
dly = pd.read_parquet("data/etf_daily.parquet", columns=["date", "code", "amount", "volume"],
                      filters=[("date", "<=", pd.Timestamp("2023-12-29").to_datetime64())])
dly["date"] = pd.to_datetime(dly["date"])
d17 = dly[(dly["date"].dt.year == 2017) & (dly["code"].isin(oth["code"]))]
print(f"\n2017 年 '其他' 类有成交标的数: {d17.loc[d17.volume > 0, 'code'].nunique()}")
top = d17.groupby("code")["amount"].mean().sort_values(ascending=False).head(10)
nm = etf.set_index("code")["name"]
print("2017 年 '其他' 类日均成交额 Top10:")
for c, v in top.items():
    print(f"   {c}  {nm.get(c, '')}  {v/1e4:.0f} 万")
