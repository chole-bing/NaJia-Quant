# -*- coding: utf-8 -*-
"""DoD 七条逐项核验（任务卡 §五）"""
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
    print("=" * 66)
    print("DoD 1: 文件是否都在 data/")
    need = ['etf_list.parquet', 'etf_daily.parquet', 'index_map.parquet',
            '_manifest.json', '_qa_report.md']
    ok1 = True
    for n in need:
        p = os.path.join(DATA, n)
        e = os.path.exists(p)
        ok1 &= e
        print(f"  {'OK ' if e else 'MISS'} {n}" + (f"  {os.path.getsize(p)}B" if e else ""))
    print("  ->", "PASS" if ok1 else "FAIL")

    etf = pd.read_parquet(os.path.join(DATA, 'etf_list.parquet'))
    daily = pd.read_parquet(os.path.join(DATA, 'etf_daily.parquet'))
    daily['date'] = pd.to_datetime(daily['date'])

    print("=" * 66)
    print("DoD 1b: 字段名与任务卡 §二 一致")
    print("  etf_list 列:", list(etf.columns))
    print("      期望: code,name,list_date,category,index_code,index_name,exchange,is_cross_border")
    print("  etf_daily 列:", list(daily.columns))
    print("      期望: date,code,open,high,low,close,preclose,volume,amount,turn,pct_chg,adj_factor")

    print("=" * 66)
    print(f"DoD 2: etf_daily 行数 >= 250万  | 实际 {len(daily):,}  | {'PASS' if len(daily)>=2500000 else 'FAIL'}")
    print(f"       code 去重 >= 1150        | 实际 {daily['code'].nunique()}   | {'PASS' if daily['code'].nunique()>=1150 else 'FAIL'}")

    print("=" * 66)
    tn = float(daily['turn'].notna().mean())
    print(f"DoD 3: turn 非空率 >= 0.95      | 实际 {tn:.5f} | {'PASS' if tn>=0.95 else 'FAIL'}")

    print("=" * 66)
    r = daily[(daily['code'] == 'sh510300') & (daily['date'] == pd.Timestamp('2026-11-13'))]
    if len(r):
        r = r.iloc[0]
        ok4 = abs(r['close'] - 4.0830) < 1e-6 and abs(r['turn'] - 1.857471) < 1e-6
        print(f"DoD 4: 510300@2026-11-13 close={r['close']} turn={r['turn']} | {'PASS' if ok4 else 'FAIL'}")
    else:
        print("DoD 4: FAIL 未找到")

    print("=" * 66)
    man = json.load(open(os.path.join(DATA, '_manifest.json'), encoding='utf-8'))
    tc = man['qa']['tencent_crosscheck']
    print(f"DoD 5: 腾讯对账最大误差 < 0.001 | 实际 {tc['max_err']} ({tc['compared']}点) | {'PASS' if tc['pass'] else 'FAIL'}")

    print("=" * 66)
    qa = man['qa']
    print("DoD 6: qa_report 六项均有结论")
    for k in ['row_completeness', 'price_continuity', 'zero_volume', 'field_missing',
              'adj_alignment', 'tencent_crosscheck']:
        print(f"  {'PASS' if qa[k]['pass'] else 'FAIL'} {k}")

    print("=" * 66)
    print("DoD 7: manifest 源可追溯")
    for s, v in man['sources'].items():
        print(f"  {s}: url={str(v.get('url'))[:60]}... sha256={str(v.get('sha256'))[:16]}")
    print("  files sha256 齐全:", all('sha256' in v for v in man['files'].values()))

    print("=" * 66)
    print("_manifest.json sha256 =", sha(os.path.join(DATA, '_manifest.json')))
    print("etf_list  index_code 非空率 =", round(float(etf['index_code'].notna().mean()), 4),
          "(任务卡要求 >=0.85)")
