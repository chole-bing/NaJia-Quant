"""gates.py smoke：用真实因子算一遍 G1–G8，并单独验证 PBO 与 DSR。"""
import sys
import numpy as np
import pandas as pd

sys.path.insert(0, ".")
from engine import dsl, evaluate, gates, ops  # noqa: E402
from engine.backtest import run_portfolio  # noqa: E402
from engine.panel import load_panel  # noqa: E402

etf = pd.read_parquet("data/etf_list.parquet")
codes = etf.loc[(etf["category"] == "股票") & (~etf["is_cross_border"].fillna(False).astype(bool)), "code"].tolist()
panel = load_panel(codes=codes, start="2019-01-01", end="2023-12-31")

results = {}
for expr in ["ts_delta(close, 5)", "rank(ts_mean(volume, 20))", "ts_rank(close, 20)"]:
    ast = dsl.compile_expr(expr, n_codes=len(panel.codes))
    fac = ops.evaluate(ast, panel.data)
    results[expr] = evaluate.evaluate_factor(fac, panel, top_n=5, min_n=20)
    print(f"{expr:32s} n_days={results[expr]['n_days']:5d} rank_ic={results[expr]['rank_ic_mean']:+.5f}")

# 用多个候选的日收益构造 PBO 矩阵（先按日期对齐，避免长度不一）
mat_df = pd.concat({e: results[e]["backtest"]["daily_net"] for e in results}, axis=1).dropna()
mat = mat_df.to_numpy()
print(f"\nPBO 矩阵: {mat.shape}")
v = gates.pbo_cscv(mat, n_blocks=16, max_combos=2000)
print(f"PBO = {v:.4f}")

# DSR
sr = results["ts_delta(close, 5)"]["backtest"]
dr = sr["daily_net"]
sh = float(dr.mean() / dr.std(ddof=1))
from scipy import stats as st
dsr = gates.deflated_sharpe_ratio(sh, len(dr), n_trials=50,
                                  skew=float(st.skew(dr)), kurt=float(st.kurtosis(dr, fisher=False)),
                                  sr_variance=0.0016)
print(f"DSR（N=50 trials）= {dsr:.4f}")

# G1–G8
for e, r in results.items():
    ctx = gates.GateContext(
        executed=True, n_days=r["n_days"], cost_adj_ret=r["backtest"]["cost_adj_ret"],
        t_stat=r["t_stat"], daily_returns=r["backtest"]["daily_net"], n_trials=50,
        ic=r["rank_ic"], factor_values=r["factor"],
        existing_factors={k: v["factor"] for k, v in results.items() if k != e},
        pbo_value=float(v),
        window_trading_days=len(panel.dates),
    )
    out = gates.run_gates(ctx)
    line = " ".join(f"{g.gate_id}{'✓' if g.passed else '✗'}" for g in out)
    print(f"\n{e}\n  {line}")
    for g in out:
        print(f"    {g.gate_id} {g.value:>12.4g}  {g.reason}")
