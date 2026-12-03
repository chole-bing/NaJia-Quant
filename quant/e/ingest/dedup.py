# -*- coding: utf-8 -*-
"""三通道去重（P-E §三）：同一天同一笔只留一条，优先级 paper > csv > ocr。

规则（缺一条即错）：
  1. 每条记录**必须带 `source_channel`**，缺失直接 ValueError（不许默认值）。
  2. 同一 `(account, trade_date, symbol, side)` 下判定「同一笔」：
       tier A：数量相对差 ≤ 1%（同一笔，允许价格不同——paper 是模拟价、csv 是真实价）
       tier B：数量差 >1% 但金额相对差 ≤ 2%（部分成交 / 价格口径差，按同一笔处理，标 note）
  3. 保留优先级最高的那条，其余标记 `dedup_status='shadowed'` 并保留在库（审计可查）。
  4. **OCR 永远不能盖掉 paper / csv**：优先级顺序在代码里排序，不靠调用方自觉。
  5. 跨账户不参与去重（sim 与 live 各算各的）。
"""
from __future__ import annotations

from collections import Counter
import re

from e.config import ALL_CHANNELS, CFG

PRIORITY = {"paper": 0, "csv_export": 1, "ocr_screenshot": 2, "manual_external": 3}
QTY_REL_TOL = 0.01     # tier A：数量相对差
AMOUNT_REL_TOL = 0.02  # tier B：金额相对差


def normalize_symbol(sym: str) -> str:
    """统一代码口径：6 位裸代码按首位补 sh/sz/bj；已带前缀的取小写。

    券商交割单常给「510500」，paper 给「sh510500」——不统一就永远去不掉重。
    """
    s = (sym or "").strip().lower()
    m = re.fullmatch(r"(sh|sz|bj)?(\d{6})", s)
    if not m:
        return s
    mk, code = m.group(1), m.group(2)
    if mk:
        return f"{mk}{code}"
    if code[0] in "56":
        return "sh" + code
    if code[0] in "013":
        return "sz" + code
    if code[0] in "48":
        return "bj" + code
    return code


class ChannelError(ValueError):
    pass


def _validate(records: list[dict]) -> None:
    for i, r in enumerate(records):
        ch = r.get("source_channel")
        if not ch:
            raise ChannelError(f"第 {i} 条记录缺 source_channel（P-E §2.2：不许默认值）")
        if ch not in ALL_CHANNELS:
            raise ChannelError(f"第 {i} 条记录 source_channel 非法：{ch!r}")
        if r.get("account") not in CFG.ACCOUNTS:
            raise ChannelError(f"第 {i} 条记录 account 非法：{r.get('account')!r}")
        for k in ("trade_date", "symbol", "side"):
            if not r.get(k):
                raise ChannelError(f"第 {i} 条记录缺字段 {k}")
        r["symbol"] = normalize_symbol(r["symbol"])
        if r["side"] not in ("buy", "sell"):
            raise ChannelError(f"第 {i} 条记录 side 非法：{r['side']!r}")
        if float(r.get("qty", 0)) <= 0 or float(r.get("price", 0)) <= 0:
            raise ChannelError(f"第 {i} 条记录 qty/price 必须为正：{r.get('qty')},{r.get('price')}")


def _rel(a: float, b: float) -> float:
    m = max(abs(a), abs(b), 1e-9)
    return abs(a - b) / m


def _match(keep: dict, cand: dict) -> str | None:
    """返回匹配等级 'A' / 'B' / None。"""
    if keep["side"] != cand["side"] or keep["trade_date"] != cand["trade_date"]:
        return None
    if keep["symbol"] != cand["symbol"]:
        return None
    if _rel(float(keep["qty"]), float(cand["qty"])) <= QTY_REL_TOL:
        return "A"
    amt_k = float(keep["qty"]) * float(keep["price"])
    amt_c = float(cand["qty"]) * float(cand["price"])
    if _rel(amt_k, amt_c) <= AMOUNT_REL_TOL:
        return "B"
    return None


def dedup(records: list[dict], account: str | None = None) -> tuple[list[dict], dict]:
    """输入三通道原始记录，输出去重结果。

    返回 (all_records, report)：
      all_records —— 全部记录，带 dedup_status('kept'|'shadowed') / shadowed_by / dedup_group
      report      —— {'input': {channel: n}, 'kept': n, 'shadowed': n, 'kept_by_channel': {...}}
    """
    _validate(records)
    if account:
        records = [r for r in records if r["account"] == account]
    order = sorted(
        range(len(records)),
        key=lambda i: (PRIORITY[records[i]["source_channel"]], records[i]["trade_date"],
                       records[i]["symbol"], records[i]["side"], -float(records[i]["qty"]), i))
    kept: list[tuple[int, dict, str]] = []   # (原始下标, 记录, dedup_group)
    out = [dict(r) for r in records]
    for idx in order:
        rec = out[idx]
        group = f"{rec['account']}|{rec['trade_date']}|{rec['symbol']}|{rec['side']}"
        hit = None
        for k_i, k_rec, k_group in kept:
            if k_rec["account"] != rec["account"]:
                continue
            lvl = _match(k_rec, rec)
            if lvl:
                hit = (k_i, k_rec, k_group, lvl)
                break
        if hit is None:
            rec["dedup_status"] = "kept"
            rec["shadowed_by"] = None
            rec["dedup_group"] = group + "|" + str(idx)
            kept.append((idx, rec, rec["dedup_group"]))
        else:
            k_i, k_rec, k_group, lvl = hit
            if PRIORITY[k_rec["source_channel"]] > PRIORITY[rec["source_channel"]]:
                raise AssertionError(
                    f"E_DEDUP_PRIORITY_BROKEN: {rec['source_channel']} 抢到了 "
                    f"{k_rec['source_channel']} 的位置")
            rec["dedup_status"] = "shadowed"
            rec["shadowed_by"] = f"{k_rec['source_channel']}:{k_rec.get('deal_no') or k_rec['trade_id']}"
            rec["dedup_group"] = k_group
            if lvl == "B":
                rec["shadow_note"] = "partial_or_price_diff"
    # 硬断言：OCR / manual 不得成为任何一组的 kept
    for _, rec, _ in kept:
        if rec["source_channel"] in CFG.OCR_CHANNELS and any(
                PRIORITY[k["source_channel"]] < PRIORITY[rec["source_channel"]]
                for _, k, _ in kept
                if k["account"] == rec["account"] and k["trade_date"] == rec["trade_date"]
                and k["symbol"] == rec["symbol"] and k["side"] == rec["side"]):
            raise AssertionError("E_OCR_OVERRODE_DRIVING_CHANNEL")
    report = {
        "input": dict(Counter(r["source_channel"] for r in out)),
        "kept": len(kept),
        "shadowed": len(out) - len(kept),
        "kept_by_channel": dict(Counter(k["source_channel"] for _, k, _ in kept)),
        "account": account,
    }
    return out, report
