# -*- coding: utf-8 -*-
"""中债（可选）—— 国债收益率曲线（10Y）/ 信用利差"""
from __future__ import annotations

import re

from .base import http_get, finalize, parse_html_rows

SID = "chinabond"

URL = "https://yield.chinabond.com.cn/cbweb-mn/yield_main"


def _is_yield_row(cells: list[str]) -> bool:
    """真数据行：除表头外，至少一格是数字（收益率/待偿期）。"""
    if not cells:
        return False
    head = "".join(cells)
    if "曲线名称" in head or "收益率(%)" in head:
        return False
    return any(re.fullmatch(r"-?\d+(\.\d+)?", c.replace(",", "").strip())
               for c in cells if c.strip())


def fetch(keep_raw: bool = False):
    r = http_get(SID, URL, referer="https://www.chinabond.com.cn/", parse="html",
                 keep_raw=keep_raw)
    html = r.payload or ""
    rows, ncols = parse_html_rows(html, min_cols=2)
    data_rows = [c for c in rows if _is_yield_row(c)]

    if data_rows:
        return finalize(r, payload=data_rows[:3], n_fields=ncols, n_rows=len(data_rows),
                        note=f"收益率曲线表解析 {len(data_rows)} 行 × {ncols} 列")

    return finalize(
        r,
        payload=rows[:2],
        note=("页面可达且表头在（颜色/曲线名称/待偿期/收益率），但数据行由 JS "
              "动态渲染、服务端为空壳 → 取不到收益率数值，需换接口或浏览器内取数"),
        degraded=True,
    )
