"""交易日历：独立产物 + 独立校验，不再靠行情表反推。

## 为什么要有这个模块

此前「今天是交易日吗 / 上一个交易日是哪天 / 最新数据日是哪天」这类判断，是靠
各张行情表里出现过的日期反推的。后果有三个：

1. **循环依赖**：数据缺了 → 日历也缺了 → 判断不出「本该有数据」→ 永远发现不了缺数据。
2. **口径不一**：`freshness` 用 archive 的 max(date)，`gate` 用 daily_ext 的文件名，
   `f/compute` 用 f_daily 的 max(date)。三处对不上时没人报警。
3. **无法独立核**：验收 D 组「交易日数一致性」没有第三方基准可比。

本模块把日历做成**独立产物**（`data/trade_cal.parquet`），三源交叉校验：
不一致的日子**显式列出**，不静默取交集、不静默丢掉。

## 三源定位

| 源 | 覆盖 | 作用 | 失效时的后果 |
|---|---|---|---|
| baostock `query_trade_dates` | 1990 → 今天 | **主源**，权威 | 回退 archive+tdx，`source` 字段标注降级 |
| tdx `g4day` 包存在性 | 最近 N 天 | **校验源**：包存在 = 该日有盘后数据 | 少一道校验，不阻塞 |
| archive 的 `date` 列 | 2012 → archive 末日 | **交叉校验**：历史段比对 | 少一道校验，不阻塞 |

**「包存在 = 交易日」的依据**：tdx 盘后包按交易日发布，非交易日与当日未收盘时段
均返回 404。实测 2026-11-19（盘中）404、11-18/11-17 均 200。

## 用法

```python
from d import trade_cal
cal = trade_cal.load()                    # 读已落盘的日历（无则自动 build）
cal.latest_trade_day()                    # 最近一个已收盘交易日
cal.is_trade_day('2026-11-18')
cal.prev('2026-11-18'), cal.next('2026-11-18')
trade_cal.build(verify_recent=10)         # 重建（联网）
trade_cal.selftest()                      # 自检
```

## 落盘格式

`data/trade_cal.parquet`：`date`(YYYY-MM-DD) / `is_trade`(bool) / `source`(str) / `verified`(str)
`data/trade_cal.meta.json`：生成时间、各源条数、不一致清单、文件 sha256
"""

from __future__ import annotations

import hashlib
import json
import os
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Dict, List, Optional, Sequence, Tuple

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
CAL_PATH = ROOT / "data" / "trade_cal.parquet"
META_PATH = ROOT / "data" / "trade_cal.meta.json"
ARCHIVE_PATH = ROOT / "data" / "etf_daily_full_archive.parquet"

TDX_URL = "https://www.tdx.com.cn/products/data/data/g4day/{ymd}.zip"

#: 默认从哪一年开始拿日历。早于这个年份的数据我们不关心（archive 起于 2012）。
DEFAULT_START = "2012-01-01"


# ────────────────────────── 数据载体 ──────────────────────────


@dataclass
class Calendar:
    """交易日历的只读视图。所有日期一律用 `datetime.date`，不接受字符串混用。"""

    days: List[date]
    source: str = "unknown"
    meta: Dict[str, object] = field(default_factory=dict)

    def __post_init__(self) -> None:
        self._set = set(self.days)
        self._sorted = sorted(self.days)

    # -- 查询 --

    def is_trade_day(self, d) -> bool:
        return _as_date(d) in self._set

    def latest_trade_day(self, before: Optional[object] = None) -> Optional[date]:
        """不晚于 `before`（默认今天）的最近一个交易日。

        注意：这**不代表**当天数据已收盘入库。要判断「应收日」用 `expect_as_of()`。
        """
        limit = _as_date(before) if before else date.today()
        cand = [d for d in self._sorted if d <= limit]
        return cand[-1] if cand else None

    def prev(self, d) -> Optional[date]:
        cur = _as_date(d)
        cand = [x for x in self._sorted if x < cur]
        return cand[-1] if cand else None

    def next(self, d) -> Optional[date]:
        cur = _as_date(d)
        cand = [x for x in self._sorted if x > cur]
        return cand[0] if cand else None

    def range(self, start, end) -> List[date]:
        a, b = _as_date(start), _as_date(end)
        return [x for x in self._sorted if a <= x <= b]

    def count(self, start, end) -> int:
        return len(self.range(start, end))

    def expect_as_of(self, now: Optional[datetime] = None, close_hour: int = 15) -> Optional[date]:
        """「此刻应该已经有完整数据」的数据日。

        规则：今天是交易日且已过收盘（默认 15:00）→ 今天；否则 → 上一个交易日。
        这是 `freshness` 判断「滞后几天」时该用的分母。
        """
        now = now or datetime.now()
        today = now.date()
        if self.is_trade_day(today) and now.hour >= close_hour:
            return today
        return self.latest_trade_day(before=today - timedelta(days=1))

    def lag_days(self, actual, now: Optional[datetime] = None) -> Optional[int]:
        """实际数据日比应收日落后几个**交易日**（不是自然日）。"""
        exp = self.expect_as_of(now)
        if exp is None or actual is None:
            return None
        act = _as_date(actual)
        if act >= exp:
            return 0
        return len(self.range(act, exp)) - 1

    def __len__(self) -> int:
        return len(self._sorted)

    def __contains__(self, d) -> bool:
        return self.is_trade_day(d)


