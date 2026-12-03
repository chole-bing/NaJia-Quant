# -*- coding: utf-8 -*-
"""T3 probe v4: 子串匹配 + 科创板别名，最终命中率判定"""
import os, re, json, ssl, time, random, urllib.request
import pandas as pd

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(ROOT, 'data')
CACHE = os.path.join(DATA, '_csindex_all.json')
UA = {'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64) Chrome/120'}
EM = 'https://fundf10.eastmoney.com/jbgk_{code}.html'

ALIAS = {
    '上证科创板50': '000688', '科创板50': '000688', '科创50': '000688',
    '上证科创板100': '000698', '科创板100': '000698',
    '上证科创板200': '000699', '科创板200': '000699',
    '创业板': '399006', '创业板指': '399006',
}


def fetch_tracked(code):
    ctx = ssl.create_default_context(); ctx.check_hostname = False; ctx.verify_mode = ssl.CERT_NONE
    req = urllib.request.Request(EM.format(code=code), headers=UA)
    with urllib.request.urlopen(req, timeout=20, context=ctx) as r:
        html = r.read().decode('utf-8', errors='replace')
    m = re.search(r'跟踪标的[^<]*</th>\s*<td[^>]*>(.*?)</td>', html, re.S)
    return re.sub(r'<[^>]+>', '', m.group(1)).strip() if m else None


def norm(s):
    if not isinstance(s, str):
        return ''
    s = re.sub(r'[（(].*?[）)]', '', s)
    for w in ['指数', '成份', '成分', '全指', '等权重', ' ', '·']:
        s = s.replace(w, '')
    return s.strip()


def match(tracked, idx_norm, idx_by_name):
    n = norm(tracked)
    if not n:
        return None, 'no_tracked'
    # 1) 精确
    if n in idx_by_name and len(idx_by_name[n]) == 1:
        return idx_by_name[n][0][0], 'exact'
    # 2) 别名
    for k, v in ALIAS.items():
        kn = norm(k)
        if kn == n or kn in n:
            return v, 'alias'
    # 3) 子串：指数简名(>=4字) 是 tracked 的子串
    cands = []
    for name, lst in idx_by_name.items():
        if len(name) >= 4 and name in n and len(lst) == 1:
            cands.append((len(name), lst[0][0]))
    if cands:
        cands.sort(reverse=True)
        # 取最长，且必须唯一领先
        if len(cands) == 1 or cands[0][0] > cands[1][0]:
            return cands[0][1], 'substr'
    return None, 'no_match'


if __name__ == '__main__':
    rows = json.load(open(CACHE, encoding='utf-8'))
    idx_by_name = {}
    for r in rows:
        c = str(r.get('indexCode') or '').strip()
        nm = norm(str(r.get('indexName') or ''))
        if c and nm:
            idx_by_name.setdefault(nm, []).append((c, r.get('indexName')))
    print("指数库:", len(rows), "唯一名:", len(idx_by_name))

    etf = pd.read_parquet(os.path.join(DATA, 'etf_list.parquet'))
    new56 = etf[etf['code'].str[2:4] == '56']['code'].tolist()
    new58 = etf[etf['code'].str[2:4] == '58']['code'].tolist()
    random.seed(7)
    samples = ['sh588000'] + random.sample(new56, 5) + random.sample(new58, 5) + \
              ['sh510300', 'sh512480', 'sz159915', 'sh510050', 'sh510500']
    samples = list(dict.fromkeys(samples))

    hit = 0
    conflict = []
    for code in samples:
        try:
            tr = fetch_tracked(code[2:])
        except Exception:
            tr = None
        mc, how = match(tr, None, idx_by_name) if tr else (None, 'no_tracked')
        cf = etf.loc[etf['code'] == code, 'index_code']
        cfv = str(cf.values[0]) if len(cf) and pd.notna(cf.values[0]) else None
        ok = mc is not None
        hit += ok
        note = ''
        if mc and cfv and mc != cfv:
            note = f'  <<冲突 cnfunds={cfv}'
            conflict.append((code, mc, cfv))
        print(f"{code}: {tr!r} -> {mc} ({how}) cnfunds={cfv}{note}")
        time.sleep(0.2)
    print(f"\n命中 {hit}/{len(samples)} = {hit/len(samples):.2f}  冲突={len(conflict)}")
