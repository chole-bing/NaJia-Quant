"""P-A.3 回测口径自证：证明引擎真的按卡里的口径算，而不是"跑出个数就当对"。

断言（P-A 卡 §三 P-A.3）：
  A 成交时点 = t+1 开盘（不是 t 日收盘、不是 t 日开盘）
  B 收益 = open[t+2]/open[t+1] - 1，与 close 无关
  C t+1 开盘涨停（涨幅 >= 9.8%）买不进 → 该标的当日剔除，不顺延
  D 停牌日（volume=0）不计入
  E 成本 = 单边换手 × 单次成本（1×佣金万 2.5 + 1×滑点 1 tick）；【HR-08】不许再乘 2
  F 当日池内 < 20 只 → 该日跳过
  G 因子值先按日截面 1%/99% winsorize

真实数据部分输出：有效天数 / IC 均值 / RankIC 均值 / 换手率（ts_delta(close,5)）。
跑法：python scripts/pa3_caliber.py
"""
from __future__ import annotations

import sys

import numpy as np
import pandas as pd

sys.path.insert(0, ".")

from engine import evaluate  # noqa: E402
from engine.backtest import (  # noqa: E402
    COMMISSION, LIMIT_UP_OPEN, SLIPPAGE_TICK, build_tradable, run_portfolio,
)
from engine.panel import Panel  # noqa: E402

RESULTS: list[tuple[str, bool, str]] = []


def check(name: str, fn) -> None:
    try:
        detail = fn()
        RESULTS.append((name, True, detail or ""))
        print(f"[PASS] {name}  {detail or ''}")
    except AssertionError as e:
        RESULTS.append((name, False, str(e)))
        print(f"[FAIL] {name}\n        {e}")


def mk(open_, close_, preclose, volume, codes=None):
    n = len(open_)
    idx = pd.bdate_range("2021-01-04", periods=n)
    if codes is None:
        codes = ["s0"] * 1
        open_ = [open_]; close = [close_]; preclose = [preclose]; volume = [volume]
    else:
        close = close_
    cols = codes if isinstance(codes, list) else list(codes)
    data = {
        "open": pd.DataFrame(np.array(open_, dtype=float).T, index=idx, columns=cols),
        "close": pd.DataFrame(np.array(close, dtype=float).T, index=idx, columns=cols),
        "preclose": pd.DataFrame(np.array(preclose, dtype=float).T, index=idx, columns=cols),
        "volume": pd.DataFrame(np.array(volume, dtype=float).T, index=idx, columns=cols),
    }
    return Panel.from_wide(data)


# ---------------------------------------------------------------- A ----
def a_entry_is_next_open():
    p = mk([10.0, 11.0, 12.0, 13.0, 14.0], [10.5, 11.5, 12.5, 13.5, 14.5],
           [10.0, 10.5, 11.5, 12.5, 13.5], [1000] * 5)
    entry, _ = build_tradable(p)
    assert entry.iloc[0, 0] == 11.0, f"entry[0]={entry.iloc[0,0]} 应为 open[1]=11"
    assert entry.iloc[1, 0] == 12.0
    assert np.isnan(entry.iloc[4, 0]), "最后一日没有次日开盘，应为 NaN"
    return "entry[t] = open[t+1]"


# ---------------------------------------------------------------- B ----
def b_return_uses_open():
    p = mk([10.0, 11.0, 12.0, 13.0], [10.5, 11.5, 12.5, 13.5],
           [10.0, 10.5, 11.5, 12.5], [1000] * 4)
    ret = evaluate.forward_return(p["open"])
    expect = 12.0 / 11.0 - 1.0
    assert abs(ret.iloc[0, 0] - expect) < 1e-12, f"ret[0]={ret.iloc[0,0]} 应为 {expect}"
    # 用 close 算会得到 11.5/10.5-1，必须不等于
    wrong = 11.5 / 10.5 - 1.0
    assert abs(ret.iloc[0, 0] - wrong) > 1e-6, "收益算成了 close 口径"
    return f"ret[0]={ret.iloc[0,0]:.6f} == open[2]/open[1]-1"


