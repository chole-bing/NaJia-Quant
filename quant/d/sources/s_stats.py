# -*- coding: utf-8 -*-
"""统计局（可选）—— CPI / PMI / 工业增加值 / 社融

easyquery 数据接口在本机 IP 上 403（IP 级风控，不是 UA）；
改用「最新发布」列表页 https://www.stats.gov.cn/sj/zxfb/ —— 统计局发布标题本身
带数值（如「2026年10月份居民消费价格同比上涨0.3%」），事件层可直接吃标题+链接。
"""
from __future__ import annotations

import re

from .base import http_get, finalize

SID = "stats"

LIST_URL = "https://www.stats.gov.cn/sj/zxfb/"


def fetch(keep_raw: bool = False):
    r = http_get(SID, LIST_URL, referer="https://www.stats.gov.cn/", parse="html",
                 keep_raw=keep_raw)
    html = r.payload or ""
    links = re.findall(
        r'<a[^>]+href="([^"]+\.html)"[^>]*>\s*([^<]{8,120})\s*</a>', html)
    seen, rows = set(), []
    for href, title in links:
        t = title.strip()
        if not t or t in seen or "index" in href:
            continue
        seen.add(t)
        rows.append((href, t))
    note = (f"最新发布列表 {len(rows)} 条，**只有标题+链接、没有数值**"
            f"（easyquery 接口本机 403）；只能喂事件层标题，F 因子不得依赖本源的数值")
    return finalize(r, payload=rows[:3], n_fields=2 if rows else 0, n_rows=len(rows),
                    note=note, degraded=True)
