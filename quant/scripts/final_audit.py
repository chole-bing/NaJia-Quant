# -*- coding: utf-8 -*-
"""最终盘点：manifest 全量对账 + 待清理项"""
import os, json, hashlib
import pandas as pd

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(ROOT, 'data')


def sha(p):
    h = hashlib.sha256()
    with open(p, 'rb') as f:
        for b in iter(lambda: f.read(1 << 20), b''):
            h.update(b)
    return h.hexdigest()


if __name__ == '__main__':
    man = json.load(open(os.path.join(DATA, '_manifest.json'), encoding='utf-8'))
    print("=" * 60)
    print("manifest.files 对账")
    ok = True
    for name, rec in man['files'].items():
        p = os.path.join(DATA, name)
        if not os.path.exists(p):
            print(f"  MISSING {name}")
            ok = False
            continue
        h = sha(p)
        sz = os.path.getsize(p)
        same = (h == rec['sha256'] and sz == rec['bytes'])
        ok &= same
        print(f"  {'MATCH' if same else 'DIFF '} {name}  rows={rec.get('rows')}  bytes={sz}")
    print("  ->", "全部一致" if ok else "存在不一致")

    print("\n" + "=" * 60)
    print("待清理项")
    items = []
    parts = os.path.join(DATA, '_parts')
    if os.path.isdir(parts):
        n = len([f for f in os.listdir(parts) if f.endswith('.parquet')])
        sz = sum(os.path.getsize(os.path.join(parts, f)) for f in os.listdir(parts))
        items.append(('_parts/（任务卡 P1.2 要求合并后删除）', n, sz))
    temps = ['_csindex_all.json', '_driver_state.json', 'etf_list_all.parquet',
             'etf_list_1221_backup.parquet', '_存量1221快照.json', '_cnfunds_raw.csv']
    for t in temps:
        p = os.path.join(DATA, t)
        if os.path.exists(p):
            items.append((t, 1, os.path.getsize(p)))
    for name, n, sz in items:
        print(f"  {name}: {n} 个文件, {sz/1e6:.2f} MB")

    print("\n" + "=" * 60)
    print("核心交付物")
    for n in ['etf_list.parquet', 'etf_daily.parquet', '_test/etf_daily_test.parquet',
              'etf_daily_full_archive.parquet', 'index_map.parquet', '_manifest.json']:
        p = os.path.join(DATA, n)
        if os.path.exists(p):
            print(f"  {n}: {os.path.getsize(p)/1e6:.2f} MB")
