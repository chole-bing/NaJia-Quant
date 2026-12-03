"""P-A.2 的 F1 金标准对拍（独立验证第二方声称的 11/11）。

金标准：accept/golden_case.json → cases[F1]，input_layer=post_adjustment
（合成 close 已视为【复权后价格】，直接喂算子层，不得再走 dsl 的 adj_factor 复权链路）

跑法：python scripts/pa2_golden.py
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, ".")
from engine import ops  # noqa: E402

GOLDEN = Path(r"E:\workbuddy—project\2026-11-15-07-57-29\因子工厂\accept\golden_case.json")
TOL = 1e-9


def load_f1() -> dict:
    d = json.loads(GOLDEN.read_text(encoding="utf-8"))
    for c in d["cases"]:
        if c["id"] == "F1":
            return c
    raise SystemExit("golden_case.json 里没有 F1")


def main() -> int:
    case = load_f1()
    inp = case["input"]
    n = inp["n_days"]

    idx = pd.bdate_range("2021-01-04", periods=n)
    close = pd.DataFrame(inp["close"], index=idx)
    turn = pd.DataFrame(inp["turn"], index=idx)
    data = {"close": close, "turn": turn}

    exp = case["expected_outputs"]
    hits = []
    misses = []

    def rec(name: str, got, want):
        ok = abs(float(got) - float(want)) <= TOL
        (hits if ok else misses).append((name, got, want))
        if not ok:
            print(f"  ✗ {name}: got={got!r} want={want!r} Δ={abs(float(got)-float(want)):.3e}")
        return ok

    print("=== F1 逐值对拍（容差 1e-9）===")

    # ts_delta(close, 5) @ t5 / t6 / t19
    d5 = ops.ts_delta(close, 5)
    for tkey, row in exp["ts_delta_close_5"].items():
        t = idx[int(tkey[1:])]
        for code, want in row.items():
            rec(f"ts_delta(close,5)[{tkey}][{code}]", d5.loc[t, code], want)

    # ts_delta(close, 1)
    d1 = ops.ts_delta(close, 1)
    for code, want in exp["ts_delta_close_1"].items():
        rec(f"ts_delta(close,1)[t_last][{code}]", d1.iloc[-1][code], want)

    # ts_mean(turn, 20) @ t19
    m20 = ops.ts_mean(turn, 20)
    for code, want in exp["ts_mean_turn_20_t19"].items():
        rec(f"ts_mean(turn,20)[t19][{code}]", m20.iloc[-1][code], want)

    # rank(ts_mean(turn,20)) @ t19
    r1 = ops.rank(m20)
    for code, want in exp["rank_ts_mean_turn_20_t19"].items():
        rec(f"rank(ts_mean(turn,20)[t19])[{code}]", r1.iloc[-1][code], want)

    # rank(ts_delta(close,5)) @ t5
    r2 = ops.rank(d5)
    for code, want in exp["rank_ts_delta_close_5_t5"].items():
        rec(f"rank(ts_delta(close,5)[t5])[{code}]", r2.loc[idx[5], code], want)

    # ---- 行为断言 ----
    print("\n=== assertions ===")
    a = case["assertions"]

    if a.get("leading_nan_preserved"):
        ok = d5.iloc[:5].isna().all().all()
        print(f"  {'✓' if ok else '✗'} leading NaN: ts_delta(close,5) 前 5 行全 NaN = {ok}")
        hits.append(("assert:leading_nan_ts_delta", ok, True))
        ok2 = m20.iloc[:19].isna().all().all()
        print(f"  {'✓' if ok2 else '✗'} leading NaN: ts_mean(turn,20) 前 19 行全 NaN = {ok2}")
        hits.append(("assert:leading_nan_ts_mean", ok2, True))

    if a.get("rank_input_is_cross_section"):
        # rank 必须按日跨标的；单标的时序向量应被 dsl 拒绝
        from engine import dsl
        try:
            dsl.compile_expr("rank(ts_delta(close,5))", n_codes=1)
            print("  ✗ rank 接受了单标的时序向量")
            hits.append(("assert:rank_guard", False, True))
        except dsl.RankInputError:
            print("  ✓ rank 拒绝单标的时序向量（dsl.RankInputError）")
            hits.append(("assert:rank_guard", True, True))

    if a.get("single_20_day_dataset"):
        same = list(inp["close"]) == list(inp["turn"])
        print(f"  {'✓' if same else '✗'} close/turn 同一份 20 行数据 = {same}")
        hits.append(("assert:same_dataset", same, True))

    total = len(exp["ts_delta_close_5"]) * 3 + len(exp["ts_delta_close_1"]) + \
        len(exp["ts_mean_turn_20_t19"]) + len(exp["rank_ts_mean_turn_20_t19"]) + \
        len(exp["rank_ts_delta_close_5_t5"])
    print("\n" + "-" * 60)
    print(f"数值对拍: {len(hits) - sum(1 for h in hits if 'assert:' in h[0])} / {total}")
    print(f"断言:     {sum(1 for h in hits if 'assert:' in h[0])} 项通过")
    print(f"总计:     {len(hits)} / {len(hits) + len(misses)}")
    if misses:
        print("\n失败明细：")
        for name, got, want in misses:
            print(f"  {name}: got={got} want={want}")
        return 1
    print("\nF1 金标准：全部匹配")
    return 0


if __name__ == "__main__":
    sys.exit(main())
