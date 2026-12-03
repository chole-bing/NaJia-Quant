# -*- coding: utf-8 -*-
"""枚举候选口径，找出最接近 1221 且满足样本要求的"""
import io, ssl, urllib.request
import pandas as pd

def load_cnfunds():
    url = "https://raw.githubusercontent.com/fxyz999/cnfunds/master/all_cn_funds_book.csv"
    ctx = ssl.create_default_context(); ctx.check_hostname=False; ctx.verify_mode=ssl.CERT_NONE
    req = urllib.request.Request(url, headers={'User-Agent':'Mozilla/5.0'})
    with urllib.request.urlopen(req, timeout=60, context=ctx) as r:
        raw = r.read()
    return pd.read_csv(io.StringIO(raw.decode('utf-8-sig', errors='replace')))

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
    cf = load_cnfunds()
    cf['ticker'] = cf['ticker'].astype(str).str.zfill(6)
    cf['pre'] = cf['ticker'].str[:2]
    cf_etf = cf[cf['pre'].isin(['51','15','56','58'])].copy()
    print("cnfunds 51/15/56/58:", len(cf_etf))

    # 各种子集
    print("  上市(上交所/深交所):", cf_etf['fundExchangeMarketCategory'].isin(['上交所上市','深交所上市']).sum())
    idx_notna = cf_etf['indexTicker'].notna() & (cf_etf['indexTicker'].astype(str).str.strip() != '--') & (cf_etf['indexTicker'].astype(str).str.strip() != '')
    print("  indexTicker 有效:", idx_notna.sum())
    listed = cf_etf['fundExchangeMarketCategory'].isin(['上交所上市','深交所上市'])
    print("  上市 且 indexTicker有效:", (listed & idx_notna).sum())
    print("  上市 且 indexTicker有效 且 fundCategoryName=股票:", (listed & idx_notna & (cf_etf['fundCategoryName']=='股票')).sum())

    # indexTicker 非空但含 -- 的比例
    print("\nindexTicker 原始样例:", cf_etf['indexTicker'].head(5).tolist())
    print("indexTicker == '--':", (cf_etf['indexTicker'].astype(str).str.strip()=='--').sum())
    print("indexTicker NaN:", cf_etf['indexTicker'].isna().sum())

    # 3 只样本的 cnfunds 记录
    for code in ['510300','512480','588000','159915']:
        row = cf_etf[cf_etf['ticker']==code]
        if len(row):
            r = row.iloc[0]
            print(f"\n{code}: indexTicker={r['indexTicker']!r} indexName={r['indexName']!r} listed={r['fundExchangeMarketCategory']} cat={r['fundCategoryName']}")
        else:
            print(f"\n{code}: cnfunds 无记录")

    # baostock 交集
    bs = load_bs_list()
    bs['plain'] = bs['code'].str.split('.').str[-1]
    bs['pre'] = bs['plain'].str[:2]
    bs_etf = bs[bs['pre'].isin(['51','15','56','58'])]
    inter = bs_etf[bs_etf['plain'].isin(set(cf_etf['ticker']))]
    print("\nbaostock∩cnfunds:", len(inter))
    # baostock 名称含ETF 且 在 cnfunds
    n2 = bs_etf[bs_etf['code_name'].str.contains('ETF',na=False) & bs_etf['plain'].isin(set(cf_etf['ticker']))]
    print("baostock名称含ETF∩cnfunds:", len(n2))
