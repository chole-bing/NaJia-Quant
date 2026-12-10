"""数据新鲜度（Data Freshness）：回答一个非常具体的问题 ——
「我现在看的这个页面，用的是哪天的数据？它老了没有？」

为什么要单独做这一块：
    原来的 system 里，数据停更两天，UI 照样满屏数字、照样一片绿。
    这不是「少了个提示」，这是**静默错误**：人会拿旧数做新决定，而且不自知。
    所以这里不只算一个日期，要给出可判定的三档状态，供前端染色。

口径（必须承认局限）：
    · latest_available = **策略真产物日**（`scores_*.parquet` 最新日 与 `e/e.db`
      max(trade_date) 取大者），算法唯一来源 `overview_today.strategy_product_date`
    · daily_ext 最新文件名日期 = 行情切片到位日，**只作 evidence**，不决定最新可用
    · last_trade_date   = 当前应收盘日（见 _expected_trade_date）
    · calendar_source   = 现在用「工作日近似」，**不是真交易日历**。
      这是诚实的降级：项目当前没有独立日历源，gate 从 etf_daily 反推，
      而 etf_daily 停更在 2023 → 那个口径更错。等接入独立日历源后替换，
      只需改 _calendar() 一处。

状态判定：
    ok    —— 滞后 ≤ 1 个交易日
    warn  —— 滞后 = 2
    stale —— 滞后 ≥ 3，或最新产物缺失
"""

from __future__ import annotations

from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Any, Dict, List, Optional

PROJ = Path(__file__).resolve().parents[2]
EXT_DIR = PROJ / "d" / "data" / "daily_ext"
SCORES_DIR = PROJ / "d" / "out"
REJECTS_GLOB = "rejects_*.json"

# 收盘后多久算「今天应该有了」。A 股 15:00 收盘，数据源通常 16:30-17:30 出齐。
CLOSE_SETTLE_HOUR = 17


def _weekdays_between(start: date, end: date) -> List[date]:
    """(start, end] 区间内的工作日列表。用工作日近似交易日，见模块 docstring。"""
    out: List[date] = []
    cur = start + timedelta(days=1)
    while cur <= end:
        if cur.weekday() < 5:
            out.append(cur)
        cur += timedelta(days=1)
    return out


def _latest_ext_date() -> Optional[date]:
    """daily_ext 里最新的交易日文件名（形如 2026-11-16.parquet）。"""
    if not EXT_DIR.is_dir():
        return None
    best: Optional[date] = None
    for p in EXT_DIR.glob("*.parquet"):
        try:
            d = datetime.strptime(p.stem, "%Y-%m-%d").date()
        except ValueError:
            continue
        if best is None or d > best:
            best = d
    return best


def _latest_scores_date() -> Optional[date]:
    """scores_YYYYMMDD.parquet 里最新的日期，作为第二个证据源。"""
    if not SCORES_DIR.is_dir():
        return None
    best: Optional[date] = None
    for p in SCORES_DIR.glob("scores_*.parquet"):
        raw = p.stem.replace("scores_", "")
        for fmt in ("%Y%m%d", "%Y-%m-%d"):
            try:
                d = datetime.strptime(raw, fmt).date()
                break
            except ValueError:
                continue
        else:
            continue
        if best is None or d > best:
            best = d
    return best


def _latest_strategy_date() -> Optional[date]:
    """策略真产物日（scores / e.db 成交），**与 /api/overview 同源同值**。

    内部编号 05（2026-11-29）：原先 `latest_available` 取 max(daily_ext, scores)，
    daily_ext 一更新就报「最新可用」跳到行情日，而策略实际还停在前几天——
    同一个「最新可用」在 `/api/overview.staleness` 与 `/api/meta/health.freshness`
    给出两个答案。现在两侧都调 `overview_today.strategy_product_date()`，
    算法只有一处；daily_ext 只作为 evidence 里的旁证，不再决定最新可用日。
    """
    try:
        from api import overview_today
        iso = str(overview_today.strategy_product_date().get("date") or "")
        return datetime.strptime(iso, "%Y-%m-%d").date() if iso else None
    except Exception:                                        # noqa: BLE001
        return None


