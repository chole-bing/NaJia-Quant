# coding: utf-8
"""把基准 K 线导到 `b/_ledger/bars.csv`（一次性、可重跑）。

为什么单独一个文件而不是塞进 batch.py：
    `b/batch.py:_load_bars` 的注释写得很清楚——"取数是 W1 的职责，混进来会让 W3
    依赖 W1 的启动顺序"。本文件就是那个"导一次"的动作，唯一消费者是 `_load_bars`。

口径（必须与 kh 侧逐值一致，否则对拍比的不是同一段行情）
--------------------------------------------------
默认 `--source kh`：**直接从 kh 自己的 kline_1d 读**（`%KH_DATA_ROOT%/<市场>/<代码>.db`）。

⚠ 已知残余差异（实测，2026-11-19）：kh 回测里 `khPrice(data, sc, 'close')` 给策略的
数 **不等于** `kline_1d.close`——2022-01-20 是 4.474 vs 4.818，2022-11-23 是 3.490 vs 3.834
（差 0.344 的常量偏移，不是等比复权；2026-11-13 两者相同）。复权在 kh 内部实现（编译产物，
读不到源码）。所以本导出只能保证"**同一数据库、同一交易日集合**"，价格口径仍是两套。
实测影响：逐根比对 B1 信号 260/263 一致（98.9%），不一致集中在除权边界附近。
要做到完全同源，得让 kh 侧落一份 per-bar tape（见 b/HANDOFF 的遗留项）。

这是刻意选 kh 源，不是图省事：

  · Q9 要的是"同一段输入、两套实现"——公式侧用 `funcs.evaluate`，策略侧用 kh 里
    跑出来的成交。**输入必须是同一条 tape**，否则差异里混进了复权/交易日集合的差，
    而报告会把它写成"策略漏信号"（实测就是这样：用 `data/etf_daily_full_archive`
    的前复权价当基准时，两侧 close 比值 1.000~1.105 逐段变化，Q9 recall 只剩 0.41，
    查出来的却是"策略少触发"）。
  · `--source archive` 保留给"kh 库里没有这只标的"的场合，会自己做前复权
    （`close × adj_factor / adj_factor[最后一日]`，与 kh `dividend_type=front` 同口径），
    **并在输出里标注 `source=archive-adj`**，方便复核方知道这条 tape 不是 kh 的原样。

日期格式 `YYYY-MM-DD`：kh 的 `trades.csv` 用 `datetime` = `2020-05-11`，
`_do_compare` 直接拿字符串求交集，格式不一致会让交集空集、一致率归零。

用法：
    python -m b.export_bars                       # 510300.SH，最后 1225 根（5 年）
    python -m b.export_bars --source archive --n 250
"""
from __future__ import annotations

import argparse
from pathlib import Path

from d.kh_paths import KH_DATA_ROOT

ARCHIVE = Path(__file__).resolve().parents[1] / "data" / "etf_daily_full_archive.parquet"
#: kh 库根只从 d/kh_paths.py 解析（原先在此硬编码旧 kh 根，R1-01 已消掉）
KH_ROOT = KH_DATA_ROOT
# R47（2026-12-01）：出口改到 `_ledger/_audit/`。原 `_ledger/bars.csv`（1225 行，
# 693 行晚于切分点 2023-12-29）是「曾经泄漏」的审计证据，不是研发输入。
# `accept/check.py` 的 C3 按目录判泄漏，把它留在 `_ledger/` 根下会一直判真泄漏嫌疑
# （MC-C3-LEAK 挂 3 轮）。研发链路早已只读 `bars_research.csv`（见 b/batch.py:631），
# 故把这个文件物理移出研发输入目录 —— 不是把检查器放松，是把越界数据挪走。
OUT = Path(__file__).resolve().parent / "_ledger" / "_audit" / "bars.csv"

