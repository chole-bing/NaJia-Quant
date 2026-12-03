# -*- coding: utf-8 -*-
"""查 cnfunds listed 字段口径，定位「去重 1202 只 ETF」"""
import os, io, ssl, urllib.request
import pandas as pd

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(ROOT, 'data')
CACHE = os.path.join(DATA, '_cnfunds_raw.csv')
URL = "https://raw.githubusercontent.com/fxyz999/cnfunds/master/all_cn_funds_book.csv"

def get_raw():
    if os.path.exists(CACHE) and os.path.getsize(CACHE) > 1_000_000:
        with open(CACHE, 'rb') as f:
            return f.read()
    ctx = ssl.create_default_context(); ctx.check_hostname=False; ctx.verify_mode=ssl.CERT_NONE
    req = urllib.request.Request(URL, headers={'User-Agent':'Mozilla/5.0'})
    with urllib.request.urlopen(req, timeout=60, context=ctx) as r:
        raw = r.read()
    with open(CACHE, 'wb') as f:
        f.write(raw)
    return raw

if __name__ == '__main__':
    raw = get_raw()
    print("字节:", len(raw), "= %.2f MiB" % (len(raw)/1048576))
    cf = pd.read_csv(io.StringIO(raw.decode('utf-8-sig', errors='replace')))
    cf['ticker'] = cf['ticker'].astype(str).str.zfill(6)
    print("行数:", len(cf), "unique ticker:", cf['ticker'].nunique())
    print("\nlisted 取值:", cf['listed'].value_counts(dropna=False).to_dict())
    for v in [True, False]:
        sub = cf[cf['listed'] == v]
        print(f"listed={v}: rows={len(sub)} unique={sub['ticker'].nunique()}")

    lt = cf[cf['listed'] == True].drop_duplicates('ticker')
    print("\nlisted=True 去重后:", len(lt))
    print("  前缀:", lt['ticker'].str[:2].value_counts().head(12).to_dict())
    print("  fundCategoryName:", lt['fundCategoryName'].value_counts(dropna=False).to_dict())
    idx = lt['indexTicker'].notna() & (lt['indexTicker'].astype(str).str.strip()!='') & (lt['indexTicker'].astype(str).str.strip()!='--')
    print("  indexTicker 有效:", idx.sum(), "/", len(lt))

    # 名称含 ETF 且 listed
    e = cf[cf['name'].astype(str).str.contains('ETF', na=False) | cf['tickerName'].astype(str).str.contains('ETF', na=False)]
    print("\n名称含ETF: rows=", len(e), "unique=", e['ticker'].nunique())
    print("  listed分布:", e['listed'].value_counts(dropna=False).to_dict())
