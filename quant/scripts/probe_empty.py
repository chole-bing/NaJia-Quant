# -*- coding: utf-8 -*-
"""抽查 empty 分片：用 baostock 直接查，判断是真无数据还是查询 bug"""
import os, glob, socket
import pandas as pd
import baostock as bs

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(ROOT, 'data')
PARTS = os.path.join(DATA, '_parts')
socket.setdefaulttimeout(30)

if __name__ == '__main__':
    empties = sorted(glob.glob(os.path.join(PARTS, '*.empty')))
    print("empty 总数:", len(empties))
    # 取前 12 个 + 特别关注的
    codes = [os.path.basename(p).replace('.empty', '') for p in empties]
    focus = ['sh512170', 'sh512480', 'sh510300']
    probes = []
    for c in focus:
        if c in codes:
            probes.append(c)
    probes += [c for c in codes if c not in probes][:12]

    bs.login()
    for code in probes:
        bscode = code[:2] + '.' + code[2:]
        for start in ['2012-01-01', '2024-01-01', '2026-01-01']:
            rs = bs.query_history_k_data_plus(bscode, 'date,close,turn',
                                              start_date=start, end_date='2026-11-14',
                                              frequency='d', adjustflag='3')
            rows = []
            while rs.next():
                rows.append(rs.get_row_data())
            print(f"{code} start={start} rows={len(rows)} err={rs.error_code}/{rs.error_msg}",
                  ("first=" + str(rows[0])) if rows else "")
            if rows:
                break
    bs.logout()
