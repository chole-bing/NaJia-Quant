# -*- coding: utf-8 -*-
"""
T1: 把 etf_list_all.parquet(1640) 与现有 list_date 合并，替换 etf_list.parquet
- 存量 1221 只：list_date 从现有 etf_daily 回填
- 新增 419 只：list_date 暂空，拉完日线后回填
"""
import os, shutil
import pandas as pd

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(ROOT, 'data')
COLS = ['code', 'name', 'list_date', 'category', 'index_code', 'index_name',
        'exchange', 'is_cross_border']

if __name__ == '__main__':
    old = pd.read_parquet(os.path.join(DATA, 'etf_list.parquet'))
    new = pd.read_parquet(os.path.join(DATA, 'etf_list_all.parquet'))
    daily = pd.read_parquet(os.path.join(DATA, 'etf_daily.parquet'))
    daily['date'] = pd.to_datetime(daily['date'])

    ld = daily.groupby('code')['date'].min().rename('list_date_daily')
    old_ld = old.set_index('code')['list_date']

    new = new.copy()
    new['list_date'] = new['code'].map(ld)
    # 兜底：用旧 etf_list 的 list_date
    mask = new['list_date'].isna()
    new.loc[mask, 'list_date'] = new.loc[mask, 'code'].map(old_ld)

    print("扩展后行数:", len(new))
    print("list_date 非空:", int(new['list_date'].notna().sum()), "空:", int(new['list_date'].isna().sum()))
    new['pre'] = new['code'].str[2:4]
    print("前缀分布:", new['pre'].value_counts().sort_index().to_dict())
    new = new.drop(columns=['pre'])

    # 备份旧 etf_list
    bak = os.path.join(DATA, 'etf_list_1221_backup.parquet')
    if not os.path.exists(bak):
        shutil.copy(os.path.join(DATA, 'etf_list.parquet'), bak)
        print("已备份旧 etf_list ->", bak)

    out = new[COLS].copy()
    out['list_date'] = pd.to_datetime(out['list_date'])
    out.to_parquet(os.path.join(DATA, 'etf_list.parquet'), index=False)
    print("已写出 etf_list.parquet 行数:", len(out))

    # 校验：588000
    s = out[out['code'] == 'sh588000']
    if len(s):
        print("sh588000:", s[['code', 'name', 'index_code']].values.tolist())
    # 校验存量老 ETF 未丢
    for c in ['sh510300', 'sh510050', 'sz159915', 'sh512480']:
        r = out[out['code'] == c]
        if len(r):
            print(f"{c}: list_date={r['list_date'].values[0]}")
