# -*- coding: utf-8 -*-
"""T3 probe 3: fund_info_index_em 是否含跟踪指数"""
import akshare as ak
import pandas as pd

if __name__ == '__main__':
    for sym in ['沪深指数', '行业主题', '全部']:
        try:
            df = ak.fund_info_index_em(symbol=sym, indicator='被动指数型')
            print(f"[{sym}] rows={len(df)} columns={list(df.columns)}")
            print(df.head(3).to_string()[:800])
            print()
        except Exception as e:
            print(f"[{sym}] FAIL: {type(e).__name__}: {str(e)[:200]}")
