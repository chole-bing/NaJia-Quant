# -*- coding: utf-8 -*-
"""人民银行（可选）—— 公开市场操作 / 货币政策"""
from __future__ import annotations

from .base import FetchResult, http_get, finalize

SID = "pbc"

import re

URL = "http://www.pbc.gov.cn/zhengcehuobisi/125207/125213/125431/125475/index.html"


def fetch(keep_raw: bool = False):
    r = http_get(SID, URL, parse="html", keep_raw=keep_raw)
    html = r.payload or ""
    rows = re.findall(r'<a[^>]+href="([^"]+\.html)"[^>]*>\s*([^<]{8,80})\s*</a>', html)
    seen, out_rows = set(), []
    for href, title in rows:
        t = title.strip()
        if t in seen:
            continue
        seen.add(t)
        out_rows.append((href, t))
    return finalize(r, payload=out_rows[:3], n_fields=2 if out_rows else 0,
                    n_rows=len(out_rows),
                    note=f"公开市场操作公告页解析出 {len(out_rows)} 条标题", degraded=True)
