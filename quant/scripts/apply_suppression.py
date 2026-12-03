# -*- coding: utf-8 -*-
"""把风控重放算出的「该拦没拦」落回真源库（R34-01 收口 · HR-45 D1=B）。

前因
----
`e/e.db` 的 `trades` 表原先连 `status` 列都没有：每一行流水都被当成真成交。
探针 P01 按这个前提回放 sim 账户，得出
现金 **−203,465.85 元**、`sh512880` 持仓 **−800 份**（打穿本金 10 万），
而对外 `sim.json` 报 `cash=61688`、`negative_positions={}` —— 报告说健康，账本说穿仓。

本脚本做的事（一句话）
----------------------
按「**先去重、再风控**」的秩序给每一行流水定性，写进 `trades.status`：

    dedup_status != 'kept'            → status='shadowed'   （重复来源，不是成交）
    dedup_status = 'kept' 且被风控拦   → status='suppressed' （该拦没拦的废单，仅 sim 重放）
    dedup_status = 'kept' 其余         → status='filled'     （真成交）

为什么必须先按 `kept` 过滤（2026-12-01 修正，记一笔反复）
--------------------------------------------------------
第一次落库只加了 `status`，没去重，得出「151 笔 suppressed / 67 笔 filled / 现金 61,688」。
但 11-11 的 `sh510300` 买入有 3 条来源记录（1 条 kept + 2 条 shadowed），
未去重时 kept 那条被判超行业拦掉、shadowed 那条反倒放行 —— 账本自相矛盾，
账户态算出 `sh510300 = −200`（卖空了自己没买入的份额）。
去重后重放：214 笔 kept → 放行 69 / 拦 145，现金 **61,698**、无负持仓，才自洽。
差 10 元不多，但**两边都能自圆其说就是两套口径**，这正是 R16-04 反复出现的病根。

硬规矩
------
· 默认 dry-run，不加 `--write` 一个字都不写
· 出现库里不存在的 trade_id 立刻报错退出（不许静默跳过）
· 幂等：重复跑结果必须完全一致
· `live` 账户不参与风控重放（那是真实成交），只做去重定性
· 落库前先试算「只回放 filled」的真值，仍穿仓就**拒绝写入**

用法
----
    .venv/Scripts/python.exe scripts/apply_suppression.py            # 只看，不写
    .venv/Scripts/python.exe scripts/apply_suppression.py --write     # 落库
"""
from __future__ import annotations

import argparse
import json
import sqlite3
import sys
from pathlib import Path

QUANT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(QUANT))

from scripts.replay_risk import replay  # noqa: E402

DB = QUANT / "e" / "e.db"
REPLAY_ACCOUNT = "sim"
COL_STATUS = "status"
COL_GATE = "suppress_gate"


