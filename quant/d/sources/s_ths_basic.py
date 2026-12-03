# -*- coding: utf-8 -*-
"""同花顺 basic（可选）—— F10 基本面（公司资料 / 财务）"""
from __future__ import annotations

from .base import FetchResult, http_get, finalize, parse_html_rows

SID = "ths_basic"

URL = "https://basic.10jqka.com.cn/"


def fetch(keep_raw: bool = False):
    r = http_get(SID, URL, referer="https://www.10jqka.com.cn/", parse="html",
                 keep_raw=keep_raw)
    rows, ncols = parse_html_rows(r.payload or "", min_cols=2)
    note = ("HTTP 403：同花顺反爬拒绝（非东财，按铁律不重试）"
            if r.status == 403 else f"F10 页面 {len(r.payload or '')}B")
    return finalize(r, payload=rows[:2], n_fields=ncols, n_rows=len(rows), note=note)
