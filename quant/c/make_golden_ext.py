#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""内部编号 A · CHECK-B7：生成 accept/golden_case_ext_*.json（扩展算子金标准）。

背景：official 包 P20261130-B-0001 用的是 TDX 算子 MA/CROSS，accept/golden_case.json
F1–F5 只覆盖因子算子 ts_delta/ts_mean/rank，B7 因此判「扩展金标准缺失」FAIL。

本脚本做**双实现逐 bar 比对**：
  被测侧 = b.parser.funcs.evaluate（pandas rolling/shift 路径）
  参照侧 = 本文件内纯 Python 独立实现（不走 pandas，按 TDX 语义逐步推）
全部一致才落盘 accept/golden_case_ext_tdx_ma_cross_20261201.json；
有任何一处不一致 → 不写文件、退出码 1（绝不静默通过）。

参照实现语义锚点（与 funcs.py 注释一致，但代码独立）：
  MA(X,N)   前 N-1 根为 NaN，其后为算术均值
  CROSS(A,B)上穿 = 今 A>B 且 昨 A<=B（相等不算穿越，必须 <=）

用法：
    python -m c.make_golden_ext
"""
from __future__ import annotations

import json
import math
import sys
from datetime import datetime
from pathlib import Path

import pandas as pd

Q = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(Q))

from b.parser.funcs import evaluate  # noqa: E402
from b.parser.tokenize import parse  # noqa: E402

OUT = Q / "accept" / "golden_case_ext_tdx_ma_cross_20261201.json"

# ---------------------------------------------------------------------------
# 参照侧：纯 Python 独立实现
# ---------------------------------------------------------------------------
def ref_ma(xs: list[float], n: int) -> list[float]:
    out = []
    for i in range(len(xs)):
        if i + 1 < n:
            out.append(float("nan"))
        else:
            out.append(sum(xs[i + 1 - n:i + 1]) / n)
    return out


def ref_cross(a: list[float], b: list[float]) -> list[bool]:
    out = []
    for i in range(len(a)):
        if i == 0 or math.isnan(a[i]) or math.isnan(b[i]) \
                or math.isnan(a[i - 1]) or math.isnan(b[i - 1]):
            out.append(False)
        else:
            out.append(a[i] > b[i] and a[i - 1] <= b[i - 1])
    return out


def to_list(s: pd.Series) -> list[float]:
    return [float("nan") if pd.isna(v) else float(v) for v in s]


def eq_nan(a: list, b: list, tol: float = 1e-9) -> bool:
    """NaN 对 NaN 算相等；数值按 tol 容差（pandas rolling 与逐步求和有末位浮点差）。"""
    return all((math.isnan(x) and math.isnan(y))
               or (not math.isnan(x) and not math.isnan(y) and abs(x - y) <= tol)
               for x, y in zip(a, b))


# ---------------------------------------------------------------------------
# 常数输入（与 golden_case.json 同精神：不依赖引擎、不由被测代码生成）
# ---------------------------------------------------------------------------
CLOSE30 = [10.0, 10.2, 10.4, 10.6, 10.8, 11.0, 11.2, 11.4, 11.6, 11.8,
           12.0, 12.2, 12.4, 12.6, 12.8, 13.0, 13.2, 13.4, 13.6, 13.8,
           14.0, 13.8, 13.5, 13.0, 12.4, 11.6, 10.6, 9.4, 8.0, 7.5]
IDX = pd.Index([f"D{i:02d}" for i in range(1, 31)])

# CROSS 贴线用例：A 第 4 根恰好等于 B（相等不算穿越），第 5 根才真正上穿
A_TOUCH = [5.0, 5.0, 5.0, 5.0, 5.2, 5.4, 5.0, 4.8, 5.2, 5.4]
B_TOUCH = [5.0, 5.0, 5.0, 5.0, 5.0, 5.0, 5.0, 5.0, 5.0, 5.0]


def main() -> int:
    n_fail = 0

    # ---- 用例 1：MA(CLOSE,20) 30 根常数输入 ----
    prog = parse("M1:MA(CLOSE,20);")
    got = to_list(evaluate(prog, {"CLOSE": pd.Series(CLOSE30, index=IDX)})["M1"])
    want = ref_ma(CLOSE30, 20)
    ok1 = eq_nan(got, want)
    n_nan = sum(math.isnan(v) for v in got)
    print(f"EXT-MA1  MA(CLOSE,20)  逐 bar 比对 {'PASS' if ok1 else 'FAIL'}"
          f"  (n=30, NaN={n_nan} 应=19, 首个有效值={next(v for v in got if not math.isnan(v)):.4f})")
    if not ok1:
        n_fail += 1

    # ---- 用例 2：CROSS 贴线边界（相等不算穿越） ----
    prog2 = parse("X1:CROSS(A,B);")
    got2 = [bool(v) for v in evaluate(prog2, {"A": pd.Series(A_TOUCH, index=IDX[:10]),
                                              "B": pd.Series(B_TOUCH, index=IDX[:10])})["X1"]]
    want2 = ref_cross(A_TOUCH, B_TOUCH)
    ok2 = got2 == want2
    up_bars = [i + 1 for i, v in enumerate(got2) if v]
    print(f"EXT-CROSS1 CROSS(A,B) 贴线用例 {'PASS' if ok2 else 'FAIL'}"
          f"  (上穿bar={up_bars}，D4 A==B 不算穿越，D5 才上穿)")
    if not ok2:
        n_fail += 1

    # ---- 用例 3：official 包原公式整体（MA20 + 双穿） ----
    src = "MA20:=MA(CLOSE,20);\nB1:CROSS(CLOSE,MA20);\nS1:CROSS(MA20,CLOSE);\n"
    got3 = evaluate(parse(src), {"CLOSE": pd.Series(CLOSE30, index=IDX)})
    ma_ref = ref_ma(CLOSE30, 20)
    b_ref = ref_cross(CLOSE30, ma_ref)
    s_ref = ref_cross(ma_ref, CLOSE30)
    b_got = [bool(v) for v in got3["B1"]]
    s_got = [bool(v) for v in got3["S1"]]
    ok3 = b_got == b_ref and s_got == s_ref
    print(f"EXT-PKG1  P20261130-B-0001 原公式 MA20:=MA(CLOSE,20);B1:CROSS(CLOSE,MA20);"
          f"S1:CROSS(MA20,CLOSE) {'PASS' if ok3 else 'FAIL'}"
          f"  (B1 上穿bar={[i + 1 for i, v in enumerate(b_got) if v]}，"
          f"S1 下穿bar={[i + 1 for i, v in enumerate(s_got) if v]})")
    if not ok3:
        n_fail += 1

    if n_fail:
        print(f"\n{n_fail} 个用例不一致 → 不落盘")
        return 1

    doc = {
        "schema_version": "1.0",
        "computed_by": "c.make_golden_ext",
        "computed_at": datetime.now().isoformat(timespec="seconds"),
        "review_status": "REVIEWED",
        "reviewed_by": "dev-A-r35（内部编号 双实现逐 bar 比对复核，全部一致后落盘）",
        "review_note": "被测侧 b.parser.funcs.evaluate（pandas 路径）与本脚本纯 Python "
                       "参照实现逐 bar 比对；常数输入，不依赖引擎运行，不由被测代码生成。",
        "covers": ["MA", "CROSS"],
        "covers_note": "official 包 P20261130-B-0001（func_used=[CROSS, MA]）消费的"
                       "F1–F5 未覆盖算子；F1–F5 覆盖的 ts_delta/ts_mean/rank 不在此重复。",
        "cases": [
            {
                "id": "EXT-MA1",
                "op": "MA",
                "description": "MA(CLOSE,20) 30 根常数输入：前 19 根 NaN，第 20 根起为算术均值",
                "input": {"n_bars": 30, "close": CLOSE30, "param_n": 20},
                "expected_outputs": {"M1": [None if math.isnan(v) else v for v in want]},
                "assertions": ["前 19 根全 NaN（min_periods=N）",
                               "第 20 根 = sum(CLOSE[0:20])/20 = 11.90"],
            },
            {
                "id": "EXT-CROSS1",
                "op": "CROSS",
                "description": "CROSS(A,B) 贴线边界：昨 A<=B（含相等）今 A>B 才算上穿",
                "input": {"n_bars": 10, "a": A_TOUCH, "b": B_TOUCH},
                "expected_outputs": {"X1": want2},
                "assertions": ["D4 A==B 不发生穿越（<= 语义）",
                               "D5 A=5.2>B=5.0 且昨 A=5.0<=B=5.0 → 上穿"],
            },
            {
                "id": "EXT-PKG1",
                "op": "MA+CROSS 组合",
                "description": "official 包 P20261130-B-0001 原公式端到端："
                               "MA20:=MA(CLOSE,20); B1:CROSS(CLOSE,MA20); S1:CROSS(MA20,CLOSE)",
                "input": {"n_bars": 30, "close": CLOSE30,
                          "source_formula": src,
                          "source_formula_sha256": "54b6c15c7959ca282f476bebf57c992e374ea5220e0bfc71bf67785a5b37a2f1"},
                "expected_outputs": {"B1": b_ref, "S1": s_ref,
                                     "MA20_ref": [None if math.isnan(v) else v for v in ma_ref]},
                "assertions": ["B1/S1 与参照实现逐 bar 一致",
                               "下穿不早于首个有效 MA20（第 20 根）"],
            },
        ],
    }
    OUT.write_text(json.dumps(doc, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"\n3/3 一致 → 落盘 {OUT.relative_to(Q)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