#: 项目内代码 → kh 库文件名（`sh510300` / `510300.SH` 两种写法都收）
def _split_code(code: str) -> tuple[str, str]:
    """`510300.SH` / `sh510300` / `510300` → ("SH", "510300")。"""
    s = code.strip()
    if "." in s:
        num, mkt = s.split(".", 1)
        return mkt.upper(), num
    if s.lower().startswith(("sh", "sz", "bj")):
        return s[:2].upper(), s[2:]
    return "SH", s


def _kh_db(code: str) -> Path:
    mkt, num = _split_code(code)
    p = KH_ROOT / mkt / f"{num}.db"
    if not p.exists():
        raise SystemExit(f"kh 库里没有 {code}：{p} 不存在（可改用 --source archive）")
    return p


def _from_kh(code: str, n: int) -> "object":
    import duckdb
    import pandas as pd

    con = duckdb.connect(str(_kh_db(code)), read_only=True)
    try:
        df = con.execute(
            "select time, open, high, low, close, volume from kline_1d order by time"
        ).fetchdf()
    finally:
        con.close()
    df = df.tail(n).reset_index(drop=True)
    if df.empty:
        raise SystemExit(f"{code} 在 kh 库里没有日线")
    return pd.DataFrame({
        "date": pd.to_datetime(df["time"]).dt.strftime("%Y-%m-%d"),
        "open": df["open"].astype(float),
        "high": df["high"].astype(float),
        "low": df["low"].astype(float),
        "close": df["close"].astype(float),
        "volume": df["volume"].astype(float),
    }), {"source": "kh:kline_1d(raw)", "adj_distinct": 0, "adj_base": None}


def _from_archive(code: str, n: int):
    import pandas as pd

    mkt, num = _split_code(code)
    key = ("sh" if mkt == "SH" else "sz") + num
    df = pd.read_parquet(ARCHIVE, columns=["date", "code", "open", "high", "low",
                                           "close", "volume", "adj_factor"])
    df = df[df["code"] == key].sort_values("date").tail(n).reset_index(drop=True)
    if df.empty:
        raise SystemExit(f"{ARCHIVE} 里没有 {key}")
    base = float(df["adj_factor"].iloc[-1])
    k = df["adj_factor"].astype(float) / base
    rows = pd.DataFrame({
        "date": pd.to_datetime(df["date"]).dt.strftime("%Y-%m-%d"),
        "open": df["open"].astype(float) * k,
        "high": df["high"].astype(float) * k,
        "low": df["low"].astype(float) * k,
        "close": df["close"].astype(float) * k,
        "volume": df["volume"].astype(float),
    })
    return rows, {"source": "archive-adj(front)", "adj_base": base,
                  "adj_distinct": int(df["adj_factor"].nunique())}


def export(code: str = "510300.SH", n: int = 1225, out: Path = OUT,
           source: str = "kh") -> dict:
    rows, meta = (_from_kh if source == "kh" else _from_archive)(code, n)
    if len(rows) < n:
        raise SystemExit(f"{code} 只取到 {len(rows)} 根（要求 {n}），拒绝少给")
    out.parent.mkdir(parents=True, exist_ok=True)
    rows.to_csv(out, index=False, encoding="utf-8-sig", lineterminator="\n")
    return {"path": str(out), "code": code, "n": len(rows),
            "start": rows["date"].iloc[0], "end": rows["date"].iloc[-1], **meta}


def main() -> int:
    ap = argparse.ArgumentParser(prog="python -m b.export_bars")
    ap.add_argument("--code", default="510300.SH")
    ap.add_argument("--n", type=int, default=1225)
    ap.add_argument("--out", default=str(OUT))
    ap.add_argument("--source", choices=["kh", "archive"], default="kh")
    a = ap.parse_args()
    info = export(a.code, a.n, Path(a.out), a.source)
    print(f"导出 {info['n']} 根 → {info['path']}  [{info['source']}]")
    print(f"  {info['start']} .. {info['end']}")
    if info.get("adj_distinct"):
        print(f"  前复权基准 adj_factor={info['adj_base']}（窗口内 distinct="
              f"{info['adj_distinct']}，>1 表示期间有除权，已按比例前复权）")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
