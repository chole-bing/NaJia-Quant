# -*- coding: utf-8 -*-
"""
修复 baostock 2000 行截断：按年分段拉取后合并去重
用法: python fix_truncated.py <code>
每段查询次数少（<10），避免卡死
"""
import os, sys, socket
import pandas as pd

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(ROOT, 'data')
PARTS = os.path.join(DATA, '_parts')
FIELDS = "date,open,high,low,close,preclose,volume,amount,turn,pctChg"
NUMCOLS = ['open', 'high', 'low', 'close', 'preclose', 'volume', 'amount', 'turn', 'pctChg']
socket.setdefaulttimeout(30)

SEGMENTS = [
    ('2012-01-01', '2016-01-01'),
    ('2016-01-01', '2020-01-01'),
    ('2020-01-01', '2023-01-01'),
    ('2023-01-01', '2026-11-14'),
]


def main():
    code = sys.argv[1]
    import baostock as bs
    bs.login()
    frames = []
    try:
        for s, e in SEGMENTS:
            rs = bs.query_history_k_data_plus(code[:2] + '.' + code[2:], FIELDS,
                                              start_date=s, end_date=e,
                                              frequency='d', adjustflag='3')
            rows = []
            while rs.next():
                rows.append(rs.get_row_data())
            if rows:
                df = pd.DataFrame(rows, columns=rs.fields)
                frames.append(df)
                print(f"{code} {s}~{e}: {len(rows)}", flush=True)
            else:
                print(f"{code} {s}~{e}: 0", flush=True)
    finally:
        bs.logout()

    if not frames:
        print(f"{code} NO DATA", flush=True)
        return
    big = pd.concat(frames, ignore_index=True).drop_duplicates('date').sort_values('date')
    for c in NUMCOLS:
        big[c] = pd.to_numeric(big[c], errors='coerce')
    big['date'] = pd.to_datetime(big['date'])
    big = big.rename(columns={'pctChg': 'pct_chg'})
    big['code'] = code

    # 保留原 adj_factor（按日期对齐找回）
    part = os.path.join(PARTS, code + '.parquet')
    if os.path.exists(part):
        old = pd.read_parquet(part)
        old['date'] = pd.to_datetime(old['date'])
        if 'adj_factor' in old.columns:
            big = big.merge(old[['date', 'adj_factor']], on='date', how='left')
    if 'adj_factor' not in big.columns:
        big['adj_factor'] = 1.0
    else:
        big['adj_factor'] = big['adj_factor'].fillna(1.0)

    big.to_parquet(part, index=False)
    print(f"{code} FIXED rows={len(big)} {big['date'].min().date()}~{big['date'].max().date()}", flush=True)


if __name__ == '__main__':
    main()
