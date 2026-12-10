# -*- coding: utf-8 -*-
"""巨潮公告（建议）—— 公告标题 / 日期 / 证券代码（POST）"""
from __future__ import annotations

from .base import FetchResult, http_post_form, finalize

SID = "cninfo"

URL = "http://www.cninfo.com.cn/new/hisAnnouncement/query"
FORM = {
    "pageNum": 1, "pageSize": 30, "column": "szse", "tabName": "fulltext",
    "plate": "", "stock": "", "searchkey": "", "secDateStart": "", "secDateEnd": "",
    "category": "", "trade": "",
}


def fetch(keep_raw: bool = False):
    r = http_post_form(SID, URL, FORM,
                       referer="http://www.cninfo.com.cn/new/commonUrl?url=disclosure/list/notice",
                       parse="json", keep_raw=keep_raw)
    items = []
    try:
        items = r.payload["announcements"]
    except Exception:
        items = []
    total = 0
    try:
        total = int(r.payload.get("totalRecordNum") or 0)
    except Exception:
        total = 0
    return finalize(r, payload=items[:3],
                    n_fields=(len(items[0]) if items else 0), n_rows=len(items),
                    note=f"公告 POST 接口（HTTP GET 打它会 500）；总记录 {total}",
                    total_rows=total)
