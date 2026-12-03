# -*- coding: utf-8 -*-
"""
T6 · 测试集物理拆分（P1 数据层 F-20 物理层闭环）

依据：P1 卡 T6（`02-P1-数据层.md`）
  1. etf_daily 拆两份：训练（date <= 2023-12-31）+ data/_test/etf_daily_test.parquet（2024+）；
     原全量文件改名归档；三者 sha256 都进 _manifest.json
  2. 守恒断言：行数和 / code 并集 / 边界无重叠（打印 train 末交易日与 test 首交易日）
  3. adj_factor 跟行走，不重算、不丢列

额外自校（本脚本加的）：拆分后 train+test 重组排序，与原全量表逐列逐行等价。
"""
import os, sys, json, time, hashlib, shutil
import pandas as pd

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from d.testset_guard import read_test_parquet  # noqa: E402  测试段唯一读入口（DR7-01=A）

DATA = os.path.join(ROOT, 'data')
TEST_DIR = os.path.join(DATA, '_test')
FULL = os.path.join(DATA, 'etf_daily.parquet')
ARCHIVE = os.path.join(DATA, 'etf_daily_full_archive.parquet')
TEST = os.path.join(TEST_DIR, 'etf_daily_test.parquet')
MANIFEST = os.path.join(DATA, '_manifest.json')
CUTOFF = '2023-12-31'
NOW = time.strftime('%Y-%m-%d %H:%M:%S')

EXPECT_TOTAL = 1531798   # 拆分前总行数（审计已验算）
EXPECT_CODES = 1640      # 拆分前 code 去重数（审计已验算）
EXPECT_TRAIN_LAST = '2023-12-29'
EXPECT_TEST_FIRST = '2024-01-02'   # 2024 年首个交易日


def sha256_file(path, chunk=1 << 20):
    h = hashlib.sha256()
    with open(path, 'rb') as f:
        for b in iter(lambda: f.read(chunk), b''):
            h.update(b)
    return h.hexdigest()


def die(msg):
    print("FAIL:", msg, flush=True)
    sys.exit(1)


