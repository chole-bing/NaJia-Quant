# -*- coding: utf-8 -*-
"""中证指数（必选）—— 指数成分 / PE（中证官网全量指数库）"""
from __future__ import annotations

from .base import FetchResult, http_post_json, finalize

SID = "csindex"

URL = "https://www.csindex.com.cn/csindex-home/index-list/query-index-item"
BODY = {
    "sorter": {"sortField": None, "sortOrder": None},
    "pager": {"pageNum": 1, "pageSize": 10},
    "indexFilter": {"ifCustomized": None, "ifTracked": None, "ifWeightCapped": None,
                    "indexCompliance": None, "hotSpot": None, "indexClassify": None,
                    "currency": None, "region": None, "indexSeries": None},
}


def fetch(keep_raw: bool = False):
    r = http_post_json(SID, URL, BODY, referer="https://www.csindex.com.cn/",
                       parse="json", keep_raw=keep_raw)
    data: list = []
    total = 0
    if isinstance(r.payload, dict):
        data = r.payload.get("data") or []
        try:
            total = int(r.payload.get("total") or 0)
        except (TypeError, ValueError):
            total = 0
    note = (f"中证指数全量列表（源端 total={total}，本页取 {len(data)} 条；"
            f"含 H30xxx 行业指数）")
    return finalize(r, payload=data[:3],
                    n_fields=(len(data[0]) if data else 0), n_rows=len(data),
                    note=note, total_rows=total)
