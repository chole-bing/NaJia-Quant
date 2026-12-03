"""P-A.2 引擎的真实数据 smoke test：dsl → ops → evaluate → backtest 全链路。

不是 P-A.3 的正式口径自证，只为证明引擎在真实面板上跑得通、且给出
「以某一年为起点时能达到多少有效交易日」的实测值（供 RAISE 决策）。
"""
import sys
import time

import pandas as pd

sys.path.insert(0, ".")
from engine import backtest, dsl, evaluate, ops  # noqa: E402
from engine.panel import load_panel  # noqa: E402

etf = pd.read_parquet("data/etf_list.parquet")
codes = etf.loc[(etf["category"] == "股票") & (~etf["is_cross_border"].fillna(False).astype(bool)), "code"].tolist()
print(f"股票型非跨境标的: {len(codes)}")

t0 = time.time()
panel = load_panel(codes=codes, start="2019-01-01", end="2023-12-31")
print(f"面板: {len(panel.dates)} 交易日 × {len(panel.codes)} 标的（加载 {time.time()-t0:.1f}s）")
print(f"含 adj_factor 列: {'adj_factor' in panel.data}（应为 False）")

ast = dsl.compile_expr("ts_delta(close, 5)", n_codes=len(panel.codes))
t0 = time.time()
fac = ops.evaluate(ast, panel.data)
print(f"因子求值: {time.time()-t0:.1f}s，非空 {int(fac.notna().sum().sum()):,} 个")

res = evaluate.evaluate_factor(fac, panel, top_n=5, min_n=20)
bt = res["backtest"]
print("\n=== ts_delta(close,5) 真实数据结果（2019-01 ~ 2023-12） ===")
print(f"有效交易日      : {res['n_days']}")
print(f"IC 均值         : {res['ic_mean']:+.5f}")
print(f"RankIC 均值     : {res['rank_ic_mean']:+.5f}")
print(f"ICIR            : {res['icir']:+.4f}")
print(f"RankIC t 统计量 : {res['t_stat']:+.3f}")
print(f"换手率(均值)    : {bt['turnover_mean']:.3f}")
print(f"扣成本累计收益  : {bt['cost_adj_ret']:+.4f}")
print(f"毛收益          : {bt['gross_ret']:+.4f}")
print(f"成本占毛收益    : {bt['cost_to_gross']:.2%}")
print(f"Sharpe / MDD    : {bt['sharpe']:+.3f} / {bt['mdd']:.2%}")
print(f"交易笔数        : {bt['trades']:.0f}")

lay = res["layer"]
print("\n分层年均收益（L1=因子最小）:")
print(lay.mean().round(5).to_string())

# 同一表达式两次 → rank_ic 一致（真实数据上的可复现性）
fac2 = ops.evaluate(ast, panel.data)
ret = evaluate.forward_return(panel["open"])
a = evaluate.rank_ic_series(fac, ret, min_n=20).mean()
b = evaluate.rank_ic_series(fac2, ret, min_n=20).mean()
print(f"\n两次 rank_ic_mean 完全相等: {a == b}  ({a!r})")
