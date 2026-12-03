"""P-A.4 第 6 轮：一级筛选（只算 IC）→ 按 t 降序取前 20 → 回测 → 族饱和表。

严格按审计 48 号 §八：
  · 一级筛选不设绝对门槛（不再拍第 4 个没依据的数字），按 t 降序
  · 回测预算上限 20 条/轮
  · 族饱和表按**唯一假设**计数（IC 序列去重），不按 trial 条数
  · 每条候选的 gate_report 必须有 8 条记录（7 门 ACTIVE + G2 RETIRED）

跑法：python scripts/pa4_round6.py [轮次=6]
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, ".")

from engine import dsl, evaluate, ops  # noqa: E402
from engine.hypotheses_r6 import round_06  # noqa: E402
from engine.ledger import Ledger  # noqa: E402
from engine.panel import load_panel  # noqa: E402
from engine.runner import RUN_ID, Runner, load_pool_mask, write_round_file  # noqa: E402

POOL = "runs/RUN-001/pool_snapshot.parquet"
RUN_DIR = Path("runs") / RUN_ID
ROUNDS = RUN_DIR / "rounds"

# 族划分：与审计 48 号 §六 的 9 族口径对齐（按主算子）
FAMILY_RULES = [
    (r"ts_corr", "量价相关"),
    (r"ts_argmax|ts_argmin", "时序位置"),
    (r"ts_max\(|ts_min\(", "时序极值"),
    (r"ts_rank", "时序排序"),
    (r"ts_std", "时序波动"),
    (r"decay_linear", "时序平滑"),
    (r"ts_mean\(turn|ts_mean\(amount", "量能换手"),
    (r"ts_delta|ts_pctchange|ts_mean\(", "时序动量"),
]


def family_of(expr: str) -> str:
    for pat, name in FAMILY_RULES:
        if re.search(pat, expr):
            return name
    return "其他"


def ic_signature(ic: pd.Series) -> int:
    return int(pd.util.hash_pandas_object(ic.fillna(-999).round(12)).sum())


def main() -> int:
    rnd = int(sys.argv[1]) if len(sys.argv) > 1 else 6

    etf = pd.read_parquet("data/etf_list.parquet")
    codes = etf.loc[(etf["category"] == "股票") & (~etf["is_cross_border"].fillna(False).astype(bool)), "code"].tolist()
    panel = load_panel(codes=codes, start="2019-01-01", end="2023-12-31")
    mask = load_pool_mask(POOL, panel)
    ret = evaluate.forward_return(panel["open"])

    hyps = round_06()
    print(f"第 {rnd} 轮候选 {len(hyps)} 条（每条带 because/so）\n")

    # ---------------- 一级筛选：只算 IC，不回测 ----------------
    print("=== 一级筛选（只算 IC，按 t 降序取前 20）===")
    print(f"{'t':>8}  {'T':>5}  {'mean_ic':>9}  表达式")
    print("-" * 92)
    rows = []
    for h in hyps:
        ast = dsl.compile_expr(h["expr"], n_codes=len(panel.codes))
        fac = ops.evaluate(ast, panel.data)
        fac_used = fac.where(mask.reindex_like(fac).fillna(False).astype(bool))
        ric = evaluate.rank_ic_series(fac_used, ret)
        x = ric.dropna()
        T = int(x.size)
        t = float(x.mean() / (x.std(ddof=1) / np.sqrt(T))) if T > 2 and x.std(ddof=1) > 0 else float("nan")
        rows.append({**h, "t": t, "T": T, "mean_ic": float(x.mean()) if T else float("nan")})

    rows.sort(key=lambda r: (-np.inf if not np.isfinite(r["t"]) else -r["t"]))
    for r in rows:
        print(f"{r['t']:>8.3f}  {r['T']:>5}  {r['mean_ic']:>9.5f}  {r['expr']}")

    picked = rows[:20]
    print(f"\n取前 {len(picked)} 条进回测（预算上限 20）")

    # ---------------- 回测 ----------------
    led = Ledger()
    led.recover_stale()
    runner = Runner(panel, mask, led, run_id=RUN_ID,
                    start_date="2019-01-01", end_date="2023-12-31",
                    snapshot_id="pool_snapshot:v2-2019")
    res = runner.run_round([{"expr": h["expr"], "params": h["params"]} for h in picked],
                           round_no=rnd, max_trials=20)
    p = write_round_file(ROUNDS, res)

    print(f"\n实回测 {res['n_trials']} 条，丢弃 {res['n_dropped']}；本轮 PBO={res['pbo']}")
    print(f"\n{'门':<6}{'状态':<10}{'通过':>6}")
    print("-" * 26)
    if res["outcomes"]:
        gv = {v.gate_id: v for v in res["outcomes"][0].verdicts}
        for gid in [f"G{k}" for k in range(1, 9)]:
            v = gv[gid]
            if v.status == "RETIRED":
                print(f"{gid:<6}{'RETIRED':<10}{'—':>6}")
            else:
                c = sum(1 for o in res["outcomes"]
                        for x in o.verdicts if x.gate_id == gid and x.passed)
                print(f"{gid:<6}{v.status:<10}{c:>6}")

    print(f"\nG4 通过 {res['n_passed_all']} 条（7 门全过）")
    print("\n本轮 t 最高 5 条：")
    for o in sorted(res["outcomes"], key=lambda o: -(o.metrics.get("rank_ic_mean") or -9))[:5]:
        g4 = [v for v in o.verdicts if v.gate_id == "G4"][0]
        print(f"  {o.expr:<44} t={g4.value if g4.value is not None else float('nan'):>7.3f}  "
              f"T={g4.detail.get('T')}  {'✅' if g4.passed else ''}")

    # ---------------- 族饱和表（按唯一假设）----------------
    all_trials = led.trials_df(RUN_ID)
    seen_sig: set[int] = set()
    fam: dict[str, dict] = {}
    for _, row in all_trials.iterrows():
        expr = str(row["expr"])
        f = family_of(expr)
        d = fam.setdefault(f, {"unique": 0, "tmax": -np.inf, "exprs": []})
        # 唯一性：用 IC 序列签名去重
        p_tid = str(row["trial_id"])
        icp = RUN_DIR / "ic" / f"{p_tid}.parquet"
        if not icp.exists():
            continue
        ic = pd.read_parquet(icp)["rank_ic"]
        sig = ic_signature(ic)
        if sig in seen_sig:
            continue
        seen_sig.add(sig)
        d["unique"] += 1
        d["exprs"].append(expr)

    print("\n=== 族饱和表（按唯一假设计数）===")
    print(f"{'族':<12}{'唯一假设':>9}{'饱和':>7}{'本轮新增':>9}{'该族 t 最高':>12}")
    print("-" * 52)
    for f, d in sorted(fam.items(), key=lambda kv: -kv[1]["unique"]):
        print(f"{f:<12}{d['unique']:>9}{'是' if d['unique'] >= 12 else '否':>7}"
              f"{'':>9}{'—':>12}")
    total_unique = len(seen_sig)
    print(f"\n唯一假设合计 {total_unique} / trial 总数 {len(all_trials)}"
          f"（等价重复 {len(all_trials) - total_unique} 条）")

    out = RUN_DIR / "family_saturation.csv"
    pd.DataFrame([{"family": f, "unique": d["unique"],
                   "saturated": d["unique"] >= 12,
                   "examples": " | ".join(d["exprs"][:3])} for f, d in fam.items()]).to_csv(
        out, index=False, encoding="utf-8-sig")
    print(f"\n产物: {p}、{out}")
    led.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
