# -*- coding: utf-8 -*-
"""通达信盘后包（必选）—— 全市场日线交叉校验

三条取数路径，按可用性排序：
  1. 通达信官网每日盘后包（HTTP zip，约 2.7MB，沪深北全市场，含成交额）← 主路径
  2. 本地 vipdoc 的 .day（若装了客户端并下载过盘后数据）
  3. pytdx（TCP 行情服务器，需另行配置）
"""
from __future__ import annotations

import datetime
import glob
import io
import os
import struct
import zipfile

from . import base
from .base import FetchResult, finalize, http_get

SID = "tdx"

PKG_URL = "https://www.tdx.com.cn/products/data/data/g4day/{ymd}.zip"
LOCAL_VIPDOC = [
    r"E:\tongdaxinglianghuaban\vipdoc",
    r"C:\new_tdx\vipdoc", r"D:\new_tdx\vipdoc", r"E:\new_tdx\vipdoc",
    r"C:\zd_zsone\vipdoc", r"E:\通达信\vipdoc",
]
BJ_FIRST = "20220506"   # 盘后包从这天起带北交所文件
MIN_PRICED = {"sh": 10000, "sz": 3000, "bj": 50}


def _dates(n: int = 4):
    d = datetime.date.today()
    return [(d - datetime.timedelta(days=i)).strftime("%Y%m%d") for i in range(n)]


def _parse_package(content: bytes, ymd: str):
    """通达信每日增量包：每市场一对 .cod(150B/条) + .md1(512B/块)。

    偏移口径（与本地 .day 不同）：prev_close 在块内 +4，OHLC 在 +12..+44，
    volume 在 +56（u64），amount 在 +72（double）。
    """
    z = zipfile.ZipFile(io.BytesIO(content))
    names = set(z.namelist())
    rows, counts = [], {}
    for market in ("sh", "sz", "bj"):
        cod_name, md1_name = f"{market}{ymd[2:]}.cod", f"{market}{ymd[2:]}.md1"
        if cod_name not in names or md1_name not in names:
            if market == "bj" and ymd < BJ_FIRST:
                counts[market] = 0
                continue
            counts[market] = 0
            continue
        cod, md1 = z.read(cod_name), z.read(md1_name)
        n0 = len(rows)
        for off in range(0, len(cod), 150):
            rec = cod[off:off + 150]
            code = rec[0:6].rstrip(b"\x00 ").decode("ascii", "replace")
            if len(code) != 6 or not code.isdigit():
                continue
            seq = struct.unpack("<H", rec[32:34])[0]
            block = md1[seq * 512:(seq + 1) * 512]
            if len(block) != 512:
                continue
            prev_close = struct.unpack("<d", block[4:12])[0]
            open_, high, low, close = struct.unpack("<4d", block[12:44])
            if close <= 0:          # 880/881 等自编板块当日无价，整块为 0
                continue
            volume = struct.unpack("<Q", block[56:64])[0]
            amount = struct.unpack("<d", block[72:80])[0]
            name = rec[40:72].split(b"\x00")[0].decode("gbk", "replace").strip()
            rows.append({"market": market, "code": code, "name": name,
                         "prev_close": round(prev_close, 4), "open": round(open_, 4),
                         "high": round(high, 4), "low": round(low, 4),
                         "close": round(close, 4), "volume": volume,
                         "amount": round(amount, 2)})
        counts[market] = len(rows) - n0
    return rows, counts


def parse_package(content: bytes, ymd: str):
    """公开别名：回溯脚本按历史包复用同一解析器，避免第二套偏移量。

    实测 2022 / 2025 / 2026 三个年份的包都能直接解析（偏移量四年未变）。
    """
    return _parse_package(content, ymd)


