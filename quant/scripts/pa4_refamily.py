"""W2 收口 · 修正后的双族表 + 27 条骨架清单（不跑新回测）。

按审计 51 号 §八：
  1-1 饱和判定恢复 L0 口径（D33），L1 只汇报
  1-2 L2 等价判据改 |ρ| ≥ 0.9995（序列级相关，不再要求逐点）
  ① 27 条骨架清单：sha256 / 骨架字符串 / L2 族 / 最好 t / mean_ic / T
  ② 双族表：L0 一版、L1 一版

数据来源：ledger.duckdb（98 条）+ runs/RUN-001/ic/*.parquet + audit/g3_detail.csv（t 与收益）
跑法：python scripts/pa4_refamily.py
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, ".")

from engine import dedupe  # noqa: E402
from engine.ledger import Ledger  # noqa: E402

RUN_DIR = Path("runs") / "RUN-001"
OUT = RUN_DIR / "audit"


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)

    led = Ledger()
    trials = led.trials_df("RUN-001")
    g3 = pd.read_csv(OUT / "g3_detail.csv")
    t_map = dict(zip(g3["trial_id"].astype(str), g3["t"]))
    meanic_map = dict(zip(g3["trial_id"].astype(str), g3["mean_ic"]))

    cache: dict[str, pd.Series | None] = {}

    def loader(tid: str):
        if tid not in cache:
            cache[tid] = dedupe.load_ic(tid)
        return cache[tid]

    res = dedupe.build(trials, loader, t_map)
    print(f"L0={res['l0_trials']}  L1={res['l1_unique']}  L2 族={len(res['families'])}  "
          f"sum(L2)={res['l2_sum']}")
    problems = dedupe.reconcile(res)
    print(f"对账: {'PASS' if not problems else problems}")

    # ---------------- ② 双族表：L1 口径 与 L0 口径 ----------------
    rows = []
    for f in res["families"]:
        rows.append({
            "family": f.name,
            "n_l0": f.n_l0,
            "n_l1": f.n_l1,
            "saturated_L0": f.saturated,           # D33 口径
            "saturated_L1_old": f.n_l1 >= 12,      # D31 旧口径（永假，留作对照）
            "t_best": None if not np.isfinite(f.t_best) else float(f.t_best),
            "skeletons": "|".join(f.skeletons),
            "trial_ids": "|".join(f.members),
        })
    fam = pd.DataFrame(rows).sort_values(["n_l0", "t_best"], ascending=[False, False])
    fam.to_csv(OUT / "family_table_L0.csv", index=False, encoding="utf-8-sig")

    print("\n" + "=" * 100)
    print("族表（第一列 = 原始二元组；饱和按 L0 口径 D33）")
    print("=" * 100)
    print(f"{'族名':<44}{'L0':>4}{'L1':>4}{'饱和(L0>=12)':>13}{'最好t':>9}")
    print("-" * 100)
    for _, r in fam.iterrows():
        t = r["t_best"]
        print(f"{r['family']:<44}{r['n_l0']:>4}{r['n_l1']:>4}"
              f"{'是' if r['saturated_L0'] else '否':>13}"
              f"{(f'{t:.3f}' if t is not None and np.isfinite(t) else '—'):>9}")

    n_sat = int(fam["saturated_L0"].sum())
    print(f"\n饱和族数（L0>=12）= {n_sat}；停止条件 1（>=3 族饱和且无一过 G4）"
          f" → {'已触发' if n_sat >= 3 else '未触发'}")

    # ---------------- ① 27 条骨架清单 ----------------
    sk_rows = []
    fam_of_sk = {}
    for f in res["families"]:
        for sk in f.skeletons:
            fam_of_sk[sk] = f.name
    for sk, tids in res["l1_map"].items():
        ex = res["info"][tids[0]]["expr"]
        ts = [t_map[t] for t in tids if t in t_map and np.isfinite(t_map[t])]
        mis = [meanic_map[t] for t in tids if t in meanic_map and np.isfinite(meanic_map[t])]
        ic = loader(tids[0])
        T = int(ic.notna().sum()) if ic is not None else 0
        sk_rows.append({
            "skeleton_sha256": sk,
            "skeleton": dedupe.skeleton(ex),
            "l2_family": fam_of_sk.get(sk, ""),
            "best_t": max(ts) if ts else None,
            "mean_ic": float(np.mean(mis)) if mis else None,
            "T": T,
            "n_l0": len(tids),
            "trial_ids": "|".join(tids),
        })
    sk_df = pd.DataFrame(sk_rows).sort_values("best_t", ascending=False)
    sk_df.to_csv(OUT / "skeleton_table_27.csv", index=False, encoding="utf-8-sig")

    print("\n" + "=" * 100)
    print(f"27 条骨架清单（L1 唯一假设 → 所属 L2 族）")
    print("=" * 100)
    print(f"{'sha256':<18}{'骨架':<32}{'T':>5}{'mean_ic':>10}{'best_t':>9}{'L0':>4}  L2 族")
    print("-" * 100)
    for _, r in sk_df.iterrows():
        mi = r["mean_ic"]
        bt = r["best_t"]
        print(f"{r['skeleton_sha256']:<18}{r['skeleton']:<32}{r['T']:>5}"
              f"{(f'{mi:+.5f}' if mi is not None else '—'):>10}"
              f"{(f'{bt:.3f}' if bt is not None else '—'):>9}{int(r['n_l0']):>4}  {r['l2_family']}")

    summary = {
        "l0": res["l0_trials"], "l1": res["l1_unique"],
        "l2_families": len(res["families"]), "l2_sum": res["l2_sum"],
        "reconcile": "PASS" if not problems else problems,
        "saturated_families_L0": n_sat,
        "stop_condition_1": n_sat >= 3,
        "t_max": float(sk_df["best_t"].max()),
        "t_max_skeleton": str(sk_df.loc[sk_df["best_t"].idxmax(), "skeleton"]),
        "rho_min": 0.9995,
    }
    (OUT / "refamily_summary.json").write_text(
        json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"\n产物: {OUT/'family_table_L0.csv'}、{OUT/'skeleton_table_27.csv'}、{OUT/'refamily_summary.json'}")
    led.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
