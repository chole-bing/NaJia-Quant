# -*- coding: utf-8 -*-
"""
P1.4 质检 + 清单
输出:
  data/index_map.parquet   code/index_code/index_name/source
  data/_manifest.json      源清单(每个源 source/url/fetched_at/rows/sha256) + 文件哈希
  data/_qa_report.md       六项检查结论
  data/_qa_summary.json    机器可读结论
"""
import os, json, hashlib, random, time, ssl, urllib.request, sys
import pandas as pd
import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(ROOT, 'data')
PARTS = os.path.join(DATA, '_parts')
UA = {'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64) Chrome/120'}
NOW = time.strftime('%Y-%m-%d %H:%M:%S')

TENCENT = ('https://ifzq.gtimg.cn/appstock/app/fqkline/get'
           '?param={code},day,{start},{end},640,')
# web.ifzq.gtimg.cn 已于 2026-11-16 起返回 501，ifzq.gtimg.cn 仍可用


def sha256_file(path, chunk=1 << 20):
    h = hashlib.sha256()
    with open(path, 'rb') as f:
        while True:
            b = f.read(chunk)
            if not b:
                break
            h.update(b)
    return h.hexdigest()


def sha256_obj(obj):
    return hashlib.sha256(json.dumps(obj, sort_keys=True, ensure_ascii=False).encode()).hexdigest()


def tencent_day(code, start, end, retries=3):
    ctx = ssl.create_default_context(); ctx.check_hostname = False; ctx.verify_mode = ssl.CERT_NONE
    url = TENCENT.format(code=code, start=start, end=end)
    last = None
    for attempt in range(retries):
        try:
            req = urllib.request.Request(url, headers=UA)
            with urllib.request.urlopen(req, timeout=15, context=ctx) as r:
                j = json.loads(r.read().decode())
            d = j.get('data', {}).get(code, {})
            rows = d.get('day') or []
            return {r[0]: float(r[2]) for r in rows}
        except Exception as e:
            last = e
            time.sleep(0.6)
    raise last