def _as_date(d) -> date:
    """统一接受 date / datetime / 'YYYY-MM-DD' / 'YYYYMMDD' / pd.Timestamp。"""
    if isinstance(d, datetime):
        return d.date()
    if isinstance(d, date):
        return d
    if isinstance(d, (int, float)):
        raise TypeError("日期不接受数字，请传 'YYYY-MM-DD' 或 'YYYYMMDD' 字符串")
    s = str(d).strip()
    for fmt in ("%Y-%m-%d", "%Y%m%d", "%Y/%m/%d"):
        try:
            return datetime.strptime(s, fmt).date()
        except ValueError:
            continue
    # 兜底：pandas 能解析的格式
    ts = pd.to_datetime(s, errors="coerce")
    if pd.isna(ts):
        raise ValueError(f"无法解析日期：{d!r}")
    return ts.date()


# ────────────────────────── 三源采集 ──────────────────────────


def _from_baostock(start: str, end: str) -> Tuple[List[date], str]:
    """主源。失败返回空列表 + 原因（不抛，让上层决定是否降级）。"""
    try:
        import baostock as bs  # type: ignore
    except Exception as exc:  # pragma: no cover
        return [], f"baostock 未安装：{exc}"
    lg = bs.login()
    if getattr(lg, "error_code", "1") != "0":
        return [], f"baostock login 失败：{getattr(lg, 'error_msg', '')}"
    try:
        rs = bs.query_trade_dates(start_date=start, end_date=end)
        if getattr(rs, "error_code", "1") != "0":
            return [], f"query_trade_dates 失败：{getattr(rs, 'error_msg', '')}"
        rows = []
        while rs.error_code == "0" and rs.next():
            rows.append(rs.get_row_data())
        out: List[date] = []
        for r in rows:
            # 列序：calendar_date, is_trading_day
            if len(r) >= 2 and str(r[1]).strip() == "1":
                out.append(_as_date(r[0]))
        return out, f"baostock {len(rows)} 行 / 交易日 {len(out)} 天"
    except Exception as exc:
        return [], f"baostock 遍历异常：{exc}"
    finally:
        try:
            bs.logout()
        except Exception:
            pass


def _from_archive() -> Tuple[List[date], str]:
    """交叉校验源：archive 里出现过的日期。

    ⚠ 这不是权威源 —— archive 缺一天它就少一天。只用来比对，不用来定案。
    """
    if not ARCHIVE_PATH.exists():
        return [], "archive 不存在"
    try:
        col = pd.read_parquet(ARCHIVE_PATH, columns=["date"])["date"]
        days = sorted({_as_date(x) for x in pd.to_datetime(col, errors="coerce").dropna()})
        return days, f"archive {len(days)} 天（{days[0]} → {days[-1]}）"
    except Exception as exc:
        return [], f"archive 读取失败：{exc}"


def _from_tdx_probe(recent: int = 10, start_from: Optional[date] = None) -> Tuple[List[date], str]:
    """校验源：tdx g4day 包的存在性。

    只探最近 `recent` 个**工作日**（含今天），因为包是按交易日发的：
      200 → 该日有盘后包（= 交易日，且已收盘）
      404 → 非交易日，或当日尚未收盘
    因此这个源**只能证明「是」，不能证明「不是」**，仅用于校验主源的尾部。
    """
    import urllib.request
    import urllib.error

    anchor = start_from or date.today()
    probes: List[date] = []
    d = anchor
    while len(probes) < recent and (anchor - d).days < recent * 2 + 10:
        if d.weekday() < 5:  # 只探工作日，省请求
            probes.append(d)
        d -= timedelta(days=1)

    hit: List[date] = []
    fails: List[str] = []
    for dd in probes:
        url = TDX_URL.format(ymd=dd.strftime("%Y%m%d"))
        try:
            req = urllib.request.Request(url, method="HEAD")
            with urllib.request.urlopen(req, timeout=12) as r:
                if r.status == 200:
                    hit.append(dd)
        except urllib.error.HTTPError as exc:
            fails.append(f"{dd}:{exc.code}")
        except Exception as exc:
            fails.append(f"{dd}:{type(exc).__name__}")
    note = f"tdx 探测 {len(probes)} 天 / 命中 {len(hit)} 天"
    if fails:
        note += f" / 未命中 {len(fails)}（含非交易日与未收盘，属正常）"
    return sorted(hit), note


