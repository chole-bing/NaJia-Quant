# -*- coding: utf-8 -*-
"""上期所（可选）—— 商品期货日行情（铜/铝/螺纹等）"""
from __future__ import annotations

from .base import FetchResult, http_get, finalize

SID = "shfe"

import datetime

TPL = "https://www.shfe.com.cn/data/tradedata/future/dailydata/kx{d}.dat"


def _dates(n=6):
    d = datetime.date.today()
    return [(d - datetime.timedelta(days=i)).strftime("%Y%m%d") for i in range(n)]


def fetch(keep_raw: bool = False):
    last = None
    for ds in _dates():
        r = http_get(SID, TPL.format(d=ds), referer="https://www.shfe.com.cn/",
                     parse="json", keep_raw=keep_raw, attempts=1)
        last = r
        rows = []
        try:
            rows = r.payload["o_curinstrument"]
        except Exception:
            rows = []
        if rows:
            return finalize(r, payload=rows[:2], n_fields=len(rows[0]), n_rows=len(rows),
                            note=f"日行情 {ds}，合约 {len(rows)} 个（data/tradedata/future/dailydata）")
    return finalize(last or FetchResult(sid=SID, status="error"),
                    note="近 6 日 kx{YYYYMMDD}.dat 均无数据（旧路径 data/dailydata/kx/ 已 404）")
