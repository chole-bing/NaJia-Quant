# -*- coding: utf-8 -*-
"""东财 datacenter（建议）—— 业绩预告 / 增减持 / 龙虎榜等事件数据"""
from __future__ import annotations

from .base import FetchResult, http_get, finalize

SID = "em_datacenter"

URL = ("https://datacenter-web.eastmoney.com/api/data/v1/get?"
       "reportName=RPT_DAILYBILLBOARD_DETAILSNEW&columns=ALL&pageSize=5&pageNumber=1"
       "&source=WEB&client=WEB&sortColumns=TRADE_DATE&sortTypes=-1")


def fetch(keep_raw: bool = False):
    r = http_get(SID, URL, referer="https://data.eastmoney.com/", parse="json", keep_raw=keep_raw)
    rows = []
    try:
        rows = r.payload["result"]["data"]
    except Exception:
        rows = []
    note = "龙虎榜明细（RPT_DAILYBILLBOARD_DETAILSNEW）；reportName 为必填"
    return finalize(r, payload=rows[:3],
                    n_fields=(len(rows[0]) if rows else 0), n_rows=len(rows), note=note)
