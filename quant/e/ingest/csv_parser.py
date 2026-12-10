# -*- coding: utf-8 -*-
"""券商 / PTrade 交割单 CSV 解析：列名映射 + 校验（去重交给 dedup.py）。

设计原则：
  * **列名靠别名表映射，不写死任何一家券商的表头**（raw 列名全部保留在 `raw` 字段）。
  * 编码先试 utf-8-sig，再试 gbk（券商导出 GBK 极常见）；BOM / 全角空格 / 千分位都清掉。
  * 合计行、空代码行、非成交业务（撤单 / 申购）一律剔除，并在 `skipped` 里说明原因。
  * 解析出来的每条记录都带 `source_channel='csv_export'`（P-E §2.2 要求一路带到指令表）。
"""
from __future__ import annotations

import csv
import io
import re
from pathlib import Path

from e.ingest.dedup import normalize_symbol

ALIASES = {
    "trade_date": ("成交日期", "发生日期", "日期", "date", "trade_date", "交收日期"),
    "symbol": ("证券代码", "代码", "股票代码", "symbol", "code", "基金代码"),
    "symbol_name": ("证券名称", "名称", "股票名称", "name", "基金名称"),
    "side_raw": ("买卖标志", "操作", "业务名称", "买卖方向", "方向", "side", "业务类型"),
    "qty": ("成交数量", "数量", "发生数量", "qty", "volume", "成交股数"),
    "price": ("成交价格", "价格", "成交均价", "price"),
    "amount": ("成交金额", "金额", "发生金额", "amount", "turnover"),
    "fee": ("手续费", "佣金", "费用", "fee", "交易费用", "总费用"),
    "deal_no": ("成交编号", "合同编号", "委托编号", "deal_no", "成交序号"),
    "strategy_id": ("策略", "策略编号", "strategy_id", "strategy", "策略号"),
}

BUY_WORDS = ("买入", "证券买入", "买", "B", "BUY", "b")
SELL_WORDS = ("卖出", "证券卖出", "卖", "S", "SELL", "s")
SKIP_WORDS = ("撤单", "申购", "赎回", "红利", "派息", "利息归本", "银行转", "指定交易", "查询")

NUM_CLEAN = re.compile(r"[,\s，¥￥元]")


def _read_text(path: Path) -> str:
    raw = path.read_bytes()
    for enc in ("utf-8-sig", "utf-8", "gbk", "gb18030"):
        try:
            return raw.decode(enc)
        except UnicodeDecodeError:
            continue
    return raw.decode("utf-8", errors="replace")


def _norm_header(h: str) -> str:
    return h.replace("\ufeff", "").strip().strip('"').strip()


def _pick(header: list[str], field: str) -> str | None:
    """按别名表找列；先精确匹配，再 contains 匹配（取最短命中，避免 成交金额 抢 成交数量）。"""
    low = {h.lower(): h for h in header}
    for a in ALIASES[field]:
        if a.lower() in low:
            return low[a.lower()]
    cands = []
    for a in ALIASES[field]:
        for h in header:
            if a.lower() in h.lower():
                cands.append(h)
    return sorted(cands, key=len)[0] if cands else None


def _num(s: str | None) -> float:
    if s is None:
        return 0.0
    t = NUM_CLEAN.sub("", str(s)).replace("+", "")
    if t in ("", "-", "--"):
        return 0.0
    try:
        return float(t)
    except ValueError:
        return 0.0


def _side(word: str) -> str | None:
    w = (word or "").strip().strip('"')
    for s in SKIP_WORDS:
        if s in w:
            return None
    if any(b in w for b in BUY_WORDS):
        return "buy"
    if any(s in w for s in SELL_WORDS):
        return "sell"
    return None


def load(path: str | Path, account: str, strategy_map: dict | None = None,
         default_strategy: str = "UNASSIGNED") -> tuple[list[dict], list[dict]]:
    """解析交割单。返回 (records, skipped)。

    strategy_map: {deal_no 或 symbol: strategy_id}，用于把券商成交挂回策略。
    """
    p = Path(path)
    if not p.exists():
        raise FileNotFoundError(f"交割单不存在：{p}")
    text = _read_text(p)
    rows = list(csv.reader(io.StringIO(text)))
    if not rows:
        return [], [{"reason": "空文件"}]
    header = [_norm_header(h) for h in rows[0]]
    cols = {f: _pick(header, f) for f in ALIASES}
    need = ("trade_date", "symbol", "side_raw", "qty", "price")
    missing = [f for f in need if not cols[f]]
    if missing:
        raise ValueError(f"交割单缺必要列 {missing}；实际表头={header}")

    idx = {f: header.index(c) for f, c in cols.items() if c}
    records, skipped = [], []
    for i, row in enumerate(rows[1:], start=2):
        if not row or all(not c.strip() for c in row):
            continue
        cell = {f: (row[j].strip() if j < len(row) else "") for f, j in idx.items()}
        if any(k in "".join(row) for k in ("合计", "汇总", "小计")):
            skipped.append({"line": i, "reason": "合计行", "raw": "".join(row)})
            continue
        side = _side(cell.get("side_raw", ""))
        if side is None:
            skipped.append({"line": i, "reason": f"非成交业务：{cell.get('side_raw')}",
                            "raw": "".join(row)})
            continue
        if not cell.get("symbol"):
            skipped.append({"line": i, "reason": "空证券代码"})
            continue
        qty = _num(cell.get("qty"))
        price = _num(cell.get("price"))
        amount = _num(cell.get("amount")) or qty * price
        if qty <= 0 or price <= 0:
            skipped.append({"line": i, "reason": f"数量/价格非正 qty={qty} price={price}"})
            continue
        date_raw = cell.get("trade_date", "").replace("/", "-").replace(".", "-")
        if re.fullmatch(r"\d{8}", date_raw):
            date_raw = f"{date_raw[:4]}-{date_raw[4:6]}-{date_raw[6:]}"
        deal_no = cell.get("deal_no", "")
        strat = cell.get("strategy_id", "") or None
        if not strat and strategy_map:
            strat = strategy_map.get(deal_no) or strategy_map.get(cell["symbol"])
        records.append({
            "account": account,
            "source_channel": "csv_export",
            "trade_date": date_raw,
            "symbol": normalize_symbol(cell["symbol"]),
            "symbol_name": cell.get("symbol_name", ""),
            "side": side,
            "qty": qty,
            "price": price,
            "amount": amount,
            "fee": _num(cell.get("fee")),
            "strategy_id": strat or default_strategy,
            "deal_no": deal_no or None,
            "raw": cell,
        })
    return records, skipped
