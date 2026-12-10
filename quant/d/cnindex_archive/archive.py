# -*- coding: utf-8 -*-
"""指数成分逐月归档（防幸存者偏差）。

规则（审计 2026-11-16 要求，不可商量）：
  1. **只增不改**：每次取数按 `<indexcode>_<as_of>.parquet` 落盘，同日快照已存在则跳过；
  2. **不许回填**：回测取成分必须用 `load_as_of(index_code, date)`，取 ≤ date 的最近快照；
  3. **取不到标 unknown**：返回 None 时调用方必须记 unknown，绝不能用当前快照冒充历史。
"""
from __future__ import annotations

from pathlib import Path

import pandas as pd

from ..sources.s_cnindex import CORE, snapshot

STORE = Path(__file__).resolve().parent / "store"


def archive_one(index_code: str) -> dict:
    """取一次快照并落盘。返回 {index_code, saved, rows, as_of} 或 {error}。"""
    df, r = snapshot(index_code)
    if df is None or not len(df):
        return {"index_code": index_code, "saved": None, "rows": 0,
                "error": (r.note or f"status={r.status}")}
    if "日期" not in df.columns:
        return {"index_code": index_code, "saved": None, "rows": len(df),
                "error": "成分文件没有日期列，无法确定 as_of"}
    as_of = str(df["日期"].iloc[0])[:10]
    STORE.mkdir(parents=True, exist_ok=True)
    path = STORE / f"{index_code}_{as_of}.parquet"
    if path.exists():
        return {"index_code": index_code, "saved": None, "rows": len(df),
                "as_of": as_of, "skipped": str(path)}
    out = df.copy()
    out["index_code"] = index_code
    out["as_of"] = as_of
    out.to_parquet(path, index=False)
    return {"index_code": index_code, "saved": str(path), "rows": len(df), "as_of": as_of}


def archive_all(codes=CORE) -> list[dict]:
    return [archive_one(c) for c in codes]


def load_as_of(index_code: str, date: str):
    """date 形如 'YYYY-MM-DD'。返回 ≤ date 的最近快照；没有则 None（调用方标 unknown）。"""
    if not STORE.exists():
        return None
    best: Path | None = None
    best_as_of = ""
    for f in sorted(STORE.glob(f"{index_code}_*.parquet")):
        as_of = f.stem.split("_")[-1]
        if as_of <= date and as_of > best_as_of:
            best, best_as_of = f, as_of
    return pd.read_parquet(best) if best else None


def inventory() -> list[dict]:
    """已归档快照清单（index_code / as_of / 行数 / 文件）。"""
    if not STORE.exists():
        return []
    out = []
    for f in sorted(STORE.glob("*.parquet")):
        code, as_of = f.stem.split("_", 1)
        try:
            n = len(pd.read_parquet(f))
        except Exception:  # noqa: BLE001
            n = -1
        out.append({"index_code": code, "as_of": as_of, "rows": n, "path": str(f)})
    return out
