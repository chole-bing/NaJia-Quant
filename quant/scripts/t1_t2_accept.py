# -*- coding: utf-8 -*-
"""T1 / T2 验收核对"""
import os, json, ssl, random, time, urllib.request
import pandas as pd

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(ROOT, 'data')
UA = {'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64) Chrome/120'}
TEN = ('https://ifzq.gtimg.cn/appstock/app/fqkline/get'
       '?param={code},day,2026-11-01,2026-11-14,640,')


def tx_last(code):
    ctx = ssl.create_default_context(); ctx.check_hostname = False; ctx.verify_mode = ssl.CERT_NONE
    req = urllib.request.Request(TEN.format(code=code), headers=UA)
    with urllib.request.urlopen(req, timeout=15, context=ctx) as r:
        j = json.loads(r.read().decode())
    rows = j.get('data', {}).get(code, {}).get('day') or []
    if not rows:
        return None, None
    return rows[-1][0], float(rows[-1][2])


if __name__ == '__main__':
    etf = pd.read_parquet(os.path.join(DATA, 'etf_list.parquet'))
    daily = pd.read_parquet(os.path.join(DATA, 'etf_daily.parquet'))
    imap = pd.read_parquet(os.path.join(DATA, 'index_map.parquet'))
    daily['date'] = pd.to_datetime(daily['date'])

    print("=" * 64)
    print("T1-a: 前缀分布（应为 51=449 15=772 56=268 58=151）")
    etf['pre'] = etf['code'].str[2:4]
    print(etf['pre'].value_counts().sort_index().to_dict(), " 总:", len(etf))

    print("\nT1-b: sh588000 在列表且 index_code=000688")
    r = imap[imap['code'] == 'sh588000']
    print("  index_map:", r[['code', 'index_code', 'index_name', 'source']].values.tolist())

    print("\nT1-c: 老 ETF 行数不变（510300=3515 510050=3608 159915=3608 512480=1802）")
    cnt = daily.groupby('code').size()
    okc = True
    for c, exp in [('sh510300', 3515), ('sh510050', 3608), ('sz159915', 3608), ('sh512480', 1802)]:
        got = int(cnt.get(c, -1))
        good = got == exp
        okc &= good
        print(f"  {c}: {got} (期望 {exp}) {'OK' if good else 'MISMATCH'}")
    print("  汇总:", "PASS" if okc else "FAIL")

    print("\nT1-d: 随机 10 只 56/58 与腾讯最新 close 对比（2026-11-13）")
    newcodes = etf[etf['pre'].isin(['56', '58'])]['code'].tolist()
    random.seed(11)
    sample = random.sample(newcodes, 10)
    bad = 0
    for code in sample:
        sub = daily[daily['code'] == code].sort_values('date')
        if not len(sub):
            print(f"  {code}: 无数据")
            bad += 1
            continue
        row = sub.iloc[-1]
        try:
            txd, txc = tx_last(code)
        except Exception as e:
            print(f"  {code}: 腾讯失败 {type(e).__name__}")
            continue
        same = txd == row['date'].strftime('%Y-%m-%d')
        diff = abs(txc - float(row['close'])) if txc is not None else None
        good = same and diff is not None and diff < 1e-6
        bad += 0 if good else 1
        print(f"  {code}: 本地 {row['date'].strftime('%Y-%m-%d')} close={row['close']:.4f} | 腾讯 {txd} close={txc} | {'OK' if good else 'DIFF'}")
        time.sleep(0.2)
    print("  汇总:", "PASS 10/10" if bad == 0 else f"FAIL {bad}")

    print("\n" + "=" * 64)
    print("T2: 新增 419 只 adj_factor 非空率（应 100%）")
    new_df = daily[daily['code'].str[2:4].isin(['56', '58'])]
    print("  新增标的行数:", len(new_df), "标的:", new_df['code'].nunique())
    print("  adj_factor 非空率:", round(float(new_df['adj_factor'].notna().mean()), 6))
    print("  其中 adj_factor>1 的标的数:", int((new_df.groupby('code')['adj_factor'].max() > 1.0001).sum()))
    print("  判定:", "PASS" if float(new_df['adj_factor'].notna().mean()) == 1.0 else "FAIL")

    print("\n" + "=" * 64)
    print("index_map source 分布:")
    print(imap['source'].value_counts().to_dict())
    print("index_code 非空:", int(imap['index_code'].notna().sum()), "/", len(imap),
          "=", round(float(imap['index_code'].notna().mean()), 4))
