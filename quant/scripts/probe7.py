# -*- coding: utf-8 -*-
"""查 cnfunds unique ticker，确认 1221 来源；并测 baostock 单只拉取速度"""
import io, ssl, urllib.request, time
import pandas as pd

def load_cnfunds():
    url = "https://raw.githubusercontent.com/fxyz999/cnfunds/master/all_cn_funds_book.csv"
    ctx = ssl.create_default_context(); ctx.check_hostname=False; ctx.verify_mode=ssl.CERT_NONE
    req = urllib.request.Request(url, headers={'User-Agent':'Mozilla/5.0'})
    with urllib.request.urlopen(req, timeout=60, context=ctx) as r:
        raw = r.read()
    return pd.read_csv(io.StringIO(raw.decode('utf-8-sig', errors='replace')))

if __name__ == "__main__":
    cf = load_cnfunds()
    cf['ticker'] = cf['ticker'].astype(str).str.zfill(6)
    cf['pre'] = cf['ticker'].str[:2]
    for p in ['51','15','56','58']:
        sub = cf[cf['pre']==p]
        u = sub['ticker'].nunique()
        listed = sub[sub['fundExchangeMarketCategory'].isin(['上交所上市','深交所上市'])]
        print(f"cnfunds {p}: rows={len(sub)} unique={u} listed_unique={listed['ticker'].nunique()}")
    sub = cf[cf['pre'].isin(['51','15','56','58'])]
    print("全部 51/15/56/58: rows=", len(sub), "unique=", sub['ticker'].nunique())
    listed = sub[sub['fundExchangeMarketCategory'].isin(['上交所上市','深交所上市'])]
    print("  其中上市: rows=", len(listed), "unique=", listed['ticker'].nunique())

    # 重复 ticker 情况
    dup = sub[sub.duplicated('ticker', keep=False)]
    print("\n重复 ticker 行数:", len(dup), "涉及 ticker:", dup['ticker'].nunique())
    if len(dup):
        print("重复样例:", dup[['ticker','name','tickerName']].head(6).values.tolist())

    # baostock 单只拉取速度测试
    import baostock as bs
    bs.login()
    t0 = time.time()
    rs = bs.query_history_k_data_plus("sh.510300",
        "date,open,high,low,close,preclose,volume,amount,turn,pctChg",
        start_date='2012-01-01', end_date='2026-11-14', frequency='d', adjustflag='3')
    rows = []
    while rs.next():
        rows.append(rs.get_row_data())
    print(f"\n510300 拉取 {len(rows)} 行, 耗时 {time.time()-t0:.2f}s")
    print("末行:", rows[-1] if rows else None)
    # 588000
    t0 = time.time()
    rs = bs.query_history_k_data_plus("sh.588000",
        "date,open,high,low,close,preclose,volume,amount,turn,pctChg",
        start_date='2012-01-01', end_date='2026-11-14', frequency='d', adjustflag='3')
    rows2 = []
    while rs.next():
        rows2.append(rs.get_row_data())
    print(f"588000 拉取 {len(rows2)} 行, 耗时 {time.time()-t0:.2f}s, 首行 {rows2[0] if rows2 else None}")
    bs.logout()
