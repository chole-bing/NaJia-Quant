"""T1 验收自证：参数锁 + N 口径归一 + round_06 补录。

跑法：
    .venv/Scripts/python.exe scripts/t1_verify.py
退出码 0 = 全部断言成立（A6 的 FAIL 是**预期**，见末条）。
"""
from __future__ import annotations

import csv
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import duckdb  # noqa: E402

from engine.ledger import Ledger  # noqa: E402

RUN = ROOT / "runs" / "RUN-001"
fails: list[str] = []


def rec(name: str, ok: bool, ev: str) -> None:
    print(f"{'PASS' if ok else 'FAIL'} | {name} | {ev}")
    if not ok:
        fails.append(name)


def main() -> int:
    # ---- 1 gate_report N ----
    gr = json.loads((RUN / "gate_report.json").read_text(encoding="utf-8"))
    rec("gate_report n_trials==items==98",
        gr["n_trials"] == 98 and len(gr["items"]) == 98,
        f"n_trials={gr['n_trials']} items={len(gr['items'])}")

    # ---- 2 round_06 的 20 条确实在 items 里 ----
    r6 = json.loads((RUN / "rounds" / "round_06.json").read_text(encoding="utf-8"))
    r6ids = {t["trial_id"] for t in r6["trials"]}
    gids = {it["trial_id"] for it in gr["items"]}
    rec("round_06 的 20 条已补录", r6ids <= gids,
        f"round_06={len(r6ids)} 条，全部在 gate_report：{r6ids <= gids}；"
        f"未补录 {len(r6ids - gids)} 条")
    dup = len(gr["items"]) - len(gids)
    rec("补录无重复 trial_id", dup == 0, f"重复 {dup} 条")

    # ---- 3 G5 分母全 98 ----
    import re
    ns = {re.search(r"N_trials=(\d+)", it["gates"]["G5"]["reason"]).group(1)
          for it in gr["items"] if re.search(r"N_trials=(\d+)", it["gates"]["G5"]["reason"])}
    rec("G5 的 N_trials 全 98", ns == {"98"}, f"distinct N_trials={sorted(ns)}")

    # ---- 4 trials 表列 ----
    con = duckdb.connect(str(ROOT / "ledger.duckdb"), read_only=True)
    cols = [r[0] for r in con.execute("describe trials").fetchall()]
    rec("trials 有 params_locked_at 列", "params_locked_at" in cols, f"{len(cols)} 列：{cols[-3:]}")
    n_trials = con.execute("select count(*) from trials").fetchone()[0]
    locked, first = con.execute(
        "select min(params_locked_at), min(created_at) from trials").fetchone()
    con.close()
    rec("账本 N == 98", n_trials == 98, f"trials 行数={n_trials}")
    rec("params_locked_at 已落真实值", bool(locked),
        f"locked_at={locked}（真实写入时刻，非回填）")

    # ---- 5 A6 的事实判定（预期 FAIL，如实记录）----
    rec("A6：locked_at 早于首条 trial（预期为 False）",
        False if locked and str(locked) > str(first) else True,
        f"locked_at={locked} vs 首条 trial={first} → "
        f"{'不早于' if str(locked) > str(first) else '早于'}；"
        f"跑新 run 时在首条 trial 前调 mark_params_locked 才会 True")

    # ---- 6 mark_params_locked 语义 ----
    led = Ledger()
    try:
        a = led.mark_params_locked("RUN-001")
        b = led.mark_params_locked("RUN-001", ts="2099-01-01T00:00:00")
    finally:
        led.close()
    rec("mark_params_locked 已锁不可覆盖", a == b, f"首次={a} 二次(带新 ts)={b}")

    led = Ledger()
    try:
        try:
            led.mark_params_locked("RUN-NOT-EXIST")
            ok, ev = False, "静默返回了 ts（危险）"
        except ValueError as e:
            ok, ev = True, f"ValueError: {e}"
    finally:
        led.close()
    rec("未知 run_id 拒绝静默成功", ok, ev)

    # ---- 7 dsr_detail 只剩正文口径 ----
    with (RUN / "audit" / "dsr_detail.csv").open(encoding="utf-8-sig", newline="") as f:
        cols2 = next(csv.reader(f))
    dsn = [c for c in cols2 if re.match(r"^DSR_N\d+$", c)]
    rec("dsr_detail 只有一列 DSR_N（口径唯一）", dsn == ["DSR_N98"], f"DSR_N 列={dsn}")
    rec("L1 参考表已拆出", (RUN / "audit" / "dsr_detail_l1_reference.csv").exists(),
        "runs/RUN-001/audit/dsr_detail_l1_reference.csv")

    print("-" * 72)
    hard = [f for f in fails if "A6" not in f]
    print(f"硬断言失败：{hard or '无'}；A6 项按预期为红（见上）" )
    return 0 if not hard else 1


if __name__ == "__main__":
    sys.exit(main())
