# -*- coding: utf-8 -*-
"""新浪（可选）—— 复权因子 / 期权 IV / 实时行情（备用）"""
from __future__ import annotations

from .base import FetchResult, http_get, finalize

SID = "sina"

HQ = "https://hq.sinajs.cn/list=sh510300,sz159915"
KL = ("https://money.finance.sina.com.cn/quotes_service/api/json_v2.php/"
      "CN_MarketData.getKLineData?symbol=sh510300&scale=240&ma=no&datalen=10")


def _parse_hq(txt):
    rows = []
    for line in str(txt or "").splitlines():
        line = line.strip()
        if not line.startswith("var hq_str_"):
            continue
        _, _, val = line.partition("=")
        parts = val.strip().strip(";").strip('"').split(",")
        if len(parts) >= 10:
            rows.append(parts)
    return rows


def fetch(keep_raw: bool = False):
    rh = http_get(SID, HQ, referer="https://finance.sina.com.cn/", parse="text",
                  encoding="gbk", keep_raw=keep_raw)
    hrows = _parse_hq(rh.payload)
    rk = http_get(SID, KL, referer="https://finance.sina.com.cn/", parse="json",
                  keep_raw=keep_raw)
    krows = rk.payload if isinstance(rk.payload, list) else []
    n_fields = (len(hrows[0]) if hrows else 0) + (len(krows[0]) if krows else 0)
    n_rows = len(hrows) + len(krows)
    out = FetchResult(sid=SID, status=rh.status if rh.status != 200 else rk.status,
                      elapsed=rh.elapsed + rk.elapsed, raw_bytes=rh.raw_bytes + rk.raw_bytes)
    note = f"实时 {len(hrows)} 条（gbk）/ K线 {len(krows)} 根"
    return finalize(out, payload={"hq": hrows[:2], "kline": krows[-2:]},
                    n_fields=n_fields, n_rows=n_rows, note=note)
