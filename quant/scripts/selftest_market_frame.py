# -*- coding: utf-8 -*-
"""反例测试 · 指数通道二级兜底 + 写盘护栏（R46）

为什么要有这个测试
------------------
R45 事故（INCIDENT-F-DAILY）的成因不是「代码写错」，而是**两件对的事拼在一起就错了**：
  · 兜底源换成了「只有最近 7 天」的本地日包 → 250 日窗口凑不满 → 因子全 NULL；
  · 写盘仍是覆盖模式 → 300 行历史被 24 行空值覆盖。
两次都「命令 exit=0」，谁都不知道出事了。所以这里必须验**失败路径**，不是验成功路径。

四个用例：
  T1 baostock 挂掉时，build_market_frame 必须改走 akshare 且返回 ≥260 行（够 250 日窗口）
  T2 三个源全挂时，必须**抛错**并同时列出三个原因（不许返回空表冒充成功）
  T3 写盘护栏：新结果比旧文件少行 → exit=3 且旧文件**字节不变**
  T4 写盘护栏：新结果含「F_volume 全 NULL」的行 → 这些行被丢弃，不进文件

用法：.venv/Scripts/python.exe scripts/selftest_market_frame.py
退出码：0 全过 / 1 有用例失败
"""
from __future__ import annotations

import hashlib
import json
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

QUANT = Path(__file__).resolve().parents[1]
PY = str(QUANT / ".venv" / "Scripts" / "python.exe")
sys.path.insert(0, str(QUANT))

RESULTS: list[tuple[str, bool, str]] = []


