# -*- coding: utf-8 -*-
"""
T3 probe: 东财 jbgk 跟踪标的 -> 指数代码 映射实测
样本：588000 + 10 只 56/58 新标的 + 5 只 cnfunds 老标的
判定：命中率 >= 0.7 且 588000->000688 正确
"""
import os, re, ssl, time, random, urllib.request
import pandas as pd
import akshare as ak

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(ROOT, 'data')
UA = {'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64) Chrome/120'}
URL = 'https://fundf10.eastmoney.com/jbgk_{code}.html'


def fetch_tracked(code):
    ctx = ssl.create_default_context(); ctx.check_hostname = False; ctx.verify_mode = ssl.CERT_NONE
    req = urllib.request.Request(URL.format(code=code), headers=UA)
    with urllib.request.urlopen(req, timeout=20, context=ctx) as r:
        raw = r.read()
    html = raw.decode('utf-8', errors='replace')
    if '跟踪标的' not in html:
        try:
            html = raw.decode('gbk', errors='replace')
        except Exception:
            pass
    m = re.search(r'跟踪标的[^<]*</th>\s*<td[^>]*>(.*?)</td>', html, re.S)
    if not m:
        return None
    return re.sub(r'<[^>]+>', '', m.group(1)).strip()


def norm(s):
    if not isinstance(s, str):
        return ''
    for w in ['指数', '成份', '成分', '全指', '价格', '综合', '等权重', '（', '）', '(', ')', ' ', '·', '-']:
        s = s.replace(w, '')
    return s.strip()


ALIAS = {
    '上证科创板50': '000688', '科创板50': '000688', '科创50': '000688',
    '上证科创板100': '000698', '科创板100': '000698',
    '上证科创板200': '000699', '科创板200': '000699',
}


def match_code(tracked, idx_df):
    if not tracked:
        return None
    n = norm(tracked)
    for k, v in ALIAS.items():
        if norm(k) in n or n in norm(k):
            return v
    # 精确
    for _, row in idx_df.iterrows():
        if norm(row['display_name']) == n:
            return str(row['index_code'])
    # 包含
    best = None
    for _, row in idx_df.iterrows():
        dn = norm(row['display_name'])
        if dn and len(dn) >= 3 and (dn in n or n in dn):
            if best is None or len(dn) > len(norm(idx_df.loc[best, 'display_name'])):
                best = row.name
    return str(idx_df.loc[best, 'index_code']) if best is not None else None


if __name__ == '__main__':
    etf = pd.read_parquet(os.path.join(DATA, 'etf_list.parquet'))
    idx_df = ak.index_stock_info()
    print("指数库:", len(idx_df))

    new56 = etf[etf['code'].str[2:4] == '56']['code'].tolist()
    new58 = etf[etf['code'].str[2:4] == '58']['code'].tolist()
    random.seed(7)
    samples = ['sh588000']
    samples += random.sample(new56, 5) + random.sample(new58, 5)
    old = ['sh510300', 'sh512480', 'sz159915', 'sh510050', 'sh510500']
    samples += old
    samples = list(dict.fromkeys(samples))[:16]
    print("样本:", samples)

    hit, miss = 0, 0
    rows = []
    for code in samples:
        plain = code[2:]
        try:
            tracked = fetch_tracked(plain)
        except Exception as e:
            tracked = None
            print(f"{code}: 抓取失败 {type(e).__name__}")
        mc = match_code(tracked, idx_df)
        # 交叉：cnfunds 已有 index_code
        cf = etf.loc[etf['code'] == code, 'index_code']
        cf_val = cf.values[0] if len(cf) and pd.notna(cf.values[0]) else None
        ok = mc is not None
        hit += ok
        if not ok:
            miss += 1
        rows.append([code, tracked, mc, cf_val, ok])
        print(f"{code}: 跟踪标的={tracked!r} -> {mc}  (cnfunds={cf_val}) {'HIT' if ok else 'MISS'}")
        time.sleep(0.3)

    print(f"\n命中 {hit}/{len(samples)} = {hit/len(samples):.2f}")
    print("588000 ->", [r[2] for r in rows if r[0] == 'sh588000'])
    # 交叉验证：与 cnfunds 一致的
    agree = sum(1 for r in rows if r[3] and r[2] and str(r[2]) == str(r[3]))
    print(f"与 cnfunds 一致的样本: {agree} 只")
