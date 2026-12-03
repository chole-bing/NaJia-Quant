# -*- coding: utf-8 -*-
"""复现「cnfunds 去重 1202 只 ETF」"""
import io, ssl, urllib.request
import pandas as pd

def load_cnfunds():
    url = "https://raw.githubusercontent.com/fxyz999/cnfunds/master/all_cn_funds_book.csv"
    ctx = ssl.create_default_context(); ctx.check_hostname=False; ctx.verify_mode=ssl.CERT_NONE
    req = urllib.request.Request(url, headers={'User-Agent':'Mozilla/5.0'})
    with urllib.request.urlopen(req, timeout=60, context=ctx) as r:
        raw = r.read()
    return pd.read_csv(io.StringIO(raw.decode('utf-8-sig', errors='replace'))), len(raw)

if __name__ == "__main__":
    cf, nbytes = load_cnfunds()
    print("文件字节:", nbytes, "行数:", len(cf))
    cf['ticker'] = cf['ticker'].astype(str).str.zfill(6)
    print("全表 unique ticker:", cf['ticker'].nunique())
    print("名称含 ETF 的行:", cf['name'].astype(str).str.contains('ETF', na=False).sum())
    e = cf[cf['name'].astype(str).str.contains('ETF', na=False) | cf['tickerName'].astype(str).str.contains('ETF', na=False)]
    print("名称/别名含 ETF 的 unique ticker:", e['ticker'].nunique())
    print("  前缀分布:", e['ticker'].str[:2].value_counts().head(12).to_dict())
    print("  fundExchangeMarketCategory:", e['fundExchangeMarketCategory'].value_counts(dropna=False).to_dict())
    print("  fundCategoryName:", e['fundCategoryName'].value_counts(dropna=False).to_dict())
    # indexTicker 有效
    idx = e['indexTicker'].notna() & (e['indexTicker'].astype(str).str.strip()!='') & (e['indexTicker'].astype(str).str.strip()!='--')
    print("  其中 indexTicker 有效:", idx.sum(), "/", len(e))
    # 去重后 indexTicker 有效
    eu = e.drop_duplicates('ticker')
    idxu = eu['indexTicker'].notna() & (eu['indexTicker'].astype(str).str.strip()!='') & (eu['indexTicker'].astype(str).str.strip()!='--')
    print("  去重后:", len(eu), "只, indexTicker 有效:", idxu.sum())

    # 按 fundCategoryName 统计（P0 说 股票871/债券64/商品9/贵金属15/货币34）
    print("\n去重后 fundCategoryName 分布:")
    print(eu['fundCategoryName'].value_counts(dropna=False).to_string())
