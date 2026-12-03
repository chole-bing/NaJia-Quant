# -*- coding: utf-8 -*-
"""iwencai（需 Key）（可选）—— 自然语言选股结果（需 API Key）"""
from __future__ import annotations

from .base import FetchResult, finalize

SID = "iwencai"

def fetch(keep_raw: bool = False):
    return finalize(FetchResult(sid=SID, status="cred", elapsed=0.0),
                    note="需 API Key / 登录态；按红线不索要凭据、不伪造结果")
