# -*- coding: utf-8 -*-
"""两层结构的实数对账（HR-103 must_do 2/4 + acceptance ④）。

把三件事一次算清，避免"设计值当验证值"：
  ① 第一层单独跑：sh000300 的 20 日年化波动在样本期内的分布，
     多少天撞下限 0.25（= 波动率层想让仓位低于 25%，被硬线拦住）、多少天封顶 1.0；
  ② 两层相乘：阶梯（f_raw 取档）× 波动率层，逐日组合目标敞口；
  ③ 容差带的价值：连续敞口下每日目标变动里，<2pp 的抖动有多少次
     （这一条正是上一轮 `verify_rebalance_tolerance.py` 在纯阶梯上算不出来、
     结果为 0 次的原因——阶梯每步 10pp，根本不存在 2pp 级别的变动）。

输出：docs/vol_target_bench.json（含逐日明细，便于回查某一天为什么是 26%）

跑法：.venv/Scripts/python.exe scripts/verify_vol_target_layer.py
退出码：0=算出来且口径自洽 / 1=数据缺失或自洽性不成立
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import pandas as pd

QUANT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(QUANT))

from d.gate.exposure import pick_level  # noqa: E402
from d.gate.rebalance import REBALANCE_TOL, plan_delta  # noqa: E402
from d.gate.vol_target import (CAP, FLOOR, TARGET_VOL, combine,  # noqa: E402
                               load_index_closes, realized_vol, vol_exposure)

OUT = QUANT / "docs" / "vol_target_bench.json"
FD = QUANT / "d" / "out" / "f_daily.parquet"


def main() -> int:
    if not FD.is_file():
        print(f"[BLOCKED] 缺 {FD}")
        return 1
    idx = load_index_closes("sh000300")
    idx["vol20"] = realized_vol(idx["close"], 20)
    # 先剔掉前 20 个 NaN 再算敞口：vol_exposure 见到 NaN 会抛错（这是故意的），
    # 所以不许把 NaN 喂进去再指望它返回 None。
    idx = idx.dropna(subset=["vol20"]).reset_index(drop=True)
    idx["vol_exp"] = idx["vol20"].apply(lambda v: vol_exposure(float(v)))
    if idx.empty:
        print("[BLOCKED] 波动率序列全为 NaN")
        return 1

    at_floor = int((idx["vol_exp"] <= FLOOR + 1e-12).sum())
    at_cap = int((idx["vol_exp"] >= CAP - 1e-12).sum())
    print(f"第一层（{TARGET_VOL:.0%} 目标波动 / 20 日实现波动，截断 [{FLOOR:.0%},{CAP:.0%}]）")
    print(f"  样本 {len(idx)} 日（{str(idx['date'].iloc[0])[:10]} ~ {str(idx['date'].iloc[-1])[:10]}）")
    print(f"  实现波动 最小 {idx['vol20'].min():.1%} / 中位 {idx['vol20'].median():.1%} / "
          f"最大 {idx['vol20'].max():.1%}")
    print(f"  敞口 最小 {idx['vol_exp'].min():.0%} / 中位 {idx['vol_exp'].median():.0%} / "
          f"最大 {idx['vol_exp'].max():.0%}；撞下限 {at_floor} 日、封顶 {at_cap} 日"
          f"（撞下限=波动率层想更少仓，被 25% 硬线拦住）")

    # ② 两层相乘：取 f_daily 落在指数样本期内的日子
    fd = pd.read_parquet(FD, columns=["date", "f_raw"]).dropna().sort_values("date")
    fd["d"] = fd["date"].astype(str).str[:10]
    idx["d"] = idx["date"].astype(str).str[:10]
    m = fd.merge(idx[["d", "vol20", "vol_exp"]], on="d", how="inner")
    if len(m) < 30:
        print(f"[BLOCKED] 两层可对齐的交易日仅 {len(m)} 天，不足 30 天不下结论")
        return 1
    rows, prev = [], None
    for _, r in m.iterrows():
        lv = pick_level(float(r["f_raw"]))
        comb = combine(float(lv["exposure"]), float(r["vol_exp"]))
        chg = None if prev is None else round(comb - prev, 6)
        rows.append({"date": r["d"], "f_raw": round(float(r["f_raw"]), 2), "level": lv["level"],
                     "level_exp": float(lv["exposure"]), "vol20": round(float(r["vol20"]), 6),
                     "vol_exp": float(r["vol_exp"]), "combined": comb, "chg": chg})
        prev = comb

    moved = [x for x in rows if x["chg"] is not None and abs(x["chg"]) > 0]
    jitter = [x for x in moved if abs(x["chg"]) < REBALANCE_TOL - 1e-12]
    real = [x for x in moved if abs(x["chg"]) >= REBALANCE_TOL - 1e-12]
    comb_series = [x["combined"] for x in rows]
    print(f"\n两层相乘（{len(rows)} 个交易日）")
    print(f"  组合目标敞口 最小 {min(comb_series):.0%} / 中位 {pd.Series(comb_series).median():.0%} / "
          f"最大 {max(comb_series):.0%}")
    print(f"  逐日变动 {len(moved)} 次；其中 <{REBALANCE_TOL:.0%} 的抖动 {len(jitter)} 次"
          f"（{len(jitter) / max(1, len(moved)):.0%}）→ 容差带会挡掉；真该调 {len(real)} 次")

    # ③ acceptance ② 的反例：给定 f_raw=0.90（L3），组合敞口会不会从 40% 掉到 20%
    l4 = pick_level(1.00)
    l3 = pick_level(0.90)
    med_vol = float(idx["vol_exp"].median())
    c4, c3 = combine(float(l4["exposure"]), med_vol), combine(float(l3["exposure"]), med_vol)
    drop = (c4 - c3) / c4
    print(f"\n反例核对（中位波动层 {med_vol:.0%}）：L4 {c4:.1%} → L3 {c3:.1%}，"
          f"相对降幅 {drop:.1%}；绝对差 {(c4 - c3) * 100:.1f}pp")
    ok = (len(jitter) + len(real) == len(moved)) and drop < 0.5

    OUT.write_text(json.dumps({
        "generated_at": pd.Timestamp.now().strftime("%Y-%m-%dT%H:%M:%S"),
        "source": ["d/data/index_ext/sh000300.parquet", "d/out/f_daily.parquet"],
        "target_vol": TARGET_VOL, "floor": FLOOR, "cap": CAP,
        "layer1": {"samples": len(idx), "vol_min": float(idx["vol20"].min()),
                   "vol_median": float(idx["vol20"].median()), "vol_max": float(idx["vol20"].max()),
                   "days_at_floor": at_floor, "days_at_cap": at_cap,
                   "exp_min": float(idx["vol_exp"].min()),
                   "exp_median": float(idx["vol_exp"].median()),
                   "exp_max": float(idx["vol_exp"].max())},
        "layer2": {"samples": len(rows), "moved": len(moved),
                   "jitter_under_tol": len(jitter), "real_actions": len(real),
                   "combined_median": float(pd.Series(comb_series).median())},
        "counterexample_L4_to_L3": {"median_vol_exp": med_vol, "from": c4, "to": c3,
                                    "abs_gap_pp": round((c4 - c3) * 100, 2),
                                    "rel_drop": round(drop, 4)},
        "daily": rows,
    }, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"\n口径自洽：{'是' if ok else '否'}；已写 {OUT.name}")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
