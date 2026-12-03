# -*- coding: utf-8 -*-
"""深入探查：cnfunds 里 ETF 的口径、1221 可能来源"""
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
    print("cnfunds 总:", len(cf))
    print("\nfundCategoryName 取值分布:")
    print(cf['fundCategoryName'].value_counts(dropna=False).to_string())
    print("\nfundAssetalCategory 分布:")
    print(cf['fundAssetalCategory'].value_counts(dropna=False).to_string())
    print("\nfundExchangeMarketCategory 分布:")
    print(cf['fundExchangeMarketCategory'].value_counts(dropna=False).to_string())

    # cnfunds 里 51/15/56/58 开头数量
    cf['pre'] = cf['ticker'].str[:2]
    for p in ['51','15','56','58']:
        sub = cf[cf['pre']==p]
        print(f"\ncnfunds {p}开头: {len(sub)}")
        if p in ('51','15'):
            print("  fundCategoryName:", sub['fundCategoryName'].value_counts(dropna=False).to_dict())

    # baostock 51/15/56/58 与 cnfunds 交集
    bs = load_bs_list()
    bs['plain'] = bs['code'].str.split('.').str[-1]
    bs['pre'] = bs['plain'].str[:2]
    etf = bs[bs['pre'].isin(['51','15','56','58'])]
    covered = etf[etf['plain'].isin(set(cf['ticker']))]
    print(f"\nbaostock 51/15/56/58={len(etf)}, cnfunds 覆盖={len(covered)}")
    print("未覆盖的样例:", etf[~etf['plain'].isin(set(cf['ticker']))]['code_name'].head(10).tolist())
    # 未覆盖里名称含 ETF 的
    not_cov = etf[~etf['plain'].isin(set(cf['ticker']))]
    print("未覆盖且名称含ETF:", not_cov['code_name'].str.contains('ETF', na=False).sum())