_CAL_CACHE: Dict[str, Any] = {}


def _cal():
    """权威交易日历（`d/trade_cal.py`，三源校验）。取不到返回 None → 走工作日近似降级。"""
    if "v" in _CAL_CACHE:
        return _CAL_CACHE["v"]
    cal = None
    try:
        import sys
        root = str(PROJ)
        if root not in sys.path:
            sys.path.insert(0, root)
        from d import trade_cal  # type: ignore
        cal = trade_cal.load()
    except Exception:
        cal = None
    _CAL_CACHE["v"] = cal
    return cal


def calendar_source() -> str:
    """当前用的日历来源。对外明示，不让人猜。"""
    return "trade_cal" if _cal() is not None else "weekday_approx"


def _expected_trade_date(now: datetime) -> date:
    """当前应收盘日。

    规则：今天若是交易日且已过收盘结算时间 → 今天；否则回退到上一个交易日。

    优先用**权威日历**（`d/trade_cal.py`：baostock + archive + tdx 包存在性，三源
    交叉校验）。日历不可用时才降级到「工作日近似」—— 后者会把法定假日的周中
    当成交易日（国庆/春节那一整周都是周五），`build()` 用 `calendar_source`
    字段明示当前走的是哪条，不让调用方误以为拿到了真日历。
    """
    cal = _cal()
    if cal is not None:
        got = cal.expect_as_of(now, close_hour=CLOSE_SETTLE_HOUR)
        if got is not None:
            return got

    # ── 降级路径：工作日近似（原逻辑）──
    cur = now.date()
    if cur.weekday() >= 5:
        # 周末：回退到上周五
        while cur.weekday() >= 5:
            cur -= timedelta(days=1)
        return cur
    if now.hour < CLOSE_SETTLE_HOUR:
        prev = cur - timedelta(days=1)
        while prev.weekday() >= 5:
            prev -= timedelta(days=1)
        return prev
    return cur


CAL_EXPIRED_TRADE_DAYS = 3
CAL_REBUILD_CMD = r".venv\Scripts\python.exe -m d.trade_cal --build"


def _calendar_health(now: datetime) -> Dict[str, Any]:
    """日历体检：先看「日历本身是否过期」，再谈数据滞后。

    没有这一步时，日历停在 11-19 会让「应收日」也停在 11-19，
    于是数据 11-19 → 滞后 0 天 → 页面写「可用于当日决策」。
    真实缺口 4 个交易日被算成了 0 —— 这是「拿旧数做新决定」的直接入口。
    """
    cal = _cal()
    if cal is None:
        return {"calendar_end": None, "calendar_lag_days": None,
                "calendar_expired": False}
    end = cal.latest_trade_day(now)
    if end is None:
        return {"calendar_end": None, "calendar_lag_days": None,
                "calendar_expired": False}
    # 不能用 cal.range(end, today)：日历自己停在 end，range 之后一律为空，
    # 会算出 0 天滞后——这正是「日历过期却报 ok」的成因。按工作日近似数。
    lag = len(_weekdays_between(end, now.date()))
    return {"calendar_end": end.isoformat(), "calendar_lag_days": lag,
            "calendar_expired": lag > CAL_EXPIRED_TRADE_DAYS}


def _suspect_count() -> int:
    """rejects_<date>.json 的条数合计（suspect 被剔除的记录）。

    文件还不存在时返回 0 —— 这是「尚未启用剔除台账」，不是「没有剔除」。
    前端靠 `rejects_available` 字段区分这两种含义。
    """
    if not SCORES_DIR.is_dir():
        return 0
    total = 0
    files = sorted(SCORES_DIR.glob(REJECTS_GLOB))[-3:]
    for p in files:
        try:
            import json
            data = json.loads(p.read_text(encoding="utf-8"))
            total += len(data) if isinstance(data, list) else int(data.get("count") or 0)
        except Exception:
            continue
    return total


