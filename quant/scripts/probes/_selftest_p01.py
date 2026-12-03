# -*- coding: utf-8 -*-
"""P01 的控制组：证明它改完以后**仍然有区分力**（不是被改松成永远绿）。

为什么必须有这个
----------------
这个项目已经被「假绿」骗过多次：G17 首版把 list 当 set，空清单直接绕过跑出绿；
P06 有一轮把三天记录补成 9 条就转绿，实际 `ok=6/9`。所以任何一条探针放宽
（P01 从「回放 218 笔」改成「回放 status=filled 的 67 笔」就是放宽），
都必须同时证明「该红的时候它还红」。

三个场景（在 e.db 的**副本**上做，不碰生产库）
--------------------------------------------
  ① 原样副本                → 期望 exit 0（GREEN）
  ② 把 151 笔改回 filled    → 期望 exit 1（RED：真穿仓还得红）
  ③ 删掉 status 列          → 期望 exit 2（BLOCKED：分不清真单废单不许出数）

三个都对 → exit 0；任一不对 → exit 1 并点名。
"""
from __future__ import annotations

import os
import shutil
import sqlite3
import subprocess
import sys
import tempfile
from pathlib import Path

QUANT = Path(__file__).resolve().parents[2]
PROBE = QUANT / "scripts" / "probes" / "p01_account_truth.py"
SRC_DB = QUANT / "e" / "e.db"
PY = str(QUANT / ".venv" / "Scripts" / "python.exe")


def _run(db: Path) -> tuple[int, str]:
    env = dict(os.environ)
    env["NAJIA_E_DB"] = str(db)
    r = subprocess.run([PY, str(PROBE)], capture_output=True, text=True,
                       encoding="utf-8", errors="replace", env=env)
    return r.returncode, (r.stdout or "") + (r.stderr or "")


def main() -> int:
    if not SRC_DB.is_file():
        print(f"[BLOCKED] 找不到 {SRC_DB}")
        return 2

    tmp = Path(tempfile.mkdtemp(prefix="p01_ctl_"))
    cases: list[tuple[str, Path, int]] = []
    try:
        # ① 原样
        a = tmp / "as_is.db"
        shutil.copy2(SRC_DB, a)
        cases.append(("原样副本（已落库）", a, 0))

        # ② 把 suppressed 全改回 filled = 回到修复前的世界
        b = tmp / "all_filled.db"
        shutil.copy2(SRC_DB, b)
        con = sqlite3.connect(str(b))
        with con:
            con.execute("update trades set status='filled' where account='sim'")
        con.close()
        cases.append(("全量改回 filled（穿仓应重现）", b, 1))

        # ③ 删列 = 老库，分不清真单废单
        c = tmp / "no_status.db"
        shutil.copy2(SRC_DB, c)
        con = sqlite3.connect(str(c))
        try:
            with con:
                con.execute("alter table trades drop column status")
        except sqlite3.OperationalError as e:
            print(f"[SKIP] 本机 sqlite 不支持 DROP COLUMN（{e}），改用重建表")
            with con:
                con.execute("create table trades_new as select trade_id, account, source_channel, "
                            "trade_date, symbol, symbol_name, side, qty, price, amount, fee, "
                            "strategy_id, factor_ids, deal_no, raw_hash, dedup_group, dedup_status, "
                            "shadowed_by, valuation_source, created_at, order_id_source from trades")
                con.execute("drop table trades")
                con.execute("alter table trades_new rename to trades")
        con.close()
        cases.append(("删掉 status 列（老库）", c, 2))

        bad = 0
        for name, db, want in cases:
            code, out = _run(db)
            ok = code == want
            verdict = "PASS" if ok else "FAIL"
            print(f"[{verdict}] {name}: exit={code} 期望 {want}")
            if not ok:
                bad += 1
                print("  ---- 探针输出 ----")
                print("  " + "\n  ".join(out.strip().splitlines()[:14]))

        print(f"\n控制组结果：{len(cases) - bad}/{len(cases)} 通过")
        if bad:
            print("[FAIL] P01 区分力不足 —— 改完后仍必须「该红就红、缺列就 BLOCKED」")
        return 0 if bad == 0 else 1
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    raise SystemExit(main())
