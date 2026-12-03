# -*- coding: utf-8 -*-
"""验证 56/58 开头是否有日线：抽样各 15 只，短区间查询"""
import baostock as bs
import pandas as pd, time

def get_list():
    bs.login()
    rs = bs.query_all_stock(day="2026-11-13")
    rows = []
    while rs.next():
        rows.append(rs.get_row_data())
    df = pd.DataFrame(rows, columns=rs.fields)
    df['plain'] = df['code'].str.split('.').str[-1]
    df['pre'] = df['plain'].str[:2]
    return df

def has_data(code_full, start='2025-01-01'):
    rs = bs.query_history_k_data_plus(code_full, "date,close", start_date=start,
                                      end_date='2026-11-14', frequency='d', adjustflag='3')
    n = 0
    while rs.next():
        n += 1
    return n

if __name__ == "__main__":
    df = get_list()
    print("清单:", len(df))
    samples = {}
    for p, k in [('56', 15), ('58', 15), ('51', 10), ('15', 10)]:
        sub = df[df['pre']==p]
        samples[p] = sub.head(k)
        print(f"{p} 开头: {len(sub)} 只, 抽 {k}")

    for p, sub in samples.items():
        ok, empty, t0 = 0, 0, time.time()
        details = []
        for _, row in sub.iterrows():
            n = has_data(row['code'])
            if n > 0:
                ok += 1
                details.append((row['plain'], n))
            else:
                empty += 1
        print(f"{p}: 有数据 {ok}/{len(sub)}, 空 {empty}, 耗时 {time.time()-t0:.1f}s, 样例 {details[:5]}")
    bs.logout()
