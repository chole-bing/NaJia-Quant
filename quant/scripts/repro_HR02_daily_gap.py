# coding: utf-8
"""HR-02 复现：日更账本断口 + 账本里根本没有「日更」这一类记录。

跑法（在 quant/ 下）：
    .venv\\Scripts\\python.exe scripts\\repro_HR02_daily_gap.py

输出四件事，任何一项与预期不符即说明缺陷已变（可能被修好，也可能换了形态）：
  1. runs.csv 的行数、末条 started_at/exit_code、executor 去重集合
  2. 交易日历里 2026-11-20 之后、今天之前的交易日（= 应跑未跑的天）
  3. 2026-11-21 / 11-22 是否为非交易日
  4. e/out 下日更产物的最后写入时间（证明日更确实跑过，但账本里没有对应行）

只读，不写任何业务数据；不碰 quant/data/_test。
"""
from __future__ import annotations

import csv
import io
import sys
from datetime import datetime
from pathlib import Path

QUANT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(QUANT))

RUNS = QUANT / "b" / "_ledger" / "runs.csv"
LAST_OK = "2026-11-20"


def main() -> int:
    print("== 1. runs.csv ==")
    rows = list(csv.DictReader(io.open(RUNS, encoding="utf-8-sig")))
    print(f"rows={len(rows)}")
    print(f"cols={list(rows[0].keys()) if rows else []}")
    print(f"last started_at={rows[-1]['started_at']} exit_code={rows[-1]['exit_code']}")
    execs = sorted({r["executor"] for r in rows})
    print(f"executor 去重={execs}")
    print(f"存在日更记录（executor=e.run_daily）: "
          f"{any(r['executor'].startswith('e.run_daily') for r in rows)}")

    print("\n== 2. 应跑未跑的交易日 ==")
    from e.run_daily import trading_calendar
    today = datetime.now().date().isoformat()
    cal = trading_calendar(today)
    missing = [d for d in cal if LAST_OK < d < today]
    print(f"today={today}  日历末三天={cal[-3:]}")
    print(f"缺口交易日={missing}")

    print("\n== 3. 周末是否为非交易日 ==")
    for d in ("2026-11-21", "2026-11-22", "2026-11-23", "2026-11-24"):
        print(f"  {d}: in_calendar={d in cal}")

    print("\n== 4. e/out 日更产物时间 ==")
    for p in sorted((QUANT / "e" / "out").glob("*.json")):
        print(f"  {p.name} mtime={datetime.fromtimestamp(p.stat().st_mtime):%Y-%m-%d %H:%M:%S}")
    print("\n结论：日更产物存在，但 runs.csv 无一条 e.run_daily 记录 → 断口无法从账本发现")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
