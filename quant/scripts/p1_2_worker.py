# -*- coding: utf-8 -*-
"""
P1.2 区间 Worker：只处理 [start, end) 区间，每批 10 只（独立 login）
用法: python p1_2_worker.py <start> <end>
"""
import os, sys, time, subprocess, json

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(ROOT, 'data')
PARTS = os.path.join(DATA, '_parts')
BATCH = 10
BATCH_TIMEOUT = 360
MAX_RETRY = 4


def load_codes():
    import pandas as pd
    return pd.read_parquet(os.path.join(DATA, 'etf_list.parquet'))['code'].tolist()


def is_done(code):
    return os.path.exists(os.path.join(PARTS, code + '.parquet')) or \
           os.path.exists(os.path.join(PARTS, code + '.empty')) or \
           os.path.exists(os.path.join(PARTS, code + '.broken'))


def first_pending(codes, lo, hi):
    for i in range(lo, hi):
        if not is_done(codes[i]):
            return i
    return -1


def main():
    lo = int(sys.argv[1]) if len(sys.argv) > 1 else 0
    hi = int(sys.argv[2]) if len(sys.argv) > 2 else 1221
    codes = load_codes()
    hi = min(hi, len(codes))
    retry = {}
    print(f"WORKER {lo}-{hi}", flush=True)
    t0 = time.time()
    while True:
        start = first_pending(codes, lo, hi)
        if start < 0:
            print(f"WORKER_DONE {lo}-{hi}", flush=True)
            break
        retry[start] = retry.get(start, 0) + 1
        if retry[start] > MAX_RETRY:
            print(f"WORKER_BROKEN at {start} {codes[start]}", flush=True)
            for c in codes[start:min(start+BATCH, hi)]:
                if not is_done(c):
                    open(os.path.join(PARTS, c + '.broken'), 'w').write('broken')
            continue
        cmd = [sys.executable, os.path.join(ROOT, 'scripts', 'p1_2_batch.py'), str(start), str(BATCH)]
        try:
            subprocess.run(cmd, timeout=BATCH_TIMEOUT, capture_output=True, text=True,
                           encoding='utf-8', errors='replace')
        except subprocess.TimeoutExpired:
            print(f"WORKER_TIMEOUT {start} retry {retry[start]}", flush=True)
            continue
        nd = sum(1 for c in codes[lo:hi] if is_done(c))
        if nd % 50 < BATCH:
            print(f"WORKER {lo}-{hi} {nd}/{hi-lo} {(time.time()-t0)/60:.1f}min", flush=True)


if __name__ == '__main__':
    main()
