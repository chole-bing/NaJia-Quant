# -*- coding: utf-8 -*-
"""
P1.2 日线拉取 - 单批 Worker（每进程只拉 N 只，拉完退出）
用法: python p1_2_batch.py <start_index> <count>
落盘: data/_parts/{code}.parquet  | 无数据打标记 data/_parts/{code}.empty
"""
import os, sys, time, socket
import pandas as pd

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(ROOT, 'data')
PARTS = os.path.join(DATA, '_parts')
os.makedirs(PARTS, exist_ok=True)

FIELDS = "date,open,high,low,close,preclose,volume,amount,turn,pctChg"
NUMCOLS = ['open', 'high', 'low', 'close', 'preclose', 'volume', 'amount', 'turn', 'pctChg']

START_DATE = '2012-01-01'
END_DATE = '2026-11-14'

socket.setdefaulttimeout(30)   # 单次查询 30 秒无响应即抛


def bs_code(code):
    """sh510300 -> sh.510300"""
    return code[:2] + '.' + code[2:]


def main():
    start_i = int(sys.argv[1]) if len(sys.argv) > 1 else 0
    count = int(sys.argv[2]) if len(sys.argv) > 2 else 10

    etf = pd.read_parquet(os.path.join(DATA, 'etf_list.parquet'))
    codes = etf['code'].tolist()[start_i:start_i + count]
    if not codes:
        print("BATCH_EMPTY", flush=True)
        return

    import baostock as bs
    lg = bs.login()
    if lg.error_code != '0':
        print("LOGIN_FAIL", lg.error_msg, flush=True)
        sys.exit(1)

    done = 0
    try:
        for code in codes:
            part = os.path.join(PARTS, code + '.parquet')
            mark = os.path.join(PARTS, code + '.empty')
            if os.path.exists(part) or os.path.exists(mark):
                done += 1
                continue
            t0 = time.time()
            try:
                rs = bs.query_history_k_data_plus(
                    bs_code(code), FIELDS,
                    start_date=START_DATE, end_date=END_DATE,
                    frequency='d', adjustflag='3')
                rows = []
                while rs.next():
                    rows.append(rs.get_row_data())
                elapsed = time.time() - t0
                if rows:
                    df = pd.DataFrame(rows, columns=rs.fields)
                    for c in NUMCOLS:
                        if c in df.columns:
                            df[c] = pd.to_numeric(df[c], errors='coerce')
                    df['date'] = pd.to_datetime(df['date'], errors='coerce')
                    df = df.rename(columns={'pctChg': 'pct_chg'})
                    df['code'] = code
                    df.to_parquet(part, index=False)
                    print(f"OK {code} rows={len(rows)} {elapsed:.1f}s", flush=True)
                else:
                    open(mark, 'w').write('no_data')
                    print(f"EMPTY {code} {elapsed:.1f}s", flush=True)
            except Exception as e:
                print(f"ERR {code} {round(time.time()-t0,1)}s {type(e).__name__}: {e}", flush=True)
                # 不写标记，留在下一批重试
            done += 1
    finally:
        try:
            bs.logout()
        except Exception:
            pass
    print(f"BATCH_DONE {done}/{len(codes)}", flush=True)


if __name__ == '__main__':
    main()
