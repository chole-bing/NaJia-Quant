# -*- coding: utf-8 -*-
"""
T3 probe v2: 收紧匹配，宁可 MISS 不可错
- 精确(norm) > 别名表 > 长名包含(>=5字)
- 与 cnfunds 已有的交叉验证，统计「正确命中/冲突/未命中」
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
    m = re.search(r'跟踪标的[^<]*</th>\s*<td[^>]*>(.*?)</td>', html, re.S)
    return re.sub(r'<[^>]+>', '', m.group(1)).strip() if m else None


def norm(s):
    if not isinstance(s, str):
        return ''
    s = re.sub(r'[（(].*?[）)]', '', s)
    for w in ['指数', '成份', '成分', '全指', '等权重', ' ', '·']:
        s = s.replace(w, '')
    return s.strip()


# 明确别名（科创板/创业板等，来自指数代码常识）
ALIAS = {
    '上证科创板50': '000688', '科创板50': '000688', '科创50': '000688',
    '上证科创板100': '000698', '科创板100': '000698',
    '上证科创板200': '000699', '科创板200': '000699',
    '创业板': '399006', '创业板指': '399006',
    '沪深300': '000300',
    '中证500': '000905',
    '中证1000': '000852',
    '上证50': '000016',
}


def match_code(tracked, idx_norm):
    if not tracked:
        return None, 'no_tracked'
    n = norm(tracked)
    # 1) 精确
    if n in idx_norm:
        codes = idx_norm[n]
        if len(codes) == 1:
            return codes[0], 'exact'
    # 2) 别名
    for k, v in ALIAS.items():
        if norm(k) == n:
            return v, 'alias'
    # 3) 长名包含（display 作为完整片段出现在 tracked 中，且 >=5 字，且唯一）
    cands = []
    for dn, codes in idx_norm.items():
        if len(dn) >= 5 and dn in n and len(codes) == 1:
            cands.append((len(dn), codes[0]))
    if cands:
        cands.sort(reverse=True)
        if len(cands) == 1 or cands[0][0] > cands[1][0]:
            return cands[0][1], 'contains'
    return None, 'no_match'


if __name__ == '__main__':
    etf = pd.read_parquet(os.path.join(DATA, 'etf_list.parquet'))
    idx_df = ak.index_stock_info()
    idx_df['index_code'] = idx_df['index_code'].astype(str)
    idx_norm = {}
    for _, r in idx_df.iterrows():
        idx_norm.setdefault(norm(r['display_name']), []).append(r['index_code'])

    new56 = etf[etf['code'].str[2:4] == '56']['code'].tolist()
    new58 = etf[etf['code'].str[2:4] == '58']['code'].tolist()
    random.seed(7)
    samples = ['sh588000'] + random.sample(new56, 5) + random.sample(new58, 5) + \
              ['sh510300', 'sh512480', 'sz159915', 'sh510050', 'sh510500']
    samples = list(dict.fromkeys(samples))

    stat = {'exact': 0, 'alias': 0, 'contains': 0, 'no_match': 0, 'no_tracked': 0}
    conflict = []
    agree = 0
    rows = []
    for code in samples:
        try:
            tr = fetch_tracked(code[2:])
        except Exception:
            tr = None
        mc, how = match_code(tr, idx_norm) if tr else (None, 'no_tracked')
        stat[how] += 1
        cf = etf.loc[etf['code'] == code, 'index_code']
        cfv = str(cf.values[0]) if len(cf) and pd.notna(cf.values[0]) else None
        if mc and cfv:
            if mc == cfv:
                agree += 1
            else:
                conflict.append((code, mc, cfv, tr))
        rows.append([code, tr, mc, how, cfv])
        print(f"{code}: {tr!r} -> {mc} ({how})  cnfunds={cfv}")
        time.sleep(0.25)

    hit = len(samples) - stat['no_match'] - stat['no_tracked']
    print(f"\n命中 = {hit}/{len(samples)} = {hit/len(samples):.2f}")
    print("方式分布:", stat)
    print("与 cnfunds 冲突:", len(conflict), conflict[:5])
    print("与 cnfunds 一致:", agree)
    print("588000 ->", [r[2] for r in rows if r[0] == 'sh588000'])
