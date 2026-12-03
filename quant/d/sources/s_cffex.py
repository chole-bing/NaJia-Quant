# -*- coding: utf-8 -*-
"""中金所（可选）—— 股指期货日行情 / 持仓（IF/IC/IH）

日行情 CSV：http://www.cffex.com.cn/fzjy/mrhq/{YYYYMM}/{DD}/{YYYYMMDD}_1.csv（GBK）
表头：合约代码,今开盘,最高价,最低价,成交量,成交金额,持仓量,持仓变化,今收盘,今结算,前结算,涨跌1,涨跌2,Delta
旧路径 /sj/hqsj/rt/index.xml 已重定向到首页，不要再用。
"""
from __future__ import annotations

import csv
import datetime
import io

from .base import FetchResult, http_get, finalize

SID = "cffex"

TPL = "http://www.cffex.com.cn/fzjy/mrhq/{ym}/{dd}/{ymd}_1.csv"
HEADER = ["合约代码", "今开盘", "最高价"]


def _dates(n: int = 4):
    d = datetime.date.today()
    return [(d - datetime.timedelta(days=i)).strftime("%Y%m%d") for i in range(n)]


def fetch(keep_raw: bool = False):
    last = None
    for ymd in _dates():
        url = TPL.format(ym=ymd[:6], dd=ymd[6:], ymd=ymd)
        r = http_get(SID, url, referer="http://www.cffex.com.cn/", parse="text",
                     encoding="gbk", attempts=1, keep_raw=keep_raw)
        last = r
        if r.status != 200 or not r.payload:
            continue
        rows = list(csv.reader(io.StringIO(r.payload)))
        if len(rows) < 2 or [c.strip() for c in rows[0][:3]] != HEADER:
            continue
        data = [x for x in rows[1:] if x and x[0].strip()
                and x[0].strip() not in ("小计", "合计", "总计")]
        if not data:
            continue
        fut = [x for x in data if not ("-C-" in x[0] or "-P-" in x[0])]
        note = (f"日行情 CSV {ymd}：{len(data)} 个合约（其中期货 {len(fut)}、"
                f"期权 {len(data) - len(fut)}）")
        return finalize(r, payload=data[:3], n_fields=len(rows[0]), n_rows=len(data), note=note)
    return finalize(last or FetchResult(sid=SID, status="error"),
                    note="近 4 个自然日均无中金所日行情 CSV（非交易日或尚未发布）")
