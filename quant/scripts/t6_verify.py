# -*- coding: utf-8 -*-
"""
T6 只读复核：守恒断言 + 边界 + 数据等价（不写任何文件）
"""
import os
import sys
import pandas as pd

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from d.testset_guard import read_test_parquet  # noqa: E402  测试段唯一读入口（DR7-01=A）

DATA = os.path.join(ROOT, 'data')
TRAIN = os.path.join(DATA, 'etf_daily.parquet')
TEST = os.path.join(DATA, '_test', 'etf_daily_test.parquet')
ARCH = os.path.join(DATA, 'etf_daily_full_archive.parquet')
EXPECT_ROWS = 1531798
EXPECT_CODES = 1640

if __name__ == '__main__':
    tr = pd.read_parquet(TRAIN)
    te = read_test_parquet(TEST, script="scripts/t6_verify.py", purpose="T6 守恒复核（只读）")
    ar = pd.read_parquet(ARCH)
    for df in (tr, te, ar):
        df['date'] = pd.to_datetime(df['date'])

    print("=== 规模 ===")
    print(f"  train   : {len(tr):>9,} 行  {tr['code'].nunique():>5} 只  {tr['date'].min().date()} ~ {tr['date'].max().date()}")
    print(f"  test    : {len(te):>9,} 行  {te['code'].nunique():>5} 只  {te['date'].min().date()} ~ {te['date'].max().date()}")
    print(f"  archive : {len(ar):>9,} 行  {ar['code'].nunique():>5} 只  {ar['date'].min().date()} ~ {ar['date'].max().date()}")

    checks = {}
    checks['train+test 行数 == 全量'] = (len(tr) + len(te) == len(ar) == EXPECT_ROWS)
    checks['code 并集 == 全量 1640'] = (set(tr['code']) | set(te['code']) == set(ar['code']) and len(set(ar['code'])) == EXPECT_CODES)
    checks['train 最大日期 <= 2023-12-31'] = (tr['date'].max() <= pd.Timestamp('2023-12-31'))
    checks['test 最小日期 >= 2024-01-01'] = (te['date'].min() >= pd.Timestamp('2024-01-01'))
    checks['train 末 < test 首（边界无重叠）'] = (tr['date'].max() < te['date'].min())

    # 行级无重叠：(code, date) 键集合不相交
    kt = set(map(tuple, tr[['code', 'date']].values.tolist()))
    ke = set(map(tuple, te[['code', 'date']].values.tolist()))
    checks['(code,date) 键无重叠'] = len(kt & ke) == 0

    # 数据等价：重排后与归档逐列 equal
    merged = pd.concat([tr, te], ignore_index=True).sort_values(['date', 'code']).reset_index(drop=True)
    ar2 = ar.sort_values(['date', 'code']).reset_index(drop=True)
    cols = ['date', 'code', 'open', 'high', 'low', 'close', 'preclose', 'volume', 'amount', 'turn', 'pct_chg', 'adj_factor']
    eq_all = True
    for c in cols:
        if not merged[c].equals(ar2[c]):
            eq_all = False
            print(f"  !! 列不等: {c}")
    checks['train+test 重排后 12 列 equals 归档'] = eq_all

    # adj_factor 完整性
    checks['adj_factor 两文件均无 NaN'] = (tr['adj_factor'].notna().all() and te['adj_factor'].notna().all())

    print("\n=== 守恒断言 ===")
    for k, v in checks.items():
        print(f"  {'PASS' if v else 'FAIL'}  {k}")
    print(f"\n边界：train 末 = {tr['date'].max().date()}，test 首 = {te['date'].min().date()}")
    print("结论:", "全部 PASS" if all(checks.values()) else "存在 FAIL")
