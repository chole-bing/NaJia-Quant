# -*- coding: utf-8 -*-
"""R24-07 验收：`order_id_source` 真正落进 trades 表（整改 2 收口 / M5 开闸前置）。

上一轮判 partial 的唯一缺口是「落库这一跳」没人验：guard 把标记写在内存 dict，
`store.upsert_trades` 只挑 TRADE_COLS，列不存在 → 标了也查不到。
本脚本用 **e/e.db 的临时副本** 做四段验证，**不写真库、不跑日更**：

  ① 幂等迁移：连跑两次 ensure_trades_schema，列集合与行数必须一致
  ② 正控制组：paper 通道全带 order_id → 全放行，落库 order_id_source='contract'
  ③ 负控制组：csv_export 缺 order_id → 不抛，落库 order_id_source='unavailable'，
     且 guard_new_trades.json 的 warnings > 0
  ④ 硬失败控制组：paper 缺 order_id → 抛 TraceContractError，且一笔都没落库

用法（quant/ 下）：
  .venv\\Scripts\\python.exe scripts/verify_R24-07_order_id_source.py
  .venv\\Scripts\\python.exe scripts/verify_R24-07_order_id_source.py --src e/e.db --json
退出码 0 = 四段全过。
"""
from __future__ import annotations

import argparse
import json
import os
import shutil
import sqlite3
import sys
import tempfile
from pathlib import Path

QUANT = Path(__file__).resolve().parents[1]
if str(QUANT) not in sys.path:
    sys.path.insert(0, str(QUANT))

from e import order_contract as OC  # noqa: E402
from e import run_daily as RD  # noqa: E402
from e import store  # noqa: E402

D = "2026-11-26"          # >= NEW_TRADE_ORDER_ID_SINCE，才进 guard 的扫描范围


def _rec(ch: str, i: int, *, order_id: str = "", date: str = D) -> dict:
    return {
        "trade_id": f"R24-07-{ch}-{i:03d}",
        "account": "sim", "source_channel": ch, "trade_date": date,
        "symbol": f"sh51030{i % 10}", "symbol_name": "测试ETF", "side": "buy",
        "qty": 100.0 * (i + 1), "price": 3.5 + i * 0.01, "fee": 5.0,
        "strategy_id": "STG-R2407", "factor_ids": "", "deal_no": f"R2407-{ch}-{i}",
        "valuation_source": "R24-07", "order_id": order_id,
    }


def _count(conn: sqlite3.Connection, where: str = "1=1", params: tuple = ()) -> int:
    return conn.execute(f"SELECT count(*) FROM trades WHERE {where}", params).fetchone()[0]


def _by_source(conn: sqlite3.Connection) -> dict:
    rows = conn.execute(
        "SELECT order_id_source, count(*) n FROM trades GROUP BY order_id_source").fetchall()
    return {r[0]: r[1] for r in rows}


