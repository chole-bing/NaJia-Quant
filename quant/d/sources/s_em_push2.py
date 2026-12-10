# -*- coding: utf-8 -*-
"""东财 push2（可选）—— 实时价 / 涨跌家数 / 全市场成交额"""
from __future__ import annotations

from .base import FetchResult, http_get, finalize

SID = "em_push2"

STOCK = ("https://push2.eastmoney.com/api/qt/stock/get?secid=1.510300"
         "&fields=f43,f57,f58,f170")
CLIST = ("https://push2.eastmoney.com/api/qt/clist/get?pn=1&pz=5&po=1&np=1&fltt=2"
         "&invt=2&fid=f3&fs=m:1+t:2,m:1+t:23&fields=f12,f14,f2,f3,f6")


def fetch(keep_raw: bool = False):
    r1 = http_get(SID, STOCK, referer="https://quote.eastmoney.com/", parse="json",
                  keep_raw=keep_raw)
    d1 = {}
    try:
        d1 = r1.payload.get("data") or {}
    except Exception:
        d1 = {}
    r2 = http_get(SID, CLIST, referer="https://quote.eastmoney.com/", parse="json",
                  keep_raw=keep_raw)
    rows = []
    try:
        rows = r2.payload["data"]["diff"]
    except Exception:
        rows = []
    n_rows = len(rows) + (1 if d1 else 0)
    n_fields = (len(rows[0]) if rows else 0) + (len(d1) if d1 else 0)
    out = FetchResult(sid=SID, status=r1.status if r1.status != 200 else r2.status,
                      elapsed=r1.elapsed + r2.elapsed, raw_bytes=r1.raw_bytes + r2.raw_bytes)
    note = f"个股快照 {'有' if d1 else '无'}（{len(d1)} 字段）/ 涨幅榜 {len(rows)} 条"
    return finalize(out, payload={"stock": d1, "list": rows[:2]},
                    n_fields=n_fields, n_rows=n_rows, note=note)
