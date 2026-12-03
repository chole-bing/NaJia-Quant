# -*- coding: utf-8 -*-
"""对比 baostock adjustflag 1/2/3，判断前复权是否有效"""
import socket
import pandas as pd
import baostock as bs

socket.setdefaulttimeout(30)

if __name__ == '__main__':
    bs.login()
    out = {}
    for flag in ['1', '2', '3']:
        rs = bs.query_history_k_data_plus('sh.510300', 'date,close',
                                          start_date='2012-01-01', end_date='2026-11-14',
                                          frequency='d', adjustflag=flag)
        rows = []
        while rs.next():
            rows.append(rs.get_row_data())
        df = pd.DataFrame(rows, columns=rs.fields)
        df['date'] = pd.to_datetime(df['date'])
        df['close'] = pd.to_numeric(df['close'], errors='coerce')
        out[flag] = df.set_index('date')['close']
        print(f"flag={flag} rows={len(df)}")

    merged = pd.DataFrame(out)
    merged.columns = ['后复权_1', '前复权_2', '不复权_3']
    print("\n关键日期三个口径:")
    for d in ['2012-05-28', '2012-12-17', '2012-12-18', '2026-01-16', '2026-01-19', '2026-11-13']:
        if pd.Timestamp(d) in merged.index:
            print(d, merged.loc[pd.Timestamp(d)].to_dict())
    bs.logout()
