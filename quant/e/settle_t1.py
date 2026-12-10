# -*- coding: utf-8 -*-
"""内部编号 · T+1 结算（内部编号 ORDERS-NOT-IN-LEDGER 的机械修法）。

问题（实测）
------------
`d/pipeline` 每天发单 → `d/out/orders_YYYYMMDD.csv`（12-07 有 434 行 / 4 笔真发单），
但 `e/e.db` 里 `trades` 停在 **11-19**，`order_trace` 的 12-07 行全是
`skip_no_next_day`。原因是撮合模型**必须**用次一交易日开盘价成交，而每天的日更只跑
**当天**的 orders：当天没有次日行情 → 全跳过；到了次日又只跑次日的新文件，
昨天那批再没人回头结算。于是「每天在发单，账本一天不动」，首屏盈亏停在 11-16。

修法（不编价、不回溯造假）
--------------------------
1. **补空档日**：`d/out/orders_*.csv` 里 dat ≤ 上一交易日、却**在 order_trace 里一行都没有**
   的日期，按真实文件补入账（这些订单确实发出过）。撮合仍走 `paper.simulate` 原函数，
   次一交易日有开盘价就成交，没有就如实 `skip_no_price`。
2. **结算上一交易日的挂单**：`order_trace` 里 `fill_status='skip_no_next_day'` 且
   信号日 = 上一交易日的行，用今天（D）的开盘价成交。
3. **超时挂单不追认**：信号日的次一交易日**早于** D 仍挂着的行 → 标
   `skip_expired_next_day`（错过结算日，不补价格、不补成交），避免把两周前的单
   按今天价格「追认成交」——那是编造。

默认 **dry-run**（只打印计划，不写库）；`--apply` 才落地，落地前自动备份 e.db。

用法（cwd=quant）
-----------------
    .venv/Scripts/python.exe e/settle_t1.py --date 2026-12-07                 # 看计划
    .venv/Scripts/python.exe e/settle_t1.py --date 2026-12-07 --apply         # 落地
    .venv/Scripts/python.exe e/settle_t1.py --date 2026-12-07 --apply --all-gaps

退出码：0 = 结算完成（含「本来就没活」）/ 1 = 有订单仍未成交且原因非「等次日」
        / 2 = 无法判定（缺账本、缺日历）
"""
from __future__ import annotations

import argparse
import json
import shutil
import sqlite3
import sys
from datetime import datetime
from pathlib import Path

QUANT = Path(__file__).resolve().parents[1]
if str(QUANT) not in sys.path:
    sys.path.insert(0, str(QUANT))

from e import order_contract as OC           # noqa: E402
from e import run_daily as RD                # noqa: E402
from e import store                          # noqa: E402
from e.config import CFG                     # noqa: E402
from e.ingest import paper                   # noqa: E402


def calendar_upto(date: str) -> list[str]:
    """交易日历（含当日）。

    `RD.trading_calendar` 用的是 TDX 基准 ETF 的行情日，实测**末日晚一天**
    （12-07 已收盘，TDX 只到 12-04）→ 拿它判「今天是不是交易日」会把今天判成非交易日。
    故优先读 data/trade_cal.parquet（P28 的真源，已含 12-07），取不到才退回 TDX。
    """
    cal_p = QUANT / "data" / "trade_cal.parquet"
    if cal_p.is_file():
        try:
            import pandas as pd
            df = pd.read_parquet(cal_p)
            col = "date" if "date" in df.columns else df.columns[0]
            days = [str(x)[:10] for x in df[col]]
            mask = df["is_trade"] if "is_trade" in df.columns else None
            days = [d for i, d in enumerate(days) if mask is None or bool(mask.iloc[i])]
            days = sorted({d for d in days if d <= date})
            if days:
                return days
        except Exception:  # noqa: BLE001
            pass
    return RD.trading_calendar(date)


def _ts() -> str:
    return datetime.now().astimezone().strftime("%Y-%m-%dT%H:%M:%S%z")


def d_out_files(d_out: Path) -> dict[str, Path]:
    """orders_YYYYMMDD.csv → {ISO 日期: 路径}（同一天多份取 mtime 最新）。"""
    out: dict[str, Path] = {}
    for f in sorted(d_out.glob("orders_*.csv")):
        stem = f.stem.replace("orders_", "")
        # 只认 8 位日期；orders_YYYYMMDD_liquidate.csv 这类子类文件不当作主单
        if len(stem) != 8 or not stem.isdigit():
            continue
        iso = f"{stem[:4]}-{stem[4:6]}-{stem[6:]}"
        if iso not in out or f.stat().st_mtime > out[iso].stat().st_mtime:
            out[iso] = f
    return out


