# -*- coding: utf-8 -*-
"""M3 指令表契约自检组（`_selftest_all` 的 e 组）。

防的失效：**只加列不校验** —— describe 看得到 6 列，但缺字段照样落库；
以及回填漏计数导致「不可回填」被静默吞掉。
"""
from __future__ import annotations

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
    "side": "buy", "decision": "place", "reason": "自检", "s0": 0.4, "s_final": 0.7,
    "top_layer": "L1", "events": "", "f_factors": "F_breadth", "qty": 100.0,
    "fill_date": "2026-11-26", "fill_price": 10.0, "fill_status": "filled",
}


def _selftest() -> list[tuple[str, bool, str]]:
    out: list[tuple[str, bool, str]] = []
    conn = store.connect(":memory:")

    cols = {r[1] for r in conn.execute("pragma table_info(order_trace)")}
    miss = [c for c in OC.ORDER_FIELDS if c not in cols]
    out.append(("六字段在表内", not miss, f"missing={miss}"))

    n = RD._write_traces(conn, "sim", [dict(TRACE)], DATE)
    row = conn.execute("SELECT * FROM order_trace").fetchone()
    out.append(("正常记录可落库", n == 1 and row is not None,
                f"order_id={row['order_id'] if row else None}"))
    keys = set(json.loads(row["reason_trace"])) if row else set()
    out.append(("reason_trace 五键齐全",
                {"factor_id", "factor_value", "rule_id", "params_hash", "decided_at"} <= keys,
                f"keys={sorted(keys)}"))
    out.append(("order_id 唯一", conn.execute(
        "SELECT count(*)-count(distinct order_id) FROM order_trace").fetchone()[0] == 0, "gap=0"))

    orig = OC.build_reason_trace
    # 内部编号 17 附带修复：run_daily._write_traces 现已多传 operator=，旧桩签名缺这个
    # 关键字 → 直接 TypeError，整组自检变成 ERROR（不是断言失败，是夹具过期）。
    OC.build_reason_trace = lambda row, phash=None, **kw: ""
    try:
        RD._write_traces(conn, "sim", [{**TRACE, "symbol": "sh600001"}], DATE)
        raised, msg = False, ""
    except OC.TraceContractError as e:
        raised, msg = True, str(e)[:60]
    finally:
        OC.build_reason_trace = orig
    out.append(("缺 reason_trace 必抛", raised, msg))

    orig2 = OC.audit_row_and_id
    OC.audit_row_and_id = lambda *a, **k: ""
    try:
        RD._write_traces(conn, "sim", [{**TRACE, "symbol": "sh600002"}], DATE)
        raised2, msg2 = False, ""
    except OC.TraceContractError as e:
        raised2, msg2 = True, str(e)[:60]
    finally:
        OC.audit_row_and_id = orig2
    out.append(("缺 audit_id 必抛", raised2, msg2))

    try:
        conn.execute(
            "INSERT INTO order_trace(account,trade_date,strategy_id,symbol,side,decision,"
            "created_at,order_id,valid_until,audit_id,reason_trace) VALUES('sim',?,'D-GATE',"
            "'sh600003','buy','place','2026-11-25T10:00:00','O20261125-9998',"
            "'2026-11-26T09:30:00+08:00','A20261125-9998',NULL)", (DATE,))
        trig, tmsg = False, "NULL 竟落库"
    except sqlite3.IntegrityError as e:
        trig, tmsg = True, str(e)[:50]
    out.append(("库级触发器拒 NULL", trig, tmsg))

    total = conn.execute("SELECT count(*) FROM order_trace").fetchone()[0]
    out.append(("失败批次未污染表", total == 1, f"rows={total}"))

    st = OC.backfill(conn)      # 幂等：已有行的 order_id 不变
    row2 = conn.execute("SELECT order_id FROM order_trace WHERE symbol='sh600000'").fetchone()
    out.append(("回填幂等", st["still_empty"] == 0 and row2["order_id"] == row["order_id"],
                f"total={st['total']} empty={st['still_empty']}"))
    return out
