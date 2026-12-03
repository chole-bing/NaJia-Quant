# -*- coding: utf-8 -*-
"""查 tradeStatus 分布，核对 1221"""
import pandas as pd

def load_bs_list():
    import baostock as bs
    bs.login()
    rs = bs.query_all_stock(day="2026-11-13")
    rows = []
    while rs.next():
        rows.append(rs.get_row_data())
    bs.logout()
    return pd.DataFrame(rows, columns=rs.fields)

if __name__ == "__main__":
    bs = load_bs_list()
    print("总:", len(bs), "tradeStatus 分布:", bs['tradeStatus'].value_counts(dropna=False).to_dict())
    bs['plain'] = bs['code'].str.split('.').str[-1]
    bs['pre'] = bs['plain'].str[:2]
    etf = bs[bs['pre'].isin(['51','15','56','58'])]
    print("51/15/56/58:", len(etf))
    print("其中 tradeStatus=1:", (etf['tradeStatus']=='1').sum(), " tradeStatus=0:", (etf['tradeStatus']=='0').sum())
    # 按 tradeStatus 各前缀
    for p in ['51','15','56','58']:
        sub = etf[etf['pre']==p]
        print(f"  {p}: total={len(sub)} t1={(sub['tradeStatus']=='1').sum()} t0={(sub['tradeStatus']=='0').sum()}")
    # tradeStatus=1 且名称含 ETF
    t1 = etf[etf['tradeStatus']=='1']
    print("tradeStatus=1 且名称含ETF:", t1['code_name'].str.contains('ETF', na=False).sum())
    # 15 开头细分 158/159
    s15 = etf[etf['pre']=='15']
    print("\n15 开头细分:", s15['plain'].str[:3].value_counts().head(10).to_dict())
    print("159xxx:", (s15['plain'].str[:3]=='159').sum(), "158xxx:", (s15['plain'].str[:3]=='158').sum())
