# -*- coding: utf-8 -*-
"""行情数据前沿（唯一实现）。

口径：`frontier` = 日线数据里真实出现过的最大交易日（`d/data/daily_ext/*.parquet`
的 `date` 列取 max，有 kh 数据可读时一并取 max）。
**不再用 `data/trade_cal.parquet` 的末日当行情末日**——那张表只说明日历生成到了哪天。

调用：
    from d.frontier import market_frontier
    market_frontier()  ->  {"frontier": "2026-11-19", "calendar_end": "2026-11-19",
                            "stale_days": 0, "source": "d/data/daily_ext", ...}
"""
from __future__ import annotations

import glob
import os
from datetime import date as _date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]          # quant/
DAILY_EXT_DIR = ROOT / "d" / "data" / "daily_ext"
TRADE_CAL = ROOT / "data" / "trade_cal.parquet"


def _d(x) -> str | None:
    """把日期列的值统一成 YYYY-MM-DD。"""
    if x is None:
        return None
    if hasattr(x, "date") and not isinstance(x, str):
        try:
            return x.date().isoformat()
        except Exception:
            pass
    s = str(x)[:10]
    if len(s) == 8 and s.isdigit():
        return f"{s[:4]}-{s[4:6]}-{s[6:]}"
    return s


def _max_parquet_date(pattern: str, cols: tuple[str, ...] = ("date", "trade_date")) -> tuple[str | None, int]:
    """扫描一组 parquet，返回 (最大日期, 命中文件数)。取不到就 (None, 0)。"""
    try:
        import pandas as pd
    except Exception:
        return None, 0
    best, n = None, 0
    for p in sorted(glob.glob(pattern)):
        try:
            df = pd.read_parquet(p)
        except Exception:
            continue
        col = next((c for c in cols if c in df.columns), None)
        if col is None:
            continue
        n += 1
        try:
            v = _d(df[col].max())
        except Exception:
            continue
        if v and (best is None or v > best):
            best = v
    return best, n


def _kh_daily_glob() -> str | None:
    """kh 行情库（若可读）的日线 glob；只查已知浅层目录，绝不递归全盘扫描。"""
    try:
        from d.kh_paths import KH_DATA_ROOT
    except Exception:
        return None
    base = Path(os.environ.get("KH_DATA_ROOT", str(KH_DATA_ROOT)))
    if not base.exists():
        return None
    for sub in ("daily", "day", "kline/day"):
        d = base / sub
        if d.is_dir() and any(d.glob("*.parquet")):
            return str(d / "*.parquet")
    return None


def trading_day_gap(target: str | None, calendar_end: str | None) -> int | None:
    """目标日相对 `calendar_end` 落后几个交易日（DR25-02=A_calendar_end 口径）。

    为什么分母换成 calendar_end：原 `stale_days` 量的是「行情前沿落后日历末日几天」，
    分母是日历末日；当行情没到、日历也停在同一天时，它恒为 0 —— 目标日比末日新 4 个
    交易日却报 0，等于「自证不老」（R25-35）。本函数量的是「目标日落后日历末日几天」，
    target == calendar_end 时才为 0。

    日历未生成到 target 时（`trade_cal` 末日 < target），按工作日（周一~周五）近似，
    不含法定节假日；返回值语义不变，只说明分母是近似。
    """
    if not target or not calendar_end:
        return None
    if target <= calendar_end:
        return 0
    days: list[str] = []
    try:
        import pandas as pd
        cal = pd.read_parquet(TRADE_CAL)
        col = next((c for c in ("date", "trade_date", "cal_date") if c in cal.columns), None)
        if col is not None:
            if "is_trade" in cal.columns:
                days = sorted({_d(r[col]) for _, r in cal.iterrows() if bool(r["is_trade"])})
            else:
                days = sorted({_d(x) for x in cal[col].tolist()})
    except Exception:
        days = []
    if days and days[-1] >= target:
        return sum(1 for d in days if calendar_end < d <= target)
    try:
        from datetime import timedelta
        d0, d1, n = _date.fromisoformat(calendar_end), _date.fromisoformat(target), 0
        while d0 < d1:
            d0 += timedelta(days=1)
            if d0.weekday() < 5:
                n += 1
        return n
    except Exception:
        return None


def market_frontier() -> dict:
    """返回行情前沿。字段：frontier / calendar_end / stale_days / source。"""
    frontier, n_ext = _max_parquet_date(str(DAILY_EXT_DIR / "*.parquet"))
    sources = [f"d/data/daily_ext({n_ext})"]

    kh_glob = _kh_daily_glob()
    if kh_glob:
        kh_max, n_kh = _max_parquet_date(kh_glob)
        if kh_max:
            sources.append(f"kh({n_kh})")
            if frontier is None or kh_max > frontier:
                frontier = kh_max

    calendar_end, n_cal = _max_parquet_date(str(TRADE_CAL), cols=("date", "trade_date", "cal_date"))
    if calendar_end:
        sources.append("data/trade_cal(日历，仅作 calendar_end)")

    stale_days = None
    if frontier and calendar_end:
        try:
            import pandas as pd
            cal = pd.read_parquet(TRADE_CAL)
            col = next((c for c in ("date", "trade_date", "cal_date") if c in cal.columns), None)
            if col is not None:
                days = sorted({_d(x) for x in cal[col].tolist()})
                if "is_trade" in cal.columns:
                    days = sorted({_d(r[col]) for _, r in cal.iterrows() if bool(r["is_trade"])})
                stale_days = sum(1 for d in days if frontier < d <= calendar_end)
        except Exception:
            stale_days = None
    if stale_days is None and frontier and calendar_end:
        try:
            stale_days = (_date.fromisoformat(calendar_end) - _date.fromisoformat(frontier)).days
        except Exception:
            stale_days = None

    return {
        "frontier": frontier,
        "calendar_end": calendar_end,
        "stale_days": stale_days,
        "source": " + ".join(sources),
        "daily_ext_files": n_ext,
        "calendar_files": n_cal,
    }


if __name__ == "__main__":
    import json
    print(json.dumps(market_frontier(), ensure_ascii=False, indent=2))
