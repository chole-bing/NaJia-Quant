"""P-A.2 强制自检：8 条断言，任一失败即中止。

跑法：python -m engine._selftest
通过输出 "8/8 PASS"。

断言清单（P-A 卡 §三 P-A.2）：
  1 ts_mean(close,5) 与 pandas rolling(5).mean() 逐值误差 < 1e-9
  2 rank(ts_delta(close,5)) 可解析，算子数=2、depth=2；rank 收到单标的时序向量时拒绝
  3 future / shift(-1) / 负向位移被拒绝
  4 算子数 13 或 depth 7 被拒绝
  5 同一表达式跑两次 rank_ic_mean 完全相同
  6 线性上涨价格下 ts_delta(close,1) 恒等于每日涨幅
  7 除权案例：复权后 < 2%，不复权 > 20%
  8 复权因子缺失两子例：(a) 整列 null 不丢票 (b) 中间断 3 日不造假跳变
"""
from __future__ import annotations

import sys
import traceback

import numpy as np
import pandas as pd

from . import dsl, evaluate, ops
from .panel import apply_adjust


# ------------------------------------------------------------ 工具 ----

def make_panel(n_days: int = 160, n_codes: int = 8, seed: int = 0,
               drift: float = 0.0, vol: float = 0.012) -> dict[str, pd.DataFrame]:
    rng = np.random.default_rng(seed)
    dates = pd.bdate_range("2020-01-01", periods=n_days)
    codes = [f"s{i:02d}" for i in range(n_codes)]
    rets = rng.normal(drift, vol, (n_days, n_codes))
    close = pd.DataFrame(10.0 * np.exp(np.cumsum(rets, axis=0)), index=dates, columns=codes)
    open_ = close.shift(1).fillna(close.iloc[0]) * (1.0 + rng.normal(0, 0.001, close.shape))
    vol_ = pd.DataFrame(rng.integers(10_000, 100_000, close.shape), index=dates, columns=codes)
    return {
        "open": open_, "high": close * 1.01, "low": close * 0.99, "close": close,
        "preclose": close.shift(1).fillna(close.iloc[0]),
        "volume": vol_.astype(float), "amount": vol_ * close,
        "turn": pd.DataFrame(rng.uniform(0.1, 5.0, close.shape), index=dates, columns=codes),
        "pct_chg": close.pct_change(fill_method=None) * 100,
    }


class Check:
    def __init__(self, n: int, title: str):
        self.n = n
        self.title = title

    def __enter__(self):
        return self

    def __exit__(self, et, ev, tb):
        if et is None:
            print(f"[{self.n}/8] PASS  {self.title}")
            RESULTS.append((self.n, self.title, True, ""))
        else:
            msg = f"{et.__name__}: {ev}"
            print(f"[{self.n}/8] FAIL  {self.title}\n         {msg}")
            RESULTS.append((self.n, self.title, False, msg))
        return True  # 吞掉异常，继续跑后面的断言


RESULTS: list[tuple[int, str, bool, str]] = []


# ------------------------------------------------------------ 断言 ----

def check_1() -> None:
    with Check(1, "ts_mean(close,5) 与 pandas rolling(5).mean() 逐值误差 < 1e-9"):
        data = make_panel(n_days=120, n_codes=6)
        ast = dsl.compile_expr("ts_mean(close, 5)", n_codes=6)
        out = ops.evaluate(ast, data)
        ref = data["close"].rolling(5).mean()
        diff = (out - ref).abs().max().max()
        assert diff < 1e-9, f"最大误差 {diff}"
        assert out.iloc[:4].isna().all().all(), "前 4 行必须保留 NaN，不得 fillna"
        assert out.iloc[4:].notna().all().all(), "第 5 行起应全部有值"


def check_2() -> None:
    with Check(2, "rank(ts_delta(close,5)) 可解析且 ops=2/depth=2；rank 拒绝单标的时序向量"):
        ast = dsl.compile_expr("rank(ts_delta(close, 5))", n_codes=50)
        assert dsl.count_ops(ast) == 2, f"算子数 {dsl.count_ops(ast)}"
        assert dsl.depth_of(ast) == 2, f"depth {dsl.depth_of(ast)}"

        # 单标的时序向量：截面只有 1 只票 → 解析/编译期拒绝
        try:
            dsl.compile_expr("rank(ts_delta(close, 5))", n_codes=1)
        except dsl.RankInputError:
            pass
        else:
            raise AssertionError("rank 收到单标的时序向量却未被拒绝")

        # 常量入参同样不是截面
        try:
            dsl.compile_expr("rank(0.5)", n_codes=50)
        except dsl.RankInputError:
            pass
        else:
            raise AssertionError("rank(常量) 却未被拒绝")

        # rank 值域必须 0–1，不是 1..N 序号
        data = make_panel(n_days=30, n_codes=10)
        r = ops.evaluate(dsl.compile_expr("rank(close)", n_codes=10), data)
        assert abs(float(r.min().min()) - 0.0) < 1e-12, f"rank 最小值 {r.min().min()}"
        assert abs(float(r.max().max()) - 1.0) < 1e-12, f"rank 最大值 {r.max().max()}"


