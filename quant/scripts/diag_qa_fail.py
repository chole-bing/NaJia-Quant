# -*- coding: utf-8 -*-
"""诊断两个 FAIL：行数完整性 7 只 / 价格连续性 160 行"""
import os
import pandas as pd

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(ROOT, 'data')

if __name__ == '__main__':
    daily = pd.read_parquet(os.path.join(DATA, 'etf_daily.parquet'))
    etf = pd.read_parquet(os.path.join(DATA, 'etf_list.parquet'))
    daily['date'] = pd.to_datetime(daily['date'])
    cnt = daily.groupby('code').size()

    print("=== 7 只 row_completeness 不达标明细 ===")
    for c in ['sh510710', 'sh511670', 'sh511980', 'sh512120', 'sh512800', 'sh513050', 'sz159949']:
        sub = daily[daily['code'] == c]
        ld = etf.loc[etf['code'] == c, 'list_date']
        print(f"{c}: rows={len(sub)} date={sub['date'].min().date()}~{sub['date'].max().date()} "
              f"list_date={ld.values[0] if len(ld) else None}")

    print("\n=== etf_list.list_date 异常检查 ===")
    print("list_date 空值:", etf['list_date'].isna().sum())
    print("list_date 分布:", pd.to_datetime(etf['list_date']).dt.year.value_counts().sort_index().to_dict())

    print("\n=== 价格连续性：pct_chg>20% 的行 ===")
    bad = daily[daily['pct_chg'].abs() > 20].sort_values('pct_chg')
    print("总数:", len(bad))
    print(bad[['code', 'date', 'close', 'preclose', 'pct_chg', 'volume']].head(25).to_string())
    print("\n按 code 汇总:")
    print(bad.groupby('code').size().to_string())
    print("\n按年份:")
    print(bad['date'].dt.year.value_counts().sort_index().to_string())
