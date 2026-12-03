# -*- coding: utf-8 -*-
"""口径定位：baostock 1640 构成、cnfunds 匹配详情"""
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
    bs = load_bs_list()
    bs['plain'] = bs['code'].str.split('.').str[-1]
    bs['pre'] = bs['plain'].str[:2]
    etf = bs[bs['pre'].isin(['51','15','56','58'])].copy()
    print("=== baostock 1640 构成 ===")
    for p in ['51','15','56','58']:
        sub = etf[etf['pre']==p]
        print(f"{p}: {len(sub)}, 样例: {sub['plain'].head(3).tolist()}, 名称: {sub['code_name'].head(3).tolist()}")

    cf = load_cnfunds()
    cf['ticker'] = cf['ticker'].astype(str).str.zfill(6)
    listed = cf[cf['fundExchangeMarketCategory'].isin(['上交所上市','深交所上市'])]
    print("\n=== cnfunds 上市基金 ===")
    print("上市总数:", len(listed), "前缀分布:", listed['ticker'].str[:2].value_counts().head(10).to_dict())
    etf_like = listed[listed['ticker'].str[:2].isin(['51','15','56','58'])]
    print("上市且51/15/56/58:", len(etf_like))
    print("fundCategoryName:", etf_like['fundCategoryName'].value_counts(dropna=False).to_dict())

    # baostock 1640 未匹配 cnfunds 的，主要是哪些前缀
    bs_codes = set(etf['plain'])
    cf_codes = set(cf['ticker'])
    unmatched = etf[~etf['plain'].isin(cf_codes)]
    print("\n=== baostock 1640 未匹配 cnfunds 的构成 ===")
    print("未匹配总数:", len(unmatched), "前缀:", unmatched['pre'].value_counts().to_dict())
    print("未匹配样例(前15):", unmatched[['code','code_name']].head(15).values.tolist())
    print("未匹配中名称含ETF:", unmatched['code_name'].str.contains('ETF', na=False).sum())
    print("未匹配中名称含LOF/封闭:", unmatched['code_name'].str.contains('LOF|封闭', na=False, regex=True).sum())

    # cnfunds 有但 baostock 没有的 51/15/56/58
    cf_etf = cf[cf['ticker'].str[:2].isin(['51','15','56','58'])]
    print("\ncnfunds 51/15/56/58 总数:", len(cf_etf))
    print("cnfunds 该范围但 baostock 没有:", len(set(cf_etf['ticker']) - bs_codes))