def fetch_day(ymd: str):
    """取某个交易日的全市场快照 → DataFrame（build_pool 所需的最小列集）。

    ymd 形如 '20261116'。非交易日 / 包未发布 → **抛异常，不许静默回退**：
    回退到最近一日会把 11-13 冒充 11-16，比报错危险得多（任务单 §三 第 3 条）。

    ⚠ `adj_factor = 1.0` 是**本日占位值，不是真复权因子**：盘后包不带复权信息。
       当日 pct_chg 用它没问题（只用 close/preclose，同口径），
       但任何**跨日复权收益都不能用这一行**。
    """
    import pandas as pd

    r = http_get(SID, PKG_URL.format(ymd=ymd), parse="bytes", timeout=90, attempts=1)
    if r.status != 200 or not r.payload or r.payload[:2] != b"PK":
        raise RuntimeError(f"盘后包 {ymd} 不可用：status={r.status}")
    rows, _ = _parse_package(r.payload, ymd)
    if not rows:
        raise RuntimeError(f"盘后包 {ymd} 解析出 0 行")

    df = pd.DataFrame(rows)
    df["date"] = pd.to_datetime(ymd)
    df["code"] = df["market"] + df["code"]            # sh510300，与 etf_list.code 同构
    df["preclose"] = df["prev_close"]
    df["pct_chg"] = (df["close"] / df["preclose"] - 1).where(df["preclose"] > 0)
    df["adj_factor"] = 1.0                            # 占位，见 docstring
    return df[["date", "code", "close", "preclose", "amount", "pct_chg", "adj_factor"]]


def _etf_coverage(rows):
    """用工作根的 etf_list 核对包对 ETF 池的覆盖——D 只交易 ETF，这个数比总行数更有意义。"""
    p = base.ROOT / "data" / "etf_list.parquet"
    if not p.exists() or not rows:
        return 0, 0
    try:
        import pandas as pd
        df = pd.read_parquet(p)
        have = {(r["market"], r["code"]) for r in rows}
        ex = {"SH": "sh", "SZ": "sz", "BJ": "bj"}
        hit = sum(1 for _, r in df.iterrows()
                  if (ex.get(r["exchange"]), str(r["code"])[2:]) in have)
        return hit, len(df)
    except Exception:  # noqa: BLE001 —— 覆盖统计失败不影响取数
        return 0, 0


def _local():
    for p in LOCAL_VIPDOC:
        if os.path.isdir(p):
            return p
    return None


def fetch(keep_raw: bool = False):
    last = None
    for ymd in _dates():
        r = http_get(SID, PKG_URL.format(ymd=ymd), parse="bytes", timeout=90,
                     attempts=1, keep_raw=keep_raw)
        last = r
        if r.status != 200 or not r.payload or r.payload[:2] != b"PK":
            continue
        rows, counts = _parse_package(r.payload, ymd)
        if not rows:
            continue
        hit, n_etf = _etf_coverage(rows)
        note = (f"官网盘后包 {ymd}：{len(rows)} 条有价证券"
                f"（sh {counts.get('sh', 0)} / sz {counts.get('sz', 0)} / bj {counts.get('bj', 0)}）"
                f"；ETF 池覆盖 {hit}/{n_etf}")
        return finalize(r, payload={"date": ymd, "counts": counts, "etf_hit": [hit, n_etf]},
                        n_fields=len(rows[0]), n_rows=len(rows), note=note,
                        total_rows=len(rows))

    p = _local()
    if p:
        files = (glob.glob(os.path.join(p, "sh", "lday", "*.day"))
                 + glob.glob(os.path.join(p, "sz", "lday", "*.day"))
                 + glob.glob(os.path.join(p, "bj", "lday", "*.day")))
        return finalize(FetchResult(sid=SID, status="offline"),
                        payload={"vipdoc": p, "n_files": len(files)},
                        n_fields=1 if files else 0, n_rows=len(files),
                        note=f"官网包不可用，回退本地 vipdoc={p}（{len(files)} 个 .day，"
                             f"只会给文件数，不含 OHLC）",
                        degraded=True)
    return finalize(last or FetchResult(sid=SID, status="error"),
                    note="官网盘后包未发布且本地无 vipdoc；pytdx 未配置 → 不得伪造日线")