def run(src_db: Path, work: Path) -> dict:
    work.mkdir(parents=True, exist_ok=True)
    db_copy = work / "e_copy.db"
    shutil.copyfile(src_db, db_copy)

    out: dict = {"source_db": str(src_db), "temp_copy": str(db_copy)}

    # ---------------- ① 幂等迁移（先用裸连接量「改之前」，再连续跑两次）
    raw = sqlite3.connect(str(db_copy))
    raw.row_factory = sqlite3.Row
    cols0 = store._trade_cols(raw)
    n0 = _count(raw)
    mig1 = store.ensure_trades_schema(raw)
    cols1 = store._trade_cols(raw)
    n1 = _count(raw)
    mig2 = store.ensure_trades_schema(raw)
    cols2 = store._trade_cols(raw)
    n2 = _count(raw)
    legacy = _by_source(raw)
    raw.commit()
    raw.close()
    out["migrate"] = {
        "cols_before": cols0, "has_column_before": "order_id_source" in cols0,
        "n_cols_before": len(cols0), "rows_before": n0,
        "run1": {"added": mig1["added"], "backfilled": mig1["backfilled"]},
        "run2": {"added": mig2["added"], "backfilled": mig2["backfilled"]},
        "n_cols_after": len(cols1), "rows_after": n2,
        "by_source_after_backfill": legacy,
        "idempotent": (mig2["added"] == [] and mig2["backfilled"] == 0
                       and n0 == n2 and cols1 == cols2),
    }
    out["migrate"]["ok"] = (out["migrate"]["idempotent"]
                            and "order_id_source" in cols1)
    conn = store.connect(db_copy)

    # ---------------- ② 正控制组：paper 全带 order_id
    pos = [_rec("paper", i, order_id=f"O20261126-{i + 1:04d}") for i in range(5)]
    rep_pos = OC.guard_new_trades(pos)
    out_dir = work / "out"
    out_dir.mkdir(parents=True, exist_ok=True)
    RD._guard_new_trades(conn, pos, out_dir=out_dir, date=D, account="sim")
    store.upsert_trades(conn, pos)
    pos_rows = conn.execute(
        "SELECT count(*) FROM trades WHERE trade_id LIKE 'R24-07-paper-0%' "
        "AND order_id_source='contract'").fetchone()[0]
    out["positive"] = {
        "guard": {"checked": rep_pos["checked"], "missing_hard": len(rep_pos["missing_hard"]),
                  "missing_soft": len(rep_pos["missing_soft"]), "warnings": rep_pos["warnings"]},
        "in_memory_marks": [r.get("order_id_source") for r in pos],
        "db_rows_contract": pos_rows, "expected": len(pos),
        "ok": (rep_pos["missing_hard"] == [] and rep_pos["missing_soft"] == []
               and pos_rows == len(pos)),
    }

    # ---------------- ③ 负控制组：csv_export 缺 order_id
    neg = [_rec("csv_export", i) for i in range(4)]
    rep_neg = OC.guard_new_trades(neg)
    RD._guard_new_trades(conn, neg, out_dir=out_dir, date=D, account="sim")
    store.upsert_trades(conn, neg)
    guard_json = json.loads((out_dir / "guard_new_trades.json").read_text(encoding="utf-8"))
    unavail = _count(conn, "order_id_source='unavailable'")
    out["negative"] = {
        "guard": {"checked": rep_neg["checked"], "missing_hard": len(rep_neg["missing_hard"]),
                  "missing_soft": len(rep_neg["missing_soft"]), "warnings": rep_neg["warnings"]},
        "guard_json_warnings": guard_json["warnings"],
        "guard_json_marked": len(guard_json["marked"]),
        "db_rows_unavailable": unavail,
        "ok": (rep_neg["missing_hard"] == [] and guard_json["warnings"] > 0
               and unavail > 0 and len(neg) == unavail),
    }

    # ---------------- ④ 硬失败控制组：paper 缺 order_id
    hard = [_rec("paper", 90), _rec("paper", 91)]
    before = _count(conn)
    exc_txt, err = "", ""
    try:
        OC.guard_new_trades(hard)
    except OC.TraceContractError as e:
        exc_txt = type(e).__name__
        err = str(e)[:160]
    # 生产路径：guard 抛错 → upsert 不会被调用（run_daily.py:341-342 的顺序）
    after = _count(conn)
    out["hard_fail"] = {
        "raised": exc_txt, "msg": err,
        "rows_before": before, "rows_after": after,
        "ok": exc_txt == "TraceContractError" and before == after,
    }

    out["by_source_final"] = _by_source(conn)
    out["all_ok"] = all(out[k]["ok"] for k in ("migrate", "positive", "negative", "hard_fail"))
    conn.close()
    return out


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="R24-07：order_id_source 落库验收（只读真库，写临时副本）")
    ap.add_argument("--src", default=str(QUANT / "e" / "e.db"))
    ap.add_argument("--work", default="")
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args(argv)
    base = Path(a.work) if a.work else Path(tempfile.mkdtemp(
        prefix="r24_07_", dir=os.environ.get("TEMP") or tempfile.gettempdir()))
    out = run(Path(a.src), base)
    if a.json:
        print(json.dumps(out, ensure_ascii=False, indent=2))
    else:
        m = out["migrate"]
        print(f"① 迁移：改前列存在={m['has_column_before']}（{m['n_cols_before']} 列）"
              f" 行数 {m['rows_before']}→{m['rows_after']} run1={m['run1']} "
              f"run2={m['run2']} 幂等={m['idempotent']}")
        print(f"   回填后分布={m['by_source_after_backfill']}")
        p = out["positive"]
        print(f"② 正控制组：guard={p['guard']} 落库 contract={p['db_rows_contract']}/"
              f"{p['expected']} ok={p['ok']}")
        n = out["negative"]
        print(f"③ 负控制组：guard={n['guard']} json.warnings={n['guard_json_warnings']} "
              f"落库 unavailable={n['db_rows_unavailable']} ok={n['ok']}")
        h = out["hard_fail"]
        print(f"④ 硬失败：raised={h['raised']} 行数 {h['rows_before']}→{h['rows_after']} "
              f"ok={h['ok']}")
        print(f"   msg={h['msg']}")
        print(f"最终分布={out['by_source_final']}")
        print(f"ALL_OK={out['all_ok']}  work={base}")
    return 0 if out["all_ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
