# -*- coding: utf-8 -*-
"""
P1.2 合并：_parts/*.parquet -> etf_daily.parquet（长表）
字段: date, code, open, high, low, close, preclose, volume, amount, turn, pct_chg, adj_factor
"""
import os, sys, time, glob
import pandas as pd

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(ROOT, 'data')
PARTS = os.path.join(DATA, '_parts')
COLS = ['date', 'code', 'open', 'high', 'low', 'close', 'preclose',
        'volume', 'amount', 'turn', 'pct_chg', 'adj_factor']


def main():
    etf = pd.read_parquet(os.path.join(DATA, 'etf_list.parquet'))
    codes = etf['code'].tolist()
    frames = []
    missing = []
    t0 = time.time()
    for i, code in enumerate(codes):
        p = os.path.join(PARTS, code + '.parquet')
        if not os.path.exists(p):
            missing.append(code)
            continue
        df = pd.read_parquet(p)
        df['code'] = code
        for c in COLS:
            if c not in df.columns:
                df[c] = pd.NA
        frames.append(df[COLS])
        if (i + 1) % 200 == 0:
            print(f"MERGE {i+1}/{len(codes)} rows={sum(len(f) for f in frames)}", flush=True)

    print(f"读入 {len(frames)} 只, 缺 {len(missing)} 只", flush=True)
    if missing:
        print("缺失:", missing[:20], flush=True)

    big = pd.concat(frames, ignore_index=True)
    # 类型
    big['date'] = pd.to_datetime(big['date'], errors='coerce')
    for c in ['open', 'high', 'low', 'close', 'preclose', 'volume', 'amount', 'turn', 'pct_chg', 'adj_factor']:
        big[c] = pd.to_numeric(big[c], errors='coerce')
    big = big.sort_values(['date', 'code']).reset_index(drop=True)

    out = os.path.join(DATA, 'etf_daily.parquet')
    big.to_parquet(out, index=False)
    print(f"写出 {out}", flush=True)
    print(f"总行数={len(big)} 标的数={big['code'].nunique()} 日期范围={big['date'].min()} ~ {big['date'].max()}", flush=True)
    print(f"内存={big.memory_usage(deep=True).sum()/1e6:.1f}MB 耗时={(time.time()-t0)/60:.1f}min", flush=True)

    # 顺带回填 etf_list.list_date 并写回
    ld = big.groupby('code')['date'].min()
    etf['list_date'] = etf['code'].map(ld)
    etf.to_parquet(os.path.join(DATA, 'etf_list.parquet'), index=False)
    print("已回填 etf_list.list_date", flush=True)


if __name__ == '__main__':
    main()
