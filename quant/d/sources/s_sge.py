# -*- coding: utf-8 -*-
"""上金所（可选）—— 黄金现货价（Au99.99）"""
from __future__ import annotations

from .base import FetchResult, http_get, finalize

SID = "sge"

URL = "https://www.sge.com.cn/graph/quotations"


def fetch(keep_raw: bool = False):
    r = http_get(SID, URL, referer="https://www.sge.com.cn/", parse="json",
                 keep_raw=keep_raw)
    payload = r.payload if isinstance(r.payload, dict) else {}
    times = payload.get("times") or []
    pairs = {k: v for k, v in payload.items() if isinstance(v, list)}
    n_rows = len(times)
    n_fields = len(pairs) + 1 if pairs else 0
    note = f"分时报价 {n_rows} 点，键 {list(pairs)[:6]}" if n_rows else "未取到 times"
    return finalize(r, payload={k: (v[-2:] if isinstance(v, list) else v) for k, v in pairs.items()},
                    n_fields=n_fields, n_rows=n_rows, note=note)
