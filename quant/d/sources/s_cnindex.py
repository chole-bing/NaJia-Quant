# -*- coding: utf-8 -*-
"""国证指数（必选）—— 深市指数成分（官网 download-history，xlsx）

端点：https://www.cnindex.com.cn/sample-detail/download-history?indexcode=399006
返回 xlsx（PK 头），列：日期 / 样本代码 / 样本简称 / 所属行业 / 总市值(亿元) / 权重（%）。

**口径**：这是"最近公布的月末快照"，不是历史时点成分。历史成分必须靠
`d/cnindex_archive` 逐月落盘累积，回测按 as_of 取 ≤ 当日快照，取不到标 unknown。
"""
from __future__ import annotations

import io
import warnings

from .base import FetchResult, http_get, finalize

SID = "cnindex"

URL = "https://www.cnindex.com.cn/sample-detail/download-history"
CORE = ("399006", "399001", "399005")   # 创业板指 / 深证成指 / 中小板指


def _read_excel(content: bytes):
    import pandas as pd
    with warnings.catch_warnings():       # openpyxl 对国证文件会报 no default style，不影响解析
        warnings.simplefilter("ignore")
        return pd.read_excel(io.BytesIO(content), engine="openpyxl")


def snapshot(code: str, keep_raw: bool = False):
    """取单个指数的成分快照 → (DataFrame | None, FetchResult)。

    供 `d/cnindex_archive/archive.py` 复用；探测路径也走这里，保证只有一份解析逻辑。
    """
    r = http_get(SID, f"{URL}?indexcode={code}",
                 referer="https://www.cnindex.com.cn/", parse="bytes",
                 timeout=40, attempts=1, keep_raw=keep_raw)
    if r.status != 200 or not r.payload or r.payload[:2] != b"PK":
        return None, r
    try:
        df = _read_excel(r.payload)
    except Exception:  # noqa: BLE001
        return None, r
    if not len(df) or "样本代码" not in [str(c) for c in df.columns]:
        return None, r
    return df, r


def fetch(keep_raw: bool = False):
    rs: list[FetchResult] = []
    frames: list[tuple[str, "object", str]] = []
    for code in CORE:
        df, r = snapshot(code, keep_raw)
        rs.append(r)
        if df is not None:
            as_of = str(df["日期"].iloc[0])[:10] if "日期" in df.columns else "?"
            frames.append((code, df, as_of))

    if not frames:
        last = rs[-1] if rs else FetchResult(sid=SID, status="error")
        return finalize(last, note="国证 download-history 未返回可解析的成分 xlsx")

    n_fields = len(frames[0][1].columns)
    total = sum(len(df) for _, df, _ in frames)       # 三个指数的成分总行数，不是单表行数
    parts = " + ".join(f"{c} {len(df)} 行" for c, df, _ in frames)
    dates = sorted({d for _, _, d in frames})
    note = (f"国证成分：{parts}（合计 {total} 行）；快照日期 {','.join(dates)}"
            f"（月末文件、非历史时点成分）")
    out = FetchResult(sid=SID, status=200,
                      elapsed=sum(x.elapsed for x in rs),
                      raw_bytes=sum(x.raw_bytes for x in rs))
    payload = {c: df.head(3).to_dict("records") for c, df, _ in frames}
    return finalize(out, payload=payload, n_fields=n_fields, n_rows=total,
                    total_rows=total, note=note)
