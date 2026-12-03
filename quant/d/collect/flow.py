# -*- coding: utf-8 -*-
"""P1-2 · 资金流向采集落盘（T3.2，2026-11-18）

产出什么
--------
    d/out/flow_<fetch_date>.parquet   每行 = 一个资金观测点

字段与 `ui/api/overview_today.py` 的 `today.flow` 对齐：
    flow = {"status", "reason", "items": [...], "not_for_escore": False}
`items` 在那边是 `[]`（没有元素级 schema 约束），所以本模块产出的就是
**items 的物化表**：一行一个观测点。`overview_today.py` 一行都不用改 ——
它不读本模块，是页面层将来接 `items` 时按列名取。这是刻意为之：
改它（哪怕只是让它读 parquet）就会碰首屏契约，风险不成比例。

三类观测（kind）
----------------
  northbound_minute  北向分钟流向（ths_hsgt，262 点 × hgt/sgt）
  dragon_tiger       龙虎榜明细（em_datacenter，39 字段进 extra_json）
  market_turnover    两市成交额（tencent，sh000001 + sz399106，元）

两条不许猜的边界
----------------
1. **单位**：ths_hsgt 的接口不标单位（实测 sgt 末值 379.75、hgt 末值 −9.28，
   量级像「亿元」但无文档佐证）→ 一律 `unit="源未标注"`，原值入 `value`，
   不改写、不换算。要参与计算前必须先用对账确认单位。
2. **数据日期**：北向与腾讯实时行情都不带交易日期 → `trade_date=None`，
   只留 `fetch_date`（抓取日）。龙虎榜带 `TRADE_DATE`，照录。
   宁可留 None，也不把抓取日当数据日填进去。

⚠ `not_for_escore = False` 是契约值（这里的口径与 overview 的 flow 一致：
   资金数据不属于「不许进 E_score」那一类）。F_north / F_margin 在 F 因子层
   仍是 dry 期，那是 F 层的事，本模块不碰 F。

用法
----
    python -m d.collect.flow                # 抓三类，落盘
    python -m d.collect.flow --dry-run      # 只抓不落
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

COLUMNS = [
    "kind", "series", "label", "trade_date", "as_of", "value", "unit",
    "extra_json", "source", "data_date_source", "fetched_at", "fetch_date",
    "not_for_escore",
]

# 两市成交额锚（P0 / d/f/compute.py 同口径）：全市场指数，不是成分指数
TURNOVER_ANCHORS = ("sh000001", "sz399106")


def _now() -> tuple[str, str]:
    n = datetime.now(BEIJING)
    return n.isoformat(timespec="seconds"), n.strftime("%Y-%m-%d")


def _northbound(fetched_at: str, fetch_date: str) -> list[dict]:
    from d.sources import s_ths_hsgt

    r = s_ths_hsgt.http_get(s_ths_hsgt.SID, s_ths_hsgt.URL,
                            referer="https://data.10jqka.com.cn/", parse="json")
    if r.status != 200 or not isinstance(r.payload, dict):
        raise RuntimeError(f"ths_hsgt 取数失败：status={r.status}")
    p = r.payload
    times = p.get("time") or []
    if not times:
        raise RuntimeError("ths_hsgt 未返回 time 序列，拒绝落空表")
    out = []
    n_t = len(times)
    for series in ("hgt", "sgt"):
        vals = p.get(series) or []
        if len(vals) < n_t:
            # 源侧缺口：实测 sgt 只给 35 点而 time 有 262 点。不补齐、不插值、不前向填充。
            print(f"!! ths_hsgt {series} 只给 {len(vals)}/{n_t} 个点"
                  f"（源侧缺口，不补齐、不插值）", file=sys.stderr)
        for t, v in zip(times, vals):
            try:
                fv = float(v)
            except (TypeError, ValueError):
                continue
            out.append({
                "kind": "northbound_minute",
                "series": series,
                "label": "沪股通" if series == "hgt" else "深股通",
                "trade_date": None,
                "as_of": str(t),
                "value": fv,
                "unit": "源未标注",
                "extra_json": json.dumps({"time": str(t)}, ensure_ascii=False),
                "source": "ths_hsgt",
                "data_date_source": "源未提供日期，仅 HH:MM",
                "fetched_at": fetched_at,
                "fetch_date": fetch_date,
                "not_for_escore": False,
            })
    return out


def _dragon_tiger(fetched_at: str, fetch_date: str) -> list[dict]:
    from d.sources import s_em_datacenter

    r = s_em_datacenter.http_get(s_em_datacenter.SID, s_em_datacenter.URL,
                                 referer="https://data.eastmoney.com/", parse="json")
    if r.status != 200 or not isinstance(r.payload, dict):
        raise RuntimeError(f"em_datacenter 取数失败：status={r.status}")
    rows = ((r.payload.get("result") or {}).get("data")) or []
    if not rows:
        raise RuntimeError("em_datacenter 返回 0 行龙虎榜，拒绝落空表")
    out = []
    for row in rows:
        code = str(row.get("SECURITY_CODE") or "")
        name = str(row.get("SECURITY_NAME_ABBR") or "")
        td = row.get("TRADE_DATE")
        trade_date = str(td)[:10] if td else None
        # 数值列单独提出：其余 39 字段原样进 extra_json（不丢、不改名）
        amount = row.get("BILLBOARD_NET_AMT") or row.get("ACCUM_AMOUNT")
        try:
            value = float(amount) if amount is not None else None
        except (TypeError, ValueError):
            value = None
        extra = {k: (str(v) if isinstance(v, (datetime,)) else v)
                 for k, v in row.items()}
        out.append({
            "kind": "dragon_tiger",
            "series": code,
            "label": name,
            "trade_date": trade_date,
            "as_of": trade_date,
            "value": value,
            "unit": "元" if value is not None else "源未标注",
            "extra_json": json.dumps(extra, ensure_ascii=False, default=str),
            "source": "em_datacenter",
            "data_date_source": "TRADE_DATE",
            "fetched_at": fetched_at,
            "fetch_date": fetch_date,
            "not_for_escore": False,
        })
    return out


def _turnover(fetched_at: str, fetch_date: str) -> list[dict]:
    """两市成交额：qt.gtimg.cn 第 37 位 = 成交额（万元）→ ×1e4 = 元。

    口径与 `d/sources/s_tencent.py` 的单位铁律一致，逐位解析也复用它。
    """
    from d.sources import s_tencent

    url = "https://qt.gtimg.cn/q=" + ",".join(TURNOVER_ANCHORS)
    r = s_tencent.http_get(s_tencent.SID, url, referer="https://gu.qq.com/",
                           parse="text", encoding="gbk")
    rows = s_tencent._parse_qt(r.payload)
    if not rows:
        raise RuntimeError("tencent 行情解析出 0 条，拒绝落空表")
    out, total = [], 0.0
    for symbol, parts in rows:
        try:
            amt_wan = float(parts[37])
        except (IndexError, ValueError):
            raise RuntimeError(f"tencent {symbol} 第 37 位不是成交额：{parts[37:38]}")
        yuan = round(amt_wan * 1e4, 2)
        total += yuan
        out.append({
            "kind": "market_turnover",
            "series": symbol,
            "label": parts[1],
            "trade_date": None,
            "as_of": fetched_at,
            "value": yuan,
            "unit": "元",
            "extra_json": json.dumps({"amount_wan": amt_wan, "field_index": 37},
                                     ensure_ascii=False),
            "source": "tencent",
            "data_date_source": "源未提供日期（实时快照）",
            "fetched_at": fetched_at,
            "fetch_date": fetch_date,
            "not_for_escore": False,
        })
    out.append({
        "kind": "market_turnover",
        "series": "total",
        "label": "两市成交额合计",
        "trade_date": None,
        "as_of": fetched_at,
        "value": round(total, 2),
        "unit": "元",
        "extra_json": json.dumps({"anchors": list(TURNOVER_ANCHORS)}, ensure_ascii=False),
        "source": "tencent",
        "data_date_source": "源未提供日期（实时快照）",
        "fetched_at": fetched_at,
        "fetch_date": fetch_date,
        "not_for_escore": False,
    })
    return out


def collect(kinds: tuple[str, ...] = ("northbound", "dragon_tiger", "turnover")) -> pd.DataFrame:
    fetched_at, fetch_date = _now()
    recs: list[dict] = []
    errors: list[str] = []
    if "northbound" in kinds:
        try:
            recs += _northbound(fetched_at, fetch_date)
        except Exception as e:                      # noqa: BLE001
            errors.append(f"northbound: {type(e).__name__}: {e}")
    if "dragon_tiger" in kinds:
        try:
            recs += _dragon_tiger(fetched_at, fetch_date)
        except Exception as e:                      # noqa: BLE001
            errors.append(f"dragon_tiger: {type(e).__name__}: {e}")
    if "turnover" in kinds:
        try:
            recs += _turnover(fetched_at, fetch_date)
        except Exception as e:                      # noqa: BLE001
            errors.append(f"turnover: {type(e).__name__}: {e}")
    if not recs:
        raise RuntimeError("三类资金数据全部为空：" + "; ".join(errors))
    if errors:
        print("!! 部分源失败（未用占位值补齐）：" + "; ".join(errors), file=sys.stderr)
    return pd.DataFrame(recs, columns=COLUMNS)


# 快照类观测：每次抓取给的是「当前值」，同一天重跑必须**覆盖**而不是追加，
# 否则每跑一次 latest() 就多几条历史快照，读的人分不清哪条是当前。
# 北向/龙虎榜是流水类（带自己的时间点/交易日），累积是对的。
SNAPSHOT_KINDS = ("market_turnover",)


def write(df: pd.DataFrame) -> Path:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    fetch_date = str(df["fetch_date"].iloc[0]).replace("-", "")
    path = OUT_DIR / f"flow_{fetch_date}.parquet"
    if path.exists():
        old = pd.read_parquet(path)
        # 快照类先剔掉当日旧值，再写新值（幂等）
        old = old[~old["kind"].isin(SNAPSHOT_KINDS)]
        df = pd.concat([old, df], ignore_index=True)
    # 去重键必须带 extra_json：龙虎榜里同一只票会有多条明细（不同营业部/不同席位），
    # 只按 kind+series+as_of 去重会把它们误合成一条（实测 5 条被压成 4 条）。
    df = df.drop_duplicates(subset=["kind", "series", "as_of", "extra_json", "fetch_date"],
                            keep="last").reset_index(drop=True)
    df.to_parquet(path, index=False)
    return path


def latest() -> tuple[pd.DataFrame | None, Path | None]:
    files = sorted(OUT_DIR.glob("flow_*.parquet"))
    if not files:
        return None, None
    return pd.read_parquet(files[-1]), files[-1]


def summary(df: pd.DataFrame) -> dict:
    if df is None or not len(df):
        return {"status": "pending", "n_items": 0, "not_for_escore": False}
    return {
        "status": "ok",
        "n_items": int(len(df)),
        "by_kind": {k: int(v) for k, v in df["kind"].value_counts().items()},
        "trade_dates": sorted({str(d) for d in df["trade_date"].dropna().unique()}),
        "fetch_date": str(df["fetch_date"].iloc[0]),
        "not_for_escore": False,
    }


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="资金流向落盘 → d/out/flow_<date>.parquet")
    ap.add_argument("--dry-run", action="store_true", help="只抓不落盘")
    ap.add_argument("--json", action="store_true", help="额外打印摘要 JSON")
    args = ap.parse_args(argv)

    df = collect()
    print(f"抓到 {len(df)} 个观测点")
    for k, v in df["kind"].value_counts().items():
        print(f"  {k}: {v}")
    if args.dry_run:
        print("--dry-run：未落盘")
        return 0
    path = write(df)
    back = pd.read_parquet(path)
    print(f"落盘 {path.relative_to(ROOT)}：{len(back)} 行 × {len(back.columns)} 列")
    print(f"  列：{list(back.columns)}")
    if args.json:
        print(json.dumps(summary(back), ensure_ascii=False, indent=2, default=str))
    return 0


if __name__ == "__main__":
    sys.exit(main())