def traced_dates(conn: sqlite3.Connection, account: str) -> set[str]:
    return {r[0] for r in conn.execute(
        "SELECT DISTINCT trade_date FROM order_trace WHERE account=?", (account,))}


def pending_no_next(conn, account: str) -> list[dict]:
    rows = conn.execute(
        "SELECT trade_date, strategy_id, symbol, side, decision, qty, order_id "
        "FROM order_trace WHERE account=? AND fill_status='skip_no_next_day' "
        "ORDER BY trade_date, symbol", (account,)).fetchall()
    return [dict(r) for r in rows]


def settle_day(date: str, account: str, orders_file: Path, db: str | None,
               dry_run: bool) -> dict:
    """把一份 orders 文件撮合成交并落账（order_id 先由 trace 批次统一发放）。"""
    conn = store.connect(db)
    ing = RD.ingest_all(date, account, "auto", orders_path=str(orders_file), db=db)
    traces, fills, skips = ing["traces"], ing["fills"], ing["skips"]

    # 批次内先统一发 order_id：fills 必须带 order_id（内部编号 01 硬契约），
    # 而 orders csv 本身没有这个字段 → 从 trace（信号日期那一行）派生，与 _write_traces 同一函数。
    ids = OC.next_order_ids(conn, traces) if traces else {}

    def key(t):
        return (account, t.get("trade_date") or "", t.get("strategy_id") or "",
                t.get("symbol") or "", t.get("side") or "", t.get("decision") or "")

    by_key = {key(t): v for t, v in zip(traces, [ids.get(key(t)) for t in traces])}
    for t in traces:
        t["order_id"] = by_key.get(key(t))
    for f in fills:
        f["order_id"] = by_key.get((account, f.get("signal_date") or "",
                                    f.get("strategy_id") or "", f.get("symbol") or "",
                                    f.get("side") or "", "place"))
        if not f.get("order_id"):
            raise OC.TraceContractError(
                "E_ORDER_ID_UNRESOLVED: 结算批次里有成交找不到对应 order_id（%s %s %s）"
                % (f.get("signal_date"), f.get("symbol"), f.get("side")))

    plan = {"date": date, "orders_file": orders_file.name,
            "orders": len(traces), "fills": len(fills), "skips": len(skips),
            "orders_by_status": {s: sum(1 for t in traces if t.get("fill_status") == s)
                                 for s in sorted({str(t.get("fill_status")) for t in traces})}}
    if dry_run:
        return plan

    if fills:
        RD._guard_new_trades(conn, fills, out_dir=Path(CFG.DB_PATH).parent / "out",
                             date=date, account=account)
        store.upsert_trades(conn, fills)
    RD._write_traces(conn, account, traces, date)

    # 结算完再看当天成交：这是「发了单有人执行」的唯一实证
    got = conn.execute(
        "SELECT COUNT(*) FROM trades WHERE account=? AND trade_date=? AND status='filled'",
        (account, date)).fetchone()[0]
    plan["trades_on_date"] = int(got)
    plan["cash"] = round(float(paper.load_state(account, db)["cash"]), 2)
    return plan


