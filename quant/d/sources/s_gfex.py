# -*- coding: utf-8 -*-
"""广期所（可选）—— 碳酸锂 / 工业硅行情

POST http://www.gfex.com.cn/u/interfacesWebTiDayQuotes/loadList
表单 trade_date=YYYYMMDD & trade_type=1（1=期货日行情，2/3 只回总计行），必须带 Referer。
"""
from __future__ import annotations

import datetime

from .base import FetchResult, http_post_form, finalize

SID = "gfex"

URL = "http://www.gfex.com.cn/u/interfacesWebTiDayQuotes/loadList"
REFER = "http://www.gfex.com.cn/gfex/rihq/hqsj_tjsj.shtml"


def _dates(n: int = 4):
    d = datetime.date.today()
    return [(d - datetime.timedelta(days=i)).strftime("%Y%m%d") for i in range(n)]


def fetch(keep_raw: bool = False):
    last = None
    for ymd in _dates():
        r = http_post_form(SID, URL, {"trade_date": ymd, "trade_type": "1"},
                           referer=REFER, parse="json", attempts=1, keep_raw=keep_raw)
        last = r
        if not isinstance(r.payload, dict) or str(r.payload.get("code")) != "0":
            continue
        data = r.payload.get("data") or []
        rows = [x for x in data if isinstance(x, dict) and str(x.get("delivMonth") or "")]
        if not rows:
            continue
        note = f"日行情 {ymd}：{len(rows)} 个合约（trade_type=1，POST）"
        return finalize(r, payload=rows[:2], n_fields=len(rows[0]), n_rows=len(rows), note=note)
    return finalize(last or FetchResult(sid=SID, status="error"),
                    note="近 4 个自然日均无广期所合约行情（trade_type=1 只回总计行视为无数据）")
