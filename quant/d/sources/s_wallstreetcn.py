# -*- coding: utf-8 -*-
"""华尔街见闻（建议）—— 宏观快讯 / 事件"""
from __future__ import annotations

from .base import FetchResult, http_get, finalize

SID = "wallstreetcn"

URL = "https://api-one-wscn.awtmt.com/apiv1/content/lives?channel=global-channel&limit=5"


def fetch(keep_raw: bool = False):
    r = http_get(SID, URL, parse="json", keep_raw=keep_raw)
    items = []
    try:
        items = r.payload["data"]["items"]
    except Exception:
        items = []
    return finalize(r, payload=items[:3],
                    n_fields=(len(items[0]) if items else 0), n_rows=len(items),
                    note="全球快讯 live 列表")