# ---------------------------------------------------------------- C ----
def c_limit_up_excluded():
    p = mk([10.0, 12.0, 12.0, 12.0], [10.0, 12.0, 12.0, 12.0],
           [10.0, 10.5, 12.0, 12.0], [1000] * 4)
    _, tradable = build_tradable(p)
    assert not bool(tradable.iloc[0, 0]), "t+1 开盘涨停（12/10.5-1=14.3%）却仍可买"
    return f"开板涨幅 {12/10.5-1:.2%} >= {LIMIT_UP_OPEN:.1%} → 剔除"


# ---------------------------------------------------------------- D ----
def d_suspended_excluded():
    p = mk([10.0, 11.0, 12.0, 13.0], [10.0, 11.0, 12.0, 13.0],
           [10.0, 10.0, 11.0, 12.0], [1000, 0, 1000, 1000])
    _, tradable = build_tradable(p)
    assert not bool(tradable.iloc[0, 0]), "t+1 停牌（volume=0）却仍可选"
    return "volume[t+1]=0 → 剔除"


# ---------------------------------------------------------------- E ----
def e_cost():
    p = mk([10.0, 10.0, 10.0, 10.0, 10.0, 10.0], [10.0] * 6,
           [10.0] * 6, [1000] * 6)
    fac = pd.DataFrame({"s0": [1.0] * 6}, index=p.dates)
    bt = run_portfolio(fac, p, top_n=1, min_n=1)
    # 【HR-08】首日全建仓 u=1：cost = 1×佣金 + 1×滑点/价格，只乘一次。
    # 换手率 u 本身是单边口径，买卖各一次已含在 u 里，不得再乘 2。
    unit = COMMISSION + SLIPPAGE_TICK / 10.0
    expect = 1.0 * unit
    got = float(bt["cost"])
    assert abs(got - expect) < 1e-12, f"首日成本 {got} 应为 {expect}（= 换手 1 × 单次成本）"
    return f"单边换手 1 → 成本 {got:.6f}（佣金 {COMMISSION:.5f} + 滑点 {SLIPPAGE_TICK/10:.5f}，各乘 1 次）"


# ---------------------------------------------------------------- H ----
def h_cost_is_turnover_times_unit():
    """HR-08 单测：给定换手率 t，当天成本必须恰等于 t × (佣金 + 滑点/价格)。

    构造：3 只票、价格恒 10 元。第 0 日选 {s0,s1}，第 1 日选 {s1,s2} → 单边换手
    u = 1 - 1/3 = 2/3；第 2 日起持仓不变 → u = 0。逐日对拍 cost == u × unit。
    """
    n = 6
    idx = pd.bdate_range("2021-01-04", periods=n)
    data = {k: pd.DataFrame(np.full((n, 3), 10.0), index=idx, columns=["s0", "s1", "s2"])
            for k in ("open", "close", "preclose", "volume")}
    p = Panel.from_wide(data)
    fac = pd.DataFrame({"s0": [3, 1, 1, 1, 1, 1], "s1": [2, 2, 2, 2, 2, 2],
                        "s2": [1, 3, 3, 3, 3, 3]}, index=p.dates, dtype=float)
    bt = run_portfolio(fac, p, top_n=2, min_n=1)
    unit = COMMISSION + SLIPPAGE_TICK / 10.0
    # daily_gross 只在有仓日有值；daily_net = gross.fillna(0) - cost → 相减即当日成本
    cost_day = bt["daily_gross"] - bt["daily_net"].reindex(bt["daily_gross"].index)
    check = {0: 1.0, 1: 2.0 / 3.0, 2: 0.0, 3: 0.0}
    for i, t in check.items():
        got = float(cost_day.iloc[i])
        assert abs(got - t * unit) < 1e-12, f"第{i}日 换手 {t} 成本 {got} 应为 {t * unit}"
    return "换手 1 → 1×unit；换手 2/3 → 2/3×unit；换手 0 → 0（逐日对拍通过）"


# ---------------------------------------------------------------- F ----
def f_min_cross_section():
    p = mk(list(np.linspace(10, 11, 5)), list(np.linspace(10, 11, 5)),
           list(np.linspace(10, 11, 5)), [1000] * 5)
    # 只有 1 只票，min_n=20 → 全部跳过
    fac = pd.DataFrame({"s0": np.arange(5, dtype=float)}, index=p.dates)
    bt = run_portfolio(fac, p, top_n=1, min_n=20)
    assert bt["n_days"] == 0, f"截面 1 只却算出 {bt['n_days']} 天"
    return "截面 1 < 20 → 0 个有效日"


