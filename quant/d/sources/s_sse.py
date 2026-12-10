# -*- coding: utf-8 -*-
"""上交所（必选）—— ETF 份额（沪市）"""
from __future__ import annotations

from .base import FetchResult, http_get, finalize

SID = "sse"

URL = ("https://query.sse.com.cn/commonQuery.do?"
       "sqlId=COMMON_SSE_ZQPZ_ETFZL_XXPL_ETFGM_SEARCH_L&isPagination=true"
       "&pageHelp.pageSize=10&pageHelp.pageNo=1&pageHelp.beginPage=1"
       "&pageHelp.cacheSize=1&pageHelp.endPage=1")


def fetch(keep_raw: bool = False):
    r = http_get(SID, URL, referer="https://www.sse.com.cn/", parse="json", keep_raw=keep_raw)
    data = []
    try:
        data = r.payload["pageHelp"]["data"]
    except Exception:
        data = []
    note = "ETF 份额（沪市）pageHelp.data" if data else "未取到 pageHelp.data"
    return finalize(r, payload=data[:3],
                    n_fields=(len(data[0]) if data else 0), n_rows=len(data), note=note)
