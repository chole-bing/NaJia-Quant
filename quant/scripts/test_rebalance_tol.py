# -*- coding: utf-8 -*-
"""容差带控制组（HR-103 acceptance ④ 的配套）：证明「抖动该被挡住、该动的没被挡」。

跑法：.venv/Scripts/python.exe scripts/test_rebalance_tol.py
退出码：0 全过 / 1 有组不符
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from d.gate.rebalance import (RebalanceInputError, plan_delta,  # noqa: E402
                              should_rebalance)

PASS = 0
FAIL = 0


def ok(name: str, cond: bool, extra: str = "") -> None:
    global PASS, FAIL
    if cond:
        PASS += 1
        print(f"[PASS] {name}" + (f" — {extra}" if extra else ""))
    else:
        FAIL += 1
        print(f"[FAIL] {name}" + (f" — {extra}" if extra else ""))


def raises(fn, exc=RebalanceInputError) -> bool:
    try:
        fn()
    except exc:
        return True
    except Exception:
        return False
    return False


def main() -> int:
    # ① 差 1pp（<2pp）→ 不动：这就是「档位在边界抖动」的形态
    ok("① 差 1pp 不调仓", should_rebalance(0.30, 0.31) is False)
    # ② 正好 2pp → 动手（边界含等号，否则 2pp 会永远卡住）
    ok("② 差正好 2pp 调仓", should_rebalance(0.30, 0.32) is True)
    # ③ 差 1.99pp → 不动（证明边界不是"约等于"）
    ok("③ 差 1.99pp 不调仓", should_rebalance(0.3000, 0.3199) is False)
    # ④ 大幅减仓（40% → 10%）必须动手
    ok("④ 40%→10% 必须减仓", should_rebalance(0.40, 0.10) is True)
    # ⑤ 未知现状 → 抛错，不许当 0 仓满买
    ok("⑤ current=None 必须抛错", raises(lambda: should_rebalance(None, 0.30)))
    # ⑥ 把百分数当小数传（30 而不是 0.30）→ 抛错，不许静默算成 1000% 差
    ok("⑥ 传 30 而不是 0.30 必须抛错", raises(lambda: should_rebalance(0.30, 30)))
    # ⑦ tol=0 → 抛错（tol=0 等于把容差带关掉，那是另一个决定，不许默默生效）
    ok("⑦ tol=0 必须抛错", raises(lambda: should_rebalance(0.30, 0.305, tol=0)))
    # ⑧ 凭证字段完整且方向正确
    d = plan_delta(0.40, 0.10)
    ok("⑧-a 凭证含 6 个字段", all(k in d for k in
                                 ("current", "target", "gap", "abs_gap", "tol", "act", "direction", "reason")),
       str(sorted(d)))
    ok("⑧-b 方向判为减仓且 gap 为负", d["direction"] == "减仓" and d["gap"] < 0, str(d["gap"]))
    ok("⑧-c reason 里带两个百分比", "%" in d["reason"] and d["reason"].count("%") >= 2, d["reason"])

    print(f"\n合计 PASS {PASS} / FAIL {FAIL}")
    return 0 if FAIL == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
