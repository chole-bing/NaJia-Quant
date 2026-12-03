"""P-A.4 第 2–5 轮：精英 top5 变异 → 实回测 → 每 5 轮核对 trials。

不一口气跑 50 轮：先到第 5 轮，核对账本，再决定继续。
跑法：python scripts/pa4_rounds.py [起始轮] [结束轮]
"""
from __future__ import annotations

import sys

import pandas as pd

sys.path.insert(0, ".")

from engine import mutate  # noqa: E402
from engine.hypotheses import round_01  # noqa: E402
from engine.ledger import Ledger  # noqa: E402
from engine.panel import load_panel  # noqa: E402
from engine.runner import RUN_ID, Runner, load_pool_mask, write_round_file  # noqa: E402

POOL = "runs/RUN-001/pool_snapshot.parquet"
ROUNDS = "runs/RUN-001/rounds"


def elite_top5(outcomes, k: int = 5) -> list[str]:
    """按 (过门数, |RankIC|) 降序取精英父代。"""
    def score(o):
        g = sum(1 for v in o.verdicts if v.passed)
        ric = abs(o.metrics.get("rank_ic_mean") or 0.0)
        return (g, ric)
    return [o.expr for o in sorted(outcomes, key=score, reverse=True)[:k]]


def main() -> int:
    start = int(sys.argv[1]) if len(sys.argv) > 1 else 2
    end = int(sys.argv[2]) if len(sys.argv) > 2 else 5

    etf = pd.read_parquet("data/etf_list.parquet")
    codes = etf.loc[(etf["category"] == "股票") & (~etf["is_cross_border"].fillna(False).astype(bool)), "code"].tolist()
    panel = load_panel(codes=codes, start="2019-01-01", end="2023-12-31")
    mask = load_pool_mask(POOL, panel)

    led = Ledger()
    led.recover_stale()
    runner = Runner(panel, mask, led, run_id=RUN_ID,
                    start_date="2019-01-01", end_date="2023-12-31",
                    snapshot_id="pool_snapshot:v2-2019")

    # 用第 1 轮的产物做初始精英池
    import json
    from pathlib import Path
    r1 = json.loads(Path(ROUNDS, "round_01.json").read_text(encoding="utf-8"))
    parents = [t["expr"] for t in sorted(
        r1["trials"], key=lambda t: (sum(1 for g in t["gates"] if g["passed"]),
                                     abs(t["metrics"].get("rank_ic_mean") or 0)), reverse=True)][:5]
    print(f"第 1 轮精英父代: {parents}\n")

    for rnd in range(start, end + 1):
        kids = mutate.breed(parents, n_target=20, seed=rnd * 100 + 7)
        res = runner.run_round([{"expr": k} for k in kids], round_no=rnd, max_trials=30)
        p = write_round_file(ROUNDS, res)
        best = sorted(res["outcomes"],
                      key=lambda o: sum(1 for v in o.verdicts if v.passed), reverse=True)
        print(f"第 {rnd} 轮: 假设 {res['n_hypotheses']} → 实回测 {res['n_trials']}，"
              f"丢弃 {res['n_dropped']}，全门通过 {res['n_passed_all']}；累计 trials={res['ledger_trials']}")
        for o in best[:3]:
            g = sum(1 for v in o.verdicts if v.passed)
            ric = o.metrics.get("rank_ic_mean") or 0
            print(f"    top: {o.expr:<44} 门 {g}/8  RankIC {ric:+.5f}")
        parents = elite_top5(res["outcomes"])

    print("\n=== 第 5 轮后核对（只看计数，不看收益）===")
    a1 = led.a1_check(RUN_ID)
    print(f"  SELECT count(*) FROM trials WHERE run_id='{RUN_ID}' AND status='done' → {a1['trials_done']}")
    print(f"  SELECT count(*) FROM results → {a1['results']}")
    print(f"  pending 残留 → {a1['pending']}")
    print(f"  rounds 目录文件数 → {len(list(Path(ROUNDS).glob('round_*.json')))}")
    print(f"  A1: {'PASS' if a1['ok'] else 'FAIL'}")

    df = led.trials_df(RUN_ID)
    print(f"\n  按轮次: {df.groupby('round_no').size().to_dict()}")
    round_files = len(list(Path(ROUNDS).glob("round_*.json")))
    print(f"  轮次文件数 {round_files} vs ledger 最大轮次 {int(df['round_no'].max()) if len(df) else 0}")

    led.close()
    return 0 if a1["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
