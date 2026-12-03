# -*- coding: utf-8 -*-
"""财联社（建议）—— 电报快讯 / 政策事件

v1 接口要求 sign：sign = md5(sha1(按 key 字典序拼的 query 串))，纯本地算，零 key。
"""
from __future__ import annotations

import hashlib

from .base import http_get, finalize

SID = "cls"

PARAMS = {"appName": "CailianpressWeb", "os": "web", "sv": "7.7.5",
          "last_time": "", "refresh_type": "1", "rn": "20"}


def _signed_url() -> str:
    qs = "&".join(f"{k}={PARAMS[k]}" for k in sorted(PARAMS))
    sign = hashlib.md5(hashlib.sha1(qs.encode()).hexdigest().encode()).hexdigest()
    return f"https://www.cls.cn/v1/roll/get_roll_list?{qs}&sign={sign}"


def fetch(keep_raw: bool = False):
    r = http_get(SID, _signed_url(), referer="https://www.cls.cn/", parse="json",
                 keep_raw=keep_raw)
    items = []
    errno = None
    if isinstance(r.payload, dict):
        errno = r.payload.get("errno")
        items = ((r.payload.get("data") or {}).get("roll_data") or [])
    note = (f"本地签名 v1/roll 可用，errno={errno}，电报 {len(items)} 条"
            if items else f"本地签名后仍无电报列表（errno={errno}）")
    return finalize(r, payload=items[:3],
                    n_fields=(len(items[0]) if items else 0), n_rows=len(items), note=note)
