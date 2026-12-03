# -*- coding: utf-8 -*-
"""四数核对 + 全量自证（任务卡 §六 格式所需证据）"""
import os
import pandas as pd

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(ROOT, 'data')

def v(x, n=4):
    try:
        return round(float(x), n)
    except Exception:
        return x

if __name__ == '__main__':
    etf = pd.read_parquet(os.path.join(DATA, 'etf_list.parquet'))
    daily = pd.read_parquet(os.path.join(DATA, 'etf_daily.parquet'))
    daily['date'] = pd.to_datetime(daily['date'])
    daily['d'] = daily['date'].dt.strftime('%Y-%m-%d')

    print("=" * 70)
    print("① etf_list 行数 :", len(etf))
    print("   index_code 非空率 :", round(float(etf['index_code'].notna().mean()), 3))
    print("   category 分布 :", etf['category'].value_counts(dropna=False).to_dict())
    print("   is_cross_border :", int(etf['is_cross_border'].sum()))
    print("=" * 70)
    print("② etf_daily 总行数 :", len(daily))
    print("   标的数 :", daily['code'].nunique())
    print("   日期范围 :", daily['date'].min().date(), "~", daily['date'].max().date())
    print("   文件大小 :", round(os.path.getsize(os.path.join(DATA, 'etf_daily.parquet')) / 1e6, 1), "MB")
    print("=" * 70)
    turn_na = float(daily['turn'].isna().mean())
    amount_na = float(daily['amount'].isna().mean())
    print("③ turn 空缺率 :", round(turn_na, 5), f"({turn_na*100:.3f}%) 判定 <5%:", turn_na < 0.05)
    print("   amount 空缺率 :", round(amount_na, 5), f"({amount_na*100:.3f}%)")
    print("=" * 70)
    row = daily[(daily['code'] == 'sh510300') & (daily['d'] == '2026-11-13')]
    print("④ 510300 @ 2026-11-13:")
    if len(row):
        r = row.iloc[0]
        print("   close =", r['close'], "  turn =", r['turn'], "  pct_chg =", r['pct_chg'])
        print("   期望 close=4.0830 turn=1.857471 -> ",
              "PASS" if (abs(r['close'] - 4.0830) < 1e-6 and abs(r['turn'] - 1.857471) < 1e-6) else "FAIL")
    else:
        print("   未找到")
    print("=" * 70)
    print("adj_factor 覆盖率 :", round(float(daily['adj_factor'].notna().mean()), 4))
    print("adj_factor >1 的标的数 :", int((daily.groupby('code')['adj_factor'].max() > 1.0001).sum()))