# ---------------------------------------------------------------- G ----
def g_winsorize():
    x = pd.DataFrame({"a": [1.0, 2, 3, 100], "b": [2.0, 3, 4, 200]},
                     index=pd.bdate_range("2021-01-04", periods=4))
    w = evaluate.winsorize(x, 0.01, 0.99)
    # 截面只有 2 列，99 分位接近最大值，但不应超过原最大值
    assert w.max().max() <= x.max().max()
    assert w.notna().all().all()
    return "按日截面 1%/99% 截尾，不产生 NaN"


CHECKS = [
    ("A 成交时点 = t+1 开盘", a_entry_is_next_open),
    ("B 收益 = open[t+2]/open[t+1]-1", b_return_uses_open),
    ("C t+1 开盘涨停剔除", c_limit_up_excluded),
    ("D 停牌剔除", d_suspended_excluded),
    ("E 成本 = 单边换手 × 单次成本（只乘 1 次）", e_cost),
    ("H 成本 == 换手率 × 单次成本（逐日对拍）", h_cost_is_turnover_times_unit),
    ("F 最小截面 20", f_min_cross_section),
    ("G winsorize 1%/99%", g_winsorize),
]


def main() -> int:
    print("=" * 78)
    print("P-A.3 回测口径自证")
    print("=" * 78)
    for name, fn in CHECKS:
        check(name, fn)

    print("\n" + "=" * 78)
    print("真实数据：ts_delta(close, 5)（2019-01 ~ 2023-12）")
    print("=" * 78)
    from engine import dsl, ops
    from engine.panel import load_panel
    from engine.runner import load_pool_mask

    etf = pd.read_parquet("data/etf_list.parquet")
    codes = etf.loc[(etf["category"] == "股票") & (~etf["is_cross_border"].fillna(False).astype(bool)), "code"].tolist()
    panel = load_panel(codes=codes, start="2019-01-01", end="2023-12-31")
    pool = load_pool_mask("runs/RUN-001/pool_snapshot.parquet", panel)
    window_days = len(panel.dates)
    need = int(np.ceil(window_days * 0.85 - 1e-9))

    ast = dsl.compile_expr("ts_delta(close, 5)", n_codes=len(panel.codes))
    fac = ops.evaluate(ast, panel.data)

    # 【口径关键】P-A 卡：当日**池内** < 20 只 → 该日跳过。
    # 所以必须套池子 mask；不套等于把池外的票也算进截面，有效天数会虚高。
    res_nomask = evaluate.evaluate_factor(fac, panel, top_n=5, min_n=20)
    res = evaluate.evaluate_factor(fac, panel, mask=pool, top_n=5, min_n=20)
    bt = res["backtest"]

    print(f"窗口交易日      : {window_days}（G2 门槛 = {window_days} × 0.85 = {need}）")
    print(f"不套池子(错口径): {res_nomask['n_days']} 天  ← 会把池外标的算进截面")
    print(f"套池子(正确口径): {res['n_days']} 天  "
          f"{'≥ ' + str(need) + ' ✅' if res['n_days'] >= need else '< ' + str(need) + ' ❌'}")
    print(f"IC 均值         : {res['ic_mean']:+.5f}")
    print(f"RankIC 均值     : {res['rank_ic_mean']:+.5f}")
    print(f"换手率(均值)    : {bt['turnover_mean']:.3f}")
    print(f"扣成本累计收益  : {bt['cost_adj_ret']:+.4f}")

    ok = res["n_days"] >= need
    RESULTS.append(("真实数据 有效天数 >= 窗口×0.85（套池子口径）", ok,
                    f"{res['n_days']}/{window_days} = {res['n_days']/window_days:.1%}，门槛 {need}"))

    passed = sum(1 for _, ok_, _ in RESULTS if ok_)
    print("\n" + "-" * 78)
    print(f"{passed}/{len(RESULTS)} PASS")
    for name, ok_, msg in RESULTS:
        if not ok_:
            print(f"  FAIL {name}: {msg}")
    return 0 if passed == len(RESULTS) else 1


if __name__ == "__main__":
    sys.exit(main())
