# -*- coding: utf-8 -*-
"""R21-01 / DR22-01(B)：冻结历史无来源成交，不做映射回填。

用法（在 quant\\ 下）：python scripts/backfill_trace_unavailable.py
做什么：
  1. 建旁表 trace_backfill_unavailable（**只增不改**：不 ALTER trades，不改 order_trace）；
  2. 把 2026-11-19 及以前、dedup_status='kept' 且无 place 决策行可追的成交逐笔标记；
  3. 出计数报告 e/out/trace_backfill_<YYYYMMDD>.json（总数 / 可追溯 / 不可回填 / 分布）。
幂等：INSERT OR IGNORE，连跑两次标记条数不变、不删不改任何已有行。
"""
from __future__ import annotations

import json
import sqlite3
import sys
from datetime import datetime, timezone
from pathlib import Path

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

QUANT = Path(__file__).resolve().parents[1]
DB = QUANT / "e" / "e.db"
OUT_DIR = QUANT / "e" / "out"

#: 冻结边界：该日及以前的无来源成交按裁定 B 标为不可回填；之后的成交由 run_daily 强制带 order_id
CUTOFF = "2026-11-19"
SOURCE = "backfill_2026-11-26"

DDL = """
CREATE TABLE IF NOT EXISTS trace_backfill_unavailable (
  trade_id   TEXT PRIMARY KEY,
  symbol     TEXT,
  side       TEXT,
  trade_date TEXT,
  reason     TEXT NOT NULL,
  source     TEXT NOT NULL,
  created_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS ix_tbu_date ON trace_backfill_unavailable(trade_date);
"""

#: 可追溯 = 存在同账户/同标的/同方向、decision='place' 且成交日对得上的指令行
TRACEABLE_SQL = """
SELECT count(*) FROM trades tr
WHERE tr.dedup_status='kept' AND tr.trade_date<=?
  AND EXISTS (SELECT 1 FROM order_trace t
              WHERE t.account=tr.account AND t.symbol=tr.symbol AND t.side=tr.side
                AND t.decision='place'
                AND (t.fill_date=tr.trade_date OR t.trade_date=tr.trade_date))
"""

UNAVAILABLE_SQL = """
SELECT tr.trade_id, tr.symbol, tr.side, tr.trade_date
FROM trades tr
WHERE tr.dedup_status='kept' AND tr.trade_date<=?
  AND NOT EXISTS (SELECT 1 FROM order_trace t
                  WHERE t.account=tr.account AND t.symbol=tr.symbol AND t.side=tr.side
                    AND t.decision='place'
                    AND (t.fill_date=tr.trade_date OR t.trade_date=tr.trade_date))
ORDER BY tr.trade_date, tr.symbol, tr.side, tr.trade_id
"""


def main() -> int:
    now = datetime.now(timezone.utc).replace(microsecond=0)
    stamp = now.isoformat()
    conn = sqlite3.connect(str(DB))
    conn.executescript(DDL)
    kept_total = conn.execute(
        "SELECT count(*) FROM trades WHERE dedup_status='kept'").fetchone()[0]
    traceable = conn.execute(TRACEABLE_SQL, (CUTOFF,)).fetchone()[0]
    rows = conn.execute(UNAVAILABLE_SQL, (CUTOFF,)).fetchall()
    reason = (f"no_place_decision_row: {CUTOFF} 及以前无同账户/标的/方向且成交日对得上的 "
              f"decision='place' 指令行可追，按裁定 DR22-01=B 冻结，不做映射回填")
    with conn:
        conn.executemany(
            "INSERT OR IGNORE INTO trace_backfill_unavailable"
            "(trade_id,symbol,side,trade_date,reason,source,created_at) VALUES(?,?,?,?,?,?,?)",
            [(tid, sym, side, d, reason, SOURCE, stamp) for tid, sym, side, d in rows])
    marked = conn.execute(
        "SELECT count(*) FROM trace_backfill_unavailable WHERE source=?", (SOURCE,)).fetchone()[0]

    by_side = dict(conn.execute(
        "SELECT side,count(*) FROM trace_backfill_unavailable WHERE source=? GROUP BY side",
        (SOURCE,)).fetchall())
    by_ym = dict(conn.execute(
        "SELECT substr(trade_date,1,7),count(*) FROM trace_backfill_unavailable "
        "WHERE source=? GROUP BY 1 ORDER BY 1", (SOURCE,)).fetchall())
    by_symbol = dict(conn.execute(
        "SELECT symbol,count(*) FROM trace_backfill_unavailable WHERE source=? "
        "GROUP BY symbol ORDER BY 2 DESC", (SOURCE,)).fetchall())
    by_date = dict(conn.execute(
        "SELECT trade_date,count(*) FROM trace_backfill_unavailable WHERE source=? "
        "GROUP BY 1 ORDER BY 1", (SOURCE,)).fetchall())

    payload = {
        "generated_at": stamp,
        "ruling": "DR22-01 choose=B (R21-01)",
        "cutoff": CUTOFF,
        "source": SOURCE,
        "table": "trace_backfill_unavailable",
        "counts": {
            "trades_total": conn.execute("SELECT count(*) FROM trades").fetchone()[0],
            "trades_kept": kept_total,
            "kept_upto_cutoff": conn.execute(
                "SELECT count(*) FROM trades WHERE dedup_status='kept' AND trade_date<=?",
                (CUTOFF,)).fetchone()[0],
            "traceable": traceable,
            "backfill_unavailable": len(rows),
            "marked_in_table": marked,
            "kept_after_cutoff": conn.execute(
                "SELECT count(*) FROM trades WHERE dedup_status='kept' AND trade_date>?",
                (CUTOFF,)).fetchone()[0],
        },
        "distribution": {"by_side": by_side, "by_month": by_ym,
                         "by_date": by_date, "by_symbol": by_symbol},
        "note": ("历史不做映射（B）；2026-11-26 起 e/run_daily 对缺 order_id 的新成交抛 "
                 "TraceContractError。旁表只增不改，trades/order_trace 行数不变。"),
    }
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    out = OUT_DIR / f"trace_backfill_{now.astimezone().strftime('%Y%m%d')}.json"
    out.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(payload["counts"], ensure_ascii=False))
    print(f"marked={marked} report={out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
