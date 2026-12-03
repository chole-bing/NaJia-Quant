# -*- coding: utf-8 -*-
"""通达信历史盘后包回溯：聚合每日市场广度（F_breadth / F_limit 的数据底座）

为什么要有这个脚本：
  审计 2026-11-16 实测，通达信官网的**历史**盘后包同样可下（20221117 / 20250616 / 20251117 都是 200），
  且现有 `s_tdx._parse_package` 能直接解（偏移量四年未变）。所以"广度/涨停只能等逐日累计"
  这个前提不成立 —— 这两个因子今天就能出真值。

流程：
  1. 交易日历来自深交所 monthList（逐月取，不靠 404 试探白打请求）
  2. 逐日下载 https://www.tdx.com.cn/products/data/data/g4day/{ymd}.zip
  3. 用 `s_tdx.parse_package` 解析 → 按板块涨跌幅上限聚合
  4. 落盘 `d/out/breadth_daily.parquet`（断点续跑：已有日期跳过）

用法：
  python -m d.f.backfill_tdx --trading-days 300        # 最近 300 个交易日（推荐）
  python -m d.f.backfill_tdx --start 2019-01-02 --end 2026-11-16   # 全历史（约 5 小时）
"""
from __future__ import annotations

import argparse
import datetime
import sys
import time
from pathlib import Path

from ..sources import base, s_szse, s_tdx

OUT = base.D_DIR / "out" / "breadth_daily.parquet"

# 涨跌幅上限（按板块）；ST 单独 5%
LIMIT_PCT = {"main": 0.10, "gem": 0.20, "star": 0.20, "bj": 0.30, "st": 0.05}
TOL = 0.002        # 涨停判定容差（0.2%），避免四舍五入/复权误差漏判


def trading_days(start: str, end: str) -> list[str]:
    """从深交所月历取交易日。start/end 形如 'YYYY-MM-DD'。

    月历会给出**整个月**的 jybz（含未来日期），必须再按 today 截断——
    否则会把明天/下周的"交易日"当成可下载日，白打 404。
    """
    today = datetime.date.today().isoformat()
    out: list[str] = []
    y, m = int(start[:4]), int(start[5:7])
    ey, em = int(end[:4]), int(end[5:7])
    while (y, m) <= (ey, em):
        for d, is_trading in s_szse.calendar(y, m):
            if is_trading and start <= d <= min(end, today):
                out.append(d)
        m += 1
        if m > 12:
            y, m = y + 1, 1
    return sorted(set(out))


def last_n_trading_days(n: int, end: str | None = None) -> list[str]:
    """往前推 n 个交易日（按自然日 1.6 倍窗口取日历再截断，遇长假自动补）。"""
    end_d = datetime.date.fromisoformat(end) if end else datetime.date.today()
    start_d = end_d - datetime.timedelta(days=int(n * 1.6) + 30)
    days = trading_days(start_d.isoformat(), end_d.isoformat())
    return days[-n:]


def _kind(code: str, name: str) -> str:
    """涨跌幅上限分档。

    ST 只在**主板**是 5%：创业板（300）/科创板（688）的 ST 仍是 20%（审计 2026-11-16）。
    先判板块、再判 ST，否则创业板 ST 涨 6% 就会被算成涨停，limit_up 虚高。

    已知噪声：新股上市首日无涨跌幅限制，会被计入涨停（每天约 1–2 只），接受。
    """
    if code.startswith(("688", "689")):
        return "star"
    if code.startswith("30"):
        return "gem"
    if code.startswith(("8", "4", "92")):
        return "bj"
    if "ST" in (name or "").upper():
        return "st"
    return "main"


def _is_stock(market: str, code: str) -> bool:
    """只统计个股：排除 ETF（15/51/56/58）、债券（1x）、指数（000/399/880/999）。"""
    if market == "sh":
        return code.startswith(("60", "68"))
    if market == "sz":
        return code.startswith(("00", "30"))
    if market == "bj":
        return code.startswith(("8", "4", "92"))
    return False


def aggregate(rows: list[dict]) -> dict:
    """把一天的盘后包行聚合成广度指标。"""
    up = down = flat = limit_up = zhaban = total = 0
    for r in rows:
        if not _is_stock(r["market"], str(r["code"])):
            continue
        prev_close, close, high = r["prev_close"], r["close"], r["high"]
        if prev_close <= 0 or close <= 0:
            continue
        total += 1
        chg = close / prev_close - 1
        if chg > 1e-4:
            up += 1
        elif chg < -1e-4:
            down += 1
        else:
            flat += 1
        thr = LIMIT_PCT[_kind(str(r["code"]), r.get("name", ""))]
        if chg >= thr - TOL:
            limit_up += 1
        elif high / prev_close - 1 >= thr - TOL:
            zhaban += 1
    return {"up_cnt": up, "down_cnt": down, "flat_cnt": flat,
            "limit_up": limit_up, "zhaban": zhaban, "total_stock": total}


