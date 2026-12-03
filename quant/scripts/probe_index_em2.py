# -*- coding: utf-8 -*-
"""T3 probe 2: 东财指数基金列表 / 基金档案页跟踪标的"""
import inspect
import akshare as ak
import pandas as pd

if __name__ == '__main__':
    print("=" * 60)
    print("A) fund_info_index_em 签名")
    try:
        print(inspect.signature(ak.fund_info_index_em))
        src = inspect.getsource(ak.fund_info_index_em)
        print("--- source 前 40 行 ---")
        print("\n".join(src.splitlines()[:40]))
    except Exception as e:
        print("FAIL:", type(e).__name__, str(e)[:200])

    print("\n" + "=" * 60)
    print("B) fund_name_em（东财基金列表）")
    try:
        df = ak.fund_name_em()
        print("rows:", len(df), "columns:", list(df.columns))
        print(df.head(3).to_string())
    except Exception as e:
        print("FAIL:", type(e).__name__, str(e)[:200])
