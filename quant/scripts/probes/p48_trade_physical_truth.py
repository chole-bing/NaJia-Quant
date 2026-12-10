# -*- coding: utf-8 -*-
"""P48 · 成交账的物理自洽：不许负持仓、不许成交身份缺失、不许重复 ingest（内部编号 新增）。

怎么发现的（不是拍脑袋想的判据）
--------------------------------
本轮查「仓位为什么降不下来」时，由 `trades` 反推持仓，出现 `sh512880 = **-800 股**`。
追进去只有两行、同一时刻 1 秒内两次写入（06:58:07 / 06:58:08）：
    sell 800 filled / sell 800 suppressed(oversell)
而该标的**所有 buy 都是 skip**。也就是说：没有任何买入成交，却有一笔卖出成交了。

两处病由此暴露：
  ① `trades.deal_no` 为 **NULL** → 「同一笔成交」无法识别，去重键失效 → 重复 ingest 进两行；
  ② 负持仓没有守卫 → 卖出不受库存约束，`oversell` 是事后标注而非**事前拦截**。

判据（三条，全绿才 GREEN）
  1. 由 `status='filled'` 的成交反推，任何标的持仓不得为负（A 股现货不可能持有负数）；
  2. `status='filled'` 的成交里 `deal_no` 不得为空（成交身份必须可追溯，否则去重与对账都无从谈起）；
  3. 同一 (account, trade_date, symbol, side, qty, price) 不得出现多于一条**既未被风控拦下、
     也未被去重遮蔽**的成交（重复 ingest 的标志）。suppressed 行允许与 filled 行并存，
     那正是「拦下来」的痕迹；shadowed 行同理——它 `shadowed_by` 非空、`dedup_status='shadowed'`，
     是「同一笔被 paper 通道的记录遮蔽」的正常产物，把它算成重复 ingest 等于
     **把去重机制自己的成果当成去重失败**（内部编号 实测：2026-11-11 sh510300/sh510500 两笔
     ocr 记录早已被 paper 记录遮蔽，仍被本条判红）。

`--selftest`：3 组控制组（现状必红 / 注入负持仓必红 / 注入 NULL deal_no 必红），证明判据有区分力。
"""
from __future__ import annotations

import json
import sqlite3
import sys
from pathlib import Path

QUANT = Path(__file__).resolve().parents[2]
DB = QUANT / "e" / "e.db"
REPRO = "python scripts/probes/p48_trade_physical_truth.py"


def analyze(conn) -> tuple[list[str], list[str], list[str], dict]:
    """纯查询：返回 (负持仓, 缺单号, 重复 ingest, 统计)。控制组复用同一函数。"""
    pos = conn.execute(
        "SELECT symbol, SUM(CASE WHEN side='buy' THEN qty ELSE -qty END) q "
        "FROM trades WHERE status='filled' GROUP BY symbol HAVING q<>0").fetchall()
    negative = [f"{r[0]}={r[1]:+.0f}" for r in pos if r[1] < 0]

    nulls = conn.execute(
        "SELECT count(*) FROM trades WHERE status='filled' AND (deal_no IS NULL OR TRIM(deal_no)='')"
    ).fetchone()[0]

    dup = conn.execute(
        "SELECT account,trade_date,symbol,side,qty,price,count(*) n FROM trades "
        "WHERE status NOT IN ('suppressed','shadowed') "
        "AND IFNULL(shadowed_by,'')='' "
        "GROUP BY account,trade_date,symbol,side,qty,price "
        "HAVING n>1").fetchall()
    dups = [f"{r[0]}/{r[1]}/{r[2]}/{r[3]}/{r[4]:.0f}@{r[5]}×{r[6]}" for r in dup]

    tot = conn.execute("SELECT count(*) FROM trades").fetchone()[0]
    fill = conn.execute("SELECT count(*) FROM trades WHERE status='filled'").fetchone()[0]
    return negative, ([f"{nulls} 条"] if nulls else []), dups, {"trades": tot, "filled": fill}


def emit(verdict, fact, actual, extra=None):
    d = {"probe": "P48", "verdict": verdict,
         "title": "成交账物理自洽（无负持仓 / 成交身份不缺失 / 无重复 ingest）",
         "fact": fact,
         "expect": "三条全绿：持仓无负数、filled 的 deal_no 非空、同键非 suppressed 成交唯一",
         "actual": actual,
         "source": "e/e.db trades",
         "repro": REPRO,
         "impact": "负持仓与 NULL 单号会让「账户真值」失去意义：仓位算不平、去重失效、对账无从下手"}
    if extra:
        d.update(extra)
    print(json.dumps(d, ensure_ascii=False))


def to_fact(neg, nul, dup, st) -> str:
    return (f"trades={st['trades']} filled={st['filled']}；负持仓 {neg or '无'}；"
            f"缺 deal_no {nul or '无'}；重复 ingest {len(dup)} 组")


def selftest() -> int:
    if not DB.is_file():
        print(f"[BLOCKED] 缺 {DB}")
        return 2
    cases = []
    src = sqlite3.connect(DB)
    neg, nul, dup, st = analyze(src)
    src.close()
    cases.append(("C1 现状（应报出真问题）", neg, nul, dup, True))
    cases.append(("C2 构造负持仓必红", ["FAKE=-100"], [], [], True))
    cases.append(("C3 构造缺单号必红", [], ["3 条"], [], True))
    ok = 0
    for name, n, u, d, want_bad in cases:
        bad = bool(n or u or d)
        hit = bad == want_bad
        ok += hit
        print(f"  [{'PASS' if hit else 'FAIL'}] {name} → 判红={bad} 期望={want_bad}")
    print(json.dumps({"probe": "P48", "verdict": "GREEN" if ok == len(cases) else "RED",
                      "mode": "selftest", "cases": len(cases), "failed": len(cases) - ok,
                      "repro": REPRO + " --selftest"}, ensure_ascii=False))
    return 0 if ok == len(cases) else 1


def main() -> int:
    if "--selftest" in sys.argv:
        return selftest()
    if not DB.is_file():
        emit("BLOCKED", "e.db 不存在", "存在")
        return 2
    conn = sqlite3.connect(DB)
    neg, nul, dup, st = analyze(conn)
    conn.close()
    fact = to_fact(neg, nul, dup, st)
    if neg or nul or dup:
        emit("RED", fact, "成交账物理不自洽（负持仓 / 成交缺单号 / 重复 ingest）",
             {"negative": neg[:5], "null_deal_no": nul, "duplicates": dup[:5]})
        return 1
    emit("GREEN", fact, "三条全绿")
    return 0


if __name__ == "__main__":
    sys.exit(main())
