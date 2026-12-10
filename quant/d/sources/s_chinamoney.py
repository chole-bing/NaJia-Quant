# -*- coding: utf-8 -*-
"""货币网（可选）—— SHIBOR / DR007 / 拆借利率"""
from __future__ import annotations

from .base import FetchResult, http_get, finalize

SID = "chinamoney"

JSON_STATIC = "https://www.chinamoney.com.cn/r/cms/www/chinamoney/data/currency/shibor.json"
URL = ("https://www.chinamoney.com.cn/ags/ms/cm-u-bk-shibor/ShiborHis"
       "?lang=CN&startDate=2026-11-01&endDate=2026-11-16")


def fetch(keep_raw: bool = False):
    rs = http_get(SID, JSON_STATIC, referer="https://www.chinamoney.com.cn/",
                  parse="json", keep_raw=keep_raw)
    rows = []
    if rs.status == 200 and isinstance(rs.payload, dict):
        rec = rs.payload.get("records") or rs.payload.get("data") or []
        if isinstance(rec, list):
            rows = rec
    if rows:
        return finalize(rs, payload=rows[:3], n_fields=len(rows[0]), n_rows=len(rows),
                        note="SHIBOR 静态 JSON")
    r = http_get(SID, URL, referer="https://www.chinamoney.com.cn/", parse="json",
                 keep_raw=keep_raw)
    keys = []
    try:
        keys = list(r.payload.get("data", {}).keys())
    except Exception:
        keys = []
    out = FetchResult(sid=SID, status=rs.status if rs.status != 200 else r.status,
                      elapsed=rs.elapsed + r.elapsed, raw_bytes=rs.raw_bytes + r.raw_bytes)
    note = (f"ShiborHis 返回曲线配置项而非利率数值（data keys={keys[:4]}）；"
            f"静态 JSON status={rs.status}")
    return finalize(out, payload=r.payload, note=note, degraded=True)
