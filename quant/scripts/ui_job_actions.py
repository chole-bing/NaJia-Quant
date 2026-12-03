# -*- coding: utf-8 -*-
"""看板作业里没有现成 CLI 的三个真实动作（M4 新增）。

为什么单独一个脚本：`a/stop` 之外的 12 个动作都能直接调用既有模块
（`d.pipeline` / `b.batch` / `c.build`），只有下面三件事本项目还没有入口。
它们都是**真实副作用**（写文件 / 读库算持仓 / 生成 CSV），不是假成功：

    c-mode    把 C 屏问答模式落盘到 c/work/ui_mode.json（含历史 jsonl）
    c-answer  把问答答案落盘到 c/work/ui_answers.json（含历史 jsonl）
    liquidate 读 e/e.db 的 kept 成交算持仓 → 生成 d/out/orders_<YYYYMMDD>_liquidate.csv

**红线**：liquidate 只产出指令清单，提示人工在券商客户端执行，不代替下单、
不写 trades、不改任何金额参数，也不打印「已清仓」。
"""
from __future__ import annotations

import argparse
import csv
import json
import sqlite3
import sys
from collections import defaultdict
from datetime import date, datetime
from pathlib import Path

QUANT = Path(__file__).resolve().parents[1]


def _now() -> str:
    return datetime.now().isoformat(timespec="seconds")


def _append_jsonl(p: Path, obj: dict) -> None:
    p.parent.mkdir(parents=True, exist_ok=True)
    with p.open("a", encoding="utf-8") as f:
        f.write(json.dumps(obj, ensure_ascii=False) + "\n")


def cmd_c_mode(a: argparse.Namespace) -> int:
    out = QUANT / "c" / "work" / "ui_mode.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    doc = {"mode": a.mode, "operator": a.operator, "updated_at": _now(),
           "source": "ui/api/job/c/mode"}
    out.write_text(json.dumps(doc, ensure_ascii=False, indent=2), encoding="utf-8")
    _append_jsonl(QUANT / "c" / "work" / "ui_mode_history.jsonl", doc)
    print(f"mode={a.mode} operator={a.operator}")
    print(f"written: {out.relative_to(QUANT)}")
    return 0


def cmd_c_answer(a: argparse.Namespace) -> int:
    try:
        answers = json.loads(a.answers or "{}")
    except json.JSONDecodeError as exc:
        print(f"!! answers 不是合法 JSON：{exc}")
        return 2
    if not isinstance(answers, dict):
        print("!! answers 必须是 JSON 对象")
        return 2
    out = QUANT / "c" / "work" / "ui_answers.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    cur: dict = {}
    if out.is_file():
        try:
            cur = json.loads(out.read_text(encoding="utf-8")) or {}
        except Exception:                                       # noqa: BLE001
            cur = {}
    merged = dict(cur.get("answers") or {}) if isinstance(cur, dict) else {}
    merged.update(answers)
    doc = {"answers": merged, "operator": a.operator, "updated_at": _now(),
           "source": "ui/api/job/c/answer"}
    out.write_text(json.dumps(doc, ensure_ascii=False, indent=2), encoding="utf-8")
    _append_jsonl(QUANT / "c" / "work" / "ui_answers_history.jsonl",
                  {"operator": a.operator, "at": doc["updated_at"], "keys": sorted(answers)})
    print(f"答案 {len(answers)} 项已并入（累计 {len(merged)} 项）")
    print(f"written: {out.relative_to(QUANT)}")
    return 0


def _positions(db: Path, as_of: str) -> list[dict]:
    conn = sqlite3.connect(str(db))
    try:
        rows = conn.execute(
            "select symbol, symbol_name, side, qty, price, trade_date from trades "
            "where dedup_status='kept' and trade_date<=? order by trade_date, trade_id",
            (as_of,)).fetchall()
    finally:
        conn.close()
    net: dict[str, dict] = {}
    for symbol, name, side, qty, price, tdate in rows:
        try:
            q = float(qty or 0)
            px = float(price or 0)
        except (TypeError, ValueError):
            continue
        rec = net.setdefault(symbol, {"symbol": symbol, "name": name or "",
                                      "qty": 0.0, "last_price": 0.0})
        if str(side).lower() in ("buy", "b", "买", "买入"):
            rec["qty"] += q
        else:
            rec["qty"] -= q
        if px > 0:
            rec["last_price"] = px
            rec["name"] = name or rec["name"]
    return [r for r in net.values() if r["qty"] > 0]


def cmd_liquidate(a: argparse.Namespace) -> int:
    db = QUANT / "e" / "e.db"
    if not db.is_file():
        print(f"!! e/e.db 不存在：{db}")
        return 2
    pos = _positions(db, a.date)
    out_dir = QUANT / "d" / "out"
    out_dir.mkdir(parents=True, exist_ok=True)
    stamp = a.date.replace("-", "")
    out = out_dir / f"orders_{stamp}_liquidate.csv"
    cols = ["symbol", "name", "side", "price", "qty", "amount", "emitted", "reason", "source"]
    rows = []
    for p in pos:
        px = float(p["last_price"] or 0)
        qty = int(p["qty"])
        if px <= 0 or qty <= 0:
            continue
        rows.append({
            "symbol": p["symbol"], "name": p["name"], "side": "sell",
            "price": f"{px:.4f}", "qty": qty, "amount": f"{qty * px:.2f}",
            "emitted": "1", "reason": "", "source": f"liquidate/{a.operator}",
        })
    with out.open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=cols)
        w.writeheader()
        w.writerows(rows)
    print(f"as_of={a.date}  持仓标的 {len(rows)} 只")
    print(f"written: {out.relative_to(QUANT)}")
    print("请人工在券商客户端按此清单执行清仓；本地系统不下单、不写成交。")
    if not rows:
        print("（当前无持仓：清单只有表头）")
    return 0


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="scripts/ui_job_actions.py")
    sub = ap.add_subparsers(dest="cmd", required=True)

    p = sub.add_parser("c-mode")
    p.add_argument("--mode", required=True, choices=("guided", "freeform"))
    p.add_argument("--operator", default="ui")
    p.set_defaults(fn=cmd_c_mode)

    p = sub.add_parser("c-answer")
    p.add_argument("--answers", default="{}")
    p.add_argument("--operator", default="ui")
    p.set_defaults(fn=cmd_c_answer)

    p = sub.add_parser("liquidate")
    p.add_argument("--date", default=date.today().isoformat())
    p.add_argument("--operator", default="ui")
    p.set_defaults(fn=cmd_liquidate)

    a = ap.parse_args(argv)
    return int(a.fn(a) or 0)


if __name__ == "__main__":
    sys.exit(main())