def check_3() -> None:
    with Check(3, "future / shift(-1) / 负向位移被拒绝"):
        bad = [
            "future",                       # 裸标识符
            "future(close)",                # 伪装成函数
            "shift(close, 1)",              # 位移函数
            "shift(close, -1)",             # 负向位移
            "ref(close, 1)",                # 同族未来函数
            "delay(close, 2)",
            "ts_delta(close, -5)",          # 负窗口
        ]
        for e in bad:
            try:
                dsl.compile_expr(e, n_codes=10)
            except dsl.DSLError:
                continue
            raise AssertionError(f"表达式未被拒绝：{e!r}")


def check_4() -> None:
    with Check(4, "算子数 13 / depth 7 被拒绝"):
        deep = "abs(" * 7 + "close" + ")" * 7
        try:
            dsl.compile_expr(deep)
        except dsl.ComplexityError:
            pass
        else:
            raise AssertionError(f"depth 7 未被拒绝：{deep}")

        x1 = "ts_corr(close, open, 5)"
        x3 = f"ts_corr({x1}, {x1}, 5)"
        x7 = f"ts_corr({x3}, {x3}, 5)"
        x5 = f"ts_corr({x3}, {x1}, 5)"
        expr13 = f"ts_corr({x7}, {x5}, 5)"

        ast = dsl.parse_raw(expr13)  # 只解析，用来核对对照组本身确实「ops=13 且 depth 合法」
        n_ops, dep = dsl.count_ops(ast), dsl.depth_of(ast)
        assert n_ops == 13, f"构造的表达式算子数应为 13，实际 {n_ops}"
        assert dep <= dsl.MAX_DEPTH, f"该对照组 depth 应 <= 6，实际 {dep}"
        try:
            dsl.compile_expr(expr13)
        except dsl.ComplexityError:
            pass
        else:
            raise AssertionError(f"算子数 13 未被拒绝（ops={n_ops}, depth={dep}）")


def check_5() -> None:
    with Check(5, "同一表达式跑两次 rank_ic_mean 完全相同（哈希一致）"):
        data = make_panel(n_days=160, n_codes=8, seed=42)
        ast = dsl.compile_expr("rank(ts_delta(close, 5))", n_codes=8)
        ret = evaluate.forward_return(data["open"])

        f1 = ops.evaluate(ast, data)
        f2 = ops.evaluate(ast, data)
        assert f1.equals(f2), "两次求值的因子面板不一致"

        r1 = evaluate.rank_ic_series(f1, ret, min_n=2)
        r2 = evaluate.rank_ic_series(f2, ret, min_n=2)
        m1, m2 = float(r1.mean()), float(r2.mean())
        assert m1 == m2, f"rank_ic_mean 两次不同：{m1!r} vs {m2!r}"
        assert np.isfinite(m1), "rank_ic_mean 不是有限值"

        h1 = pd.util.hash_pandas_object(f1, index=True).sum()
        h2 = pd.util.hash_pandas_object(f2, index=True).sum()
        assert h1 == h2, f"因子面板哈希不同：{h1} vs {h2}"


