# -*- coding: utf-8 -*-
"""深交所（必选）—— 交易日历 / ETF 列表与份额（深市）"""
from __future__ import annotations

from .base import FetchResult, http_get, finalize

SID = "szse"

CAL = "https://www.szse.cn/api/report/exchange/onepersistenthour/monthList?month=2026-11"
ETF = ("https://www.szse.cn/api/report/ShowReport/data?"
       "SHOWTYPE=JSON&CATALOGID=1945&TABKEY=tab1&PAGENO=1")


def calendar(year: int, month: int) -> list[tuple[str, bool]]:
    """深交所整月日历 → [(YYYY-MM-DD, 是否交易日)]。

    逐月取，不要用「试下载 404」猜交易日：非交易日每天白打一次请求
    （250 个交易日里约 1/3 是周末，白打 120 次）。
    """
    url = ("https://www.szse.cn/api/report/exchange/onepersistenthour/monthList"
           f"?month={year}-{month:02d}")
    r = http_get(SID, url, referer="https://www.szse.cn/", parse="json")
    data = r.payload.get("data") if isinstance(r.payload, dict) else None
    if not isinstance(data, list):
        return []
    out = []
    for row in data:
        d = str(row.get("jyrq") or "")[:10]
        if d:
            out.append((d, str(row.get("jybz")) == "1"))
    return out


def fetch(keep_raw: bool = False):
    rc = http_get(SID, CAL, referer="https://www.szse.cn/", parse="json", keep_raw=keep_raw)
    cal = []
    try:
        cal = rc.payload["data"]
    except Exception:
        cal = []
    re_ = http_get(SID, ETF, referer="https://www.szse.cn/", parse="json", keep_raw=keep_raw)
    etf = []
    try:
        etf = re_.payload[0]["data"]
    except Exception:
        etf = []
    n_fields = max((len(cal[0]) if cal else 0), (len(etf[0]) if etf else 0))
    n_rows = len(cal) + len(etf)
    out = FetchResult(sid=SID, status=rc.status if rc.status != 200 else re_.status,
                      elapsed=rc.elapsed + re_.elapsed, raw_bytes=rc.raw_bytes + re_.raw_bytes)
    note = f"交易日历 {len(cal)} 条 / ETF 列表 {len(etf)} 条"
    return finalize(out, payload={"calendar": cal[:3], "etf": etf[:2]},
                    n_fields=n_fields, n_rows=n_rows, note=note)
