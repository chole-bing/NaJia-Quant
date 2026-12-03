# -*- coding: utf-8 -*-
"""最终完整性核查：数据截止日、行数分布、关键样本"""
import os
import pandas as pd

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(ROOT, 'data')

if __name__ == '__main__':
    daily = pd.read_parquet(os.path.join(DATA, 'etf_daily.parquet'))
    etf = pd.read_parquet(os.path.join(DATA, 'etf_list.parquet'))
    daily['date'] = pd.to_datetime(daily['date'])
    cnt = daily.groupby('code').size()
    last = daily.groupby('code')['date'].max()

    print("=== 数据截止日分布 ===")
    print(last.dt.strftime('%Y-%m').value_counts().sort_index().to_string())
    stale = last[last < pd.Timestamp('2026-11-01')]
    print("\n截止 < 2026-11-01 的 code 数:", len(stale))
    if len(stale):
        print(stale.sort_values().to_string())

    print("\n=== 恰好 2000 行的 code（截断残留）===")
    print(cnt[cnt == 2000].to_string() if (cnt == 2000).any() else "无")

    print("\n=== 关键 ETF 行数 ===")
    for c in ['sh510300', 'sh512480', 'sz159915', 'sh510050', 'sh513050']:
        sub = daily[daily['code'] == c]
        if len(sub):
            print(f"{c}: {len(sub)} 行 {sub['date'].min().date()}~{sub['date'].max().date()}")

    print("\n=== etf_list 字段完整性 ===")
    print("行数:", len(etf))
    print("list_date 空:", int(etf['list_date'].isna().sum()))
    print("code 重复:", int(etf['code'].duplicated().sum()))
    print("name 空:", int(etf['name'].isna().sum()))
    print("category 分布:", etf['category'].value_counts(dropna=False).to_dict())
    print("exchange:", etf['exchange'].value_counts().to_dict())
    print("is_cross_border:", int(etf['is_cross_border'].sum()))
    print("index_code 非空:", int(etf['index_code'].notna().sum()), "/", len(etf),
          "=", round(float(etf['index_code'].notna().mean()), 4))

    print("\n=== etf_daily 列 ===")
    print(list(daily.columns))
    print("dtypes:")
    print(daily.dtypes.to_string())
