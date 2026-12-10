# -*- coding: utf-8 -*-
"""上期能源（可选）—— 原油期货行情（SC）"""
from __future__ import annotations

from .base import FetchResult, http_get, finalize

SID = "ine"

import datetime

TPL = "https://www.ine.cn/data/tradedata/future/dailydata/kx{d}.dat"


def _dates(n=6):
    d = datetime.date.today()
    return [(d - datetime.timedelta(days=i)).strftime("%Y%m%d") for i in range(n)]


def fetch(keep_raw: bool = False):
    last = None
    for ds in _dates():
        r = http_get(SID, TPL.format(d=ds), referer="https://www.ine.cn/",
                     parse="json", keep_raw=keep_raw, attempts=1)
        last = r
        rows = []
        try:
            rows = r.payload["o_curinstrument"]
        except Exception:
            rows = []
        if rows:
            return finalize(r, payload=rows[:2], n_fields=len(rows[0]), n_rows=len(rows),
                            note=f"日行情 {ds}，合约 {len(rows)} 个")
    return finalize(last or FetchResult(sid=SID, status="error"),
                    note="近 6 日 kx{YYYYMMDD}.dat 均无数据")