def check_6() -> None:
    with Check(6, "线性上涨假数据下 ts_delta(close,1) 恒等于每日涨幅"):
        n = 30
        dates = pd.bdate_range("2020-01-01", periods=n)
        slope = 0.37
        prices = 10.0 + slope * np.arange(n, dtype=float)
        close = pd.DataFrame({f"c{i}": prices * (1 + 0.1 * i) for i in range(4)}, index=dates)
        data = {"close": close}

        # 注意：P-A 卡断言 6 指定 n=1，而 §四 的窗口白名单是 {2,3,5,...}（不含 1）。
        # 本条测的是算子语义（绝对差，不是收益率），故直接调用算子；
        # 随后再用 n=2 走一遍完整 DSL 编译路径，确保白名单内的窗口同样正确。
        out = ops.ts_delta(close, 1)

        assert out.iloc[0].isna().all(), "第 1 行应为 NaN（shift(1)）"
        expected = close.diff()
        diff = (out.iloc[1:] - expected.iloc[1:]).abs().max().max()
        assert diff < 1e-9, f"与每日涨幅最大误差 {diff}"

        # 方向没搞反：线性上涨下绝对差是常数，收益率才会逐日递减
        daily = out.iloc[1:].to_numpy()
        for j in range(daily.shape[1]):
            col = daily[:, j]
            assert np.allclose(col, col[0]), f"第 {j} 列在线性上涨下不是常数 → 被实现成收益率了"
        pct = close.pct_change(fill_method=None).iloc[-1, 0]
        assert not np.isclose(daily[-1, 0], pct), "ts_delta 返回了收益率，应为绝对差"

        # 同语义走 DSL（窗口 2 在白名单内）
        ast2 = dsl.compile_expr("ts_delta(close, 2)", n_codes=4)
        out2 = ops.evaluate(ast2, data)
        diff2 = (out2 - close.diff(2)).abs().max().max()
        assert diff2 < 1e-9, f"DSL ts_delta(close,2) 与 close.diff(2) 误差 {diff2}"


def check_7() -> None:
    with Check(7, "除权案例：复权后该日涨跌幅 < 2%，不复权 > 20%"):
        # 10 → 7.5 是 -25% 的除权跳空；adj_factor 由 1.0 跳到 1.3333
        n = 6
        dates = pd.date_range("2021-01-04", periods=n, freq="B")
        raw = [10.0, 10.0, 10.0, 7.5, 7.5, 7.5]
        adj = [1.0, 1.0, 1.0, 4.0 / 3.0, 4.0 / 3.0, 4.0 / 3.0]
        close = pd.DataFrame({"sh510300": raw}, index=dates)
        adjf = pd.DataFrame({"sh510300": adj}, index=dates)

        out = apply_adjust({"close": close, "adj_factor": adjf})
        adj_close = out["close"]

        ret_adj = adj_close["sh510300"].pct_change(fill_method=None).iloc[3]
        ret_raw = close["sh510300"].pct_change(fill_method=None).iloc[3]

        assert abs(ret_adj) < 0.02, f"复权后除权日涨跌幅 {ret_adj:.4f} 应 < 2%"
        assert abs(ret_raw) > 0.20, f"不复权涨跌幅 {ret_raw:.4f} 应 > 20%（对照）"


def check_8() -> None:
    with Check(8, "复权因子缺失：(a) 整列 null 不丢票，(b) 中间断 3 日不造假跳变"):
        # ---- (a) 整列 null ----
        n = 40
        dates = pd.bdate_range("2021-03-01", periods=n)
        rng = np.random.default_rng(3)
        px_a = 10.0 * np.exp(np.cumsum(rng.normal(0, 0.01, n)))
        px_b = 20.0 * np.exp(np.cumsum(rng.normal(0, 0.01, n)))
        close = pd.DataFrame({"shA": px_a, "shB": px_b}, index=dates)
        adjf = pd.DataFrame({"shA": 1.0, "shB": np.nan}, index=dates)  # shB 整列 null

        out = apply_adjust({"close": close, "adj_factor": adjf})
        assert out["close"]["shB"].notna().all(), "整列 null 的 ETF 复权后价格变成 NaN（会被静默剔除）"

        fac = ops.evaluate(dsl.compile_expr("ts_mean(close, 5)", n_codes=2),
                           {"close": out["close"]})
        assert fac["shB"].notna().sum() == n - 4, \
            f"shB 因子有效值 {fac['shB'].notna().sum()} 应等于 {n - 4}"
        assert np.allclose(fac["shB"].dropna(), out["close"]["shB"].rolling(5).mean().dropna())

        # ---- (b) 中间断 3 日 ----
        k = 7
        d2 = pd.date_range("2021-06-01", periods=k, freq="B")
        raw = [10.0, 7.5, 7.5, 7.5, 7.5, 7.5, 7.5]
        adj = [1.0, 4.0 / 3.0, 4.0 / 3.0, np.nan, np.nan, np.nan, 4.0 / 3.0]
        close2 = pd.DataFrame({"shC": raw}, index=d2)
        adj2 = pd.DataFrame({"shC": adj}, index=d2)

        fixed = apply_adjust({"close": close2, "adj_factor": adj2})["close"]
        rets = fixed["shC"].pct_change(fill_method=None).iloc[1:]
        assert rets.abs().max() < 0.02, \
            f"中间断 3 日复权后出现假跳变：最大涨跌幅 {rets.abs().max():.4f}"

        # 对照：若错误地 fillna(1.0) 而不 ffill，断档 3 日会造出 ~25% 假跳变
        f_bad = adj2["shC"].fillna(1.0) / adj2["shC"].ffill().fillna(1.0).iloc[-1]
        naive = close2["shC"] * f_bad
        bad_rets = naive.pct_change(fill_method=None).iloc[3:6]
        assert bad_rets.abs().max() > 0.20, \
            f"对照组（只 fillna 不 ffill）应出现 > 20% 假跳变，实际最大 {bad_rets.abs().max():.4f}"


