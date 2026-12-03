# -*- coding: utf-8 -*-
"""探查 1221 口径：1640 只中名称含 ETF 多少；cnfunds 完整列名与匹配"""
import sys, datetime, urllib.request, ssl
import io
import pandas as pd

def load_baostock_list():
    import baostock as bs
    lg = bs.login()
    rs = bs.query_all_stock(day="2026-11-13")
    rows = []
    while rs.next():
        rows.append(rs.get_row_data())
    bs.logout()
    df = pd.DataFrame(rows, columns=rs.fields)
    return df

def load_cnfunds():
    url = "https://raw.githubusercontent.com/fxyz999/cnfunds/master/all_cn_funds_book.csv"
    ctx = ssl.create_default_context(); ctx.check_hostname=False; ctx.verify_mode=ssl.CERT_NONE
    req = urllib.request.Request(url, headers={'User-Agent':'Mozilla/5.0'})
    with urllib.request.urlopen(req, timeout=60, context=ctx) as r:
        raw = r.read()
    text = raw.decode('utf-8-sig', errors='replace')
    return pd.read_csv(io.StringIO(text)), text

if __name__ == "__main__":
    bsdf = load_baostock_list()
    print("baostock 总:", len(bsdf), "列:", list(bsdf.columns))
    # code 形如 sh.510300
    bsdf['plain'] = bsdf['code'].str.split('.').str[-1]
    bsdf['pre'] = bsdf['plain'].str[:2]
    etf_pre = bsdf[bsdf['pre'].isin(['51','15','56','58'])]
    print("51/15/56/58 开头:", len(etf_pre))
    # 名称含 ETF
    n_etf_name = etf_pre['code_name'].str.contains('ETF', na=False).sum()
    print("其中名称含 ETF:", n_etf_name)
    print("top 名称样例:", etf_pre['code_name'].head(10).tolist())

    cf, text = load_cnfunds()
    print("\ncnfunds 行数:", len(cf), "列数:", len(cf.columns))
    print("完整列名:", list(cf.columns))
    # 看 ticker 与 1640 的匹配
    cf['ticker'] = cf['ticker'].astype(str).str.zfill(6)
    match = etf_pre['plain'].isin(set(cf['ticker']))
    print("cnfunds 覆盖 1640 中:", match.sum(), "/", len(etf_pre))
    print("匹配上的样例:", cf[cf['ticker'].isin(etf_pre['plain'].head(5))][['ticker','name','fundAssetalCategory','fundExchangeMarketCategory','listed','indexName','indexTicker']].to_string())
