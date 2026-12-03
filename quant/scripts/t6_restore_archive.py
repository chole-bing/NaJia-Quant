# -*- coding: utf-8 -*-
"""
恢复 etf_daily_full_archive.parquet（被误覆盖）
用 train + test 按 (date, code) 重排重建，目标 sha256 = manifest 记录的 1d941e56...
"""
import os, sys, hashlib
import pandas as pd

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from d.testset_guard import read_test_parquet  # noqa: E402  测试段唯一读入口（DR7-01=A）

DATA = os.path.join(ROOT, 'data')
MAIN = os.path.join(DATA, 'etf_daily.parquet')
TEST_F = os.path.join(DATA, '_test', 'etf_daily_test.parquet')
ARCHIVE = os.path.join(DATA, 'etf_daily_full_archive.parquet')
EXPECT_SHA = '1d941e568d53d8911c0a031626206cd32f26fff33ea96a76a20c4b00135113b7'
EXPECT_ROWS = 1531798


def sha(p):
    h = hashlib.sha256()
    with open(p, 'rb') as f:
        for b in iter(lambda: f.read(1 << 20), b''):
            h.update(b)
    return h.hexdigest()


if __name__ == '__main__':
    train = pd.read_parquet(MAIN)
    test = read_test_parquet(TEST_F, script="scripts/t6_restore_archive.py",
                             purpose="归档重建（只读测试段做拼接校验）")
    print("train:", len(train), "test:", len(test))
    full = pd.concat([train, test], ignore_index=True)
    full = full.sort_values(['date', 'code']).reset_index(drop=True)
    print("合并后:", len(full), "应为:", EXPECT_ROWS, "PASS" if len(full) == EXPECT_ROWS else "FAIL")
    print("列:", list(full.columns))
    full.to_parquet(ARCHIVE, index=False)
    got = sha(ARCHIVE)
    print("写入:", ARCHIVE, os.path.getsize(ARCHIVE), "bytes")
    print("sha256:", got)
    print("期望  :", EXPECT_SHA)
    print("匹配:", "YES 完全一致" if got == EXPECT_SHA else "NO（数据可能一致但 parquet 字节不同）")
