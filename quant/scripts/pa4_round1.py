"""P-A.4 第 1 轮：跑 20 条假设，落 ledger + round_01.json，并核对 A1。

跑法：python -m engine.pa4_round1   或   python scripts/pa4_round1.py
"""
from __future__ import annotations

import sys

import pandas as pd

sys.path.insert(0, ".")

from engine.hypotheses import round_01  # noqa: E402
from engine.ledger import Ledger  # noqa: E402
from engine.panel import load_panel  # noqa: E402
from engine.runner import RUN_ID, Runner, load_pool_mask, write_round_file  # noqa: E402

ROOT = "."
POOL = "runs/RUN-001/pool_snapshot.parquet"
ROUNDS = "runs/RUN-001/rounds"


def main() -> int:
    etf = pd.read_parquet("data/etf_list.parquet")
    codes = etf.loc[(etf["category"] == "股票") & (~etf["is_cross_border"].fillna(False).astype(bool)), "code"].tolist()

    print("加载面板（2019-01 ~ 2023-12，训练段）...")
    panel = load_panel(codes=codes, start="2019-01-01", end="2023-12-31")
    print(f"  面板 {len(panel.dates)} 交易日 × {len(panel.codes)} 标的")

    mask = load_pool_mask(POOL, panel)
    print(f"  池快照 in_pool 非空: {int(mask.to_numpy().sum()):,} 个 (date,code)")

    led = Ledger()
    stale = led.recover_stale()
    if stale:
        print(f"  ⚠ 清理 stale pending {len(stale)} 条（记入 _qa_report）")

    runner = Runner(panel, mask, led, run_id=RUN_ID,
                    start_date="2019-01-01", end_date="2023-12-31",
                    snapshot_id="pool_snapshot:v2-2019")

    hyps = round_01()
    print(f"\n第 1 轮：{len(hyps)} 条假设，开始实回测（≤30）...\n")
    res = runner.run_round(hyps, round_no=1, max_trials=30)

    p = write_round_file(ROUNDS, res)
    print(f"假设 {res['n_hypotheses']} 条 → 实回测 {res['n_trials']} 条，丢弃 {res['n_dropped']} 条")
    for e, r in res["dropped"]:
        print(f"  [丢弃] {e}  ← {r}")

    print(f"\n{'表达式':<46} {'n_days':>6} {'RankIC':>9} {'ICIR':>7} {'t':>7} {'G':>3}")
    print("-" * 88)
    for o in res["outcomes"]:
        m = o.metrics
        g = sum(1 for v in o.verdicts if v.passed)
        print(f"{o.expr:<46} {'':>6} {m.get('rank_ic_mean') or 0:>9.5f} "
              f"{m.get('icir') or 0:>7.3f} {'':>7} {g:>3}/8")

    print("\n=== 账本核对（用户最关心的那一项）===")
    a1 = led.a1_check(RUN_ID)
    print(f"  SELECT count(*) FROM trials WHERE run_id='{RUN_ID}' AND status='done' → {a1['trials_done']}")
    print(f"  SELECT count(*) FROM results                                        → {a1['results']}")
    print(f"  pending 残留 → {a1['pending']}")
    print(f"  A1: {'PASS' if a1['ok'] else 'FAIL'}")
    print(f"  DSR 分母（= trials 行数）→ {led.dsr_denominator(RUN_ID)}")
    print(f"\n  本轮文件: {p}")

    passed = [o for o in res["outcomes"] if o.passed_all]
    print(f"\n全门通过: {len(passed)} 个" + ("" if passed else "（第 1 轮 20 条单链基线，预期就是过不了 G3/G4/G5）"))

    led.close()
    return 0 if a1["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
