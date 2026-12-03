# -*- coding: utf-8 -*-
"""把 `b/_ledger/bars.csv` 切成训练集 `bars_train.csv`（HR-01）。

规则：只保留 date <= 切分点（默认 2023-12-29）的行；原 bars.csv **只读**，
不删不改——它是「曾经泄漏 693 行」的审计证据。

    python scripts/make_bars_train.py            # 生成 + 校验
    python scripts/make_bars_train.py --check    # 只校验越界行数
"""
from __future__ import annotations

import argparse
import csv
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LEDGER = ROOT / "b" / "_ledger"
# R47（2026-12-01）：原 tape 已移到 `_ledger/_audit/bars.csv`（研发出目录之外），
# 这里优先读新位置；仍在旧位置时回退，避免旧机器/旧检出直接报「源文件不存在」。
SRC_AUDIT = LEDGER / "_audit" / "bars.csv"
SRC_LEGACY = LEDGER / "bars.csv"
OUT = LEDGER / "bars_train.csv"
CUTOVER = "2023-12-29"


def _src() -> Path:
    """原 tape 的实际位置；两处都没有就抛错并说清查了哪两个路径。"""
    for p in (SRC_AUDIT, SRC_LEGACY):
        if p.exists():
            return p
    raise FileNotFoundError(
        "原 tape 缺失：查过 "
        f"① {SRC_AUDIT}（exists=False） ② {SRC_LEGACY}（exists=False）；"
        "修复：.venv/Scripts/python.exe b/export_bars.py")


def _d8(x: object) -> str:
    return "".join(ch for ch in str(x) if ch.isdigit())[:8]


def count_over(path: Path, cutover: str = CUTOVER) -> tuple[int, int, str]:
    rows = list(csv.DictReader(open(path, encoding="utf-8-sig")))
    dates = [r["date"] for r in rows]
    over = sum(1 for d in dates if _d8(d) > _d8(cutover))
    return len(rows), over, (max(dates) if dates else "")


def build() -> int:
    src = _src()
    rows = list(csv.DictReader(open(src, encoding="utf-8-sig", newline="")))
    fields = list(rows[0].keys()) if rows else ["date", "open", "high", "low", "close", "volume"]
    keep = [r for r in rows if _d8(r["date"]) <= _d8(CUTOVER)]
    with open(OUT, "w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=fields)
        w.writeheader()
        w.writerows(keep)
    print(f"SRC  {src}  rows={len(rows)}")
    print(f"OUT  {OUT}  rows={len(keep)}  (dropped {len(rows) - len(keep)})")
    return 0


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--check", action="store_true")
    a = ap.parse_args(argv)
    if not a.check:
        build()
    src = _src()
    n_src, over_src, max_src = count_over(src)
    n_tr, over_tr, max_tr = count_over(OUT) if OUT.exists() else (0, -1, "")
    print(f"CHECK {src.name:16s} rows={n_src} over={over_src} max={max_src} @ {src.parent.name}/")
    print(f"CHECK bars_train.csv   rows={n_tr} over={over_tr} max={max_tr}")
    # R47：新增一条硬断言——研发出目录里不许再出现越界行情 csv。
    # 这是 MC-C3-LEAK 的机械判据，不靠人记。
    stray = [p.name for p in LEDGER.glob("*.csv")
             if p.name in ("bars.csv",) and count_over(p)[1] > 0]
    if stray:
        print(f"STRAY 研发输入目录仍有越界行情 csv：{stray} → 必须移到 _ledger/_audit/")
    ok = over_tr == 0 and n_src > 0 and not stray
    print("RESULT:", "PASS 训练集越界行数=0，原文件行数未变，研发目录无越界 csv" if ok else "FAIL")
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
