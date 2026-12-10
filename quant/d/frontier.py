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

# ---------------------------------------------------------------------------
# 缓存（内部编号 性能修复）
# ---------------------------------------------------------------------------
# 为什么需要：`market_frontier()` 在总览首屏每次请求都被调用一次
# （`ui/api/overview_today.py:today_artifacts` → 这里），而它原来做两件重活：
#   ① 13 个 parquet 全列读进来只为了取 date 的 max；
#   ② trade_cal 3621 行用 `iterrows()` 逐行筛 `is_trade`。
# 实测 204 ms / 次，首屏 HTTP 因此 0.55 s。
#
# 为什么用「文件指纹」而不是 TTL：前沿的唯一变化源是**磁盘上新落了 parquet**。
# TTL 会让「数据刚落、看板还显示昨天」有一个窗口；指纹（mtime_ns + size）
# 在文件一变就立刻失效，语义上等价于「每次都重算」，只是跳过了没必要的 IO。
# 反例控制组见 `scripts/test_frontier_cache.py`：touch 任一 parquet → 指纹变 → 必须重算。
_CACHE: dict[str, object] = {"fp": None, "value": None, "hits": 0, "misses": 0}


def _stat_fp(paths: list[str]) -> tuple:
    """文件集合指纹：路径 + mtime_ns + size。文件消失/新增/改写都会改变它。"""
    out = []
    for p in sorted(paths):
        try:
            st = os.stat(p)
            out.append((os.path.basename(p), st.st_mtime_ns, st.st_size))
        except OSError:
            out.append((os.path.basename(p), -1, -1))
    return tuple(out)


def _scan_paths(pattern: str) -> list[str]:
    return sorted(glob.glob(pattern))


def cache_stats() -> dict:
    """缓存命中统计（只读，供控制组与探针核对「真的走了缓存」）。"""
    return {"hits": _CACHE["hits"], "misses": _CACHE["misses"], "cached": _CACHE["value"] is not None}


def reset_cache() -> None:
    """清缓存（控制组用；生产路径不需要）。"""
    _CACHE["fp"] = None
    _CACHE["value"] = None
    _CACHE["hits"] = 0
    _CACHE["misses"] = 0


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
    """扫描一组 parquet，返回 (最大日期, 命中文件数)。取不到就 (None, 0)。

    内部编号 改法：**只读日期那一列**。原来 `pd.read_parquet(p)` 把 13 个文件的全部列
    （含几十个因子列）搬进内存只为取一个 max，是首屏 200 ms 的主因。
    列名先用 parquet schema 探，探不到再退回全列读（保持旧行为，不许静默变 None）。
    """
    best, n = None, 0
    for p in _scan_paths(pattern):
        try:
            import pyarrow.parquet as pq
            names = pq.ParquetFile(p).schema_arrow.names
            col = next((c for c in cols if c in names), None)
            if col is None:
                continue
            tbl = pq.read_table(p, columns=[col])
            if tbl.num_rows == 0:
                n += 1
                continue
            # 分块文件末行不一定是最大日；用 pyarrow 的 C 层 max 内核，
            # 不要 to_pylist()（52664 行转 Python 对象要 80 ms/文件，是上一版的坑）
            import pyarrow.compute as pc
            v = _d(pc.max(tbl.column(col)).as_py())
            n += 1
        except Exception:
            try:
                import pandas as pd
                df = pd.read_parquet(p)
                col = next((c for c in cols if c in df.columns), None)
                if col is None:
                    continue
                n += 1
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
    """目标日相对 `calendar_end` 落后几个交易日（D内部编号 02=A_calendar_end 口径）。

    为什么分母换成 calendar_end：原 `stale_days` 量的是「行情前沿落后日历末日几天」，
    分母是日历末日；当行情没到、日历也停在同一天时，它恒为 0 —— 目标日比末日新 4 个
    交易日却报 0，等于「自证不老」（内部编号 35）。本函数量的是「目标日落后日历末日几天」，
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
                # 内部编号：原来 `cal.iterrows()` 逐行筛 is_trade（3621 行 → 0.29 s），改布尔掩码
                mask = cal["is_trade"].fillna(0).astype(bool)
                days = sorted({_d(x) for x in cal.loc[mask, col].tolist()})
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


def market_frontier(use_cache: bool = True) -> dict:
    """返回行情前沿。字段：frontier / calendar_end / stale_days / source。

    内部编号：带文件指纹缓存。`use_cache=False` 强制重算（控制组用它证明「缓存之外真的在算」）。
    """
    ext_paths = _scan_paths(str(DAILY_EXT_DIR / "*.parquet"))
    kh_glob = _kh_daily_glob()
    kh_paths = _scan_paths(kh_glob) if kh_glob else []
    fp = (_stat_fp(ext_paths), tuple(kh_paths) if kh_paths else (), _stat_fp([str(TRADE_CAL)]))

    if use_cache and _CACHE["fp"] == fp and _CACHE["value"] is not None:
        _CACHE["hits"] = int(_CACHE["hits"]) + 1
        return dict(_CACHE["value"])          # 返回副本：调用方改字段不许污染缓存
    _CACHE["misses"] = int(_CACHE["misses"]) + 1

    frontier, n_ext = _max_parquet_date(str(DAILY_EXT_DIR / "*.parquet"))
    sources = [f"d/data/daily_ext({n_ext})"]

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
                if "is_trade" in cal.columns:
                    mask = cal["is_trade"].fillna(0).astype(bool)
                    days = sorted({_d(x) for x in cal.loc[mask, col].tolist()})
                else:
                    days = sorted({_d(x) for x in cal[col].tolist()})
                stale_days = sum(1 for d in days if frontier < d <= calendar_end)
        except Exception:
            stale_days = None
    if stale_days is None and frontier and calendar_end:
        try:
            stale_days = (_date.fromisoformat(calendar_end) - _date.fromisoformat(frontier)).days
        except Exception:
            stale_days = None

    value = {
        "frontier": frontier,
        "calendar_end": calendar_end,
        "stale_days": stale_days,
        "source": " + ".join(sources),
        "daily_ext_files": n_ext,
        "calendar_files": n_cal,
    }
    _CACHE["fp"] = fp
    _CACHE["value"] = dict(value)
    return value


if __name__ == "__main__":
    import json
    print(json.dumps(market_frontier(), ensure_ascii=False, indent=2))