def _fetch_day(ymd: str) -> tuple[list[dict] | None, str]:
    """下载并解析某个交易日的包 → (rows, 状态说明)。"""
    compact = ymd.replace("-", "")
    url = s_tdx.PKG_URL.format(ymd=compact)
    r = base.http_get("tdx", url, parse="bytes", timeout=90, attempts=2)
    if r.status != 200 or not r.payload or r.payload[:2] != b"PK":
        return None, f"status={r.status} bytes={r.raw_bytes}"
    try:
        rows, _counts = s_tdx.parse_package(r.payload, compact)
    except Exception as e:  # noqa: BLE001 —— 单个坏包不能中断整批
        return None, f"parse {type(e).__name__}: {str(e)[:80]}"
    return rows, f"{len(rows)} 条"


def _flush(aggs: list[dict], out_path: Path) -> None:
    if not aggs:
        return
    import pandas as pd
    df = pd.DataFrame(aggs)
    if out_path.exists():
        old = pd.read_parquet(out_path)
        df = pd.concat([old, df], ignore_index=True)
    df = df.drop_duplicates(subset=["date"], keep="last").sort_values("date")
    out_path.parent.mkdir(parents=True, exist_ok=True)
    df.to_parquet(out_path, index=False)


def backfill(days: list[str], force: bool = False, flush_every: int = 25,
             gap: float = 0.2) -> dict:
    """逐日回溯。已落盘的日期默认跳过（断点续跑）。"""
    import pandas as pd
    have: set[str] = set()
    if OUT.exists() and not force:
        have = set(pd.read_parquet(OUT)["date"].astype(str))
    todo = [d for d in days if d not in have]
    if not todo:
        return {"requested": len(days), "skipped": len(days), "done": 0, "failed": [],
                "out": str(OUT)}

    aggs: list[dict] = []
    failed: list[tuple[str, str]] = []
    t0 = time.monotonic()
    for i, d in enumerate(todo, 1):
        rows, msg = _fetch_day(d)
        if rows is None:
            failed.append((d, msg))
            print(f"  [{i}/{len(todo)}] {d} FAIL {msg}", flush=True)
        else:
            agg = aggregate(rows)
            agg["date"] = d
            aggs.append(agg)
            if len(aggs) >= flush_every:
                _flush(aggs, OUT)
                aggs = []
            if i % 20 == 0 or i == len(todo):
                el = time.monotonic() - t0
                eta = el / i * (len(todo) - i)
                print(f"  [{i}/{len(todo)}] {d} up={agg['up_cnt']} down={agg['down_cnt']} "
                      f"lu={agg['limit_up']} zb={agg['zhaban']} | {el/60:.1f}min "
                      f"eta {eta/60:.1f}min", flush=True)
        if gap:
            time.sleep(gap)
    _flush(aggs, OUT)
    return {"requested": len(days), "skipped": len(days) - len(todo), "done": len(todo) - len(failed),
            "failed": failed, "out": str(OUT), "elapsed_min": round((time.monotonic() - t0) / 60, 1)}


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="通达信历史盘后包 → 每日广度指标")
    ap.add_argument("--start", default="", help="起始日 YYYY-MM-DD")
    ap.add_argument("--end", default="", help="结束日 YYYY-MM-DD（默认今天）")
    ap.add_argument("--trading-days", type=int, default=0, help="只回溯最近 N 个交易日")
    ap.add_argument("--force", action="store_true", help="忽略已有 parquet 重跑")
    args = ap.parse_args(argv)

    if args.trading_days > 0:
        days = last_n_trading_days(args.trading_days, args.end or None)
    else:
        start = args.start or "2025-09-01"
        end = args.end or datetime.date.today().isoformat()
        days = trading_days(start, end)

    print(f"目标 {len(days)} 个交易日：{days[0]} ~ {days[-1]}" if days else "无交易日", flush=True)
    res = backfill(days, force=args.force)
    print(f"完成：done={res['done']} skipped={res['skipped']} failed={len(res['failed'])}")
    if res["failed"]:
        print("  失败样例:", res["failed"][:5])
    print("  输出:", res["out"])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