def build(now: Optional[datetime] = None) -> Dict[str, Any]:
    """返回 freshness 块，供 /api/meta/health 直接挂载。"""
    now = now or datetime.now()
    ch = _calendar_health(now)
    if ch["calendar_expired"]:
        # 日历过期时滞后天数无法判定：应收日本身就来自一份过期日历。
        # 老板选「报红」不选「自愈」，所以这里不联网重建，只把命令写进 message。
        return {
            "status": "stale",
            "last_trade_date": None,
            "latest_available": None,
            "lag_trading_days": None,
            "sla_hours": CLOSE_SETTLE_HOUR,
            "calendar_source": calendar_source(),
            "evidence": {"daily_ext": None, "scores": None},
            "rejects_available": SCORES_DIR.is_dir(),
            "rejects_count": _suspect_count(),
            "checked_at": now.isoformat(timespec="seconds"),
            "message": (f"交易日历过期（末日 {ch['calendar_end']}，今天 "
                        f"{now.date().isoformat()}，已滞后 {ch['calendar_lag_days']} "
                        f"个交易日），滞后天数无法判定；请先重建日历：{CAL_REBUILD_CMD}"),
            **ch,
        }
    expected = _expected_trade_date(now)
    ext = _latest_ext_date()
    sc = _latest_scores_date()
    strat = _latest_strategy_date()

    # 内部编号 05（2026-11-29）：「最新可用」**只认策略真产物**（scores / e.db 成交），
    # 与 /api/overview 的 staleness.latest_available 同一算法、同一结果。
    # daily_ext（行情切片）只进 evidence —— 它说明「行情到了哪天」，
    # 不说明「策略算到了哪天」，拿它当最新可用就是假新鲜。
    latest = strat or sc or ext

    if latest is None:
        return {
            "status": "stale",
            "last_trade_date": expected.isoformat(),
            "latest_available": None,
            "lag_trading_days": None,
            "sla_hours": CLOSE_SETTLE_HOUR,
            "calendar_source": calendar_source(),
            "evidence": {"daily_ext": None, "scores": None},
            "rejects_available": SCORES_DIR.is_dir(),
            "rejects_count": _suspect_count(),
            "checked_at": now.isoformat(timespec="seconds"),
            "message": "没有任何行情产物，数据链从未跑通或产物已被清空",
            **ch,
        }

    # 滞后天数按**交易日**数，不按自然日：周五到周一滞后 1 天，不是 3 天。
    # 有权威日历就用它精确算（含法定假日），没有才退回工作日近似。
    cal = _cal()
    if latest < expected:
        if cal is not None:
            lag = cal.lag_days(latest, now=now)
            lag = 0 if lag is None else lag
        else:
            lag = len(_weekdays_between(latest, expected))
    else:
        lag = 0

    if lag <= 1:
        status = "ok"
        msg = "可用于当日决策"
    elif lag == 2:
        status = "warn"
        msg = "建议先补数再决策"
    else:
        status = "stale"
        msg = "页面数字不代表当前市场"

    return {
        "status": status,
        "last_trade_date": expected.isoformat(),
        "latest_available": latest.isoformat(),
        "lag_trading_days": lag,
        "sla_hours": CLOSE_SETTLE_HOUR,
        "calendar_source": calendar_source(),
        "evidence": {"daily_ext": ext.isoformat() if ext else None,
                     "scores": sc.isoformat() if sc else None,
                     # 内部编号 05：latest_available 的真实来源，与 overview 同源
                     "strategy": strat.isoformat() if strat else None},
        "latest_source": "strategy_product",
        "rejects_available": SCORES_DIR.is_dir(),
        "rejects_count": _suspect_count(),
        "checked_at": now.isoformat(timespec="seconds"),
        "message": msg,
        **ch,
    }


if __name__ == "__main__":
    import json
    print(json.dumps(build(), ensure_ascii=False, indent=1))
