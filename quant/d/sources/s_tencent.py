# -*- coding: utf-8 -*-
"""腾讯财经（必选）—— 实时价 / ETF 行情 / 指数成交额 / K 线

单位铁律（审计 2026-11-16 实测 + 本适配器复核）：
  - `qt.gtimg.cn` 第 37 位 = 成交额，单位**万元** → `amount_yuan = ×1e4`
  - 第 6 位 = 成交量，单位**手**；但**指数**与盘后包同为「手」，不能再 ×100
  - **科创板（688/689）**腾讯按**股**给量
  - 归一化只在这里做一次：下游只用 `volume_share`（股）与 `amount_yuan`（元），
    指数没有「股」概念 → `volume_share=None`，改用 `volume_raw`（手）
"""
from __future__ import annotations

from . import base
from .base import FetchResult, http_get, finalize

SID = "tencent"

# 前缀兜底（白名单之外的未知指数）：补上 sz395xxx / sh950xxx，否则会被当个股 ×100。
INDEX_PREFIX = {"sh": ("000", "880", "950", "999"), "sz": ("395", "399")}

QT = "https://qt.gtimg.cn/q=sh510300,sh000300,sz159915,sz399006"
KL = ("https://web.ifzq.gtimg.cn/appstock/app/fqkline/get?"
      "param=sh510300,day,2026-10-01,2026-11-16,640,")


def _parse_qt(txt):
    """`v_sh510300="1~沪深300ETF华泰柏瑞~...";` → [(symbol, parts), ...]。

    必须把 symbol（sh/sz + 代码）一起带出来：600000 与 sz000001 都是 000xxx，
    只留 6 位代码无法区分「指数 000300」和「个股 000001」。
    """
    rows = []
    for seg in str(txt or "").split(";"):
        seg = seg.strip()
        if not seg.startswith("v_"):
            continue
        name, _, val = seg.partition("=")
        symbol = name[2:].strip()
        parts = val.strip().strip('"').split("~")
        if len(parts) >= 40 and symbol:
            rows.append((symbol, parts))
    return rows


def _is_index(symbol: str, code: str) -> bool:
    """白名单优先（registry.index_symbols），前缀兜底。

    只靠前缀会漏 sz395xxx / sh950xxx，把指数当个股 ×100（静默错 100 倍）；
    只靠白名单又会让白名单外的新指数掉进个股分支。两者叠加才安全。
    """
    try:
        known = base.load_registry()[1].get("index_symbols") or []
    except Exception:  # noqa: BLE001 —— registry 读不到就退到前缀
        known = []
    if symbol in known:
        return True
    return code.startswith(INDEX_PREFIX.get(symbol[:2], ()))


def _norm_qt(symbol: str, parts: list[str]) -> dict:
    """把腾讯原始字段换成单位明确的记录。"""
    def f(i: int):
        try:
            return float(parts[i])
        except (ValueError, IndexError):
            return None

    vol = f(6)
    amt = f(37)
    code = parts[2]
    index = _is_index(symbol, code)
    is_star = code.startswith(("688", "689"))

    if index or is_star:
        vol_share = None if index else vol        # 指数/科创板：源值就是「股」或原值
    else:
        vol_share = None if vol is None else vol * 100   # 个股/ETF：手 → 股

    return {
        "symbol": symbol, "code": code, "name": parts[1],
        "is_index": index,
        "price": f(3), "prev_close": f(4), "open": f(5),
        "volume_hand": vol,                       # 原始字段（手；科创板为股）
        "volume_share": vol_share,                # 股（下游只用这个；指数为 None）
        "volume_raw": vol,                        # 指数用这个（单位：手）
        "volume_unit": "手" if index else "股",
        "amount_wan": amt,                        # 万元（原始字段）
        "amount_yuan": None if amt is None else round(amt * 1e4, 2),   # 元（已归一）
    }


def fetch(keep_raw: bool = False):
    rq = http_get(SID, QT, referer="https://gu.qq.com/", parse="text",
                  encoding="gbk", keep_raw=keep_raw)
    qrows = _parse_qt(rq.payload)
    rk = http_get(SID, KL, referer="https://gu.qq.com/", parse="json", keep_raw=keep_raw)
    krows = []
    try:
        krows = rk.payload["data"]["sh510300"]["day"]
    except Exception:  # noqa: BLE001
        krows = []
    n_fields = (len(qrows[0][1]) if qrows else 0) + (len(krows[0]) if krows else 0)
    n_rows = len(qrows) + len(krows)
    status = rq.status if rq.status != 200 else rk.status
    out = FetchResult(sid=SID, status=status, elapsed=rq.elapsed + rk.elapsed,
                      raw_bytes=rq.raw_bytes + rk.raw_bytes)
    note = (f"实时 {len(qrows)} 条（原始 {len(qrows[0][1]) if qrows else 0} 字段）/ "
            f"K线 {len(krows)} 根；amount_yuan=第37位×1e4，"
            f"volume_share 个股/ETF 已换算成股、指数保持手")
    return finalize(out, payload={"quote": [_norm_qt(s, p) for s, p in qrows[:4]],
                                  "kline": krows[-2:]},
                    n_fields=n_fields, n_rows=n_rows, note=note)
