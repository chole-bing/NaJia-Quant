# -*- coding: utf-8 -*-
"""T3 probe: 测东财/新浪 ETF 接口能否给出「跟踪指数」"""
import akshare as ak
import pandas as pd

if __name__ == '__main__':
    print("=" * 60)
    print("1) fund_etf_spot_em（东财 ETF 实时列表）")
    try:
        df = ak.fund_etf_spot_em()
        print("rows:", len(df))
        print("columns:", list(df.columns))
        print(df.head(3).to_string())
    except Exception as e:
        print("FAIL:", type(e).__name__, str(e)[:200])

    print("\n" + "=" * 60)
    print("2) fund_etf_category_sina（新浪 ETF 分类）")
    try:
        df2 = ak.fund_etf_category_sina(symbol="ETF基金")
        print("rows:", len(df2), "columns:", list(df2.columns))
        print(df2.head(3).to_string())
    except Exception as e:
        print("FAIL:", type(e).__name__, str(e)[:200])

    print("\n" + "=" * 60)
    print("3) fund_etf_spot_ths（同花顺）")
    try:
        df3 = ak.fund_etf_spot_ths()
        print("rows:", len(df3), "columns:", list(df3.columns))
        print(df3.head(2).to_string())
    except Exception as e:
        print("FAIL:", type(e).__name__, str(e)[:200])
