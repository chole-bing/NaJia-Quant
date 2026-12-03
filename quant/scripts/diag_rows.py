# -*- coding: utf-8 -*-
"""诊断行数分布：为什么只有 130 万行"""
import os
import pandas as pd

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(ROOT, 'data')

if __name__ == '__main__':
    daily = pd.read_parquet(os.path.join(DATA, 'etf_daily.parquet'))
    etf = pd.read_parquet(os.path.join(DATA, 'etf_list.parquet'))
    cnt = daily.groupby('code').size()
    print("总行数:", len(daily), "标的:", len(cnt))
    print("\n每只行数统计:")
    print(cnt.describe().to_string())
    print("\n行数最少的 20 只:")
    low = cnt.sort_values().head(20)
    print(low.to_string())
    print("\n行数最多的 10 只:")
    print(cnt.sort_values().tail(10).to_string())

    # 按上市年份分组
    etf['ld'] = pd.to_datetime(etf['list_date'])
    etf['year'] = etf['ld'].dt.year
    g = etf.groupby('year').size()
    print("\n上市年份分布:")
    print(g.to_string())

    # 每年上市的平均行数
    m = etf[['code', 'year']].merge(cnt.rename('rows'), left_on='code', right_index=True, how='left')
    print("\n各上市年份的 ETF 平均行数:")
    print(m.groupby('year')['rows'].agg(['count', 'mean', 'sum']).round(0).to_string())

    # 前缀分组
    etf['pre'] = etf['code'].str[2:4]
    m2 = etf[['code', 'pre']].merge(cnt.rename('rows'), left_on='code', right_index=True, how='left')
    print("\n各前缀行数合计:")
    print(m2.groupby('pre')['rows'].agg(['count', 'mean', 'sum']).round(0).to_string())

    # 抽样验证几只：sh510300, sh515000(51后段), sz159915, sz159999(15后段)
    for c in ['sh510300', 'sh515000', 'sz159915', 'sz159999', 'sh512480', 'sh588000']:
        sub = daily[daily['code'] == c]
        if len(sub):
            print(f"{c}: rows={len(sub)} {sub['date'].min().date()} ~ {sub['date'].max().date()}")