def check_9() -> None:
    with Check(9, "审计追加：PBO 可计算（G6 不得恒 nan）"):
        from . import gates

        # 20 个候选 × 300 天，纯噪声：PBO 必须是有限值且落在 [0,1]
        rng = np.random.default_rng(7)
        mat = rng.normal(0.0, 0.01, (300, 20))
        v = gates.pbo_cscv(mat, n_blocks=16, max_combos=500)
        assert np.isfinite(v), f"PBO 返回 NaN（G6 会恒 fail）: {v!r}"
        assert 0.0 <= v <= 1.0, f"PBO 越界: {v}"

        # 真实收益矩阵规模（1214 天）也必须能算，不能因样本段不足返回 NaN
        big = rng.normal(0.0, 0.01, (1200, 8))
        v2 = gates.pbo_cscv(big, n_blocks=16, max_combos=300)
        assert np.isfinite(v2), f"长序列 PBO 返回 NaN: {v2!r}"

        # 单候选（K=1）无法做 CSCV → 允许 NaN，但必须显式
        one = gates.pbo_cscv(rng.normal(0, 0.01, (300, 1)), n_blocks=16)
        assert np.isnan(one), f"单候选应返回 NaN，实际 {one!r}"


def check_10() -> None:
    with Check(10, "审计 V1：已知 PBO 输入下 gate_g6 不返回 nan；未算时落 PENDING 而非 FAIL"):
        from . import gates

        # 已知输入：pbo=0.20 < 0.40 → G6 必须判过，且 value 就是 0.20（finite）
        g = gates._g6(gates.GateContext(pbo_value=0.20))
        assert np.isfinite(g.value) and g.value == 0.20, f"G6 value 异常: {g.value!r}"
        assert g.passed is True, f"pbo=0.2 应判过，实际 passed={g.passed!r}"

        # 超线：pbo=0.55 → 必须判不过
        g_bad = gates._g6(gates.GateContext(pbo_value=0.55))
        assert g_bad.passed is False, "pbo=0.55 应判不过"

        # 未算（跑批途中）：必须是 PENDING / passed=null，不能是 False
        g_pending = gates._g6(gates.GateContext(pbo_value=float("nan")))
        assert g_pending.status == "PENDING", f"未算时应为 PENDING，实际 {g_pending.status}"
        assert g_pending.passed is None, f"PENDING 的 passed 必须为 null，实际 {g_pending.passed!r}"
        assert gates.all_passed([g_pending] * 7) is False, "PENDING 不得算作通过"


# ------------------------------------------------------------ 主流程 ----

def main() -> int:
    print("=" * 78)
    print("P-A.2 引擎自检（P-A 卡 8 条 + 审计追加 2 条）")
    print("=" * 78)
    check_1()
    check_2()
    check_3()
    check_4()
    check_5()
    check_6()
    check_7()
    check_8()
    check_9()
    check_10()

    core = [r for r in RESULTS if r[0] <= 8]
    extra = [r for r in RESULTS if r[0] > 8]
    core_pass = sum(1 for _, _, ok, _ in core if ok)
    extra_pass = sum(1 for _, _, ok, _ in extra if ok)
    passed = core_pass + extra_pass
    print("-" * 78)
    print(f"P-A 卡 8 条: {core_pass}/8   审计追加: {extra_pass}/{len(extra)}   合计 {passed}/{len(RESULTS)}")
    if core_pass != 8 or extra_pass != len(extra):
        print("\n失败项：")
        for n, title, ok, msg in RESULTS:
            if not ok:
                print(f"  [{n}] {title}\n      {msg}")
        return 1
    print("8/8 PASS（+ 审计追加 2/2）")
    return 0


if __name__ == "__main__":
    sys.exit(main())