def _columns(con: sqlite3.Connection, table: str) -> set[str]:
    return {r[1] for r in con.execute(f"PRAGMA table_info({table})")}


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="按 去重→风控 给每行流水定性并落库（默认 dry-run）")
    ap.add_argument("--account", default=REPLAY_ACCOUNT, help="跑风控重放的账户（默认 sim）")
    ap.add_argument("--write", action="store_true", help="真写库（不加则只打印）")
    a = ap.parse_args(argv)

    if not DB.is_file():
        print(f"[FAIL] 找不到 {DB}", file=sys.stderr)
        return 2

    # 1) 用同一个重放器算风控结论（判定口径只此一处，不许第二份实现）
    res = replay(a.account)
    plan = {s["trade_id"]: s["gate"] for s in res["suppressed"]}
    if len(plan) != res["suppressed_total"]:
        print(f"[FAIL] suppressed 有重复 trade_id：{res['suppressed_total']} → {len(plan)}",
              file=sys.stderr)
        return 1

    con = sqlite3.connect(str(DB))
    con.row_factory = sqlite3.Row
    try:
        cols = _columns(con, "trades")
        rows = con.execute(
            "select trade_id, account, dedup_status from trades order by account, trade_date, trade_id"
        ).fetchall()
        all_ids = {r["trade_id"] for r in rows}
        missing = sorted(set(plan) - all_ids)
        if missing:
            print(f"[FAIL] 重放算出的 suppressed 里有 {len(missing)} 个 id 库里不存在："
                  f"{missing[:5]} —— 重放与真源不同源，停止", file=sys.stderr)
            return 1

        # 2) 逐行定性
        target: dict[str, tuple[str, str | None]] = {}      # trade_id -> (status, gate)
        for r in rows:
            tid, acct, dedup = r["trade_id"], r["account"], (r["dedup_status"] or "")
            if dedup != "kept":
                target[tid] = ("shadowed", f"dedup:{dedup or 'null'}")
            elif acct == a.account and tid in plan:
                target[tid] = ("suppressed", plan[tid])
            else:
                target[tid] = ("filled", None)

        from collections import Counter
        dist = Counter((r["account"], target[r["trade_id"]][0]) for r in rows)
        print(f"账户/定性分布：{dict(dist)}")
        print(f"重放（去重后）：kept {res['trades_total']} 笔 → 放行 {res['executed']} / "
              f"拦 {res['suppressed_total']} {res['suppressed_by_gate']}；"
              f"cash={res['cash']} negative_positions={res['negative_positions']}")
        print(f"写前 status 分布：{ {r[0]: r[1] for r in con.execute(f'select {COL_STATUS}, count(*) from trades group by {COL_STATUS}')} }")

        # 3) 试算：只回放「本账户 filled」，必须 cash>=0 且无负持仓
        filled = [t for t, (st, _g) in target.items()
                  if st == "filled" and t in {r["trade_id"] for r in rows if r["account"] == a.account}]
        con2 = sqlite3.connect(str(DB))
        try:
            q = ("select trade_date, symbol, side, qty, price, amount, fee from trades "
                 "where trade_id in ({}) order by trade_date, trade_id".format(",".join("?" * len(filled))))
            cash = res["principal"]
            pos: dict[str, float] = {}
            for d, sym, side, qty, price, amt, fee in con2.execute(q, filled):
                amt = float(amt if amt is not None else float(qty) * float(price or 0))
                fee = float(fee or 0)
                if str(side).lower() == "sell":
                    cash += amt - fee
                    pos[sym] = pos.get(sym, 0.0) - float(qty)
                else:
                    cash -= amt + fee
                    pos[sym] = pos.get(sym, 0.0) + float(qty)
        finally:
            con2.close()
        neg = {k: v for k, v in pos.items() if v < -1e-9}
        print(f"落库后独立复算（仅 filled {len(filled)} 笔）：cash={round(cash, 2)} 负持仓={neg or '无'}")
        if round(cash, 2) != round(res["cash"], 2) or neg:
            print(f"[FAIL] 复算与重放不一致（{round(cash, 2)} vs {res['cash']}）或仍穿仓 —— 不许写入",
                  file=sys.stderr)
            return 1

        if not a.write:
            print("[DRY-RUN] 未写库。确认无误后加 --write")
            return 0

        # 4) 事务落库
        if COL_STATUS not in cols:
            con.execute(f"ALTER TABLE trades ADD COLUMN {COL_STATUS} TEXT")
        if COL_GATE not in cols:
            con.execute(f"ALTER TABLE trades ADD COLUMN {COL_GATE} TEXT")
        with con:
            con.executemany(
                f"update trades set {COL_STATUS}=?, {COL_GATE}=? where trade_id=?",
                [(st, g, tid) for tid, (st, g) in target.items()],
            )

        after = Counter()
        for r in con.execute(
            f"select account, {COL_STATUS} s, count(*) c from trades group by account, {COL_STATUS}"
        ):
            after[(r["account"], r["s"])] = r["c"]
        print(f"写后 账户/定性分布：{dict(after)}")

        # 5) 校验：每行的 status 必须能把 kept 数解释干净
        ok = True
        for acct in {r["account"] for r in rows}:
            kept = sum(1 for r in rows if r["account"] == acct and (r["dedup_status"] or "") == "kept")
            ok &= (after.get((acct, "filled"), 0) + after.get((acct, "suppressed"), 0)) == kept
            ok &= after.get((acct, "shadowed"), 0) == sum(
                1 for r in rows if r["account"] == acct and (r["dedup_status"] or "") != "kept")
        print(f"[{'OK' if ok else 'FAIL'}] 校验：kept = filled + suppressed；non-kept = shadowed")
        if not ok:
            return 1

        ev = QUANT / "state" / "loop" / "evidence_suppression.json"
        ev.write_text(json.dumps({
            "note": "时间戳以文件 mtime 为准，不手写（G13 教训）",
            "account": a.account,
            "basis": "HR-45 (D1=B) + scripts/replay_risk.py 重放（先去重再风控）",
            "order": "dedup_status='kept' 才参与风控重放",
            "suppressed_by_gate": res["suppressed_by_gate"],
            "replay_trades_total": res["trades_total"],
            "executed": res["executed"],
            "suppressed_total": res["suppressed_total"],
            "distribution_after": {f"{k[0]}/{k[1]}": v for k, v in after.items()},
            "recomputed_cash": round(cash, 2),
            "negative_positions": neg,
        }, ensure_ascii=False, indent=1), encoding="utf-8")
        print(f"证据：{ev}")
        return 0
    finally:
        con.close()


if __name__ == "__main__":
    raise SystemExit(main())
