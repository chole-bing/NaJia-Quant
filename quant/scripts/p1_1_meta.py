# -*- coding: utf-8 -*-
"""
P1.1 元数据：baostock 全市场清单筛 ETF + cnfunds 补 category/index
输出 quant/data/etf_list.parquet

口径说明（2026-11-15 实测）：
  baostock query_all_stock(2026-11-13) 共 7451 条
  51 开头 449 + 15 开头 772 = 1221  <-- 任务卡的 1221 即此口径
  56 开头 268 + 58 开头 151 为新发 ETF（当前全量 1640），任务卡写卡时未更新
"""
import os, io, sys, ssl, urllib.request, datetime, hashlib, json
import pandas as pd

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(ROOT, 'data')
os.makedirs(DATA, exist_ok=True)

PREFIXES = sys.argv[1].split(',') if len(sys.argv) > 1 else ['51', '15']
OUTNAME = 'etf_list.parquet' if PREFIXES == ['51', '15'] else 'etf_list_all.parquet'

CNFUNDS_URL = "https://raw.githubusercontent.com/fxyz999/cnfunds/master/all_cn_funds_book.csv"
CNFUNDS_CACHE = os.path.join(DATA, '_cnfunds_raw.csv')

CROSS_KW = ['恒生', '纳指', '纳斯达克', '标普', '日经', '德国', '法国', '港股', '中概',
            '亚太', '东南亚', '沙特', '越南', '道琼斯', '美国', '日本', '欧洲', '英国',
            '韩国', '印度', '巴西', '俄罗斯', '台湾', '海合', '中东', '新兴市场', '全球']


def get_cnfunds_raw():
    if os.path.exists(CNFUNDS_CACHE) and os.path.getsize(CNFUNDS_CACHE) > 1_000_000:
        with open(CNFUNDS_CACHE, 'rb') as f:
            return f.read()
    ctx = ssl.create_default_context(); ctx.check_hostname = False; ctx.verify_mode = ssl.CERT_NONE
    req = urllib.request.Request(CNFUNDS_URL, headers={'User-Agent': 'Mozilla/5.0'})
    with urllib.request.urlopen(req, timeout=60, context=ctx) as r:
        raw = r.read()
    with open(CNFUNDS_CACHE, 'wb') as f:
        f.write(raw)
    return raw


def get_bs_list(day=None):
    import baostock as bs
    lg = bs.login()
    assert lg.error_code == '0', lg.error_msg
    try:
        if day is None:
            for back in range(0, 8):
                d = (datetime.date.today() - datetime.timedelta(days=back)).strftime('%Y-%m-%d')
                rs = bs.query_all_stock(day=d)
                rows = []
                while rs.next():
                    rows.append(rs.get_row_data())
                if rows:
                    day = d
                    break
        else:
            rs = bs.query_all_stock(day=day)
            rows = []
            while rs.next():
                rows.append(rs.get_row_data())
        return pd.DataFrame(rows, columns=rs.fields), day
    finally:
        bs.logout()


def map_category(cat):
    if not isinstance(cat, str):
        return '其他'
    c = cat.strip()
    if c == '股票':
        return '股票'
    if c in ('债券', '偏债', '纯债', '短期纯债', '长期纯债', '同业存单'):
        return '债券'
    if c == '可转债':
        return '可转债'
    if c == '货币':
        return '货币'
    if c in ('商品', '贵金属', '黄金', '商品期货'):
        return '商品'
    if c in ('偏股', '偏股混合', '混合', '平衡混合', '灵活配置'):
        return '股票' if '股' in c else '其他'
    return '其他'


def is_cross(name):
    return isinstance(name, str) and any(k in name for k in CROSS_KW)


if __name__ == '__main__':
    bsdf, used_day = get_bs_list()
    print("baostock 清单日期:", used_day, "总数:", len(bsdf))

    bsdf['plain'] = bsdf['code'].str.split('.').str[-1]
    bsdf['prefix'] = bsdf['code'].str.split('.').str[0]
    bsdf['pre2'] = bsdf['plain'].str[:2]

    print("\n各前缀数量（51/15/56/58）:")
    for p in ['51', '15', '56', '58']:
        print(f"  {p}: {(bsdf['pre2']==p).sum()}", end='')
    print()
    print("  51+15 =", int((bsdf['pre2']=='51').sum() + (bsdf['pre2']=='15').sum()))
    print("  51+15+56+58 =", int(bsdf['pre2'].isin(['51','15','56','58']).sum()))

    etf = bsdf[bsdf['pre2'].isin(PREFIXES)].copy()
    etf['code'] = etf['prefix'] + etf['plain']
    etf['exchange'] = etf['prefix'].str.upper()
    etf['name'] = etf['code_name']
    print("\n本次取前缀:", PREFIXES, "-> 行数:", len(etf))

    # 名称含 ETF 检查
    n_etf = etf['name'].str.contains('ETF', na=False).sum()
    print("  名称含 ETF:", n_etf, "/", len(etf))
    non_etf = etf[~etf['name'].str.contains('ETF', na=False)]
    if len(non_etf):
        print("  非 ETF 样例:", non_etf[['code','name']].head(10).values.tolist())

    # cnfunds
    raw = get_cnfunds_raw()
    cf = pd.read_csv(io.StringIO(raw.decode('utf-8-sig', errors='replace')))
    cf['ticker'] = cf['ticker'].astype(str).str.zfill(6)
    cf1 = cf.drop_duplicates('ticker', keep='first')
    m_cat = dict(zip(cf1['ticker'], cf1['fundCategoryName']))
    m_idx = dict(zip(cf1['ticker'], cf1['indexTicker']))
    m_nm = dict(zip(cf1['ticker'], cf1['indexName']))

    etf['category'] = etf['plain'].map(m_cat).map(map_category)
    etf['index_code'] = etf['plain'].map(m_idx)
    etf['index_name'] = etf['plain'].map(m_nm)
    etf['is_cross_border'] = etf['name'].map(is_cross)
    etf['list_date'] = pd.NaT

    for col in ['index_code', 'index_name']:
        s = etf[col].astype(str).str.strip()
        etf[col] = etf[col].where(~s.isin(['--', 'nan', 'None', '']), None)

    out = etf[['code', 'name', 'list_date', 'category', 'index_code', 'index_name',
               'exchange', 'is_cross_border']].copy()
    out['list_date'] = pd.to_datetime(out['list_date'])
    path = os.path.join(DATA, OUTNAME)
    out.to_parquet(path, index=False)

    print("\n" + "=" * 60)
    print("写出:", path, "行数:", len(out))
    covered = etf['plain'].isin(set(cf['ticker'])).sum()
    print("cnfunds 覆盖:", covered, "/", len(etf), "=", round(covered / len(etf), 3))
    print("index_code 非空率:", round(out['index_code'].notna().mean(), 3))
    print("category 分布:", out['category'].value_counts(dropna=False).to_dict())
    print("is_cross_border 数量:", int(out['is_cross_border'].sum()))
    print("exchange 分布:", out['exchange'].value_counts().to_dict())
    print("\n样本 4 只:")
    samp = out[out['code'].isin(['sh510300', 'sh512480', 'sh588000', 'sz159915'])]
    print(samp.to_string())
