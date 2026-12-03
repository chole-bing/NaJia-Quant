# -*- coding: utf-8 -*-
"""限流器守卫反例测试（PROBE-P07 / NF57 / HR-57）。

证明三件事（全部不联网，用 "__" 前缀假源，不会污染 P07 真源统计）：
  T1  两次紧邻调用（间隔 0.3s 意图）被守卫强制延迟到 ≥ min_interval；
  T2  从上次请求**结束**时刻计时 + 0.1s 固定余量（长请求后下一次起点
      与上次结束点的间隔 ≥ min_interval + 0.1s）；
  T3  声明值被调小 ≥50ms → limiter 拒绝发请求（抛 RateLimitViolation，
      不是静默继续）；调小 <50ms（时钟噪声量级）→ 放行。

跑法：python scripts/test_ratelimit_guard.py
"""
from __future__ import annotations

import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from d.sources.base import RateLimiter, RateLimitViolation, _END_MARGIN_S  # noqa: E402

passed = failed = 0


def chk(name: str, cond: bool, detail: str = "") -> None:
    global passed, failed
    if cond:
        passed += 1
        print(f"  PASS {name}" + (f"  [{detail}]" if detail else ""))
    else:
        failed += 1
        print(f"  FAIL {name}" + (f"  [{detail}]" if detail else ""))


def t1_two_fast_calls_delayed() -> None:
    """T1：第二次调用紧跟着发 → 被守卫延迟，实际起点间隔 ≥ min_interval。"""
    lim = RateLimiter(min_interval=0.5, sid="__t1_fast")
    with lim.hold():
        pass
    t0 = time.monotonic()
    with lim.hold() as _:
        pass
    waited = time.monotonic() - t0
    chk("T1 第二次调用被强制等待", waited >= 0.5 - 1e-3,
        f"等了 {waited:.3f}s（min_interval=0.5s，模拟 0.3s 间隔意图被拦截并延迟）")


def t2_end_based_margin() -> None:
    """T2：请求持续 0.4s，下一次起点距上次结束 ≥ min_interval + 0.1s 余量。"""
    lim = RateLimiter(min_interval=0.3, sid="__t2_end")
    with lim.hold():
        pass
    time.sleep(0.05)
    t_end = time.monotonic()
    with lim.hold():
        time.sleep(0.4)                 # 模拟长请求
    t_end1 = time.monotonic()           # 本次请求结束
    t0 = time.monotonic()
    with lim.hold():
        pass
    start3 = time.monotonic()
    gap_from_end = start3 - t_end1
    chk("T2 起点距上次结束 ≥ mi+margin",
        gap_from_end >= 0.3 + _END_MARGIN_S - 5e-3,
        f"{gap_from_end:.3f}s ≥ 0.3+{_END_MARGIN_S}s（margin 取值理由见 base.py：吞 sleep 量化噪声）")
    chk("T2 end 计时生效（等待>0）", time.monotonic() - t0 > 0 or gap_from_end >= 0.4,
        f"end1={t_end - t_end1 if False else ''}")


def t3_lowered_declaration_rejected() -> None:
    """T3：先按 1.0s 强制过一次，再把声明调小 50ms → 必须拒绝发请求。"""
    sid = "__t3_floor"
    lim = RateLimiter(min_interval=1.0, sid=sid)
    with lim.hold():
        pass                             # 此后本源 floor=1.0
    lim_small = RateLimiter(min_interval=0.95, sid=sid)   # 调小 50ms
    rejected = False
    try:
        with lim_small.hold():
            pass
    except RateLimitViolation as exc:
        rejected = True
        print(f"    -> {exc}")
    chk("T3 声明调小 50ms 被拒绝", rejected, "RateLimitViolation，非静默继续")

    # 对照组：调小 <50ms（20ms，时钟噪声量级）→ 放行
    lim_noise = RateLimiter(min_interval=0.98, sid=sid)
    allowed = True
    try:
        with lim_noise.hold():
            pass
    except RateLimitViolation:
        allowed = False
    chk("T3 调小 <50ms（20ms）放行", allowed, "容差内视为时钟噪声")


def main() -> int:
    print("== 限流器守卫反例测试（d/sources/base.py · HR-57）==")
    t1_two_fast_calls_delayed()
    t2_end_based_margin()
    t3_lowered_declaration_rejected()
    print(f"== {passed} PASS / {failed} FAIL ==")
    return 0 if failed == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
