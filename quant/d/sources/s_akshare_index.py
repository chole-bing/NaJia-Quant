# -*- coding: utf-8 -*-
"""akshare 指数日线（腾讯通道）—— 给 `d/f/compute` 的 250 日窗口补历史。

为什么需要这个源（内部编号 实测）
---------------------------
`d/f/compute.py` 的 F_volume 要算「250 日成交额分位」，因此每次跑 factors 都得
把两市指数（sh000001 + sz399106）的 close/amount 从 250 个交易日之前拉到现在。

内部编号 的事实链：
- baostock `login()` 返回 `error_code=10002007 网络接收错误`（连续 3 次）→ 主源死；
- 本地日包 `d/data/daily_ext/` 只有 **7 个交易日的 parquet**（11-16 ~ 11-30）；
- 于是 内部编号 加的「本地兜底」只能拿到 8 天 → 250 日窗口凑不满 → 写出一份
  「有行但因子全 NULL」的 f_daily，还把 300 行历史覆盖成 24 行（INCIDENT-F-DAILY）。

结论：兜底源必须**本身带长期历史**，不能是「只覆盖最近几天」的本地快照。

本模块的选择与边界
------------------
- 通道：`akshare.index_zh_daily_tx`（腾讯）→ 列含 `date/close/amount`，实测
  2026-12-01 上证收盘 3653.22、成交额 8.872963e11，与盘后包（3653.2225 /
  8872.96 亿）一致，可交叉校验。
- 不用东财（`index_zh_hist_em`）：实测 `Push2RateLimitError`，会拖长限流。
- **落盘缓存**：`d/data/index_ext/<sym>.parquet` + `_meta.json`。同一交易日不重复拉，
  避免每轮 factors 都打一次 30 秒的接口。
- **不静默替换**：返回体带 `source` 字段，`build_market_frame` 会把它写进
  `d/out/market_frame_src.json`，谁供的数、什么时候供的，事后可查。
"""
from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]          # → quant/d
CACHE = ROOT / "data" / "index_ext"
META = CACHE / "_meta.json"

SOURCE = "akshare:index_zh_daily_tx"

# 本模块只认这三只（与 registry.anchors 对齐，超出范围说明配置变了，要人看）
KNOWN = ("sh000001", "sz399106", "sh000300")


def _read_meta() -> dict:
    if not META.is_file():
        return {}
    try:
        return json.loads(META.read_text(encoding="utf-8"))
    except Exception:                                    # noqa: BLE001
        return {}


def _write_meta(meta: dict) -> None:
    CACHE.mkdir(parents=True, exist_ok=True)
    META.write_text(json.dumps(meta, ensure_ascii=False, indent=1), encoding="utf-8")


def _fetch_one(sym: str) -> pd.DataFrame:
    """现拉一只指数的全量日线。返回 date(str) / close / amount 三列。"""
    import akshare as ak
    df = ak.index_zh_daily_tx(symbol=sym)
    if df is None or df.empty:
        raise RuntimeError(f"{sym} 返回空表")
    need = {"date", "close", "amount"}
    missing = need - set(df.columns)
    if missing:
        raise RuntimeError(f"{sym} 缺列 {sorted(missing)}，实际列 {list(df.columns)}")
    out = pd.DataFrame({
        "date": [str(x)[:10] for x in df["date"].values],
        "close": pd.to_numeric(df["close"], errors="coerce").values,
        "amount": pd.to_numeric(df["amount"], errors="coerce").values,
    })
    return out.drop_duplicates("date").sort_values("date").reset_index(drop=True)


def fetch_index(sym: str, end: str, *, refresh: bool = False) -> tuple[pd.DataFrame, str]:
    """取一只指数的日线（带缓存）。

    缓存命中条件：文件存在、末行 date >= end、且 close/amount 非全空。
    否则现拉一次并落盘。返回 (df, 说明文字)。
    """
    if sym not in KNOWN:
        raise KeyError(f"不认识的指数 {sym}（白名单 {KNOWN}）——配置变了要人确认，不自动放行")
    path = CACHE / f"{sym}.parquet"
    meta = _read_meta()
    if path.is_file() and not refresh:
        try:
            old = pd.read_parquet(path)
            ok = (not old.empty and str(old["date"].max()) >= end
                  and old["close"].notna().any() and old["amount"].notna().any())
            if ok:
                return old, f"缓存命中（末行 {old['date'].max()}，{len(old)} 行，源 {meta.get(sym, {}).get('source', '?')}）"
        except Exception:                                # noqa: BLE001
            pass                                         # 缓存坏了就走现拉，不当绿

    df = _fetch_one(sym)
    CACHE.mkdir(parents=True, exist_ok=True)
    df.to_parquet(path, index=False)
    meta[sym] = {
        "source": SOURCE,
        "fetched_at": datetime.now().astimezone().isoformat(timespec="seconds"),
        "rows": int(len(df)),
        "first": str(df["date"].iloc[0]),
        "last": str(df["date"].iloc[-1]),
    }
    _write_meta(meta)
    return df, f"现拉成功（末行 {df['date'].max()}，{len(df)} 行，源 {SOURCE}）"


def market_frame(symbols: list[str], start: str, end: str, *,
                 refresh: bool = False) -> tuple[pd.DataFrame, dict]:
    """把多只指数拼成一天一行的宽表：`<sym>_close` / `<sym>_amount`。

    列名与 `build_market_frame` 的 baostock 分支完全一致，调用方无需分支。
    返回 (frame, provenance)。provenance 用于落 `market_frame_src.json`。
    """
    out = None
    prov = {"source": SOURCE, "start": start, "end": end, "symbols": {}, "notes": []}
    for sym in symbols:
        df, why = fetch_index(sym, end, refresh=refresh)
        df = df[(df["date"] >= start) & (df["date"] <= end)]
        prov["symbols"][sym] = {"rows": int(len(df)), "note": why,
                                "last": str(df["date"].max()) if len(df) else None}
        cols = pd.DataFrame({
            "date": df["date"].values,
            f"{sym}_close": df["close"].values,
            f"{sym}_amount": df["amount"].values,
        })
        out = cols if out is None else out.merge(cols, on="date", how="outer")
    if out is None or out.empty:
        raise RuntimeError("akshare 指数通道返回空表")
    prov["rows"] = int(len(out))
    prov["first"] = str(out["date"].min())
    prov["last"] = str(out["date"].max())
    return out.sort_values("date").reset_index(drop=True), prov
