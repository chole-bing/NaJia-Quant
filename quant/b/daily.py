# coding: utf-8
"""日更唯一入口（内部编号）：跑 E 每日主流程，并把这一跑记进 `b/_ledger/runs.csv`。

为什么日更归 `e.run_daily`（而不是复用 `b.verify.run_kh`）
--------------------------------------------------------------------------
runs.csv 原来 7 行全是 `b.verify.run_kh`，因为**只有 run_kh 会写账本**。
而"日更"在本仓库里唯一有实体的东西是 `e/run_daily.py`（模块自述「每日主流程（一键）」：
三通道入账 → 去重 → 绩效/归因 → verdict → 干预建议 → 复盘），它算的正是健康度与
降权链条，**但从头到尾不写 runs.csv**。于是日更既查不到记录，也看不出断没断——
这正是 内部编号 报的那件事。

复用 run_kh 当"日更"是错的：run_kh 跑一次 kh 回测要 3–5 分钟，且回测结果与健康度/
降权链条毫无关系；把回测行当日子记，等于用一张验证台账冒充生产日报。

本模块不改任何判定阈值、不改 E 的健康度算法，只做两件事：
  1. 断言目标日是交易日（用 E 自己的交易日历，数据没落盘也算不可跑）
  2. 跑 `e.run_daily.run()` 并按 runs.csv 原有列追加一行，executor 写真实入口名

用法（在 quant/ 下）：
    .venv\\Scripts\\python.exe -m b.daily --date 2026-11-23
    .venv\\Scripts\\python.exe -m b.daily --date 2026-11-24 --account sim

退出码：0 成功并已记账；1 日更抛错（同样记账，exit_code=1）；2 非交易日/数据未落盘（**不记账**）。
"""
from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

# 账本路径与列名唯一来源：run_kh 已经定义了，这里 import 而不是再抄一份，
# 避免"两处各写一份列名，改了一处另一处悄悄错位"。
from b.verify.run_kh import RUNS_COLS, RUNS_CSV
from e.config import CFG
from e.run_daily import run as run_daily
from e.run_daily import trading_calendar


def _now_iso() -> str:
    return datetime.now(timezone.utc).astimezone().isoformat(timespec="seconds")


def _market_frontier() -> str:
    """行情末日唯一口径：委托 `d.frontier.market_frontier`（M5-1）。

    历史上这里另有一套 TDX/日历回退实现，与 d/ 侧各算一遍必然分叉；现在只留一处。
    """
    try:
        from d.frontier import market_frontier
        return market_frontier().get("frontier") or ""
    except Exception as e:   # noqa: BLE001  读不到就不假装有闸
        print(f"WARN 行情前沿读不到（{type(e).__name__}: {e}）", file=sys.stderr)
        return ""


def _legacy_market_frontier_doc() -> str:
    """（历史说明，保留原文便于追溯，不再被调用）

    内部编号 05：原先读 data/trade_cal.parquet 的末日，那只是**日历的生成日**（实测停
    2026-11-19），而 E 的 PriceBook 实际先读 TDX vipdoc（实测三票已到 2026-11-25 且
    成交量非零）。用日历生成日当前沿会把 11-20~11-25 这些**已有真实行情**的交易日
    全部误挡。这里改成读行情本体，不改比较符（仍是 date > frontier 才拦）。
    """
    try:
        from e.ingest.paper import TdxBook
        b = TdxBook()
        last = []
        for sym in ("sh510300", "sh510500", "sz159915"):
            ser = b.series(sym)
            ds = [d for d in sorted(ser) if float(ser[d].get("volume") or 0) > 0]
            if ds:
                last.append(ds[-1])
        if last:
            if len(set(last)) > 1:
                print(f"WARN 三票行情末日不一致：{dict(zip(('sh510300', 'sh510500', 'sz159915'), last))}，取最小 {min(last)}",
                      file=sys.stderr)
            return min(last)
    except Exception as e:   # noqa: BLE001  kh/tqsdk 读不到就回退，不假绿
        print(f"WARN TDX 行情末日读不到（{type(e).__name__}: {e}），回退 trade_cal", file=sys.stderr)
    try:
        import pandas as pd
        p = Path(__file__).resolve().parents[1] / "data" / "trade_cal.parquet"
        s = pd.to_datetime(pd.read_parquet(p)["date"]).dt.date
        return str(max(s))
    except Exception:   # noqa: BLE001  读不到就不加这道闸，宁可漏也不能假绿
        return ""


