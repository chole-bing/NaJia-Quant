# -*- coding: utf-8 -*-
"""同花顺 hsgt（可选）—— 沪深港通资金流

端点：https://data.hexin.cn/market/hsgtApi/method/dayChart/
返回 {time:[...], hgt:[...], sgt:[...]} 分钟级北向流向；历史需本地落盘累积
（同花顺只给当日/近期，不提供历史接口时不得伪造历史）。
"""
from __future__ import annotations

from .base import http_get, finalize

SID = "ths_hsgt"

URL = "https://data.hexin.cn/market/hsgtApi/method/dayChart/"


def fetch(keep_raw: bool = False):
    r = http_get(SID, URL, referer="https://data.10jqka.com.cn/", parse="json",
                 keep_raw=keep_raw)
    payload = r.payload if isinstance(r.payload, dict) else {}
    times = payload.get("time") or []
    series = [k for k, v in payload.items() if isinstance(v, list) and k != "time"]
    n_rows = len(times)
    note = (f"北向分钟流向 {n_rows} 点，序列 {series[:4]}" if n_rows
            else "hsgtApi 未返回 time 序列")
    return finalize(r, payload={k: (v[-3:] if isinstance(v, list) else v) for k, v in payload.items()},
                    n_fields=len(series) + 1 if n_rows else 0, n_rows=n_rows, note=note)