# ────────────────────────── 构建 ──────────────────────────


def build(
    start: str = DEFAULT_START,
    end: Optional[str] = None,
    verify_recent: int = 10,
    save: bool = True,
) -> Tuple[Calendar, Dict[str, object]]:
    """重建日历。返回 (Calendar, 报告)。报告里含每源条数与**所有不一致清单**。"""
    end = end or date.today().strftime("%Y-%m-%d")
    report: Dict[str, object] = {
        "start": start, "end": end,
        "generated_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "sources": {}, "conflicts": [], "source": "unknown",
    }

    bs_days, bs_note = _from_baostock(start, end)
    report["sources"]["baostock"] = {"n": len(bs_days), "note": bs_note}

    ar_days, ar_note = _from_archive()
    report["sources"]["archive"] = {"n": len(ar_days), "note": ar_note}

    tx_days, tx_note = _from_tdx_probe(recent=verify_recent)
    report["sources"]["tdx_probe"] = {"n": len(tx_days), "note": tx_note}

    # 主源选谁：baostock 有货就用它，否则 archive（并显式标注降级）
    if bs_days:
        final = sorted(set(bs_days))
        report["source"] = "baostock"
    elif ar_days:
        final = list(ar_days)
        report["source"] = "archive_fallback"
        report["degraded"] = "baostock 不可用，已降级到 archive —— 该日历无法发现「archive 缺日」"
    else:
        raise RuntimeError("三源全空，无法建立日历")

    final_set = set(final)

    # 不一致 1：archive 有但主源没有 → archive 里混进了非交易日？或主源漏了
    if ar_days:
        only_ar = sorted(set(ar_days) - final_set)
        if only_ar:
            report["conflicts"].append({
                "kind": "archive_only",
                "n": len(only_ar),
                "sample": [str(x) for x in only_ar[:10]],
                "含义": "archive 有数据但主源判为非交易日 —— 需人工核，可能是主源缺失或 archive 脏数据",
            })

    # 不一致 2：主源说有、tdx 包却不存在（仅限探测窗口）
    if tx_days:
        tx_set = set(tx_days)
        win_start = min(tx_set)
        in_win = sorted(d for d in final if d >= win_start)
        missed = [d for d in in_win if d not in tx_set and d < date.today()]
        if missed:
            report["conflicts"].append({
                "kind": "tdx_missing",
                "n": len(missed),
                "sample": [str(x) for x in missed[:10]],
                "含义": "主源判为交易日，但 tdx 盘后包不存在 —— 可能包未发布，也可能主源多算",
            })
        extra = sorted(tx_set - final_set)
        if extra:
            report["conflicts"].append({
                "kind": "tdx_extra",
                "n": len(extra),
                "sample": [str(x) for x in extra[:10]],
                "含义": "tdx 有包但主源判为非交易日 —— 主源可能漏日",
            })

    # 组装 DataFrame
    verified_set = set(tx_days)
    rows = []
    for d in final:
        rows.append({
            "date": d.strftime("%Y-%m-%d"),
            "is_trade": True,
            "source": report["source"],
            "verified": "tdx" if d in verified_set else "",
        })
    df = pd.DataFrame(rows)

    if save:
        _atomic_write(df, report)

    cal = Calendar(days=final, source=str(report["source"]), meta=report)
    return cal, report


def _atomic_write(df: pd.DataFrame, report: Dict[str, object]) -> None:
    CAL_PATH.parent.mkdir(parents=True, exist_ok=True)
    tmp = CAL_PATH.with_suffix(".parquet.tmp")
    df.to_parquet(tmp, index=False)
    os.replace(tmp, CAL_PATH)

    sha = hashlib.sha256(CAL_PATH.read_bytes()).hexdigest()
    report["sha256"] = sha
    report["rows"] = len(df)
    tmp_meta = META_PATH.with_suffix(".json.tmp")
    tmp_meta.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    os.replace(tmp_meta, META_PATH)


# ────────────────────────── 读取 ──────────────────────────


_CACHE: Dict[str, object] = {}


