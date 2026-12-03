# -*- coding: utf-8 -*-
"""
重拉 empty 分片（单进程串行，避免并发返回空）
子进程: python p1_2_batch_codes.py code1,code2,...
"""
import os, sys, time, subprocess, glob, json

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(ROOT, 'data')
PARTS = os.path.join(DATA, '_parts')
BATCH = 10
BATCH_TIMEOUT = 400


def main():
    empties = sorted(glob.glob(os.path.join(PARTS, '*.empty')))
    codes = [os.path.basename(p).replace('.empty', '') for p in empties]
    print("EMPTY 待重拉:", len(codes), flush=True)

    t0 = time.time()
    round_no = 0
    while codes:
        round_no += 1
        chunk = codes[:BATCH]
        cmd = [sys.executable, os.path.join(ROOT, 'scripts', 'p1_2_batch_codes.py'), ','.join(chunk)]
        try:
            r = subprocess.run(cmd, timeout=BATCH_TIMEOUT, capture_output=True, text=True,
                               encoding='utf-8', errors='replace')
            out = (r.stdout or '').strip()
            print(out[-800:] if out else f"[no out rc={r.returncode}]", flush=True)
        except subprocess.TimeoutExpired:
            print(f"TIMEOUT {chunk[:2]}...", flush=True)

        # 重新扫描剩余 empty（子进程成功会删掉标记）
        done_now = sum(1 for c in chunk if not os.path.exists(os.path.join(PARTS, c + '.empty')))
        print(f"ROUND {round_no}: recovered {done_now}/{len(chunk)}  total_empty_left={len(glob.glob(os.path.join(PARTS,'*.empty')))}", flush=True)
        empties = sorted(glob.glob(os.path.join(PARTS, '*.empty')))
        codes = [os.path.basename(p).replace('.empty', '') for p in empties]
        # 防止死循环：未恢复太多就停
        if round_no > 40:
            print("ROUND LIMIT", flush=True)
            break

    left = len(glob.glob(os.path.join(PARTS, '*.empty')))
    print(f"RETRY_DONE left_empty={left} elapsed={(time.time()-t0)/60:.1f}min", flush=True)


if __name__ == '__main__':
    main()
