# -*- coding: utf-8 -*-
"""核实 cnfunds 全表 indexTicker 覆盖，解释 1070/1202"""
import os, io
import pandas as pd

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(ROOT, 'data')
CACHE = os.path.join(DATA, '_cnfunds_raw.csv')

if __name__ == '__main__':
    cf = pd.read_csv(CACHE, encoding='utf-8-sig')
    cf['ticker'] = cf['ticker'].astype(str).str.zfill(6)
    u = cf.drop_duplicates('ticker')
    print("全表 unique ticker:", len(u))

    def valid(s):
        s = s.astype(str).str.strip()
        return s.notna() & (~s.isin(['--', '', 'nan', 'None']))

    idx = valid(u['indexTicker'])
    print("全表 unique 中 indexTicker 有效:", idx.sum(), "/", len(u))

    for name, mask in [
        ('listed=True', u['listed'] == True),
        ('51/15/56/58', u['ticker'].str[:2].isin(['51','15','56','58'])),
        ('listed & 51/15/56/58', (u['listed'] == True) & u['ticker'].str[:2].isin(['51','15','56','58'])),
        ('fundExchangeMarketCategory上市', u['fundExchangeMarketCategory'].isin(['上交所上市','深交所上市'])),
    ]:
        sub = u[mask]
        print(f"{name}: unique={len(sub)} index有效={valid(sub['indexTicker']).sum()}")
