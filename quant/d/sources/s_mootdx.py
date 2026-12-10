# -*- coding: utf-8 -*-
"""mootdx（可选）—— 通达信日线 / 分钟线（pip 包连行情服务器）"""
from __future__ import annotations

from .base import FetchResult, finalize

SID = "mootdx"

def fetch(keep_raw: bool = False):
    try:
        import mootdx  # noqa: F401
        return finalize(FetchResult(sid=SID, status="module", elapsed=0.0),
                        payload={"mootdx": getattr(mootdx, "__version__", "installed")},
                        note="已安装 mootdx，行情服务器连通需在接入时单独验证")
    except ImportError:
        return finalize(FetchResult(sid=SID, status="module", elapsed=0.0),
                        note="mootdx 未安装（ModuleNotFoundError）→ 需 pip install mootdx")