class NotTradingDay(Exception):
    """目标日不是可跑的交易日（周末/节假日，或当天行情还没落盘）。"""


def assert_trading_day(date: str) -> None:
    """用 E 的交易日历断言。日历来源是基准 ETF 的真实行情日期（只读）。

    **盘中跑当天会被这里挡下**：今天 2026-11-25 的行情还没落盘，日历末条是 11-24。
    宁可红，也不把"半天数据"记成一次成功的日更。
    """
    # 取**完整日历**（不按目标日截断）：trading_calendar(date) 会只返回 <= date 的日子，
    # 那样任何比末日更晚的日期都会被"自己证明自己"，11-20~11-25 就是这么被记成成功的。
    cal = trading_calendar(None)
    if date not in cal:
        tail = cal[-3:] if cal else []
        raise NotTradingDay(
            f"{date} 不在交易日历内（日历末三天 {tail}）："
            f"要么是非交易日，要么当天行情尚未落盘。不记账。")
    # 上面那份日历是 PriceBook(use_parquet=False) 生成的，末条会跟到"今天"，
    # 无法区分"真交易日"与"行情还没落盘"。所以再加一道**行情前沿**闸：
    # 目标日必须 <= data/trade_cal.parquet 的最大日期（真实行情日历的末日）。
    frontier = _market_frontier()
    if frontier and date > frontier:
        raise NotTradingDay(
            f"{date} 晚于行情数据前沿 {frontier}（data/trade_cal.parquet 末日）："
            f"当天没有行情数据，不记账。")


def append_row(run_id: str, item_id: str, started_at: str, ended_at: str,
               exit_code: int, result_dir: str, executor: str, note: str,
               status: str = "ok") -> None:
    """按 runs.csv 的既有列 append 一行（append-only，不改历史）。

    内部编号 04：表头必须带 status 列；写入前后各数一次数据行，行数不增反减即抛。
    作废只改 status=voided（或另见 runs_voided.csv），**不许删行**。
    """
    from e.ledger import append_run_row as _append
    _append(run_id, item_id, started_at, ended_at, exit_code,
            result_dir, executor, note, status)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="日更唯一入口：跑 E 主流程并记账")
    ap.add_argument("--date", required=True, help="目标交易日 YYYY-MM-DD")
    ap.add_argument("--account", default=CFG.DEFAULT_ACCOUNT, choices=CFG.ACCOUNTS)
    a = ap.parse_args(argv)

    try:
        assert_trading_day(a.date)
    except NotTradingDay as e:
        print(f"SKIP {a.date}: {e}")
        return 2

    from e import ledger as L
    rid = L.new_run_id(a.account)   # 内部编号 33：同秒多次落账不重号
    # 内部编号：item_id 必须在开跑前定死（事后改 = 账本失去可比性）
    item_id = f"daily-{a.date}"
    started = _now_iso()
    try:
        # source=d_out：只吃 d/out 的真实订单，绝不把 e/ingest/_fixtures 的构造数据
        # 灌进 e.db。没有真实订单的那天，入账就是 0 笔——这是事实，不是失败。
        digest = run_daily(a.date, a.account, source="d_out")
        rc = 0
    except Exception as e:   # noqa: BLE001  失败也要记账，否则又变回"断口看不见"
        digest = {"error": f"{type(e).__name__}: {e}"}
        rc = 1
    ended = _now_iso()

    note = json.dumps(digest, ensure_ascii=False)[:600]
    # item_id 存**被补的交易日**（不是执行时刻）：started_at 是真实执行时间，
    # 补跑历史时两者不同，acceptance 要按"哪天有没有记录"机器可查。
    # result_dir 指向该交易日的独立切片目录（内部编号 一天一份切片）。
    # rc==0 时 e.run_daily 已在默认路径记账（M5），这里不再重复追加（内部编号 34）。
    # 只有 run_daily 抛错（rc≠0，未落账）时，由本入口补一条失败记录。
    if rc != 0:
        append_row(rid, item_id, started, ended, rc, f"d/out/{a.date}",
                   "e.run_daily", note, "partial")
    print(f"{'OK' if rc == 0 else 'FAIL'} {rid} date={a.date} account={a.account}")
    print(json.dumps(digest, ensure_ascii=False, indent=2)[:2000])
    return rc


if __name__ == "__main__":
    raise SystemExit(main())
