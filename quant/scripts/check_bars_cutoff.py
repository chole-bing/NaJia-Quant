"""bars 切分点隔离自检（R28-08 守卫 · 只读，不改数据）。

三问三答：
  Q1 原始 tape（R47 起在 `b/_ledger/_audit/bars.csv`）有多少行晚于切分点？
     （审计证据，允许 >0，该文件按 HR-01 故意保留原样，绝不覆盖）
  Q2 研发实际读的 `bars_research.csv` / `bars_train.csv` 晚于切分点的行数？
     必须 = 0。
  Q3 控制组：把一份含越界行的文件喂给 `b.batch._load_bars`，是否抛
     BarsConfigError？抛 = 硬截断真的生效；不抛 = 隔离门是假绿。
  Q4（R47 新增）研发输入目录 `b/_ledger/` 根下是否还有越界行情 csv？
     必须为空 —— 这是 MC-C3-LEAK 的机械判据。

用法：.venv/Scripts/python.exe scripts/check_bars_cutoff.py
退出码：0 = Q2=0 且 Q3 抛错 且 Q4 空；1 = 任一不满足。
"""
from __future__ import annotations

import csv
import io
import os
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
LEDGER = ROOT / "b" / "_ledger"
AUDIT_TAPE = LEDGER / "_audit" / "bars.csv"
LEGACY_TAPE = LEDGER / "bars.csv"


def _tape() -> Path:
    """原 tape 位置：新位置优先，旧位置回退。"""
    return AUDIT_TAPE if AUDIT_TAPE.exists() else LEGACY_TAPE


def _d8(x: object) -> str:
    return "".join(ch for ch in str(x) if ch.isdigit())[:8]


def _count_after(path: Path, cap8: str) -> tuple[int, str]:
    with io.open(path, encoding="utf-8-sig", newline="") as fh:
        rows = list(csv.reader(fh))
    body = [r for r in rows[1:] if r and r[0].strip()]
    after = sum(1 for r in body if _d8(r[0]) > cap8)
    last = max((r[0] for r in body), default="")
    return after, last


def main() -> int:
    from d import data_root

    cap8 = _d8(data_root.cutover_date())
    cap_disp = data_root.cutover_date()
    print(f"切分点 cutover_date = {cap_disp}（比对用 8 位 {cap8}）")

    tape = _tape()
    q1_after, q1_last = _count_after(tape, cap8)
    print(f"Q1 审计原文 {tape.relative_to(ROOT).as_posix()}：晚于切分点 {q1_after} 行，"
          f"最晚 {q1_last}（HR-01 规定原样保留，不算缺陷）")

    bad = 0
    for name in ("bars_research.csv", "bars_train.csv"):
        p = LEDGER / name
        if not p.exists():
            print(f"Q2 {name}：不存在（已按 HR-09 A_STRICT 不许退回 bars.csv）")
            continue
        after, last = _count_after(p, cap8)
        ok = after == 0
        print(f"Q2 {name}：晚于切分点 {after} 行，最晚 {last} → "
              f"{'PASS' if ok else 'FAIL'}")
        bad += 0 if ok else 1

    # Q4（R47）：研发输入目录根下不许再出现越界行情 csv。
    # MC-C3-LEAK 的机械判据：accept/check.py 的 C3 按目录判泄漏，只要 `_ledger/` 根
    # 下还有越界行情 csv 就必判 WARN。把数据挪进 `_audit/` 之后这条应恒为空。
    _stray = []
    for p in sorted(LEDGER.glob("*.csv")):
        hdr = io.open(p, encoding="utf-8-sig", errors="ignore").readline().lower()
        cols = [c.strip() for c in hdr.replace('"', "").split(",")]
        if sum(1 for c in ("open", "high", "low", "close") if c in cols) < 2:
            continue                    # 账本/元数据 csv，日期是审计痕迹，不算
        after, _last = _count_after(p, cap8)
        if after:
            _stray.append(f"{p.name}×{after}")
    if _stray:
        print(f"Q4 研发输入目录仍含越界行情 csv：{_stray} → FAIL"
              "（修复：移到 b/_ledger/_audit/）")
        bad += 1
    else:
        print("Q4 研发输入目录 b/_ledger/*.csv 无越界行情 → PASS")

    # Q3 控制组：造一份含越界行的文件，看 loader 是否真抛
    from b import batch as B

    tmpdir = Path(tempfile.mkdtemp(prefix="bars_cutoff_", dir=os.environ.get("TEMP") or None))
    evil = tmpdir / "bars_research.csv"
    io.open(evil, "w", encoding="utf-8", newline="").write(
        io.open(tape, encoding="utf-8-sig").read())
    orig = B.LEDGER
    try:
        B.LEDGER = tmpdir
        try:
            B._load_bars(tail_n=250)
        except Exception as exc:                      # noqa: BLE001
            name = type(exc).__name__
            ok = name == "BarsConfigError"
            print(f"Q3 控制组（含 {q1_after} 行越界的副本）→ 抛 {name} → "
                  f"{'PASS（隔离门真在拦）' if ok else 'FAIL（异常类型不对）'}")
            print("   " + str(exc).splitlines()[0][:160])
            bad += 0 if ok else 1
        else:
            print("Q3 控制组 → 未抛错，越界行被静默接受 → FAIL（隔离门是假绿）")
            bad += 1
    finally:
        B.LEDGER = orig
        for f in tmpdir.glob("*"):
            f.unlink()
        tmpdir.rmdir()

    print(f"结论：{'PASS' if bad == 0 else 'FAIL'}（不满足项 {bad}）")
    return 0 if bad == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