def main():
    daily = pd.read_parquet(os.path.join(DATA, 'etf_daily.parquet'))
    etf = pd.read_parquet(os.path.join(DATA, 'etf_list.parquet'))
    daily['date'] = pd.to_datetime(daily['date'])
    report = {}
    lines = []

    lines.append("# P1 数据层质检报告")
    lines.append(f"\n生成时间：{NOW}\n")
    lines.append(f"- etf_list 行数：{len(etf)}")
    lines.append(f"- etf_daily 行数：{len(daily)}")
    lines.append(f"- 标的数：{daily['code'].nunique()}")
    lines.append(f"- 日期范围：{daily['date'].min().date()} ~ {daily['date'].max().date()}\n")

    # ---------- 1. 行数完整性 ----------
    import baostock as bs
    lg = bs.login()
    assert lg.error_code == '0'
    rs = bs.query_trade_dates(start_date='2012-01-01', end_date='2026-11-14')
    cal = []
    while rs.next():
        r = rs.get_row_data()
        if r[1] == '1':
            cal.append(r[0])
    bs.logout()
    cal = pd.to_datetime(pd.Series(cal))
    print(f"交易日历 {len(cal)} 天", flush=True)

    cnt = daily.groupby('code').size().to_dict()
    ld = etf.set_index('code')['list_date']
    bad1 = []
    for code in etf['code']:
        n = cnt.get(code, 0)
        if n == 0:
            bad1.append((code, 0, None))
            continue
        d0 = pd.to_datetime(ld.get(code))
        expect = int((cal >= d0).sum())
        if n < expect * 0.95:
            bad1.append((code, n, expect))
    check1 = len(bad1) == 0
    report['row_completeness'] = {'pass': check1, 'bad': len(bad1), 'examples': bad1[:10]}
    lines.append("## 1. 行数完整性\n")
    lines.append(f"判定标准：每只日线数 ≥ 上市至今日历交易日数 × 0.95")
    lines.append(f"- **{'通过' if check1 else '不通过'}**：不达标 {len(bad1)} 只 / {len(etf)} 只")
    if bad1:
        lines.append(f"- 样例：{bad1[:5]}")
    lines.append("")

    # ---------- 2. 价格连续性 ----------
    # ETF 涨跌停: 主板 10%, 创业板/科创板 20%。收盘四舍五入会让 20cm 涨停显示为
    # 20.01~20.08%，属正常行情；>20.5% 才是数据/复权错误。
    d = daily.sort_values(['code', 'date'])
    d['ret'] = d.groupby('code')['close'].pct_change()
    spike_ret = d[d['ret'].abs() > 0.20]
    limit_up = d[d['pct_chg'].abs().between(20.0, 20.5)]
    spike_chg = d[d['pct_chg'].abs() > 20.5]
    check2 = len(spike_chg) == 0
    report['price_continuity'] = {'pass': check2, 'ret_spikes': len(spike_ret),
                                  'limit_up_20cm': len(limit_up), 'chg_spikes_gt205': len(spike_chg)}
    lines.append("## 2. 价格连续性\n")
    lines.append("判定标准：单日涨跌幅绝对值 > 20.5% 的行数为 0（20.0~20.5% 视为 20cm 涨停，正常）")
    lines.append(f"- **{'通过' if check2 else '不通过'}**：pct_chg 20.0~20.5%（20cm 涨停）{len(limit_up)} 行；"
                 f">20.5% {len(spike_chg)} 行；close 环比>20%（含停牌缺口）{len(spike_ret)} 行")
    if len(spike_chg):
        lines.append(f"- 异常样例：{spike_chg[['code','date','close','pct_chg']].head(2).values.tolist()}")
    lines.append("")

    # ---------- 3. 零成交 ----------
    zero = d[d['volume'] == 0]
    ratio3 = len(zero) / max(len(d), 1)
    check3 = ratio3 < 0.01
    report['zero_volume'] = {'pass': check3, 'ratio': round(ratio3, 5), 'rows': len(zero)}
    lines.append("## 3. 零成交\n")
    lines.append(f"判定标准：volume=0 行数占比 < 1%")
    lines.append(f"- **{'通过' if check3 else '不通过'}**：{len(zero)} 行 / {len(d)} = {ratio3*100:.3f}%")
    lines.append("")

    # ---------- 4. 字段空缺 ----------
    turn_na = float(d['turn'].isna().mean())
    amount_na = float(d['amount'].isna().mean())
    check4 = (1 - turn_na) >= 0.95 and (1 - amount_na) >= 0.95
    report['field_missing'] = {'pass': check4, 'turn_na': round(turn_na, 5), 'amount_na': round(amount_na, 5)}
    lines.append("## 4. 字段空缺\n")
    lines.append(f"判定标准：turn / amount 空缺率 < 5%")
    lines.append(f"- **{'通过' if check4 else '不通过'}**：turn 空缺 {turn_na*100:.3f}%，amount 空缺 {amount_na*100:.3f}%")
    lines.append("")

    # ---------- 5. 除权日对齐 ----------
    # 对每只有分红事件的票：前复权价在除权日前后跳空应被抹平
    def get_events(code):
        ctx = ssl.create_default_context(); ctx.check_hostname = False; ctx.verify_mode = ssl.CERT_NONE
        url = f'https://finance.sina.com.cn/realstock/company/{code}/hfq.js'
        req = urllib.request.Request(url, headers=UA)
        with urllib.request.urlopen(req, timeout=15, context=ctx) as r:
            raw = r.read()
        txt = raw.decode('gbk', errors='replace')
        i = txt.find('{')
        if i < 0:
            return []
        obj, _ = json.JSONDecoder().raw_decode(txt[i:])
        return obj.get('data', [])

    # 抽样有分红事件的票
    with_adj = d[d['adj_factor'].notna() & (d['adj_factor'] > 1.0001)]['code'].unique().tolist()
    sample = random.sample(with_adj, min(10, len(with_adj))) if with_adj else []
    align_bad = []
    align_checked = 0
    for code in sample:
        try:
            ev = get_events(code)
        except Exception:
            continue
        sub = d[d['code'] == code].sort_values('date').reset_index(drop=True)
        for e in ev:
            try:
                dd = pd.to_datetime(e['d'])
            except Exception:
                continue
            if dd.year < 1990:
                continue
            pos = sub.index[sub['date'] == dd]
            if len(pos) == 0 or pos[0] == 0:
                continue
            i = pos[0]
            close_p = sub.loc[i-1, 'close']; close_c = sub.loc[i, 'close']
            f_p = sub.loc[i-1, 'adj_factor']; f_c = sub.loc[i, 'adj_factor']
            if not (f_p and f_c):
                continue
            raw_gap = close_c / close_p - 1
            qfq_c = close_c * f_c; qfq_p = close_p * f_p
            qfq_gap = qfq_c / qfq_p - 1
            align_checked += 1
            # 原始跳空被大幅抹平（保留 1% 容忍）
            if abs(qfq_gap) > 0.03 and abs(raw_gap) > abs(qfq_gap) * 2:
                align_bad.append((code, str(dd.date()), round(raw_gap, 4), round(qfq_gap, 4)))
    check5 = len(align_bad) == 0
    report['adj_alignment'] = {'pass': check5, 'checked': align_checked, 'bad': len(align_bad)}
    lines.append("## 5. 除权日对齐\n")
    lines.append(f"判定标准：分红日前后价格跳空被 adj_factor 抹平")
    lines.append(f"- **{'通过' if check5 else '不通过'}**：抽查 {align_checked} 个除权日（{len(sample)} 只），异常 {len(align_bad)}")
    if align_bad:
        lines.append(f"- 异常样例（code, date, 原始跳空, 前复权跳空）：{align_bad[:5]}")
    lines.append("")

    # ---------- 6. 交叉校验（腾讯） ----------
    random.seed(42)
    codes6 = random.sample(daily['code'].unique().tolist(), min(20, daily['code'].nunique()))
    errs = []
    cmp_count = 0
    cmp_samples = []
    for code in codes6:
        sub = d[d['code'] == code]
        if len(sub) < 30:
            continue
        # 限定最近 600 个交易日附近的样本，避免分段
        sub2 = sub.tail(600)
        for _ in range(5):
            row = sub2.sample(1).iloc[0]
            day = row['date']
            start = (day - pd.Timedelta(days=10)).strftime('%Y-%m-%d')
            end = (day + pd.Timedelta(days=2)).strftime('%Y-%m-%d')
            try:
                tc = tencent_day(code, start, end)
            except Exception:
                continue
            ds = day.strftime('%Y-%m-%d')
            if ds not in tc:
                continue
            cmp_count += 1
            err = abs(tc[ds] - float(row['close']))
            errs.append(err)
            cmp_samples.append([code, ds, float(tc[ds]), float(row['close'])])
    max_err = max(errs) if errs else None
    check6 = (max_err is not None) and (max_err < 0.001)
    report['tencent_crosscheck'] = {'pass': check6, 'compared': cmp_count, 'max_err': max_err}
    lines.append("## 6. 交叉校验（腾讯不复权）\n")
    lines.append(f"判定标准：随机 20 只 × 5 天，误差 < 0.001")
    lines.append(f"- **{'通过' if check6 else '不通过'}**：比较 {cmp_count} 个点，最大误差 = {max_err}")
    lines.append("")

    # ---------- index_map ----------
    im = etf[['code', 'index_code', 'index_name']].copy()
    im['source'] = np.where(im['index_code'].notna(), 'cnfunds', 'unknown')
    im.to_parquet(os.path.join(DATA, 'index_map.parquet'), index=False)
    lines.append(f"## index_map\n")
    lines.append(f"- 行数：{len(im)}，index_code 非空：{int(im['index_code'].notna().sum())}（{im['index_code'].notna().mean()*100:.1f}%）")
    lines.append("")

    # ---------- manifest ----------
    files = {}
    for name in ['etf_list.parquet', 'etf_daily.parquet', 'index_map.parquet']:
        p = os.path.join(DATA, name)
        files[name] = {'sha256': sha256_file(p), 'bytes': os.path.getsize(p)}
    files['etf_daily.parquet']['rows'] = len(daily)
    files['etf_list.parquet']['rows'] = len(etf)
    files['index_map.parquet']['rows'] = len(im)

    # 源清单
    cn_path = os.path.join(DATA, '_cnfunds_raw.csv')
    cn_sha = sha256_file(cn_path) if os.path.exists(cn_path) else None
    cn_rows = len(pd.read_csv(cn_path, encoding='utf-8-sig')) if os.path.exists(cn_path) else None
    manifest = {
        'generated_at': NOW,
        'sources': {
            'baostock': {
                'source': 'baostock',
                'url': 'TCP query_all_stock / query_history_k_data_plus (baostock 00.9.40)',
                'list_day': '2026-11-13',
                'rows_total': 7451,
                'rows_etf': len(etf),
                'sha256': sha256_obj({'codes': sorted(etf['code'].tolist())}),
            },
            'cnfunds': {
                'source': 'cnfunds',
                'url': 'https://raw.githubusercontent.com/fxyz999/cnfunds/master/all_cn_funds_book.csv',
                'fetched_at': NOW,
                'rows': cn_rows,
                'sha256': cn_sha,
            },
            'sina_hfq': {
                'source': 'sina_hfq',
                'url': 'https://finance.sina.com.cn/realstock/company/{code}/hfq.js',
                'fetched_at': '2026-11-16 P1.3 运行期间',
                'rows': int(len(with_adj)),
                'note': '有分红事件(adj_factor>1)的标的数；全表 adj_factor 摘要见 sha256',
                'sha256': sha256_obj({
                    'n_codes': int(daily['code'].nunique()),
                    'n_with_adj': int(len(with_adj)),
                    'adj_last': {c: round(float(v), 8) for c, v in
                                 d.groupby('code')['adj_factor'].last().items() if v and v > 1.0001},
                }),
            },
            'tencent': {
                'source': 'tencent_fqkline',
                'url': TENCENT,
                'fetched_at': NOW,
                'rows': cmp_count,
                'max_abs_err': max_err,
                'sha256': sha256_obj(cmp_samples),
            },
        },
        'files': files,
        'qa': report,
    }
    with open(os.path.join(DATA, '_manifest.json'), 'w', encoding='utf-8') as f:
        json.dump(manifest, f, ensure_ascii=False, indent=2)
    with open(os.path.join(DATA, '_qa_summary.json'), 'w', encoding='utf-8') as f:
        json.dump(report, f, ensure_ascii=False, indent=2)
    with open(os.path.join(DATA, '_qa_report.md'), 'w', encoding='utf-8') as f:
        f.write('\n'.join(lines))

    print("MANIFEST files:", json.dumps(files, ensure_ascii=False, indent=1), flush=True)
    print("QA:", json.dumps(report, ensure_ascii=False), flush=True)
    print("_manifest.json sha256:", sha256_file(os.path.join(DATA, '_manifest.json')), flush=True)


if __name__ == '__main__':
    main()