def load(rebuild: bool = False) -> Calendar:
    """读已落盘的日历。不存在或 `rebuild=True` 则现场构建。"""
    if not rebuild and "cal" in _CACHE and CAL_PATH.exists():
        cached = _CACHE["cal"]
        assert isinstance(cached, Calendar)
        return cached
    if not CAL_PATH.exists() or rebuild:
        cal, _ = build()
        _CACHE["cal"] = cal
        return cal
    df = pd.read_parquet(CAL_PATH)
    days = [_as_date(x) for x in df["date"]]
    meta: Dict[str, object] = {}
    if META_PATH.exists():
        try:
            meta = json.loads(META_PATH.read_text(encoding="utf-8"))
        except Exception:
            meta = {}
    src = str(df["source"].iloc[0]) if len(df) and "source" in df.columns else "file"
    cal = Calendar(days=days, source=src, meta=meta)
    _CACHE["cal"] = cal
    return cal


def ensure_fresh(today: Optional[object] = None, rebuild: bool = True) -> Tuple[Calendar, str]:
    """日历必须是「今天构建的」，否则现场重建；重建后仍不是今天 → 抛错（不许降级）。

    为什么需要这一条（2026-12-04 实测，第 内部轮次）
    --------------------------------------------
    日历停在 2026-12-03，于是 `is_trade_day('2026-12-04')` 返回 **False** ——
    「日历里没有」被所有调用方当成了「这一天不是交易日」。后果是两条静默：
      · `d/ingest/scheduler.check_due()` 判 `can_trigger=False` → **日更根本不触发**，
        而且它给出的是一个看起来很正常的「今天不是交易日」理由；
      · `d/f/compute --end <今天>` 认为不需要那天的行 → 少行也 exit 0。
    2026-12-03 的日更九步整天没跑、f_daily 停在 12-02，就是这条链的结果。

    判据只看 `meta.generated_at` 是不是今天。**不用「末日 < 今天」**：
    周末与节假日末日永远小于今天，会把正常状态判成过期，每天白重建一次。

    返回 (cal, 说明)。说明是给调用方写进日志/台账用的，例如
    `skip（日历今天已构建，末日 2026-12-04）`。重建失败或被调用方判定无效时**抛异常**，
    绝不返回旧日历——旧日历正是上面那两个静默的来源。
    """
    import datetime as _dt

    today_d = _as_date(today) if today is not None else _dt.date.today()

    def _built(c: "Calendar") -> str:
        return str(((c.meta or {}).get("generated_at") or ""))[:10]

    cal = load()
    if _built(cal) == today_d.isoformat():
        last = max(cal.days) if cal.days else "空"
        return cal, f"skip（日历今天已构建，末日 {last}）"
    if not rebuild:
        raise RuntimeError(
            f"日历 meta.generated_at={_built(cal) or '空'} 不是今天 {today_d.isoformat()}，"
            f"且调用方禁止重建 → 无法证明日历有效")
    cal = load(rebuild=True)
    if _built(cal) != today_d.isoformat():
        raise RuntimeError(
            f"重建后日历的 generated_at 仍是 {_built(cal) or '空'}，不是今天 "
            f"{today_d.isoformat()} → 无法证明日历有效，拒绝继续")
    last = max(cal.days) if cal.days else "空"
    return cal, f"rebuilt（末日 {last}，源 {(cal.meta or {}).get('source')}）"


# ────────────────────────── 自检 ──────────────────────────


