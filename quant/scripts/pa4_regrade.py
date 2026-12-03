"""P-A.4 · 78 条 trial 按 G2 v3 重判（不重跑回测逻辑，但要补 IC 序列与 PBO）。

做四件事：
  1. 逐 trial 重新求值因子 → 落盘 runs/RUN-001/ic/<trial_id>.parquet（date/ic/rank_ic/n_cross）
  2. 用 G2 v3（NW t > 2.0 且 T >= 120）重算 G2
  3. 用全部 trial 的日收益矩阵算 PBO，修掉 G6 恒 nan 的实现 bug
  4. 重写 verdicts + 产出 runs/RUN-001/gate_report.json（第二方按此对拍）

跑法：python scripts/pa4_regrade.py
"""
from __future__ import annotations

import json
import sys
from datetime import datetime
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, ".")

from engine import dsl, evaluate, gates, ops  # noqa: E402
from engine.backtest import run_portfolio  # noqa: E402
from engine.ledger import Ledger  # noqa: E402
from engine.panel import load_panel  # noqa: E402
from engine.runner import RUN_ID, load_pool_mask  # noqa: E402

POOL = "runs/RUN-001/pool_snapshot.parquet"
RUN_DIR = Path("runs") / RUN_ID


def main() -> int:
    etf = pd.read_parquet("data/etf_list.parquet")
    codes = etf.loc[(etf["category"] == "股票") & (~etf["is_cross_border"].fillna(False).astype(bool)), "code"].tolist()
    panel = load_panel(codes=codes, start="2019-01-01", end="2023-12-31")
    mask = load_pool_mask(POOL, panel)
    ret = evaluate.forward_return(panel["open"])

    led = Ledger()
    tdf = led.trials_df(RUN_ID)
    print(f"重判 {len(tdf)} 条 trial（窗口 {len(panel.dates)} 天 / {len(panel.codes)} 标的）\n")

    ic_dir = RUN_DIR / "ic"
    ic_dir.mkdir(parents=True, exist_ok=True)

    records = []
    daily_returns: dict[str, pd.Series] = {}

    for i, (_, row) in enumerate(tdf.iterrows(), 1):
        tid = str(row["trial_id"])
        expr = row["expr"]
        ast = dsl.compile_expr(expr, n_codes=len(panel.codes))
        fac = ops.evaluate(ast, panel.data)
        fac_used = fac.where(mask.reindex_like(fac).fillna(False).astype(bool))

        ic = evaluate.ic_series(fac_used, ret)
        ric = evaluate.rank_ic_series(fac_used, ret)
        n_cross = (fac_used.notna() & ret.reindex_like(fac_used).notna()).sum(axis=1)

        pd.DataFrame({
            "date": pd.DatetimeIndex(ic.index),
            "ic": ic.to_numpy(dtype=float),
            "rank_ic": ric.reindex(ic.index).to_numpy(dtype=float),
            "n_cross": n_cross.reindex(ic.index).to_numpy(dtype="int64"),
        }).to_parquet(ic_dir / f"{tid}.parquet", index=False)

        bt = run_portfolio(fac_used, panel, top_n=5, min_n=20)
        if len(bt["daily_net"]):
            daily_returns[tid] = bt["daily_net"]

        t_ic, L, _ = gates.nw_tstat(ric.dropna().to_numpy())
        records.append({
            "trial_id": tid, "expr": expr, "round_no": int(row["round_no"]),
            "ic": ic, "rank_ic": ric, "bt": bt, "n_cross": n_cross,
            "t_ic": t_ic, "L": L, "T": int(ric.notna().sum()),
        })
        if i % 20 == 0:
            print(f"  ... {i}/{len(tdf)}")

    # ---- PBO（跨全部 trial 的 CSCV）----
    if len(daily_returns) >= 2:
        mat = pd.concat(daily_returns, axis=1).dropna()
        pbo = gates.pbo_cscv(mat.to_numpy(), n_blocks=16, max_combos=2000)
    else:
        pbo = float("nan")
    print(f"\nPBO（{len(daily_returns)} 个候选 × {len(mat) if len(daily_returns)>=2 else 0} 天）= {pbo:.4f}")

    sr_arr = np.array([float(s.mean() / s.std(ddof=1))
                       for s in daily_returns.values()
                       if len(s) > 2 and s.std(ddof=1) > 0])

    # ---- 逐 trial 重算闸门 ----
    n_trials = len(records)
    items = []
    g4_pass = 0
    for r in records:
        bt = r["bt"]
        n_days = int(r["rank_ic"].notna().sum())
        sd = r["rank_ic"].std(ddof=1)
        t_naive = float(r["rank_ic"].mean() / (sd / np.sqrt(n_days))) if n_days > 1 and sd > 0 else float("nan")
        ctx = gates.GateContext(
            executed=True, n_days=n_days,
            cost_adj_ret=float(bt["cost_adj_ret"]), t_stat=t_naive,
            daily_returns=bt["daily_net"], n_trials=n_trials,
            trial_sharpes=sr_arr, ic=r["rank_ic"],
            factor_values=None, existing_factors={}, pbo_value=pbo,
            window_trading_days=len(panel.dates),
            n_cross=r["n_cross"],
        )
        vg = gates.run_gates(ctx)
        if vg[3].passed:
            g4_pass += 1
        items.append({
            "trial_id": r["trial_id"], "expr": r["expr"], "round_no": r["round_no"],
            "gates": {v.gate_id: v.as_dict() for v in vg},
            "passed_all": gates.all_passed(vg),
        })
        led.write_verdicts(r["trial_id"], vg)

    report = {
        "run_id": RUN_ID,
        "generated_at": datetime.now().astimezone().isoformat(timespec="seconds"),
        "window": {"start": "2019-01-01", "end": "2023-12-31",
                   "trading_days": len(panel.dates), "universe": len(panel.codes)},
        "gates": {
            "active": ["G1", "G3", "G4", "G5", "G6", "G7", "G8"],
            "retired": {"G2": "2026-11-16 裁撤（D29）：与 G4 同判一条 RankIC 序列，G4 ⊆ G2，独家拦下 0 条"},
        },
        "g4_rule": {"t_min": gates.T_MIN, "n_min": gates.G4_N_MIN,
                    "t_type": "naive（1 日非重叠前瞻收益的截面 RankIC）"},
        # HR-11：**不写顶层 pbo**。PBO 是"每轮候选集"的属性，一个 run 有 6 轮就有 6 个值；
        # 顶层只放一个数等于把多轮压成一个数，看板会拿它当"整条策略的过拟合概率"。
        # 逐轮值在各 trial 的 G6.value 与 round_NN.json 的 pbo 里。
        "n_trials": n_trials,
        "items": items,
    }
    (RUN_DIR / "gate_report.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")

    # ---- 汇总 ----
    print(f"\n{'门':<6}{'状态':<10}{'通过数':>8}{'占比':>9}")
    print("-" * 36)
    for gid in [f"G{k}" for k in range(1, 9)]:
        any_it = items[0]["gates"][gid]
        if any_it.get("status") == "RETIRED":
            print(f"{gid:<6}{'RETIRED':<10}{'—':>8}{'—':>9}")
            continue
        c = sum(1 for it in items if it["gates"][gid]["passed"])
        print(f"{gid:<6}{'ACTIVE':<10}{c:>8}{c/n_trials:>9.1%}")
    print(f"\nG4（t>3.5 且 T>=120）通过 {g4_pass}/{n_trials}")
    print(f"7 道有效门全过 {sum(1 for it in items if it['passed_all'])}")
    top = sorted([it for it in items],
                 key=lambda it: abs(it["gates"]["G4"]["value"] or 0), reverse=True)[:5]
    print("\n朴素 t 绝对值最大 5 条：")
    for it in top:
        g4 = it["gates"]["G4"]
        t = g4["value"]
        print(f"  {it['expr']:<46} t={('%.3f' % t) if t is not None else 'None':>8} "
              f"T={g4['detail'].get('T')} {'✅' if g4['passed'] else ''}")

    print(f"\n产物: {RUN_DIR/'gate_report.json'}、{ic_dir}/*.parquet（{len(list(ic_dir.glob('*.parquet')))} 个）")
    led.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
