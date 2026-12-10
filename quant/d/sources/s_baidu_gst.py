# -*- coding: utf-8 -*-
"""百度股市通（可选）—— 行情 / 热搜（备用）

端点：https://finance.pae.baidu.com/selfselect/getstockquotation
必须带 Accept: application/vnd.finance-web.v1+json + Origin/Referer gushitong.baidu.com，
否则返回空结果集（ResultNum=0）。返回 newMarketData.keys + marketData（分号分隔）。
"""
from __future__ import annotations

from .base import http_get, finalize

SID = "baidu_gst"

URL = ("https://finance.pae.baidu.com/selfselect/getstockquotation"
       "?all=1&isIndex=false&isBk=false&isBlock=false&isFutures=false&isStock=true"
       "&newFormat=1&group=quotation_kline_ab&finClientType=pc&code=510300"
       "&start_time=&ktype=1")
HEADERS = {"Accept": "application/vnd.finance-web.v1+json",
           "Origin": "https://gushitong.baidu.com"}


def fetch(keep_raw: bool = False):
    r = http_get(SID, URL, referer="https://gushitong.baidu.com/", headers=HEADERS,
                 parse="json", keep_raw=keep_raw)
    payload = r.payload if isinstance(r.payload, dict) else {}
    md = ((payload.get("Result") or {}).get("newMarketData") or {})
    keys = md.get("keys") or []
    rows = [x for x in str(md.get("marketData") or "").split(";") if x]
    note = (f"百度 K 线 {len(rows)} 根 × {len(keys)} 字段（自带 ma5/ma10/ma20）"
            if rows else f"newMarketData 为空（Result keys={list(payload)[:3]}）")
    if r.status == 403:
        note = ("HTTP 403 + hit risk（百度 IP 级风控 / captcha，非参数问题）；"
                "三种 UA/Accept 组合均被拒 → 本源当前不可用")
    return finalize(r, payload={"keys": keys[:12], "rows": rows[-2:]},
                    n_fields=len(keys), n_rows=len(rows), note=note)