def selftest(verbose: bool = True) -> Tuple[int, int]:
    """自检。返回 (pass, fail)。不联网也能跑（用已落盘产物）。"""
    passed = failed = 0

    def chk(name: str, cond: bool, detail: str = "") -> None:
        nonlocal passed, failed
        if cond:
            passed += 1
            if verbose:
                print(f"  PASS {name}" + (f"  [{detail}]" if detail else ""))
        else:
            failed += 1
            if verbose:
                print(f"  FAIL {name}" + (f"  [{detail}]" if detail else ""))

    if not CAL_PATH.exists():
        if verbose:
            print(f"  SKIP 日历产物不存在（{CAL_PATH.relative_to(ROOT)}），先跑 build()")
        return 0, 0

    cal = load()
    chk("日历非空", len(cal) > 0, f"{len(cal)} 天")
    chk("严格递增无重复", cal._sorted == sorted(set(cal._sorted)))
    chk("不含周末", all(d.weekday() < 5 for d in cal._sorted),
        f"周末命中 {sum(1 for d in cal._sorted if d.weekday() >= 5)}")

    # 边界：查询
    mid = cal._sorted[len(cal._sorted) // 2]
    chk("is_trade_day 命中自身", cal.is_trade_day(mid), str(mid))
    chk("prev 早于自身", cal.prev(mid) is not None and cal.prev(mid) < mid)
    chk("next 晚于自身", cal.next(mid) is not None and cal.next(mid) > mid)
    chk("prev/next 都在日历内", cal.prev(mid) in cal and cal.next(mid) in cal)

    # 字符串 / date 两种入参等价
    chk("字符串与 date 等价",
        cal.is_trade_day(mid.strftime("%Y-%m-%d")) == cal.is_trade_day(mid))
    chk("YYYYMMDD 也认", cal.is_trade_day(mid.strftime("%Y%m%d")) == cal.is_trade_day(mid))

    # 区间计数一致性
    a, b = cal._sorted[10], cal._sorted[40]
    chk("range/count 一致", len(cal.range(a, b)) == cal.count(a, b), f"{a}→{b}")

    # expect_as_of：盘后且是交易日 → 当天；盘中 → 上一交易日
    sample = cal._sorted[-1]
    e1 = cal.expect_as_of(datetime.combine(sample, datetime.min.time()).replace(hour=16))
    chk("盘后同日为应收日", e1 == sample, f"{sample} 16:00 → {e1}")
    e2 = cal.expect_as_of(datetime.combine(sample, datetime.min.time()).replace(hour=10))
    chk("盘中回退到上一交易日", e2 == cal.prev(sample), f"{sample} 10:00 → {e2}")

    # lag_days 单调性
    if len(cal) > 5:
        d0 = cal._sorted[-5]
        lag = cal.lag_days(d0, now=datetime.combine(cal._sorted[-1], datetime.min.time()).replace(hour=16))
        chk("lag_days 与区间计数对齐", lag == 4, f"倒数第5日 lag={lag}（应为4）")

    # 元数据完整性
    if META_PATH.exists():
        meta = json.loads(META_PATH.read_text(encoding="utf-8"))
        chk("meta 有 sha256", bool(meta.get("sha256")))
        chk("meta 记了冲突清单", "conflicts" in meta, f"{len(meta.get('conflicts') or [])} 类")
        chk("sha256 与实际文件一致",
            meta.get("sha256") == hashlib.sha256(CAL_PATH.read_bytes()).hexdigest())

    return passed, failed


if __name__ == "__main__":
    import argparse

    ap = argparse.ArgumentParser(description="交易日历：独立产物 + 三源校验")
    ap.add_argument("--build", action="store_true", help="联网重建并落盘")
    ap.add_argument("--selftest", action="store_true", help="自检")
    ap.add_argument("--start", default=DEFAULT_START)
    ap.add_argument("--end", default=None)
    ap.add_argument("--verify-recent", type=int, default=10, help="tdx 包探测最近多少个工作日")
    ap.add_argument("--info", action="store_true", help="打印当前日历概况")
    args = ap.parse_args()

    if args.build:
        cal, rep = build(start=args.start, end=args.end, verify_recent=args.verify_recent)
        print(f"已落盘 {CAL_PATH.relative_to(ROOT)}：{len(cal)} 个交易日（{cal._sorted[0]} → {cal._sorted[-1]}）")
        print(f"主源：{rep['source']}")
        for k, v in rep["sources"].items():
            print(f"  {k:14} {v['n']:>5} 天  {v['note']}")
        if rep.get("degraded"):
            print(f"  ⚠ 降级：{rep['degraded']}")
        for c in rep["conflicts"]:
            print(f"  ⚠ 不一致 {c['kind']}：{c['n']} 天  样本={c['sample']}")
            print(f"     {c['含义']}")
        if not rep["conflicts"]:
            print("  ✓ 三源无冲突")
    if args.selftest:
        print("== trade_cal 自检 ==")
        p, f = selftest()
        print(f"== {p} PASS / {f} FAIL ==")
        raise SystemExit(0 if f == 0 else 1)
    if args.info:
        cal = load()
        print(f"日历 {len(cal)} 天：{cal._sorted[0]} → {cal._sorted[-1]}  主源={cal.source}")
        print(f"今日 {date.today()} 是交易日：{cal.is_trade_day(date.today())}")
        print(f"应收数据日（15:00 后口径）：{cal.expect_as_of()}")
        # 「上一交易日」用 prev()：严格早于今天。latest_trade_day(before=今天) 含今天，
        # 在盘中会把今天算进来，标签会误导（2026-11-19 实测踩过）。
        print(f"上一交易日：{cal.prev(date.today())}")
        print(f"含今天的最近交易日：{cal.latest_trade_day()}")
