import pandas as pd, pyarrow.parquet as pq
p = "quant/data/etf_daily.parquet"
print(pq.read_schema(p))
d = pd.read_parquet(p).head(3)
print(d.to_string())
print("\ndtypes:\n", pd.read_parquet(p, columns=["date","amount"]).dtypes)
