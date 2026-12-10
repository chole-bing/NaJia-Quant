# -*- coding: utf-8 -*-
"""东财 reportapi（可选）—— 研报标题 / 评级 / 目标价"""
from __future__ import annotations

from .base import FetchResult, http_get, finalize

SID = "em_reportapi"

URL = ("https://reportapi.eastmoney.com/report/list?cb=&industryCode=*&pageSize=5"
       "&industry=*&rating=&ratingChange=&beginTime=2026-11-01&endTime=2026-11-16"
       "&pageNo=1&fields=&qType=0&orgCode=&code=*&rcode=&p=1&pageNum=1")


def fetch(keep_raw: bool = False):
    r = http_get(SID, URL, referer="https://data.eastmoney.com/report/", parse="json",
                 keep_raw=keep_raw)
    rows = []
    hits = 0
    try:
        rows = r.payload["data"]
        hits = r.payload.get("hits", 0)
    except Exception:
        rows = []
    note = f"研报列表 hits={hits}"
    if r.status == 400:
        note = "HTTP 400：参数不全（beginTime/endTime/qType 必填）"
    return finalize(r, payload=rows[:2], n_fields=(len(rows[0]) if rows else 0),
                    n_rows=len(rows), note=note)
