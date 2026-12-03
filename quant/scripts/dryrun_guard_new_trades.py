# -*- coding: utf-8 -*-
"""R23-02 / 整改 2a：`_guard_new_trades` 爆炸半径 **dry-run**（只读，不写库、不改库）。

背景：`e/run_daily.py` 在 `store.upsert_trades` 之前调用 `_guard_new_trades(recs)`，
DR22-01-B 原实现「缺一笔 order_id 即整批不落库」，从没用真实成交验过。本脚本用
`e/e.db` 的 `trades` 表做离库推演，回答两个问题：

  1. **按当前 guard（since=NEW_TRADE_ORDER_ID_SINCE=2026-11-26）**：这批真实成交会被拦几笔？
  2. **若把 since 提前到建库起（等价于未来每一笔新成交都过这道门）**：爆炸半径多大？
     按 `source_channel` / `trade_date` 分组打印，用来决定哪些通道必须降级为告警。

控制组（必须绿）：构造一批**全部带 order_id** 的记录 → `scan_order_id` 必须
`missing_hard=0 && missing_soft=0`，证明 guard 不会误杀。

用法（quant/ 下）：
  .venv\\Scripts\\python.exe scripts/dryrun_guard_new_trades.py
  .venv\\Scripts\\python.exe scripts/dryrun_guard_new_trades.py --db e/e.db --json
"""
from __future__ import annotations

import argparse
import json
import sqlite3
import sys
from collections import defaultdict
from pathlib import Path

QUANT = Path(__file__).resolve().parents[1]
if str(QUANT) not in sys.path:
    sys.path.insert(0, str(QUANT))

from e import order_contract as OC  # noqa: E402

COLS = ("trade_date", "source_channel", "symbol", "side", "deal_no")


def load_trades(db: str) -> list[dict]:
    conn = sqlite3.connect(f"file:{db}?mode=ro", uri=True)
    try:
        has_col = any(r[1] == "order_id_source"
                      for r in conn.execute("pragma table_info(trades)"))
        cols = COLS + (("order_id_source",) if has_col else ())
        rows = conn.execute(
            f"SELECT {','.join(cols)} FROM trades ORDER BY trade_date, source_channel").fetchall()
        out = []
        for r in rows:
            if not r[0]:
                continue
            d = dict(zip(cols, r))
            d["__has_order_id_source_col"] = has_col
            out.append(d)
        return out
    finally:
        conn.close()


def summarize(recs: list[dict], rep: dict) -> dict:
    """按通道 / 日期统计被拦笔数（用扫描结果重放，不依赖库）。"""
    hard_by_ch: dict[str, int] = defaultdict(int)
    soft_by_ch: dict[str, int] = defaultdict(int)
    hard_by_date: dict[str, int] = defaultdict(int)
    for x in rep["missing_hard"]:
        hard_by_ch[x["channel"]] += 1
        hard_by_date[x["record"].split("/", 1)[0]] += 1
    for x in rep["missing_soft"]:
        soft_by_ch[x["channel"]] += 1
    total_by_ch: dict[str, int] = defaultdict(int)
    for r in recs:
        total_by_ch[r["source_channel"]] += 1
    return {
        "checked": rep["checked"],
        "missing_hard": len(rep["missing_hard"]),
        "missing_soft": len(rep["missing_soft"]),
        "total_rows": len(recs),
        "by_channel": {ch: {"rows": total_by_ch[ch],
                            "hard_blocked": hard_by_ch.get(ch, 0),
                            "soft_warned": soft_by_ch.get(ch, 0)}
                       for ch in sorted(total_by_ch)},
        "hard_blocked_by_date": dict(sorted(hard_by_date.items())),
    }


def control_group(n: int = 5) -> dict:
    """控制组：全带 order_id 的批次必须全放行（证明 guard 不误杀）。"""
    recs = [{"trade_date": "2026-11-26", "source_channel": ch,
             "symbol": f"sh5100{i:02d}", "side": "buy", "deal_no": f"D{i}",
             "order_id": f"O20261126-{i + 1:04d}"}
            for i, ch in enumerate(["paper", "csv_export", "ocr_screenshot"] * n)]
    rep = OC.scan_order_id(recs)
    ok = rep["missing_hard"] == [] and rep["missing_soft"] == [] and rep["checked"] == len(recs)
    return {"expected_checked": len(recs), "checked": rep["checked"],
            "missing_hard": len(rep["missing_hard"]),
            "missing_soft": len(rep["missing_soft"]), "ok": ok}


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="dry-run：新成交缺 order_id 的爆炸半径（只读）")
    ap.add_argument("--db", default=str(QUANT / "e" / "e.db"))
    ap.add_argument("--json", action="store_true", help="只输出 JSON")
    a = ap.parse_args(argv)

    recs = load_trades(a.db)
    by_src: dict[str, int] = defaultdict(int)
    for r in recs:
        by_src[r.get("order_id_source") or "<null>"] += 1
    # trades 表当前无 order_id 列 → 全部按「缺」处理（这正是最坏情况的上界）
    for r in recs:
        r["order_id"] = ""
        r["account"] = ""
    out_by_src = dict(by_src)

    cur = OC.scan_order_id(recs)                       # 按当前 policy（since=2026-11-26）
    cf = OC.scan_order_id(list(map(dict, recs)), since="1900-01-01")  # 反事实：全历史都过门
    ctl = control_group()

    out = {
        "db": a.db,
        "policy": {"since": OC.NEW_TRADE_ORDER_ID_SINCE,
                   "hard_channels": list(OC.HARD_ORDER_ID_CHANNELS),
                   "soft_channels": list(OC.SOFT_ORDER_ID_CHANNELS),
                   "soft_deadline": OC.ORDER_ID_SOFT_DEADLINE},
        "trades_table_has_order_id_column": bool(
            recs and recs[0].get("__has_order_id_source_col")),
        "trades_by_order_id_source": {},
        "current_policy": summarize(recs, cur),
        "counterfactual_since_1900": summarize(recs, cf),
        "trades_by_order_id_source": out_by_src,
        "control_group_all_with_order_id": ctl,
    }
    if a.json:
        print(json.dumps(out, ensure_ascii=False, indent=2))
    else:
        print(f"DB: {a.db}  行数={len(recs)}")
        print(f"policy: since={OC.NEW_TRADE_ORDER_ID_SINCE} hard={OC.HARD_ORDER_ID_CHANNELS} "
              f"soft={OC.SOFT_ORDER_ID_CHANNELS} deadline={OC.ORDER_ID_SOFT_DEADLINE}")
        print("\n[当前 policy] " + json.dumps(out["current_policy"], ensure_ascii=False))
        print("\n[反事实 since=1900-01-01] " + json.dumps(
            out["counterfactual_since_1900"], ensure_ascii=False))
        print("\n[控制组：全带 order_id → 必须全放行] " + json.dumps(ctl, ensure_ascii=False))
    return 0 if ctl["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
