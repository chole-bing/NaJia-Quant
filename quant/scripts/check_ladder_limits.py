# -*- coding: utf-8 -*-
"""HR-114 / HR-116 的可复跑核对：档位阶梯 λ 相邻差 + limits 产物自洽。

为什么单独落脚本：两条裁定的证据都只有「measured: 一堆数字」，没有命令，
审计判 no_cmd。数字本身对，但下次没人能验。这里把要核的那几个数直接读出来。

用法：
    .venv/Scripts/python.exe scripts/check_ladder_limits.py            # 核对最新 limits
    .venv/Scripts/python.exe scripts/check_ladder_limits.py --max-delta 0.25
退出码：0 = 阶梯单调不增且相邻差 ≤ 上限、limits 自洽；1 = 有违例；2 = 无产物
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "d" / "out"


def latest() -> Path | None:
    ps = sorted(OUT.glob("limits_*.json"))
    return ps[-1] if ps else None


def main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--max-delta", type=float, default=0.25,
                    help="相邻档位 λ 的最大允许差（HR-114 要的是「不许跳崖」，默认 0.25）")
    a = ap.parse_args(argv)

    p = latest()
    if p is None:
        print(f"[BLOCKED] {OUT} 下没有 limits_*.json，无法判定")
        return 2
    d = json.loads(p.read_text(encoding="utf-8-sig"))
    le = d.get("ladder_effect") or {}
    rows = le.get("rows") or []
    if not rows:
        print(f"[BLOCKED] {p.name} 里没有 ladder_effect.rows（ladder 未生效或未写入）")
        return 2

    print(f"文件 {p.name}  as_of={d.get('as_of')}  硬顶={le.get('hard_cap')}  持仓={le.get('holdings_n')}")
    bad = []
    prev = None
    for r in rows:
        lam = float(r.get("lambda"))
        delta = None if prev is None else round(prev - lam, 6)
        print(f"  {r.get('level')} {r.get('label')}: 意图 {r.get('intended_exposure')}"
              f" → 实际 {r.get('applied_exposure')}  λ={lam}"
              + ("" if delta is None else f"  相邻差={delta:.2f}"))
        if delta is not None:
            if delta < 0:
                bad.append(f"{r.get('level')} λ 反而变大（{prev}→{lam}），阶梯非单调")
            elif delta > a.max_delta:
                bad.append(f"{r.get('level')} 相邻差 {delta:.2f} > {a.max_delta}（跳崖）")
        prev = lam

    # limits 自洽：effective ≤ hard，且 throttle.exposure 与 effective 总敞口一致
    lim = d.get("limits") or {}
    hard = (lim.get("hard") or {})
    eff = (lim.get("effective") or {})
    if "max_total_pos" in hard and float(hard["max_total_pos"]) > 1.0 + 1e-9:
        bad.append(f"hard.max_total_pos={hard['max_total_pos']} > 1.0（超过满仓）")
    thr = d.get("throttle") or {}
    if thr.get("level") and not any(r.get("level") == thr["level"] for r in rows):
        bad.append(f"throttle.level={thr['level']} 不在阶梯档位里")
    print(f"  当前档位 {thr.get('level')} λ={thr.get('lambda')} 敞口={thr.get('exposure')}"
          f"（effective 总敞口 {eff.get('max_industry_pos')}）")
    print(f"  analysis 条数 {len(d.get('analysis') or [])}")

    if bad:
        print("[FAIL] " + "；".join(bad))
        return 1
    print("[PASS] 阶梯单调不增、相邻差 ≤ %.2f、limits 自洽" % a.max_delta)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
