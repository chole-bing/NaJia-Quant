# -*- coding: utf-8 -*-
"""北交所（可选）—— 北交所行情 / 清单

官网首页是 JS 反爬挑战页（HMY_JC cookie）；行情接口要先用「行情页」建匿名会话，
再 POST nqhq_en.do（返回 JSONP）。直接 GET 接口会 404。
"""
from __future__ import annotations

import json
import re

from .base import FetchResult, http_get, http_request, finalize

SID = "bse"

PAGE = "https://www.bse.cn/nq/quotation.html"
API = "https://www.bse.cn/nqhqController/nqhq_en.do"
FORM = {"page": "0", "type_en": '["B"]', "sortfield": "hqzqdm",
        "sorttype": "asc", "xxfcbj_en": "[2]", "zqdm": ""}


def _jsonp(text: str):
    text = (text or "").strip()
    m = re.fullmatch(r"[A-Za-z_$][\w$]*\((.*)\);?", text, re.S)
    body = m.group(1) if m else text
    return json.loads(body)


def fetch(keep_raw: bool = False):
    # 1) 先建匿名会话（不跟随重定向，避免 302 回自己）
    rh = http_get(SID, PAGE, referer="https://www.bse.cn/", parse="html", attempts=1,
                  keep_raw=keep_raw, allow_redirects=False)
    # 2) 再打行情接口（同样不跟随重定向）
    r = http_request(SID, API, method="POST", data=FORM,
                     headers={"Accept": "application/json, text/javascript, */*; q=0.01"},
                     referer=PAGE, parse="text", attempts=1, keep_raw=keep_raw,
                     allow_redirects=False)
    rows = []
    total = None
    if r.status == 200:
        try:
            data = _jsonp(r.payload)
            if isinstance(data, list) and data and isinstance(data[0].get("content"), list):
                total = data[0].get("totalElements")
                rows = data[0]["content"]
        except Exception:  # noqa: BLE001
            rows = []
    out = FetchResult(sid=SID, status=r.status, elapsed=rh.elapsed + r.elapsed,
                      raw_bytes=rh.raw_bytes + r.raw_bytes)
    if rows:
        note = (f"北交所行情第 1 页 {len(rows)} 条（全板 totalElements={total}，"
                f"正式取数要翻页）")
        return finalize(out, payload=rows[:2], n_fields=len(rows[0]), n_rows=len(rows),
                        note=note, total_rows=int(total or 0))
    note = (f"行情页 status={rh.status}、行情接口 status={r.status}；"
            f"未拿到 content 列表（反爬会话未建立或接口改版）")
    return finalize(out, payload=(r.payload or "")[:160], note=note)
