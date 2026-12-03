# -*- coding: utf-8 -*-
"""统计被 2000 行截断的 code，并检查 ret_spikes 来源"""
import os
import pandas as pd

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(ROOT, 'data')

if __name__ == '__main__':
    daily = pd.read_parquet(os.path.join(DATA, 'etf_daily.parquet'))
    daily['date'] = pd.to_datetime(daily['date'])
    cnt = daily.groupby('code').size()

    print("=== 恰好 2000 行的 code ===")
    eq2000 = cnt[cnt == 2000]
    print("数量:", len(eq2000))
    print(eq2000.to_string())

    print("\n=== 其他可疑整数行数 ===")
    for n in [1000, 1500, 2500, 3000]:
        c = cnt[cnt == n]
        if len(c):
            print(f"{n} 行: {len(c)} 只 -> {c.index.tolist()[:10]}")

    print("\n=== 数据截止日期异常（< 2026-11-01）的 code ===")
    last = daily.groupby('code')['date'].max()
    stale = last[last < pd.Timestamp('2026-11-01')]
    print("数量:", len(stale))
    print(stale.sort_values().head(30).to_string())

    print("\n=== ret_spikes (>20% close 环比) 来源 ===")
    d = daily.sort_values(['code', 'date']).copy()
    d['ret'] = d.groupby('code')['close'].pct_change()
    sp = d[d['ret'].abs() > 0.20]
    print("总数:", len(sp))
    print("按年份:", sp['date'].dt.year.value_counts().sort_index().to_dict())
    print("按 code 前10:", sp.groupby('code').size().sort_values(ascending=False).head(10).to_dict())
    print("前 10 行:")
    print(sp[['code', 'date', 'close', 'preclose', 'turn']].head(10).to_string())
