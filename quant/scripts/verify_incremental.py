# -*- coding: utf-8 -*-
"""合并前后对比：存量 1221 只(51/15)数据是否被改动
用法: python verify_incremental.py before|after
"""
import os, sys, hashlib, json
import pandas as pd

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(ROOT, 'data')
SNAP = os.path.join(DATA, '_存量1221快照.json')


def subset_hash():
    df = pd.read_parquet(os.path.join(DATA, 'etf_daily.parquet'))
    df['date'] = pd.to_datetime(df['date'])
    sub = df[df['code'].str[2:4].isin(['51', '15'])].sort_values(['code', 'date']).reset_index(drop=True)
    cols = ['date', 'code', 'open', 'high', 'low', 'close', 'preclose', 'volume', 'amount', 'turn', 'pct_chg', 'adj_factor']
    sub = sub[cols]
    # 一次性对整个子集做行哈希，再整体哈希
    row_hashes = pd.util.hash_pandas_object(sub, index=False).values
    h = hashlib.sha256(row_hashes.tobytes()).hexdigest()
    return {'rows': int(len(sub)), 'codes': int(sub['code'].nunique()), 'sha256': h}


if __name__ == '__main__':
    mode = sys.argv[1] if len(sys.argv) > 1 else 'after'
    cur = subset_hash()
    print(f"[{mode}] 存量(51/15) rows={cur['rows']} codes={cur['codes']} sha256={cur['sha256']}")
    if mode == 'before':
        with open(SNAP, 'w', encoding='utf-8') as f:
            json.dump(cur, f)
        print("已保存快照 ->", SNAP)
    else:
        if os.path.exists(SNAP):
            old = json.load(open(SNAP, encoding='utf-8'))
            same = old['sha256'] == cur['sha256'] and old['rows'] == cur['rows']
            print(f"对比合并前: rows {old['rows']} vs {cur['rows']}, sha256 {'相同' if same else '不同'}")
            print("结论:", "PASS 存量未被改写" if same else "FAIL 存量被改动")
        else:
            print("无快照")
