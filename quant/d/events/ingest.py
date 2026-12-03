# -*- coding: utf-8 -*-
"""P-D §六 · 事件采集落盘（T3.1，2026-11-18）

产出什么
--------
把采集到的电报快讯落成按抓取日分文件的 parquet：
    d/out/events_<fetch_date>.parquet

字段对齐 `ui/api/overview_today.py` 的 `today.events.items` 契约：
    event_id, source, title, brief, published_at, trade_date,
    theme_id, level, w_base, symbols, url, fetched_at, fetch_date, not_for_escore

不做什么（硬约束，违反即事故）
----------------------------
1. **不写人工录入表**：那条路只归 `d/events/resolve.py` 的人工录入入口。
   把抓来的快讯灌进人工录入表，会让 E_score 对所有标的乘一个静默折价
   （实测 0.7692）—— 这是验收判据里写死不许碰的一条。
2. **不猜归簇/定级**：`theme_id` / `level` / `w_base` 一律 NULL。
   归簇与定级是人/规则的活；采集器自己猜，等于往 E_score 灌脏数据。
3. **不进 E_score**：每行带 `not_for_escore = True`，下游接的是「事件候选流水」，
   不是「事件层事件」。两者之间隔着归簇与定级两道人工动作。

用法
----
    python -m d.events.ingest                  # 抓今天的，落盘
    python -m d.events.ingest --dry-run        # 只抓不落
    python -m d.events.ingest --source cls     # 指定源（目前只接了 cls）
"""
from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

OUT_DIR = ROOT / "d" / "out"
BEIJING = timezone(timedelta(hours=8))

# 一条事件候选的列（顺序即落盘列序，别乱动：下游按名取）
COLUMNS = [
    "event_id", "source", "source_id", "title", "brief", "published_at",
    "trade_date", "theme_id", "level", "w_base", "symbols", "url",
    "fetched_at", "fetch_date", "not_for_escore",
]


def _cls_items() -> tuple[list[dict], int]:
    """抓财联社电报全量（不走 s_cls.fetch：那边 payload 只留前 3 条做探测证据，
    正式取数要全量，所以这里直接调同一套 http_get + 同一套签名）。"""
    from d.sources import s_cls

    r = s_cls.http_get(s_cls.SID, s_cls._signed_url(),
                       referer="https://www.cls.cn/", parse="json")
    if r.status != 200 or not isinstance(r.payload, dict):
        raise RuntimeError(f"cls 取数失败：status={r.status}")
    errno = r.payload.get("errno")
    if errno not in (0, None):
        raise RuntimeError(f"cls 接口 errno={errno}（签名或参数变了）")
    return ((r.payload.get("data") or {}).get("roll_data") or []), r.status


def _to_beijing(ctime) -> datetime | None:
    try:
        ts = int(ctime)
    except (TypeError, ValueError):
        return None
    if ts <= 0:
        return None
    return datetime.fromtimestamp(ts, tz=BEIJING)


def _norm_cls(rows: list[dict], fetched_at: str, fetch_date: str) -> list[dict]:
    out = []
    for it in rows:
        rid = it.get("id")
        if rid in (None, ""):
            continue
        pub = _to_beijing(it.get("ctime"))
        brief = str(it.get("brief") or "").strip()
        content = str(it.get("content") or "").strip()
        # cls 的 title 字段常常是空的，正文在 brief/content 里；title 留空不臆造
        out.append({
            "event_id": f"cls:{rid}",
            "source": "cls",
            "source_id": str(rid),
            "title": str(it.get("title") or "").strip(),
            "brief": brief or content,
            "published_at": pub.isoformat(timespec="seconds") if pub else None,
            "trade_date": pub.strftime("%Y-%m-%d") if pub else None,
            "theme_id": None,      # 未归簇（不猜）
            "level": None,         # 未定级（不猜）
            "w_base": None,        # 未定权（不猜）
            "symbols": None,       # 未映射标的（不猜）
            "url": f"https://www.cls.cn/detail/{rid}",
            "fetched_at": fetched_at,
            "fetch_date": fetch_date,
            "not_for_escore": True,
        })
    return out


def collect(source: str = "cls") -> pd.DataFrame:
    now = datetime.now(BEIJING)
    fetched_at = now.isoformat(timespec="seconds")
    fetch_date = now.strftime("%Y-%m-%d")
    if source != "cls":
        raise ValueError(f"未接入的源：{source}（当前只接 cls）")
    rows, _status = _cls_items()
    recs = _norm_cls(rows, fetched_at, fetch_date)
    df = pd.DataFrame(recs, columns=COLUMNS)
    return df


def write(df: pd.DataFrame) -> Path:
    """按 fetch_date 落盘；同一天多次跑按 event_id 去重（后到覆盖先到）。"""
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    fetch_date = str(df["fetch_date"].iloc[0]).replace("-", "")
    path = OUT_DIR / f"events_{fetch_date}.parquet"
    if path.exists():
        old = pd.read_parquet(path)
        df = pd.concat([old, df], ignore_index=True)
    df = df.drop_duplicates(subset=["event_id"], keep="last").sort_values(
        ["published_at", "event_id"], na_position="last").reset_index(drop=True)
    df.to_parquet(path, index=False)
    return path


def latest() -> tuple[pd.DataFrame | None, Path | None]:
    files = sorted(OUT_DIR.glob("events_*.parquet"))
    if not files:
        return None, None
    return pd.read_parquet(files[-1]), files[-1]


def summary(df: pd.DataFrame) -> dict:
    """给 overview 侧用的摘要（只描述，不替页面决定渲染什么）。"""
    if df is None or not len(df):
        return {"status": "pending", "n_items": 0, "not_for_escore": True}
    days = sorted({str(d) for d in df["trade_date"].dropna().unique()})
    return {
        "status": "ok",
        "n_items": int(len(df)),
        "trade_dates": days,
        "fetch_date": str(df["fetch_date"].iloc[0]),
        "sources": sorted(df["source"].unique().tolist()),
        "n_clustered": int(df["theme_id"].notna().sum()),   # 归簇了才进事件层
        "not_for_escore": True,
    }


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="事件采集落盘 → d/out/events_<date>.parquet")
    ap.add_argument("--source", default="cls", help="采集源（当前只接 cls）")
    ap.add_argument("--dry-run", action="store_true", help="只抓不落盘")
    ap.add_argument("--json", action="store_true", help="额外打印摘要 JSON")
    args = ap.parse_args(argv)

    df = collect(args.source)
    if not len(df):
        print("!! 抓到 0 条，不落盘（不用空表冒充有数据）")
        return 1
    print(f"抓到 {len(df)} 条 / {args.source}；trade_date "
          f"{sorted({str(d) for d in df['trade_date'].dropna().unique()})}")
    if args.dry_run:
        print("--dry-run：未落盘")
        return 0
    path = write(df)
    back = pd.read_parquet(path)
    print(f"落盘 {path.relative_to(ROOT)}：{len(back)} 行 × {len(back.columns)} 列")
    print(f"  列：{list(back.columns)}")
    if args.json:
        print(json.dumps(summary(back), ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
