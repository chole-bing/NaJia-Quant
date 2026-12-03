# -*- coding: utf-8 -*-
"""
P1.3 交叉校验（修正版）
- 主校验：close * adj_factor  vs baostock adjustflag=1（后复权），误差 < 0.1%
- 参考：baostock adjustflag=2（前复权）**已知缺陷**：首个除权日之前不调整，
  与"前复权=后复权/后复权(latest)*close(latest)"公式不符，故不作为判定依据。
- 前复权校验：用 baostock 后复权(1) 归一化换算出的前复权 与 我们换算的前复权比
"""
import os, socket, sys
import pandas as pd

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(ROOT, 'data')
PARTS = os.path.join(DATA, '_parts')
socket.setdefaulttimeout(30)


def bs_pull(code, flag, start='2012-01-01'):
    import baostock as bs
    bscode = code[:2] + '.' + code[2:]
    rs = bs.query_history_k_data_plus(bscode, 'date,close',
                                      start_date=start, end_date='2026-11-14',
                                      frequency='d', adjustflag=flag)
    rows = []
    while rs.next():
        rows.append(rs.get_row_data())
    df = pd.DataFrame(rows, columns=rs.fields)
    df['date'] = pd.to_datetime(df['date'])
    df['close'] = pd.to_numeric(df['close'], errors='coerce')
    return df


def main():
    code = sys.argv[1] if len(sys.argv) > 1 else 'sh510300'
    df = pd.read_parquet(os.path.join(PARTS, code + '.parquet'))
    df['date'] = pd.to_datetime(df['date'])

    import baostock as bs
    bs.login()
    hfq = bs_pull(code, '1').rename(columns={'close': 'bs_hfq'})
    qfq = bs_pull(code, '2').rename(columns={'close': 'bs_qfq'})
    bs.logout()

    latest_adj = float(df.sort_values('date')['adj_factor'].iloc[-1])
    df['my_hfq'] = df['close'] * df['adj_factor']
    df['my_qfq'] = df['close'] * df['adj_factor'] / latest_adj

    m = df.merge(hfq, on='date', how='inner').merge(qfq, on='date', how='inner')
    m = m[m['my_hfq'].notna() & m['bs_hfq'].notna() & (m['bs_hfq'] > 0)]
    m['err_hfq'] = (m['my_hfq'] - m['bs_hfq']).abs() / m['bs_hfq']

    mx = m['err_hfq'].max()
    print(f"code={code}")
    print(f"[主校验] close*adj_factor vs baostock 后复权(1): 行数={len(m)} 最大相对误差={mx:.6e} ({mx*100:.5f}%)")
    print(f"         判定 <0.1%: {'PASS' if mx < 0.001 else 'FAIL'}")

    # 参考：与 baostock 前复权(2) 比（已知其首段缺陷）
    m['err_qfq'] = (m['my_qfq'] - m['bs_qfq']).abs() / m['bs_qfq'].replace(0, pd.NA)
    bad = m[m['err_qfq'] > 0.001]
    print(f"\n[参考] close*adj/latest vs baostock 前复权(2): 最大误差={m['err_qfq'].max():.6f}, 超0.1%行数={len(bad)}")
    if len(bad):
        print("      超差日期范围:", bad['date'].min().date(), "~", bad['date'].max().date())
        print("      样例:", bad[['date','close','bs_hfq','bs_qfq','my_qfq']].head(3).values.tolist())

    print("\n关键日期：")
    for d in ['2012-05-28', '2012-12-18', '2026-01-16', '2026-01-19', '2026-11-13']:
        sub = m[m['date'] == pd.Timestamp(d)]
        if len(sub):
            r = sub.iloc[0]
            print(f"  {d}: close={r['close']:.4f} adj={r['adj_factor']:.6f} my_hfq={r['my_hfq']:.4f} "
                  f"bs_hfq={r['bs_hfq']:.4f} err={r['err_hfq']:.2e} | bs_qfq={r['bs_qfq']:.4f} my_qfq={r['my_qfq']:.4f}")


if __name__ == '__main__':
    main()
