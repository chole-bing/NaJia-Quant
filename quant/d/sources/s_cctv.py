# -*- coding: utf-8 -*-
"""央视网（建议）—— 政策 / 新闻事件"""
from __future__ import annotations

from .base import FetchResult, http_get, finalize

SID = "cctv"

import re

URL = "https://news.cctv.com/"


def fetch(keep_raw: bool = False):
    r = http_get(SID, URL, parse="html", keep_raw=keep_raw)
    html = r.payload or ""
    links = re.findall(
        r'<a[^>]+href="(https?://news\.cctv\.com/\d{4}/\d{2}/\d{2}/[^"]+)"[^>]*>\s*([^<]{6,80})\s*</a>',
        html)
    seen, rows = set(), []
    for url, title in links:
        if url in seen:
            continue
        seen.add(url)
        rows.append((url, title.strip()))
    out = r
    return finalize(out, payload=rows[:3], n_fields=2 if rows else 0, n_rows=len(rows),
                    note=f"首页 HTML 解析出新闻链接 {len(rows)} 条（无公开列表 JSON）",
                    degraded=bool(rows))