def _sha(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()[:16] if p.is_file() else "-"


def _run(code: str, timeout: int = 300) -> tuple[int, str]:
    r = subprocess.run([PY, "-c", code], cwd=str(QUANT), capture_output=True,
                       text=True, encoding="utf-8", errors="replace", timeout=timeout)
    return r.returncode, (r.stdout + r.stderr).strip()


def t1_akshare_fallback() -> None:
    """baostock 抛异常时，必须落到 akshare，且行数够 250 日窗口、末行是今天。"""
    code = r"""
import sys; sys.path.insert(0, '.')
from d.sources import s_baostock
def boom(*a, **k):
    raise RuntimeError("模拟 baostock login 10002007")
s_baostock.fetch_many = boom
from d.f.compute import build_market_frame
df = build_market_frame('2025-11-01', '2026-12-01')
print('rows', len(df), 'last', str(df['date'].max()), 'cols', [c for c in df.columns if 'amount' in c or c == 'index_close'])
assert len(df) >= 260, f"行数 {len(df)} < 260，凑不满 F_volume 的 250 日窗口"
assert str(df['date'].max()) == '2026-12-01', f"末行 {df['date'].max()} 不是今天"
assert df['amount'].notna().sum() >= 260, "amount 有效行不足"
print('OK')
"""
    rc, out = _run(code)
    RESULTS.append(("T1 baostock挂→akshare兜底", rc == 0 and "OK" in out, out.splitlines()[-1][:160]))


def t2_all_sources_down() -> None:
    """三个源全挂时必须抛错，且错误里带三个原因（不许空表当成功）。"""
    code = r"""
import sys; sys.path.insert(0, '.')
from d.sources import s_baostock, s_akshare_index
def boom(*a, **k):
    raise RuntimeError("模拟主源故障")
s_baostock.fetch_many = boom
s_akshare_index.market_frame = boom
import d.f.compute as C
C._market_frame_local = lambda *a, **k: (None, "模拟本地日包也没有")
try:
    C.build_market_frame('2025-11-01', '2026-12-01')
    print('BUG: 三源全挂却没有抛错')
    raise SystemExit(9)
except RuntimeError as e:
    msg = str(e)
    ok = ('主源' in msg) and ('akshare' in msg) and ('本地兜底' in msg)
    print('ERR_OK' if ok else f'ERR_MISSING_REASON: {msg}')
    assert ok, msg
"""
    rc, out = _run(code)
    RESULTS.append(("T2 三源全挂→报错且三因齐全", rc == 0 and "ERR_OK" in out, out.splitlines()[-1][:160]))


def t3_shrink_rejected() -> None:
    """护栏：写后校验不过 → 临时文件被丢弃，旧文件 sha 一个字都不变。

    注意：这条用例在 R46 首跑时**判过我自己的红**——原来的「合并后行数变少就中止」是
    死代码（并集不可能变少），所以第一次跑出来 exit=0。现在的护栏是「临时文件 → 回读
    校验 → 原子替换」，这里用两种方式验它真的会拦：
      T3a 直接把一个 5 行的文件交给 `_verify_written`，必须报「行数 < 旧」；
      T3b 让 main 的校验必然失败，旧文件 sha 必须不变、退出码必须 3。
    """
    code = r"""
import sys, tempfile; sys.path.insert(0, '.')
from pathlib import Path
import pandas as pd
import d.f.compute as C
old = pd.read_parquet('d/out/f_daily.parquet')
tmp = Path(tempfile.mkdtemp()) / 'trunc.parquet'
old.tail(5).to_parquet(tmp, index=False)          # 造一个真·被截断的文件
probs = C._verify_written(tmp, len(old), old, int(old['F_volume'].notna().sum()))
print('T3a_probs', probs[:2])
assert probs, 'T3a: 5 行文件居然通过了校验，护栏没在看行数'
print('T3a_OK')
"""
    rc, out = _run(code, timeout=120)
    ok_a = rc == 0 and "T3a_OK" in out

    src = QUANT / "d" / "out" / "f_daily.parquet"
    old_sha = _sha(src)
    tmp = Path(tempfile.mkdtemp())
    try:
        fake = tmp / "f_daily.parquet"
        shutil.copy2(src, fake)
        before = _sha(fake)
        code = f"""
import sys; sys.path.insert(0, '.')
import pandas as pd
import d.f.compute as C
C.OUT = __import__('pathlib').Path(r'{fake}')
old = pd.read_parquet(C.OUT)
C.run = lambda *a, **k: old.tail(5)
C._verify_written = lambda *a, **k: ['模拟写坏：行数不足']
raise SystemExit(C.main(['--days', '5']))
"""
        rc2, out2 = _run(code, timeout=180)
        after = _sha(fake)
        ok_b = (rc2 == 3) and (after == before)
        note = (f"T3a={'过' if ok_a else '败'} / T3b exit={rc2} sha同={'是' if after == before else '否'}"
                f" | {out.splitlines()[-1][:40]}")
        RESULTS.append(("T3 写坏→丢弃临时件保旧文件", ok_a and ok_b, note))
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
        assert _sha(src) == old_sha, "测试改动了真实 f_daily！"


def t4_null_rows_dropped() -> None:
    """护栏：主因子全 NULL 的行不许进文件（R45 就是这些行覆盖了历史）。"""
    tmp = Path(tempfile.mkdtemp())
    try:
        code = f"""
import sys; sys.path.insert(0, '.')
import numpy as np, pandas as pd
import d.f.compute as C
C.OUT = __import__('pathlib').Path(r'{tmp}') / 'f_daily.parquet'
cols = list(C.FACTOR_COLS)
base = {{c: np.nan for c in cols}}
rows = []
for i in range(3):
    r = dict(base); r.update({{'date': f'2026-01-0{{i+1}}', 'f_total': 1.0, 'f_raw': 1.0,
                             'f_dry_run': True, 'alerts_count': 0, 'alerts': ''}})
    rows.append(r)
r = dict(base); r.update({{'date': '2026-02-01', 'F_volume': 0.9, 'F_breadth': 1.0,
                          'F_limit': 1.0, 'f_total': 0.9, 'f_raw': 0.9, 'f_dry_run': True,
                          'alerts_count': 0, 'alerts': ''}})
rows.append(r)
C.run = lambda *a, **k: pd.DataFrame(rows)
rc = C.main(['--days', '4'])
out = pd.read_parquet(C.OUT)
print('exit', rc, 'rows', len(out), 'dates', list(out['date']))
assert len(out) == 1, f'应只留 1 行有值的，实际 {{len(out)}}'
print('OK')
"""
        rc, out = _run(code, timeout=180)
        RESULTS.append(("T4 NULL行→拒写", rc == 0 and "OK" in out, out.splitlines()[-1][:160]))
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def main() -> int:
    for fn in (t1_akshare_fallback, t2_all_sources_down, t3_shrink_rejected, t4_null_rows_dropped):
        try:
            fn()
        except Exception as exc:                                  # noqa: BLE001
            RESULTS.append((fn.__name__, False, f"用例自身异常 {type(exc).__name__}: {exc}"[:160]))
    print("=" * 72)
    for name, ok, note in RESULTS:
        print(f"{'PASS' if ok else 'FAIL'}  {name:<30} {note}")
    print("=" * 72)
    bad = sum(1 for _, ok, _ in RESULTS if not ok)
    print(f"合计 {len(RESULTS)} 条：PASS {len(RESULTS) - bad} / FAIL {bad}")
    out = QUANT / "state" / "loop" / "selftest_market_frame_46.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps({"results": [{"case": n, "pass": o, "note": t} for n, o, t in RESULTS],
                               "pass": len(RESULTS) - bad, "fail": bad},
                              ensure_ascii=False, indent=1), encoding="utf-8")
    return 0 if bad == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
