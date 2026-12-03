# -*- coding: utf-8 -*-
"""成本四项取值的真源守卫（r48 固化，元规则 35：修完就固化成判据）。

抓的是这个真 bug：HR-17 规定成本四项唯一真源是 `cost.*`，`e.config.*` 只是镜像、
不进 params.yaml；而 `c/param_ref.py` 一直读 `e.config.COMMISSION_RATE`。
两者在旧树上「恰好」都成立（镜像行还在），一旦按 HR-17 重建 params.yaml，
**20 个 C 包的 C6 全部 FAIL**——r48 实测：`KeyError: params.yaml 里没有
e.config.COMMISSION_RATE`，全量验收从 42/42 掉到 41/42。

守卫三条：
  1. 只有 cost.*（没有镜像行）时，commission_rate/slippage_ticks 必须取得到值
  2. 只有 e.config.*（旧树）时，仍要取得到（向后兼容，别在真源收敛期炸掉别的分支）
  3. 两者都没有时，必须抛 KeyError 并列出候选路径（不许静默返回 0）

用法：python scripts/test_param_ref_sources.py   → exit 0/1
"""
from __future__ import annotations

import sys
from pathlib import Path

QUANT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(QUANT))

import c.param_ref as pr  # noqa: E402

RESULTS: list[tuple[str, bool, str]] = []


def check(name: str, ok: bool, detail: str = "") -> None:
    RESULTS.append((name, ok, detail))


def with_values(vals: dict):
    """临时替换 _params()，跑完还原。"""
    old = pr._params
    pr._params = lambda: dict(vals)
    return old


def run() -> int:
    # 1 只有 cost.*（HR-17 的现行口径）
    old = with_values({"cost.COMMISSION_RATE": 0.0003, "cost.SLIPPAGE_TICKS": 1})
    try:
        check("T1 只有 cost.* 时取到佣金率", abs(pr.commission_rate() - 0.0003) < 1e-12,
              f"got={pr.commission_rate()}")
        check("T2 只有 cost.* 时取到滑点", pr.slippage_ticks() == 1, f"got={pr.slippage_ticks()}")
    finally:
        pr._params = old

    # 2 只有镜像（向后兼容）
    old = with_values({"e.config.COMMISSION_RATE": 0.00025, "e.config.SLIPPAGE_TICKS": 2})
    try:
        check("T3 只有 e.config.* 时仍取到（兼容旧树）",
              abs(pr.commission_rate() - 0.00025) < 1e-12 and pr.slippage_ticks() == 2)
    finally:
        pr._params = old

    # 3 两者都没有 → 必须抛错并点名候选
    old = with_values({})
    try:
        raised, msg = False, ""
        try:
            pr.commission_rate()
        except KeyError as e:
            raised, msg = True, str(e)
        check("T4 两者都没有时抛 KeyError 且列出候选",
              raised and "cost.COMMISSION_RATE" in msg and "e.config.COMMISSION_RATE" in msg,
              msg[:80])
    finally:
        pr._params = old

    # 4 真实真源可用（不是造出来的假通过）
    check("T5 真实 params.yaml 可取值", pr.commission_rate() > 0,
          f"cost.COMMISSION_RATE 实得 {pr.commission_rate()}")

    bad = [r for r in RESULTS if not r[1]]
    for name, ok, detail in RESULTS:
        print(f"[{'PASS' if ok else 'FAIL'}] {name}" + (f"  {detail}" if detail else ""))
    print("-" * 56)
    print(f"{len(RESULTS) - len(bad)}/{len(RESULTS)} PASS")
    return 1 if bad else 0


if __name__ == "__main__":
    raise SystemExit(run())
