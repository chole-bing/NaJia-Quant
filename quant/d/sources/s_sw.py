# -*- coding: utf-8 -*-
"""申万（可选）—— 申万行业分类 / 指数成分（xls 下载）"""
from __future__ import annotations

from .base import FetchResult, http_get, finalize

SID = "sw"

XLS = "https://www.swsresearch.com/swindex/pdf/SwClass2021/StockClassifyUse_stock.xls"


def fetch(keep_raw: bool = False):
    r = http_get(SID, XLS, referer="https://www.swsresearch.com/", parse="bytes",
                 keep_raw=keep_raw)
    ok = r.status == 200 and r.raw_bytes > 100_000
    note = (f"行业分类 xls 可下载 {r.raw_bytes} 字节（需 xlrd 解析，D 落盘后二次处理）"
            if ok else f"xls status={r.status} bytes={r.raw_bytes}")
    return finalize(r, payload={"bytes": r.raw_bytes}, note=note, degraded=ok)
