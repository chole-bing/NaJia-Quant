# -*- coding: utf-8 -*-
"""上证 e 互动（可选）—— 投资者问答 / 互动数"""
from __future__ import annotations

import re

from .base import FetchResult, http_get, finalize

SID = "sseinfo"

HOME = "https://sns.sseinfo.com/"
FEED = "https://sns.sseinfo.com/ajax/feeds.do?type=11&pageSize=5&page=1"


def fetch(keep_raw: bool = False):
    """首页只给公司入口链接（user.do?uid=...），问答正文走 ajax（当前 500）。

    诚实判定：解析出公司代码清单 = 降级；问答正文拿不到就不算可用。
    """
    rh = http_get(SID, HOME, parse="html", keep_raw=keep_raw)
    html = rh.payload or ""
    codes = sorted(set(re.findall(r"user\.do\?uid=(\d+)", html)))
    rf = http_get(SID, FEED, referer="https://sns.sseinfo.com/", parse="json",
                  keep_raw=keep_raw)
    out = FetchResult(sid=SID, status=rh.status, elapsed=rh.elapsed + rf.elapsed,
                      raw_bytes=rh.raw_bytes + rf.raw_bytes)
    note = (f"首页可解析公司入口 {len(codes)} 个；问答正文接口 ajax/feeds.do "
            f"status={rf.status}（500）→ 问答数据取不到")
    return finalize(out, payload={"company_uids": codes[:20]},
                    note=note, degraded=True)