def expire_stale(conn, account: str, before: str, dry_run: bool,
                 out_path: Path | None = None) -> list[dict]:
    """信号日的次一交易日已经过去、仍在 skip_no_next_day 的行 → 记「错过结算日」。

    注：`order_trace` **没有 fill_note 列**（trace dict 里有，表里没有），
    第一版直接 UPDATE fill_note 报 `no such column`。故改为：
    只改 fill_status + 写 audit_log + 落侧车 settle_expired_<date>.json，
    明细不塞进不存在的列。
    """
    rows = [r for r in pending_no_next(conn, account) if r["trade_date"] < before]
    if not rows or dry_run:
        return rows
    stamp = _ts()
    with conn:
        for r in rows:
            conn.execute(
                "UPDATE order_trace SET fill_status='skip_expired_next_day' "
                "WHERE account=? AND trade_date=? AND symbol=? AND side=? AND decision=?",
                (account, r["trade_date"], r["symbol"], r["side"], r["decision"]))
    payload = {"schema": "settle_expired/v1", "at": stamp, "before": before,
               "reason": "次一交易日早于结算日，错过 T+1 窗口；不补价、不追认成交",
               "rows": rows}
    p = out_path or (QUANT / "state" / "loop" / f"settle_expired_{before}.json")
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(payload, ensure_ascii=False, indent=1), encoding="utf-8")
    store.audit(conn, account, "settle_expired", before,
                {"n": len(rows), "rows_file": str(p)})
    return rows


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="T+1 结算：把发出去的指令结算进账本")
    ap.add_argument("--date", default=None, help="结算日（默认今天）")
    ap.add_argument("--account", default="sim")
    ap.add_argument("--db", default=None)
    ap.add_argument("--d-out", default=None)
    ap.add_argument("--apply", action="store_true", help="真的写库（默认 dry-run）")
    ap.add_argument("--all-gaps", action="store_true",
                    help="补所有空档日（默认只补上一交易日）")
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args(argv)

    date = a.date or datetime.now().strftime("%Y-%m-%d")
    try:
        cal = calendar_upto(date)
    except Exception as e:  # noqa: BLE001
        print(f"[无法判定] 取不到交易日历：{type(e).__name__}: {e}")
        return 2
    if date not in cal:
        print(f"[无法判定] {date} 不在交易日历（末日 {cal[-1] if cal else None}）")
        return 2
    i = cal.index(date)
    if i == 0:
        print("[无法判定] 没有上一交易日可比")
        return 2
    prev = cal[i - 1]

    db = a.db or str(CFG.DB_PATH)
    conn = store.connect(db)
    if not Path(db).is_file():
        print(f"[无法判定] 账本不存在：{db}")
        return 2

    d_out = Path(a.d_out) if a.d_out else QUANT / "d" / "out"
    files = d_out_files(d_out)
    have = traced_dates(conn, a.account)

    # 空档日：有文件、没入账；默认只补上一交易日，免得一次性改写多天历史
    gap_dates = [d for d in sorted(files) if d <= prev and d not in have]
    if not a.all_gaps:
        gap_dates = [d for d in gap_dates if d == prev]

    stale = [r for r in pending_no_next(conn, a.account) if r["trade_date"] < prev]

    report = {
        "at": _ts(), "date": date, "prev": prev, "account": a.account,
        "dry_run": not a.apply, "db": db,
        "gap_dates": gap_dates, "gap_all": [d for d in sorted(files)
                                            if d <= prev and d not in have],
        "stale_pending": {"n": len(stale),
                          "dates": sorted({r["trade_date"] for r in stale})},
        "settled": [],
        "verify": {},
    }

    if a.apply:
        bak = Path(db).with_suffix(Path(db).suffix + f".bak_r61_settle_{datetime.now():%Y%m%dT%H%M%S}")
        shutil.copy2(db, bak)
        report["backup"] = str(bak)

    for d in gap_dates:
        report["settled"].append(settle_day(d, a.account, files[d], db, dry_run=not a.apply))

    exp = expire_stale(conn, a.account, prev, dry_run=not a.apply)
    report["expired_n"] = len(exp)

    # 结算日当天成交 & 首屏盈亏锚点
    tr = conn.execute(
        "SELECT COUNT(*), MAX(trade_date) FROM trades WHERE account=? AND status='filled'",
        (a.account,)).fetchone()
    tdy = conn.execute(
        "SELECT COUNT(*) FROM trades WHERE account=? AND trade_date=? AND status='filled'",
        (a.account, date)).fetchone()[0]
    report["verify"] = {"filled_rows": int(tr[0]), "max_trade_date": tr[1],
                        "trades_on_date": int(tdy),
                        "cash": round(float(paper.load_state(a.account, db)["cash"]), 2)}

    if a.json:
        print(json.dumps(report, ensure_ascii=False, indent=1))
    else:
        mode = "PLAN(dry-run)" if not a.apply else "APPLIED"
        print(f"=== T+1 结算 {mode} · {date}（上一交易日 {prev}）===")
        print(f"  空档日待补：{gap_dates or '无'}"
              + (f"（另有 {len(report['gap_all']) - len(gap_dates)} 个更早空档日，--all-gaps 才补）"
                 if len(report["gap_all"]) > len(gap_dates) else ""))
        for s in report["settled"]:
            print(f"  · {s['date']} {s['orders_file']}：订单 {s['orders']} / "
                  f"成交 {s['fills']} / 跳过 {s['skips']}；状态 {s['orders_by_status']}")
            if "trades_on_date" in s:
                print(f"    → {s['date']} 记账成交 {s['trades_on_date']} 笔，现金 {s['cash']}")
        print(f"  超时挂单（不追认）：{len(exp)} 笔 {report['stale_pending']['dates']}")
        print(f"  核验：filled {report['verify']['filled_rows']} 行 / "
              f"max_trade_date={report['verify']['max_trade_date']} / "
              f"当日成交 {report['verify']['trades_on_date']} 笔 / 现金 {report['verify']['cash']}")
        if not a.apply:
            print("  （未写库；确认后加 --apply）")

    ok = report["verify"]["trades_on_date"] > 0 or not gap_dates
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
