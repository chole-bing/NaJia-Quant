# -*- coding: utf-8 -*-
"""第一层波动率目标 + 两层相乘 的控制组（HR-103 must_do 2）。

跑法：.venv/Scripts/python.exe scripts/test_vol_target.py
退出码：0 全过 / 1 有组不符
"""
from __future__ import annotations

import math
import sys
from pathlib import Path

import numpy as np
import pandas as pd

QUANT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(QUANT))

from d.gate.vol_target import (CAP, FLOOR, VolDataMissing, combine,  # noqa: E402
                               load_index_closes, realized_vol, vol_exposure)

PASS = 0
FAIL = 0


def ok(name, cond, extra=""):
    global PASS, FAIL
    if cond:
        PASS += 1
        print(f"[PASS] {name}" + (f" — {extra}" if extra else ""))
    else:
        FAIL += 1
        print(f"[FAIL] {name}" + (f" — {extra}" if extra else ""))


def raises(fn, exc=VolDataMissing):
    try:
        fn()
    except exc:
        return True
    except Exception:
        return False
    return False


def main() -> int:
    # ① 波动率计算：造一条日波动恰好 1% 的序列（对数收益 = 0.01 恒定）
    # 收益在 +1% / -1% 之间交替：std ≈ 1%，年化 ≈ 15.9%。
    # 注意不能写成「每天都 +1%」——那是零波动（std=0），首版控制组就是这么写错的，
    # 结果算出来 0.000000，被这条断言当场抓住。
    n = 80
    rets = [0.01 if i % 2 == 0 else -0.01 for i in range(n)]
    closes = pd.Series([100.0 * math.exp(sum(rets[: i + 1])) for i in range(n)])
    v = realized_vol(closes, window=20).dropna()
    expect = 0.01 * math.sqrt(252)
    ok("① 日收益 ±1% 交替 → 年化波动 ≈15.9%", abs(float(v.iloc[-1]) - expect) < 0.01,
       f"{float(v.iloc[-1]):.4f} vs {expect:.4f}")
    ok("①-b 前 20 个点必须是 NaN（不许 expand 填满）", int(realized_vol(closes, 20).isna().sum()) == 20,
       str(int(realized_vol(closes, 20).isna().sum())))

    # ② 波动大 → 敞口小，且方向单调
    lo = vol_exposure(0.10)   # 年化 10% → 0.20/0.10 = 2.0 → 被 CAP 截到 1.0
    hi = vol_exposure(0.80)   # 年化 80% → 0.25 → 撞 FLOOR
    ok("② 低波动封顶 1.0、高波动封底 0.25", lo == CAP and hi == FLOOR, f"lo={lo} hi={hi}")

    # ③ 下界 0.25 是硬线：波动再大也不许更低（这就是「不许隐性清仓」）
    ok("③ 极端波动仍 ≥0.25", vol_exposure(5.0) == FLOOR, str(vol_exposure(5.0)))

    # ④ NaN / None / 0 不许当 1.0
    ok("④-a realized=None 必抛", raises(lambda: vol_exposure(None)))
    ok("④-b realized=0 必抛", raises(lambda: vol_exposure(0.0)))
    ok("④-c realized=NaN 必抛", raises(lambda: vol_exposure(float("nan"))))

    # ⑤ 两层相乘：任一缺层必抛（不许当 1.0）
    ok("⑤-a 缺一层必抛", raises(lambda: combine(0.30, None)))
    ok("⑤-b 正常相乘", combine(0.30, 0.80) == 0.24, str(combine(0.30, 0.80)))

    # ⑥ 两层相乘的连续性：阶梯不变、波动率连续变 → 结果连续变，不跳格
    series = [combine(0.30, v_) for v_ in (0.500, 0.499, 0.498, 0.497)]
    gaps = [abs(a - b) for a, b in zip(series, series[1:])]
    ok("⑥ 波动率微变时组合敞口不跳变（差 <0.001）", max(gaps) < 0.001, str([round(x, 5) for x in gaps]))

    # ⑦ 真数据能读且末行是交易日
    try:
        df = load_index_closes("sh000300")
        ok("⑦ sh000300 缓存可读", len(df) > 200, f"{len(df)} 行 / 末行 {str(df['date'].iloc[-1])[:10]}")
    except VolDataMissing as exc:
        ok("⑦ sh000300 缓存可读", False, str(exc))

    # ⑧ 缺文件必须抛（不许返回空序列算出 NaN 再当 0）
    ok("⑧ 缺指数文件必抛", raises(lambda: load_index_closes("sh999999", QUANT / "d" / "data" / "_nope.parquet")))

    # ⑨ 负价格必抛（对数收益无定义）
    bad = pd.Series([100.0, 99.0, -1.0, 98.0, 97.0])
    ok("⑨ 收盘价出现负值必抛", raises(lambda: realized_vol(bad, window=2)))

    print(f"\n合计 PASS {PASS} / FAIL {FAIL}")
    return 0 if FAIL == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
