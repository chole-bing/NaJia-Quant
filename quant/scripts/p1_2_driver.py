# -*- coding: utf-8 -*-
"""
P1.2 调度器：自动分批、卡死超时重起、断点续传
每批 10 只（任务卡：每进程只拉 10 只），单批超时 360s
"""
import os, sys, time, subprocess, glob, json

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(ROOT, 'data')
PARTS = os.path.join(DATA, '_parts')
BATCH = 10
BATCH_TIMEOUT = 360
MAX_RETRY = 3
STATE = os.path.join(DATA, '_driver_state.json')


def load_codes():
    import pandas as pd
    etf = pd.read_parquet(os.path.join(DATA, 'etf_list.parquet'))
    return etf['code'].tolist()


def is_done(code):
    return os.path.exists(os.path.join(PARTS, code + '.parquet')) or \
           os.path.exists(os.path.join(PARTS, code + '.empty'))


def first_pending(codes):
    for i, c in enumerate(codes):
        if not is_done(c):
            return i
    return -1


def progress(codes):
    n = sum(1 for c in codes if is_done(c))
    return n, len(codes)


def main():
    codes = load_codes()
    total = len(codes)
    retry = {}
    broken = []
    t_start = time.time()
    last_report = 0

    print(f"TOTAL {total}", flush=True)
    while True:
        start = first_pending(codes)
        if start < 0:
            print("ALL_DONE", flush=True)
            break
        key = start
        retry[key] = retry.get(key, 0) + 1
        if retry[key] > MAX_RETRY:
            broken.append(start)
            print(f"BROKEN_batch at index {start} (code {codes[start]})", flush=True)
            # 标记这 10 只 broken 跳过
            for c in codes[start:start + BATCH]:
                if not is_done(c):
                    open(os.path.join(PARTS, c + '.broken'), 'w').write('broken')
            continue

        cmd = [sys.executable, os.path.join(ROOT, 'scripts', 'p1_2_batch.py'), str(start), str(BATCH)]
        try:
            r = subprocess.run(cmd, timeout=BATCH_TIMEOUT, capture_output=True, text=True, encoding='utf-8', errors='replace')
            out = (r.stdout or '') + (r.stderr or '')
            if r.returncode != 0:
                print(f"[batch {start} rc={r.returncode}] {out.strip()[-500:]}", flush=True)
        except subprocess.TimeoutExpired:
            print(f"TIMEOUT batch at {start} (retry {retry[key]}/{MAX_RETRY})", flush=True)
            continue

        n_done, n = progress(codes)
        if n_done - last_report >= 50 or n_done == n:
            elapsed = (time.time() - t_start) / 60
            print(f"PROGRESS {n_done}/{n}  elapsed={elapsed:.1f}min", flush=True)
            last_report = n_done

    n_done, n = progress(codes)
    print(f"FINISH done={n_done}/{n} broken_batches={len(broken)} elapsed={(time.time()-t_start)/60:.1f}min", flush=True)
    with open(STATE, 'w', encoding='utf-8') as f:
        json.dump({'done': n_done, 'total': n, 'broken': broken}, f)


if __name__ == '__main__':
    main()