def main():
    print(f"[{NOW}] T6 拆分开始", flush=True)
    src_sha = sha256_file(FULL)
    src_bytes = os.path.getsize(FULL)
    df = pd.read_parquet(FULL)
    n_total = len(df)
    codes_all = set(df['code'].unique())
    cols_all = list(df.columns)
    dtypes_all = {c: str(df[c].dtype) for c in df.columns}
    print(f"读入 {n_total} 行 / {len(codes_all)} 只 / {len(cols_all)} 列", flush=True)
    print("列:", cols_all, flush=True)

    # ---- 0. 先归档原始全量（逐字节拷贝，保原哈希）----
    if os.path.exists(ARCHIVE):
        if sha256_file(ARCHIVE) != src_sha:
            die("归档文件已存在且哈希与原文件不一致，拒绝继续")
        print(f"归档已存在且哈希一致，复用：{ARCHIVE}", flush=True)
    else:
        shutil.copyfile(FULL, ARCHIVE)
        if sha256_file(ARCHIVE) != src_sha:
            die("归档文件哈希与原文件不一致")
        print(f"归档完成 {ARCHIVE}（sha256 与原文件一致：{src_sha[:16]}…）", flush=True)

    # ---- 1. 拆分 ----
    d = df.copy()
    d['date'] = pd.to_datetime(d['date'])
    train = d[d['date'] <= CUTOFF].copy()
    test = d[d['date'] > CUTOFF].copy()
    print(f"train {len(train)} 行（{train['date'].min().date()} ~ {train['date'].max().date()}）", flush=True)
    print(f"test  {len(test)} 行（{test['date'].min().date()} ~ {test['date'].max().date()}）", flush=True)

    # ---- 2. 守恒断言（写盘前先断）----
    if len(train) + len(test) != n_total:
        die(f"行数不守恒：{len(train)}+{len(test)} != {n_total}")
    if n_total != EXPECT_TOTAL:
        die(f"拆分前总行数与审计基准不符：{n_total} != {EXPECT_TOTAL}")
    codes_train, codes_test = set(train['code'].unique()), set(test['code'].unique())
    if codes_train | codes_test != codes_all:
        die(f"code 并集不一致：{len(codes_train | codes_test)} != {len(codes_all)}")
    if len(codes_all) != EXPECT_CODES:
        die(f"code 数与审计基准不符：{len(codes_all)} != {EXPECT_CODES}")
    # 只在 test 出现的 code 必须是 2024 后上市（否则是真缺口）；只披露不判死
    only_test = codes_test - codes_train
    only_train = codes_train - codes_test
    etf_ld = pd.read_parquet(os.path.join(DATA, 'etf_list.parquet')).set_index('code')['list_date']
    bad_only_test = []
    for c in sorted(only_test):
        ld = pd.to_datetime(etf_ld.get(c))
        if pd.isna(ld) or ld <= pd.Timestamp(CUTOFF):
            bad_only_test.append((c, None if pd.isna(ld) else str(ld.date())))
    if bad_only_test:
        die(f"存在 train 缺样本但 list_date 早于切分线的 code（真缺口）：{bad_only_test[:5]}")
    print(f"只在 test 的 code {len(only_test)} 只（均为 2024+ 上市，符合预期）；"
          f"只在 train 的 code {len(only_train)} 只（2024 前退市/停更，符合预期）", flush=True)
    if train['date'].max() > pd.Timestamp(CUTOFF):
        die(f"train 越过切分线：{train['date'].max()}")
    if test['date'].min() <= pd.Timestamp(CUTOFF):
        die(f"test 越过切分线：{test['date'].min()}")
    if str(train['date'].max().date()) != EXPECT_TRAIN_LAST:
        die(f"train 末交易日 {train['date'].max().date()} != 预期 {EXPECT_TRAIN_LAST}")
    if str(test['date'].min().date()) != EXPECT_TEST_FIRST:
        die(f"test 首交易日 {test['date'].min().date()} != 预期 {EXPECT_TEST_FIRST}")
    if list(train.columns) != cols_all or list(test.columns) != cols_all:
        die("拆出的文件列集合与原表不一致")
    if 'adj_factor' not in train.columns:
        die("adj_factor 列丢失")
    # 重组等价：排序后逐列逐行等于原表（adj_factor 等所有列一值不差）
    a = pd.concat([train, test], ignore_index=True)
    a = a.sort_values(['code', 'date']).reset_index(drop=True)
    b = d.sort_values(['code', 'date']).reset_index(drop=True)
    if list(a.columns) != list(b.columns):
        die("重组后列顺序不一致")
    for c in b.columns:
        if not a[c].equals(b[c]):
            die(f"重组后列 {c} 与原表不等（拆分改动了数据）")
    print("守恒断言 PASS：行数和 / code 并集 / 边界无重叠 / 列完整 / 重组逐列等价", flush=True)

    # ---- 3. 写盘 ----
    # parquet 里 date 原本是什么类型就写回什么类型
    orig_date_dtype = dtypes_all['date']
    for x in (train, test):
        if 'datetime' not in orig_date_dtype:
            x['date'] = x['date'].dt.strftime('%Y-%m-%d')
    os.makedirs(TEST_DIR, exist_ok=True)
    train.to_parquet(FULL, index=False)
    test.to_parquet(TEST, index=False)
    print("写盘完成：train → etf_daily.parquet，test → _test/etf_daily_test.parquet", flush=True)

    # 回读校验（防止落盘截断）
    r1 = pd.read_parquet(FULL)
    r2 = read_test_parquet(TEST, script="scripts/p1_5_t6_split.py",
                           purpose="拆盘后回读校验（刚落盘的文件，同行数/dtype 复核）")
    if len(r1) != len(train) or len(r2) != len(test):
        die(f"落盘行数不符：train {len(r1)}/{len(train)}，test {len(r2)}/{len(test)}")
    for c in cols_all:
        if r1[c].dtype != train[c].dtype or r2[c].dtype != test[c].dtype:
            die(f"落盘列 {c} 的 dtype 改变")
    print("回读校验 PASS：行数 / dtype 一致", flush=True)

    # ---- 4. 行完整性 QA（两份各跑一遍，规则同 p1_4_qa 第 1 项）----
    report = {}
    try:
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
        etf = pd.read_parquet(os.path.join(DATA, 'etf_list.parquet'))
        ld = etf.set_index('code')['list_date']

        def completeness(frame, floor, ceil):
            cnt = frame.groupby('code').size().to_dict()
            bad = []
            for code in etf['code']:
                n = cnt.get(code, 0)
                d0 = pd.to_datetime(ld.get(code))
                if n == 0:
                    # 该段尚未上市（list_date 晚于本段上界）属合法空集；否则是真缺口
                    if pd.notna(d0) and d0 > pd.Timestamp(ceil):
                        continue
                    bad.append((code, 0, None))
                    continue
                start = max(d0, pd.Timestamp(floor))
                expect = int(((cal >= start) & (cal <= pd.Timestamp(ceil))).sum())
                if n < expect * 0.95:
                    bad.append((code, n, expect))
            return bad

        bad_train = completeness(r1, '2012-01-01', CUTOFF)
        bad_test = completeness(r2, '2024-01-01', '2026-11-14')
        # train 里 code 缺失属于真问题（除未上市）；test 里 0 行可能是 2024 后退市，单列披露
        report['row_completeness_train'] = {'pass': len(bad_train) == 0, 'bad': len(bad_train), 'examples': bad_train[:10]}
        report['row_completeness_test'] = {'pass': len(bad_test) == 0, 'bad': len(bad_test), 'examples': bad_test[:10]}
        print(f"行完整性 train：{'通过' if not bad_train else '不通过'}（不达标 {len(bad_train)}）", flush=True)
        print(f"行完整性 test ：{'通过' if not bad_test else '不通过'}（不达标 {len(bad_test)}）", flush=True)
        if bad_test:
            zero = [x for x in bad_test if x[1] == 0]
            short = [x for x in bad_test if x[1] != 0]
            print(f"  test 中 0 行 {len(zero)} 只（2024 后无交易，需判定是退市还是缺数据）", flush=True)
            print(f"  test 中行数不足 {len(short)} 只，样例 {short[:5]}", flush=True)
    except Exception as e:
        report['row_completeness'] = {'pass': None, 'error': repr(e)}
        print(f"行完整性 QA 未能执行（原样上报，不掩盖）：{e!r}", flush=True)

    # ---- 5. 更新 _manifest.json ----
    with open(MANIFEST, encoding='utf-8') as f:
        mf = json.load(f)
    files = mf.get('files', {})
    files['etf_daily.parquet'] = {'sha256': sha256_file(FULL), 'bytes': os.path.getsize(FULL), 'rows': len(r1)}
    files['_test/etf_daily_test.parquet'] = {'sha256': sha256_file(TEST), 'bytes': os.path.getsize(TEST), 'rows': len(r2)}
    files['etf_daily_full_archive.parquet'] = {'sha256': sha256_file(ARCHIVE), 'bytes': os.path.getsize(ARCHIVE), 'rows': n_total}
    mf['files'] = files
    mf['split'] = {
        'done_at': NOW,
        'cutoff': CUTOFF,
        'train': 'etf_daily.parquet',
        'test': '_test/etf_daily_test.parquet',
        'archive': 'etf_daily_full_archive.parquet',
        'train_rows': len(r1), 'test_rows': len(r2), 'total_rows': n_total,
        'codes': len(codes_all),
        'conservation': 'PASS',
        'qa': report,
    }
    with open(MANIFEST, 'w', encoding='utf-8') as f:
        json.dump(mf, f, ensure_ascii=False, indent=2)
    print("manifest 已更新（三份文件哈希 + split 段）", flush=True)
    print(json.dumps({'train': files['etf_daily.parquet'], 'test': files['_test/etf_daily_test.parquet'],
                      'archive': files['etf_daily_full_archive.parquet']}, ensure_ascii=False, indent=1), flush=True)
    print(f"_manifest.json sha256: {sha256_file(MANIFEST)}", flush=True)
    print("T6 DONE", flush=True)


if __name__ == '__main__':
    main()
