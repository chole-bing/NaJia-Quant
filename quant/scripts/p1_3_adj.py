# -*- coding: utf-8 -*-
"""
P1.3 复权因子：新浪 hfq.js 分红事件 -> 后复权因子 adj_factor
写入每个 _parts/{code}.parquet 的 adj_factor 列

算法：
  按日期升序排列事件，D_i = u_i - u_{i-1}（首条 u_prev=0）
  P_prev = 除权日前一交易日的不复权收盘
  factor_i = P_prev / (P_prev - D_i)
  adj_factor(t) = prod_{i: d_i <= t} factor_i
  前复权价 = 不复权价 * adj_factor(t) / adj_factor(latest)
"""
import os, re, json, time, urllib.request, ssl, sys
import pandas as pd
import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(ROOT, 'data')
PARTS = os.path.join(DATA, '_parts')
SINA = 'https://finance.sina.com.cn/realstock/company/{code}/hfq.js'
UA = {'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64) Chrome/120'}


def fetch_events(code, retries=3):
    """返回 data 列表 [{d,f,s,u}]，失败返回 None"""
    ctx = ssl.create_default_context(); ctx.check_hostname = False; ctx.verify_mode = ssl.CERT_NONE
    for attempt in range(retries):
        try:
            req = urllib.request.Request(SINA.format(code=code), headers=UA)
            with urllib.request.urlopen(req, timeout=20, context=ctx) as r:
                raw = r.read()
            txt = raw.decode('gbk', errors='replace')
            i = txt.find('{')
            if i < 0:
                return []
            obj, _ = json.JSONDecoder().raw_decode(txt[i:])
            return obj.get('data', [])
        except Exception as e:
            if attempt == retries - 1:
                return ('ERROR', type(e).__name__, str(e)[:80])
            time.sleep(1.2)
    return ('ERROR', 'unknown', '')


def compute_adj(df, events):
    """df 需含 date(date), close(float)，返回 adj_factor Series + 校验信息"""
    df = df.sort_values('date').reset_index(drop=True)
    dts = pd.to_datetime(df['date']).values.astype('datetime64[ns]')
    close = df['close'].astype(float).values
    n = len(df)
    adj = np.ones(n, dtype=float)

    # 解析事件
    ev = []
    for e in events:
        try:
            d = pd.to_datetime(e['d'])
            u = float(e['u'])
        except Exception:
            continue
        if d.year < 1990:
            continue
        ev.append((d, u))
    ev.sort()
    if not ev or n == 0:
        return pd.Series(adj, index=df.index), {'n_events': len(ev), 'applied': 0}

    # 差分得每次分红
    items = []
    prev_u = 0.0
    for d, u in ev:
        D = u - prev_u
        prev_u = u
        items.append((np.datetime64(d.to_datetime64()), D))

    # 每个除权日的复权系数
    factors = []
    applied, skipped = 0, 0
    for d64, D in items:
        if not (D > 0):
            skipped += 1
            continue
        idx = int(np.searchsorted(dts, d64, side='left')) - 1   # 前一交易日
        if idx < 0:
            skipped += 1
            continue
        p_prev = close[idx]
        if not (p_prev > D) or not np.isfinite(p_prev):
            skipped += 1
            continue
        factors.append((d64, p_prev / (p_prev - D)))
        applied += 1

    # 累积
    acc = 1.0
    fi = 0
    for i in range(n):
        while fi < len(factors) and factors[fi][0] <= dts[i]:
            acc *= factors[fi][1]
            fi += 1
        adj[i] = acc

    return pd.Series(adj, index=df.index), {'n_events': len(ev), 'applied': applied, 'skipped': skipped}


def main():
    only = sys.argv[1] if len(sys.argv) > 1 else None   # 指定单只 code 调试
    prefix_arg = sys.argv[2] if len(sys.argv) > 2 else None   # 前缀过滤，如 "56,58"
    if only == 'all':
        only = None
    etf = pd.read_parquet(os.path.join(DATA, 'etf_list.parquet'))
    codes = etf['code'].tolist()
    if only:
        codes = [only]
    elif prefix_arg:
        pf = [p.strip() for p in prefix_arg.split(',') if p.strip()]
        codes = [c for c in codes if c[2:4] in pf]
    print(f"处理 {len(codes)} 只 (only={only}, prefix={prefix_arg})", flush=True)

    ok = 0
    no_hfq = 0
    err = 0
    t0 = time.time()
    for i, code in enumerate(codes):
        part = os.path.join(PARTS, code + '.parquet')
        if not os.path.exists(part):
            continue
        try:
            events = fetch_events(code)
            if isinstance(events, tuple) and events and events[0] == 'ERROR':
                err += 1
                print(f"ERR_HFQ {code} {events[1]} {events[2]}", flush=True)
                continue
            if events is None or len(events) == 0:
                no_hfq += 1
                events = []
            df = pd.read_parquet(part)
            adj, info = compute_adj(df, events)
            df2 = df.copy()
            df2['adj_factor'] = adj.values
            df2.to_parquet(part, index=False)
            ok += 1
            if only or (i % 200 == 0):
                print(f"ADJ {code} events={info['n_events']} applied={info['applied']} last_adj={adj.values[-1]:.6f}", flush=True)
        except Exception as e:
            err += 1
            print(f"ERR {code} {type(e).__name__}: {e}", flush=True)
        if (i + 1) % 100 == 0:
            print(f"PROGRESS {i+1}/{len(codes)} {(time.time()-t0)/60:.1f}min ok={ok} no_hfq={no_hfq} err={err}", flush=True)

    print(f"DONE ok={ok} no_hfq={no_hfq} err={err} elapsed={(time.time()-t0)/60:.1f}min", flush=True)


if __name__ == '__main__':
    main()
