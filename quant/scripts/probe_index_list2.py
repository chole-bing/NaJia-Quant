# -*- coding: utf-8 -*-
"""T3 probe 6: 验证 index_stock_info 覆盖 + 名称映射可行性"""
import akshare as ak
import pandas as pd

if __name__ == '__main__':
    df = ak.index_stock_info()
    print("指数总数:", len(df))
    codes = set(df['index_code'].astype(str))
    print("代码前 3 位分布:", df['index_code'].astype(str).str[:3].value_counts().head(10).to_dict())
    for c in ['000300', '399006', '000688', 'H30184', '000905', '000852', '399673', '000016']:
        row = df[df['index_code'].astype(str) == c]
        print(f"  {c}: {'有' if len(row) else '无'}  {row['display_name'].values.tolist()}")

    print("\n名称含关键词的指数:")
    for kw in ['沪深300', '科创50', '创业板', '中证1000', '半导体', '中证500', '上证50']:
        sub = df[df['display_name'].astype(str).str.contains(kw, na=False)]
        print(f"  '{kw}': {len(sub)} 条 -> {sub[['index_code','display_name']].head(4).values.tolist()}")
