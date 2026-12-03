# -*- coding: utf-8 -*-
"""按 code 列表拉取（单进程，最多 10 只），成功写 part 并删除 .empty"""
import os, sys, time, socket
import pandas as pd

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(ROOT, 'data')
PARTS = os.path.join(DATA, '_parts')

FIELDS = "date,open,high,low,close,preclose,volume,amount,turn,pctChg"
NUMCOLS = ['open', 'high', 'low', 'close', 'preclose', 'volume', 'amount', 'turn', 'pctChg']
socket.setdefaulttimeout(30)


def main():
    codes = sys.argv[1].split(',')
    import baostock as bs
    lg = bs.login()
    if lg.error_code != '0':
        print("LOGIN_FAIL", lg.error_msg, flush=True)
        sys.exit(1)
    ok, empty, err = 0, 0, 0
    try:
        for code in codes:
            if not code:
                continue
            part = os.path.join(PARTS, code + '.parquet')
            mark = os.path.join(PARTS, code + '.empty')
            if os.path.exists(part):
                if os.path.exists(mark):
                    os.remove(mark)
                ok += 1
                continue
            bscode = code[:2] + '.' + code[2:]
            t0 = time.time()
            try:
                rs = bs.query_history_k_data_plus(bscode, FIELDS,
                                                  start_date='2012-01-01', end_date='2026-11-14',
                                                  frequency='d', adjustflag='3')
                rows = []
                while rs.next():
                    rows.append(rs.get_row_data())
                if rows:
                    df = pd.DataFrame(rows, columns=rs.fields)
                    for c in NUMCOLS:
                        if c in df.columns:
                            df[c] = pd.to_numeric(df[c], errors='coerce')
                    df['date'] = pd.to_datetime(df['date'], errors='coerce')
                    df = df.rename(columns={'pctChg': 'pct_chg'})
                    df['code'] = code
                    df.to_parquet(part, index=False)
                    if os.path.exists(mark):
                        os.remove(mark)
                    ok += 1
                    print(f"RECOVER {code} rows={len(rows)} {time.time()-t0:.1f}s", flush=True)
                else:
                    empty += 1
                    print(f"STILL_EMPTY {code} {time.time()-t0:.1f}s", flush=True)
            except Exception as e:
                err += 1
                print(f"ERR {code} {type(e).__name__}: {e}", flush=True)
    finally:
        try:
            bs.logout()
        except Exception:
            pass
    print(f"BATCH_CODES_DONE ok={ok} empty={empty} err={err}", flush=True)


if __name__ == '__main__':
    main()
