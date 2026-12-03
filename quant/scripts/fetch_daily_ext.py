# -*- coding: utf-8 -*-
"""补 daily_ext 日线到最新交易日（frontier 数据源）。

为什么需要它
------------
`d/frontier.market_frontier()` 取 `d/data/daily_ext/*.parquet` 的 date 最大值当行情前沿。
此前 daily_ext 只到 2026-11-19，导致日更全部记 partial、看板显示落后 9 天。

数据源选择（2026-11-28 实测）
----------------------------
- baostock：查询接口卡住（login 成功但 query 30s 不返回），且 socket 非线程安全；
- **akshare `fund_etf_hist_em`：0.72s/标的，数据真（11-27 收盘 4.162 与 baostock 一致）** → 采用。

落盘格式与现有 daily_ext 一致（7 列）：
  date / code / close / preclose / amount / pct_chg / adj_factor

口径纪律
--------
1. 只拉真实交易日（从 trade_cal.parquet 读）；周末/节假日不拉。
2. 标的集取 etf_list 的 code（默认前 N 个，控时）+ 主要宽基指数 ETF。
3. 已存在日期默认跳过；--force 才覆盖。
4. adj_factor=1.0（与现有 daily_ext 惯例一致；frontier 只用 date，不拿这里做复权）。
5. 拉到 0 行即**硬失败**，不许静默记"完成 0 天 exit=0"（假绿）。

用法：
  python scripts/fetch_daily_ext.py --start 2026-11-20 --end 2026-11-27
  python scripts/fetch_daily_ext.py --start 2026-11-20 --end 2026-11-27 --check
"""
from __future__ import annotations

import argparse
import sys
import time
from pathlib import Path
from typing import Any, Dict, List

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

OUT_DIR = ROOT / "d" / "data" / "daily_ext"
CAL = ROOT / "data" / "trade_cal.parquet"
ETF_LIST = ROOT / "data" / "etf_list.parquet"

# 主要宽基 ETF（akshare 用 6 位纯代码）
CORE_ETFS = ["510300", "510050", "510500", "512880", "159915", "159901", "588000", "511010"]


def load_symbols(limit: int) -> List[str]:
    """标的集：核心宽基 ETF 打头 + etf_list 补足。去重，控总量。"""
    out: List[str] = list(CORE_ETFS)
    try:
        import pandas as pd
        df = pd.read_parquet(ETF_LIST)
        col = next((c for c in ("code", "ts_code", "symbol") if c in df.columns), None)
        if col:
            for c in df[col].astype(str).tolist():
                six = "".join(ch for ch in c if ch.isdigit())[-6:]
                if len(six) == 6 and six not in out:
                    out.append(six)
                if len(out) >= limit:
                    break
    except Exception as exc:  # noqa: BLE001
        print(f"  ⚠ etf_list 读取失败，只用核心 ETF：{type(e).__name__}: {exc}", file=sys.stderr)
    return out[:limit]


def trading_days(start: str, end: str) -> List[str]:
    import pandas as pd
    df = pd.read_parquet(CAL)
    col = next((c for c in ("date", "cal_date") if c in df.columns), "date")
    mask = (df[col].astype(str) >= start) & (df[col].astype(str) <= end)
    if "is_trade" in df.columns:
        mask &= df["is_trade"].astype(bool)
    return sorted(df.loc[mask, col].astype(str).tolist())


def fetch_symbol(ak: Any, code: str, start: str, end: str) -> List[Dict[str, Any]]:
    """用 akshare 拉单标的区间日线，转成 7 列 dict。"""
    import pandas as pd
    s = start.replace("-", "")
    e = end.replace("-", "")
    df = ak.fund_etf_hist_em(symbol=code, period="daily", start_date=s, end_date=e, adjust="")
    if df is None or df.empty:
        return []
    out: List[Dict[str, Any]] = []
    for _, r in df.iterrows():
        day = str(r["日期"])[:10]
        close = r.get("收盘")
        preclose = r.get("涨跌额")
        # preclose 用 收盘 - 涨跌额 反推（akshare 没直接给昨收）
        if close is not None and preclose is not None:
            try:
                pre = round(float(close) - float(preclose), 6)
            except (ValueError, TypeError):
                pre = None
        else:
            pre = None
        # code 必须带 sh/sz 前缀：data/adj_factor.parquet 的列名是 sh510300，
        # 闸门按同格式join价格与复权因子。纯 6 位会 join 不上 → "价格/复权因子全缺"。
        prefixed = ("sh" if code.startswith(("5", "6")) else "sz") + code
        out.append({
            "date": day,
            "code": prefixed,
            "close": float(close) if close is not None else None,
            "preclose": pre,
            "amount": float(r.get("成交额")) if r.get("成交额") is not None else None,
            "pct_chg": float(r.get("涨跌幅")) if r.get("涨跌幅") is not None else None,
            "adj_factor": 1.0,
        })
    return out


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="补 daily_ext 日线（frontier 数据源, akshare）")
    ap.add_argument("--start", required=True, help="起始日 YYYY-MM-DD")
    ap.add_argument("--end", required=True, help="结束日 YYYY-MM-DD")
    ap.add_argument("--check", action="store_true", help="只预览，不写盘")
    ap.add_argument("--force", action="store_true", help="覆盖已存在日期")
    ap.add_argument("--limit", type=int, default=120, help="最多拉多少标的（默认 120，控时）")
    args = ap.parse_args(argv)

    days = trading_days(args.start, args.end)
    symbols = load_symbols(args.limit)
    print(f"交易日 {len(days)} 天：{days[0] if days else '—'} ~ {days[-1] if days else '—'}")
    print(f"标的 {len(symbols)} 个（核心 ETF + etf_list）")
    if args.check:
        for d in days:
            p = OUT_DIR / f"{d}.parquet"
            print(f"  {d}: {'已存在' if p.exists() else '待拉'}")
        return 0

    import akshare as ak
    import pandas as pd

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    t0 = time.monotonic()
    by_day: Dict[str, List[Dict[str, Any]]] = {d: [] for d in days}
    errs = 0
    for i, code in enumerate(symbols, 1):
        try:
            rows = fetch_symbol(ak, code, args.start, args.end)
            for r in rows:
                if r["date"] in by_day:
                    by_day[r["date"]].append(r)
        except Exception:  # noqa: BLE001
            errs += 1
        if i % 20 == 0:
            print(f"  已拉 {i}/{len(symbols)} 标的，用时 {round(time.monotonic()-t0,1)}s", flush=True)

    done = skipped = 0
    for day in days:
        p = OUT_DIR / f"{day}.parquet"
        rows = by_day[day]
        if not rows:
            raise RuntimeError(
                f"{day} 拉到 0 行：检查网络/标的清单；不许静默当作完成（假绿）")
        if p.exists() and not args.force:
            skipped += 1
            continue
        df = pd.DataFrame(rows, columns=[
            "date", "code", "close", "preclose", "amount", "pct_chg", "adj_factor"])
        tmp = p.with_suffix(".parquet.tmp")
        df.to_parquet(tmp, index=False)
        tmp.replace(p)
        done += 1
        print(f"  [{day}] 落盘 {len(df)} 行 → {p.name}")
    print(f"完成：新增 {done} 天，跳过 {skipped} 天，标的失败 {errs} 个，用时 {round(time.monotonic()-t0,1)}s")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
