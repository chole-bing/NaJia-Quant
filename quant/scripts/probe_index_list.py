# -*- coding: utf-8 -*-
"""T3 probe 5: 找「指数名称 -> 指数代码」映射源"""
import inspect
import akshare as ak

if __name__ == '__main__':
    tests = [
        ('index_stock_info', lambda: ak.index_stock_info()),
        ('stock_zh_index_spot_sina', lambda: ak.stock_zh_index_spot_sina()),
        ('index_stock_cons_csindex_all', lambda: ak.index_stock_cons_csindex_all()),
    ]
    for name, fn in tests:
        print("=" * 60)
        print(name)
        try:
            sig = inspect.signature(fn) if not name.startswith('index_stock_info') else ''
            print("signature:", sig)
            df = fn()
            print("rows:", len(df), "columns:", list(df.columns))
            print(df.head(3).to_string()[:500])
        except Exception as e:
            print("FAIL:", type(e).__name__, str(e)[:200])
