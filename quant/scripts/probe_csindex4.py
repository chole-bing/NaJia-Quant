# -*- coding: utf-8 -*-
"""T3 probe v3: 中证官网 3020 指数全量 + 东财跟踪标的名称精确匹配"""
import os, re, json, ssl, time, random, urllib.request
import pandas as pd

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(ROOT, 'data')
CACHE = os.path.join(DATA, '_csindex_all.json')
UA = {'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64) Chrome/120',
      'Content-Type': 'application/json', 'Referer': 'https://www.csindex.com.cn/'}
URL = 'https://www.csindex.com.cn/csindex-home/index-list/query-index-item'
EM = 'https://fundf10.eastmoney.com/jbgk_{code}.html'


def load_csindex():
    if os.path.exists(CACHE):
        with open(CACHE, encoding='utf-8') as f:
            return json.load(f)
    ctx = ssl.create_default_context(); ctx.check_hostname = False; ctx.verify_mode = ssl.CERT_NONE
    body = json.dumps({
        "sorter": {"sortField": None, "sortOrder": None},
        "pager": {"pageNum": 1, "pageSize": 5000},
        "indexFilter": {"ifCustomized": None, "ifTracked": None, "ifWeightCapped": None,
                        "indexCompliance": None, "hotSpot": None, "indexClassify": None,
                        "currency": None, "region": None, "indexSeries": None},
    }).encode()
    req = urllib.request.Request(URL, data=body, headers=UA, method='POST')
    with urllib.request.urlopen(req, timeout=40, context=ctx) as r:
        j = json.loads(r.read().decode())
    rows = j['data']
    with open(CACHE, 'w', encoding='utf-8') as f:
        json.dump(rows, f, ensure_ascii=False)
    return rows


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


if __name__ == '__main__':
    rows = load_csindex()
    print("中证官网指数总数:", len(rows))
    by_norm = {}
    for r in rows:
        code = str(r.get('indexCode') or '').strip()
        name = str(r.get('indexName') or '').strip()
        if code and name:
            by_norm.setdefault(norm(name), []).append((code, name))
    print("唯一 norm 名称:", len(by_norm))
    for t in ['H30184', '000300', '399006', '000688']:
        hit = [r for r in rows if str(r.get('indexCode')) == t]
        print(f"  {t}: {hit[0]['indexName'] if hit else '不在中证库'}")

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
        n = norm(tr)
        cand = by_norm.get(n, [])
        mc = cand[0][0] if len(cand) == 1 else (sorted(cand)[0][0] if cand else None)
        cf = etf.loc[etf['code'] == code, 'index_code']
        cfv = str(cf.values[0]) if len(cf) and pd.notna(cf.values[0]) else None
        ok = mc is not None
        hit += ok
        note = ''
        if mc and cfv and mc != cfv:
            note = f'  <<冲突 cnfunds={cfv}'
            conflict.append((code, mc, cfv, tr))
        print(f"{code}: {tr!r} -> {mc} {'HIT' if ok else 'MISS'} cnfunds={cfv}{note}")
        time.sleep(0.2)
    print(f"\n命中 {hit}/{len(samples)} = {hit/len(samples):.2f}")
    print("冲突:", len(conflict), conflict[:3])
    print("588000 ->", [c for c in [None] if False] or '见上')
