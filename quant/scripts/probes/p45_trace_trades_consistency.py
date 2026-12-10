# -*- coding: utf-8 -*-
"""P45 · 成交账与指令账互证（内部编号 新增）。

事故形态（内部编号 实测）：同一天重跑日更，`INSERT OR REPLACE` 把 `order_trace` 的
`fill_status` 从 `filled` 改成 `suppressed_max_total_pos`，而 `trades` 里仍是 `filled`。
两本账对同一天给出相反结论 —— 事后无法回答「这笔到底成交没有」。

判据：
  1. 对 `trades.status='filled'` 的每一笔，同 (trade_date, symbol, side) 的
     `order_trace.decision='place'` 行必须存在，且 `fill_status` 不是 `suppressed_*` / `skip_*`
  2. 控制组：把副本里一条改成 suppressed，检测器必须报 ≥1（证明有区分力）
  3. 起点 `since` 之前的历史不追究（契约只约束新账）
GREEN=0 处矛盾；RED=列出前 5 条；BLOCKED=库读不到。
"""
from __future__ import annotations

import json
import shutil
import sqlite3
import sys
import tempfile
from pathlib import Path

QUANT = Path(__file__).resolve().parents[2]
DB = QUANT / "e" / "e.db"
SINCE = "2026-11-26"
REPRO = "python scripts/probes/p45_trace_trades_consistency.py"


def conflicts(conn) -> list[dict]:
    # 口径（元规则 51）：order_trace.trade_date 记的是**信号日**，trades.trade_date 是
    # **成交日**（T+1）。按同日 join 会得到一批假红（实测 4 条）。真正可对齐的锚是
    # deal_no 里的信号日：P-<signal_date>-<symbol>-<side>。
    rows = conn.execute(
        "SELECT t.trade_date, t.symbol, t.side, t.status, o.fill_status, o.order_id "
        "FROM trades t LEFT JOIN order_trace o "
        "  ON o.trade_date=substr(t.deal_no,3,10) AND o.symbol=t.symbol AND o.side=t.side "
        "     AND o.decision='place' AND o.account=t.account "
        "WHERE t.status='filled' AND t.trade_date>=? AND t.source_channel='paper'",
        (SINCE,)).fetchall()
    out = []
    for d, sym, side, st, fs, oid in rows:
        if fs is None or str(fs).startswith(("suppressed", "skip")):
            out.append({"date": d, "symbol": sym, "side": side,
                        "trades": st, "trace_fill_status": fs, "order_id": oid})
    return out


def emit(verdict, fact, actual, extra=None):
    d = {"probe": "P45", "verdict": verdict,
         "title": "成交账(trades) 与指令账(order_trace) 互证",
         "fact": fact, "expect": "filled 的成交在指令账里不得是 suppressed/skip；控制组必红",
         "actual": actual, "source": "e/e.db trades × order_trace", "repro": REPRO,
         "impact": "两账矛盾 = 无法判断成交真假，净值与回撤都不可信"}
    if extra:
        d.update(extra)
    print(json.dumps(d, ensure_ascii=False))


def main() -> int:
    if not DB.is_file():
        emit("BLOCKED", f"缺 {DB}", "库可读", "不存在")
        return 2
    conn = sqlite3.connect(DB)
    bad = conflicts(conn)
    # 控制组：副本里把一条 filled 的改成 suppressed，必须被抓到
    tmpdir = Path(tempfile.mkdtemp(prefix="p45_"))
    copy = tmpdir / "e.db"
    shutil.copy2(DB, copy)
    c2 = sqlite3.connect(copy)
    # 控制组必须打**真有成交**的那一行，否则打空（内部编号 首版打中了一条无关 place 行，
    # 检出 0 处 → 被自己的控制组判红，这是对的：证明判据不会假绿）。
    c2.execute(
        "UPDATE order_trace SET fill_status='suppressed_max_total_pos' WHERE order_id=("
        "  SELECT o.order_id FROM trades t JOIN order_trace o"
        "    ON o.trade_date=substr(t.deal_no,3,10) AND o.symbol=t.symbol"
        "   AND o.side=t.side AND o.decision='place'"
        "  WHERE t.status='filled' AND t.source_channel='paper' AND t.trade_date>=?"
        "  ORDER BY t.trade_date DESC LIMIT 1)", (SINCE,))
    c2.commit()
    ctrl = len(conflicts(c2))
    c2.close()
    shutil.rmtree(tmpdir, ignore_errors=True)
    fact = (f"矛盾 {len(bad)} 处（since={SINCE}，paper filled 笔数口径）；"
            f"控制组注入 1 处后检出 {ctrl} 处")
    if ctrl < 1:
        emit("RED", fact, "控制组未变红 = 检测器失效", {"sample": bad[:5]})
        return 1
    if bad:
        emit("RED", fact, f"前 5 条：{bad[:5]}", {"sample": bad[:5]})
        return 1
    emit("GREEN", fact, "0 处矛盾，且控制组能抓到 1 处")
    return 0


if __name__ == "__main__":
    sys.exit(main())
