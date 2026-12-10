# -*- coding: utf-8 -*-
"""同花顺热点（建议）—— 热榜 / 热门股 / 题材归因（已升必选用法，只留 30 天）"""
from __future__ import annotations

from .base import FetchResult, http_get, finalize

SID = "ths_hot"

URL = ("https://dq.10jqka.com.cn/fuyao/hot_list_data/out/hot_list/v1/stock"
       "?stock_type=a&type=hour&list_type=normal")


def fetch(keep_raw: bool = False):
    r = http_get(SID, URL, referer="https://eq.10jqka.com.cn/", parse="json",
                 keep_raw=keep_raw)
    items = []
    try:
        if str(r.payload.get("status_code")) == "0":
            items = r.payload["data"]["stock_list"]
    except Exception:
        items = []
    return finalize(r, payload=items[:3],
                    n_fields=(len(items[0]) if items else 0), n_rows=len(items),
                    note="热榜 stock_list（必须带 stock_type/type/list_type，缺参数返回 Param Error）")
