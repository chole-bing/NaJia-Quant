# -*- coding: utf-8 -*-
"""郑商所（可选）—— 商品期货日行情（文本表格）"""
from __future__ import annotations

from .base import FetchResult, http_get, finalize, count_text_table

SID = "czce"

import datetime

TPL = "http://www.czce.com.cn/cn/DFSStaticFiles/Future/{y}/{d}/FutureDataDaily.txt"


def _dates(n=6):
    d = datetime.date.today()
    return [(d - datetime.timedelta(days=i)) for i in range(n)]


def fetch(keep_raw: bool = False):
    last = None
    for d in _dates():
        url = TPL.format(y=d.strftime("%Y"), d=d.strftime("%Y%m%d"))
        r = http_get(SID, url, referer="http://www.czce.com.cn/", parse="text",
                     encoding="gbk", keep_raw=keep_raw, attempts=1)
        last = r
        rows, ncols = count_text_table(r.payload or "")
        if rows:
            return finalize(r, payload=(r.payload or "").splitlines()[:3],
                            n_fields=ncols, n_rows=rows,
                            note=f"日行情文本表格 {d}，{rows} 行 × {ncols} 列（GBK）")
    return finalize(last or FetchResult(sid=SID, status="error"),
                    note="近 6 日文本表格均无数据")
