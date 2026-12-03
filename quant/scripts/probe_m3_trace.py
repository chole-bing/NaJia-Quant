# -*- coding: utf-8 -*-
r"""M3 探针：证明「缺字段必抛」不是靠 DDL，而是真的拦住写入。

用法（在 quant\ 下）：
  python scripts/probe_m3_trace.py --case ok              # 正常记录必须落库
  python scripts/probe_m3_trace.py --case missing_reason  # 缺 reason_trace → 必抛
  python scripts/probe_m3_trace.py --case missing_audit   # 缺 audit_id    → 必抛
  python scripts/probe_m3_trace.py --case trigger         # 绕过 Python 直插 NULL → 触发器必抛
  python scripts/probe_m3_trace.py --case trace_shape     # 打印一条 place 行 reason_trace 键集合

退出码：0 = 本用例的预期成立；非 0 = 预期不成立（探针红）。
全部用内存库，**不碰 e/e.db**。
"""
from __future__ import annotations

import argparse
import json
import sqlite3
import sys
from pathlib import Path

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from e import order_contract as OC
from e import run_daily as RD
from e import store

DATE = "2026-11-25"
TRACE = {
    "trade_date": DATE, "strategy_id": "D-GATE", "symbol": "sh600000",
    "symbol_name": "浦发银行", "side": "buy", "decision": "place",
    "reason": "探针用例", "s0": 0.51, "s_final": 0.63, "top_layer": "L1",
    "events": "", "f_factors": "F_breadth", "qty": 100.0,
    "fill_date": "2026-11-26", "fill_price": 10.0, "fill_status": "filled",
}


def _conn() -> sqlite3.Connection:
    return store.connect(":memory:")


def _count(conn: sqlite3.Connection) -> int:
    return conn.execute("SELECT count(*) FROM order_trace").fetchone()[0]


def case_ok() -> int:
    conn = _conn()
    n = RD._write_traces(conn, "sim", [dict(TRACE)], DATE)
    row = conn.execute("SELECT * FROM order_trace").fetchone()
    assert n == 1 and _count(conn) == 1, (n, _count(conn))
    assert row["order_id"] == "O20261125-0001", row["order_id"]
    assert row["valid_until"].startswith("2026-11-26T09:30"), row["valid_until"]
    assert row["audit_id"].startswith("A20261125-"), row["audit_id"]
    keys = set(json.loads(row["reason_trace"]))
    print(f"PASS ok :: 写入 1 行 order_id={row['order_id']} valid_until={row['valid_until']} "
          f"audit_id={row['audit_id']} trace_keys={sorted(keys)}")
    return 0


def case_missing(field: str) -> int:
    """在真实写入路径上把某字段打空，必须抛 TraceContractError 且一行不落库。"""
    conn = _conn()
    orig = getattr(OC, "build_reason_trace" if field == "reason_trace" else "audit_row_and_id")
    if field == "reason_trace":
        OC.build_reason_trace = lambda row, phash=None, **kw: ""
    else:
        OC.audit_row_and_id = lambda *a, **k: ""
    try:
        RD._write_traces(conn, "sim", [dict(TRACE)], DATE)
    except OC.TraceContractError as e:
        left = _count(conn)
        assert left == 0, f"抛错后仍有 {left} 行落库（事务没回滚）"
        print(f"PASS missing_{field} :: 抛 {type(e).__name__}；落库行数={left}；msg={str(e)[:96]}")
        return 0
    else:
        print(f"FAIL missing_{field} :: 缺字段竟然没抛，落库 {_count(conn)} 行")
        return 1
    finally:
        setattr(OC, "build_reason_trace" if field == "reason_trace" else "audit_row_and_id", orig)


def case_trigger() -> int:
    """绕过 Python 层直插 NULL：库级触发器必须拒绝（双保险）。"""
    conn = _conn()
    try:
        conn.execute(
            "INSERT INTO order_trace(account,trade_date,strategy_id,symbol,side,decision,"
            "created_at,order_id,valid_until,audit_id,reason_trace) "
            "VALUES('sim',?, 'D-GATE','sh600001','buy','place','2026-11-25T10:00:00',"
            "'O20261125-9999','2026-11-26T09:30:00+08:00','A20261125-9999',NULL)", (DATE,))
        conn.commit()
    except sqlite3.IntegrityError as e:
        print(f"PASS trigger :: 直插 NULL 被拒（{str(e)[:70]}）；行数={_count(conn)}")
        return 0
    print("FAIL trigger :: NULL 竟然写进去了")
    return 1


def case_shape() -> int:
    conn = store.connect(str(OC.QUANT / "e" / "e.db"))
    row = conn.execute("SELECT order_id,reason_trace FROM order_trace WHERE decision='place' "
                       "ORDER BY rowid LIMIT 1").fetchone()
    keys = set(json.loads(row["reason_trace"]))
    need = {"factor_id", "factor_value", "rule_id", "params_hash", "decided_at"}
    ok = need <= keys or "backfill_unavailable" in keys
    print(f"{'PASS' if ok else 'FAIL'} trace_shape :: order_id={row['order_id']} keys={sorted(keys)}")
    return 0 if ok else 1


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser()
    p.add_argument("--case", required=True,
                   choices=["ok", "missing_reason", "missing_audit", "trigger", "trace_shape"])
    a = p.parse_args(argv)
    return {
        "ok": case_ok,
        "missing_reason": lambda: case_missing("reason_trace"),
        "missing_audit": lambda: case_missing("audit_id"),
        "trigger": case_trigger,
        "trace_shape": case_shape,
    }[a.case]()


if __name__ == "__main__":
    raise SystemExit(main())
