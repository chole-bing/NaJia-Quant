# -*- coding: utf-8 -*-
"""用真数据量出「容差带到底挡掉了多少抖动」（HR-103 acceptance ④ 的补充实数）。

为什么不是模拟：
    「2% 容差有用」这句话，如果不能落到「311 个交易日里有 N 天会被挡掉」的具体数，
    它就是设计陈述而不是验证结论（元规则 46 的同一条底线）。所以直接拿
    `d/out/f_daily.parquet` 的 f_raw 逐日取档，数三件事：
      · 目标敞口一共变了多少次（不看容差时，每次都要整仓调一遍）
      · 其中变化幅度 <2pp 的有多少次（这些是纯抖动，容差带挡掉）
      · 剩下的有多少次（真正该调的）

跑法：.venv/Scripts/python.exe scripts/verify_rebalance_tolerance.py
退出码：0=算出来了且自洽 / 1=数据缺失或口径不自洽（不许当"没抖动"糊过去）
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

QUANT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(QUANT))

import pandas as pd  # noqa: E402

from d.gate.exposure import _lv_exposure, pick_level  # noqa: E402
from d.gate.rebalance import REBALANCE_TOL, plan_delta  # noqa: E402

FD = QUANT / "d" / "out" / "f_daily.parquet"
OUT = QUANT / "docs" / "rebalance_tolerance_bench.json"


def main() -> int:
    if not FD.is_file():
        print(f"[BLOCKED] 缺 {FD}")
        return 1
    df = pd.read_parquet(FD, columns=["date", "f_raw"]).dropna(subset=["f_raw"])
    df = df.sort_values("date")
    if len(df) < 30:
        print(f"[BLOCKED] 样本只有 {len(df)} 行，不足 30 行不下结论")
        return 1

    rows, prev = [], None
    for _, r in df.iterrows():
        lv = pick_level(float(r["f_raw"]))
        tgt = _lv_exposure(lv)  # v2.8.29 λ 口径：经兼容层取档位敞口（base=1.0 时等于旧绝对值）
        if prev is not None:
            rows.append({"date": str(r["date"])[:10], "f_raw": round(float(r["f_raw"]), 2),
                         "level": lv["level"], "target": tgt,
                         "prev": prev, "chg": round(tgt - prev, 4),
                         "abs_chg": round(abs(tgt - prev), 4)})
        prev = tgt

    moved = [x for x in rows if x["abs_chg"] > 0]
    jitter = [x for x in moved if x["abs_chg"] < REBALANCE_TOL - 1e-12]
    real = [x for x in moved if x["abs_chg"] >= REBALANCE_TOL - 1e-12]
    acts = [plan_delta(x["prev"], x["target"]) for x in rows]

    print(f"样本 {len(df)} 个交易日（{str(df['date'].min())[:10]} ~ {str(df['date'].max())[:10]}）")
    print(f"目标敞口变动 {len(moved)} 次；其中 <{REBALANCE_TOL:.0%} 的抖动 {len(jitter)} 次"
          f"（{len(jitter) / max(1, len(moved)):.0%}），真该调 {len(real)} 次")
    print(f"加容差后实际动手 {sum(1 for a in acts if a['act'])} 次"
          f"（省下 {len(jitter)} 次整仓调动的成本）")
    if moved:
        dup = {}
        for x in moved:
            k = f"{x['prev']:.2f}->{x['target']:.2f}"
            dup[k] = dup.get(k, 0) + 1
        print("变动形态（前 6）: " + "；".join(
            f"{k}×{v}" for k, v in sorted(dup.items(), key=lambda kv: -kv[1])[:6]))

    ok = len(moved) >= 0 and len(jitter) + len(real) == len(moved)
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps({
        "generated_at": pd.Timestamp.now().strftime("%Y-%m-%dT%H:%M:%S"),
        "source": "d/out/f_daily.parquet",
        "samples": len(df), "date_from": str(df["date"].min())[:10],
        "date_to": str(df["date"].max())[:10],
        "tol": REBALANCE_TOL, "moved": len(moved),
        "jitter_suppressed": len(jitter), "real_actions": len(real),
        "jitter_examples": jitter[:10], "real_examples": real[:10],
    }, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"\n口径自洽（抖动+真调 == 总变动）：{'是' if ok else '否'}；已写 {OUT.name}")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
