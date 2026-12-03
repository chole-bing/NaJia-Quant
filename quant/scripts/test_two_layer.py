# -*- coding: utf-8 -*-
"""两层结构（阶梯 × 波动率）+ 容差带 在 decision 层的控制组。

为什么要单独一组：`test_exposure_trim.py` 的 14 组只覆盖阶梯；第一层接进来以后，
最容易出的错是「开了波动率层但没给值 → 静默当 1.0」，那样等于没开。
本组把这条钉死，并验容差带在 decision 里真的能"按住"敞口。

跑法：.venv/Scripts/python.exe scripts/test_two_layer.py
"""
from __future__ import annotations

import sys
from pathlib import Path

QUANT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(QUANT))

from d.gate.exposure import ThrottleConfigError, effective_limits  # noqa: E402

LIM = {"max_symbol_pos": 0.20, "max_industry_pos": 0.40}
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


def thr(mode="trim", enabled=True, vol_enabled=None):
    t = {"enabled": enabled, "mode": mode}
    if vol_enabled is not None:
        t["vol_layer"] = {"enabled": vol_enabled, "target_vol": 0.20, "floor": 0.25}
    return t


def raises(fn, exc=ThrottleConfigError):
    try:
        fn()
    except exc:
        return True
    except Exception:
        return False
    return False


def main() -> int:
    # ① 波动率层关闭：与只有阶梯时完全一致（0.90 → λ 表 0.85）
    lim, dec = effective_limits(LIM, thr(vol_enabled=False), f_raw=0.90, holdings_n=10)
    ok("① 波动率层关闭 → min(硬顶0.40, λ0.85)=0.40", abs(lim["max_industry_pos"] - 0.40) < 1e-9,
       str(lim["max_industry_pos"]))
    ok("①-b 关闭时 decision 不带 two_layer", "two_layer" not in dec, str(sorted(dec)))

    # ② 开了波动率层却没给值 → 抛错（不许当 1.0）
    ok("② vol_exp=None 必抛", raises(lambda: effective_limits(
        LIM, thr(vol_enabled=True), f_raw=0.90, holdings_n=10)))

    # ③ 两层相乘：0.30 × 0.50 = 0.15
    lim, dec = effective_limits(LIM, thr(vol_enabled=True), f_raw=0.90, vol_exp=0.50, holdings_n=10)
    ok("③ 0.85 × 0.50 = 0.425 → 被硬顶按在 0.40", abs(lim["max_industry_pos"] - 0.40) < 1e-9,
       str(lim["max_industry_pos"]))
    ok("③-b 凭证带两层实数", dec.get("two_layer") is True and dec.get("combined") == 0.425,
       str(dec.get("combined")))

    # ④ 波动率层撞下限 0.25：0.85 × 0.25 = 0.2125（不低于 21.25%，不是清仓）
    lim, _ = effective_limits(LIM, thr(vol_enabled=True), f_raw=0.90, vol_exp=0.25, holdings_n=10)
    ok("④ 撞下限仍留 21.25% 仓位（非清仓）", abs(lim["max_industry_pos"] - 0.2125) < 1e-9,
       str(lim["max_industry_pos"]))

    # ⑤ 容差带按住：λ 表下 L3=0.85，但被行业硬顶 0.40 按住；目标 0.40、现状 0.39（差 1pp）→ 不动手
    lim, dec = effective_limits(LIM, thr(vol_enabled=False), f_raw=0.90,
                                vol_exp=None, current_exposure=0.39, holdings_n=10)
    ok("⑤ 差 1pp 被容差带按住", abs(lim["max_industry_pos"] - 0.39) < 1e-9
       and dec.get("held_by_tolerance") is True, str(lim["max_industry_pos"]))
    ok("⑤-b 凭证说明未执行的理由", "抖动" in str(dec.get("rebalance", {}).get("reason")),
       str(dec.get("rebalance", {}).get("reason")))

    # ⑥ 容差带放行：现状 0.10 → 目标 0.40（30pp）→ 动手
    lim, dec = effective_limits(LIM, thr(vol_enabled=False), f_raw=0.90,
                                current_exposure=0.10, holdings_n=10)
    ok("⑥ 差 30pp 正常执行", abs(lim["max_industry_pos"] - 0.40) < 1e-9
       and dec.get("held_by_tolerance") is None, str(lim["max_industry_pos"]))

    # ⑦ 总开关关闭时，即使传了 vol_exp 也原样返回（零行为变化）
    lim, dec = effective_limits(LIM, thr(enabled=False, vol_enabled=True), f_raw=0.90, vol_exp=0.50, holdings_n=10)
    ok("⑦ enabled=false 时忽略波动率层", abs(lim["max_industry_pos"] - 0.40) < 1e-9 and dec is None,
       f"{lim['max_industry_pos']} dec={dec}")

    print(f"\n合计 PASS {PASS} / FAIL {FAIL}")
    return 0 if FAIL == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
