# -*- coding: utf-8 -*-
"""HR-103 验收 ④：总敞口档位对照实验（7 个交易日 × 5 个档位 × 2 种削减方式）。

为什么必须真跑而不是算表：`docs/exposure_throttle_benchmark.md` 那张「敞口能切几档」
是按上限做的算术推演，文档自己写了「不能用于推断改完之后收益多少」。
G29 要的是**实数**：给定档位值，组合实际吃到多少敞口、发单金额变多少。

两种削减方式并排跑，是这条实验的全部意义：
  reject（现行 d/gate/limits.py::cap_weight）  超总敞口 → 整笔拒 → 50% → 20% 跳变
  trim  （本次新增 cap_weight_proportional）   超总敞口 → 按剩余 room 削减 → 连续

判据（任一不过 → exit=1）：
  C1 trim 模式下，相邻档位的组合敞口差 ≤10pp
  C2 trim 模式下，档位从 0.40 降到 0.00，敞口单调不增（不许中途反弹）
  C3 反例：在 0.02–0.50 扫描档位，取「reject 模式敞口欠量最深」的那一档，
     证明旧路径真的会跳变（欠量 >5pp）而 trim 模式贴住目标（欠量 ≤5pp）
     —— 这条不是「测通过」，是「证明旧路径真的会跳」，否则 trim 路径没有存在理由。
     注意：跳变点由扫描给出，**不许写死**。r49 前写死 0.36（基于旧单票上限 0.50），
     HR-110 改成派生的单票上限后 reject 只掉 4.1pp，脚本每天报「反例失效」——
     写死的反例就是会随配置漂移静默过期。

用法：
    python scripts/bench_exposure_levels.py                # 打印 + 写 docs/exposure_levels_bench.json
    python scripts/bench_exposure_levels.py --json out.json
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import pandas as pd

QUANT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(QUANT))

from d.gate import industry_of, load_config, order_layer, score_chain, values  # noqa: E402
from d.gate.limits import cap_weight, cap_weight_proportional, load_limits  # noqa: E402

DATES = ["2026-11-16", "2026-11-18", "2026-11-20", "2026-11-26",
         "2026-11-27", "2026-11-30", "2026-12-01"]
LEVELS = [0.40, 0.30, 0.20, 0.10, 0.00]


def simulate(df: pd.DataFrame, cfg: dict, *, target_exposure: float, mode: str) -> dict:
    """重跑第 5–9 步，总敞口上限压到 target_exposure。

    mode="reject"：用现行 cap_weight（整笔拒）
    mode="trim"  ：用 cap_weight_proportional（按剩余 room 削减）
    F 一律按现行 score 口径进 S_final（F=1.0，dry 现状），本实验只动敞口门，
    不动打分——动了两样就看不出是谁造成的差异（元规则 45 的实测纪律）。
    """
    v = values(cfg)
    asset = float(v["chain.total_asset"])
    t_low = float(v["chain.t_low"])
    max_pos = float(v["chain.max_symbol_pos"])
    lot = int(v["chain.lot"])
    min_amt = float(v["chain.min_order_amount"])
    cash_budget = float(v["chain.cash_budget"])
    industry_cap = float(v["chain.industry_cap"])
    top_n = int(v["chain.top_n"])
    h_s = float(v["health.h_strategy"])
    h_r = float(v["health.h_regime"])
    base = load_limits()
    limits = {**base, "max_industry_pos": min(float(base["max_industry_pos"]), target_exposure)}

    rows = []
    for r in df.itertuples(index=False):
        sc = score_chain(S0=float(r.s0), E_score=float(r.e_score),
                         WatchList_coeff=float(r.watch), F_total=1.0,
                         H_strategy=h_s, H_regime=h_r, t_low=t_low, max_symbol_pos=max_pos)
        rows.append({"code": r.code, "price": float(r.price),
                     "w_target": sc["w_target"], "s0": float(r.s0),
                     "s_final": sc["S_final"]})
    s = pd.DataFrame(rows).sort_values(["w_target", "s0"], ascending=[False, False])

    cash_left = asset * cash_budget
    total_used = 0.0
    n_emit = 0
    amount = 0.0
    trims = 0
    for r in s.itertuples(index=False):
        if r.w_target <= 0 or n_emit >= top_n:
            continue
        cash_usable = cash_left if cash_left >= min_amt else 0.0
        cands = {"max_symbol_pos": max_pos, "industry_cap": industry_cap,
                 "cash_remaining": max(cash_usable / asset, 0.0)}
        w = min([float(r.w_target), *cands.values()])
        if mode == "trim":
            w, note = cap_weight_proportional(w, industry=industry_of(r.code),
                                              total_used=total_used,
                                              industry_used=total_used,
                                              limits=limits,
                                              target_exposure=target_exposure)
            if note and note.get("kind") == "trim":
                trims += 1
        else:
            w, note = cap_weight(w, industry=industry_of(r.code),
                                 total_used=total_used, industry_used=total_used,
                                 limits=limits)
        if w <= 0:
            continue
        o = order_layer(w_capped=w, total_asset=asset, price=float(r.price),
                        lot=lot, min_order_amount=min_amt)
        if not o["emitted"]:
            continue
        cash_left -= o["amount"]
        total_used += w
        amount += o["amount"]
        n_emit += 1
    return {"n_emit": n_emit, "amount": round(amount, 2),
            "exposure_pct": round(total_used * 100, 2), "trims": trims}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--json", default=str(QUANT / "docs" / "exposure_levels_bench.json"))
    a = ap.parse_args()
    cfg = load_config()

    out: dict[str, dict] = {}
    print(f"{'日期':<12}{'档位':>6}{'reject敞口%':>12}{'trim敞口%':>10}"
          f"{'reject金额':>12}{'trim金额':>11}")
    print("-" * 70)
    for d in DATES:
        p = QUANT / "d" / "out" / f"scores_{d.replace('-', '')}.parquet"
        if not p.is_file():
            print(f"[FAIL] 缺打分层 {p}")
            return 2
        df = pd.read_parquet(p)
        out[d] = {}
        for lv in LEVELS:
            rj = simulate(df, cfg, target_exposure=lv, mode="reject")
            tr = simulate(df, cfg, target_exposure=lv, mode="trim")
            out[d][f"{lv:.2f}"] = {"reject": rj, "trim": tr}
            print(f"{d:<12}{lv:>6.2f}{rj['exposure_pct']:>12.2f}{tr['exposure_pct']:>10.2f}"
                  f"{rj['amount']:>12.0f}{tr['amount']:>11.0f}")

    # ---- C1 / C2：trim 模式相邻档位差、单调性
    fails = []
    for d, rows in out.items():
        seq = [rows[f"{lv:.2f}"]["trim"]["exposure_pct"] for lv in LEVELS]
        gaps = [round(x - y, 2) for x, y in zip(seq, seq[1:])]
        bad = [g for g in gaps if g > 10.0 + 1e-6]
        if bad:
            fails.append(f"C1 {d} trim 相邻档位差超 10pp: {bad}（序列 {seq}）")
        if any(b > a2 + 1e-6 for a2, b in zip(seq, seq[1:])):
            fails.append(f"C2 {d} trim 敞口随档位下降反而上升: {seq}")

    # ---- C3：反例——旧路径（reject）真的会跳，trim 不会。
    #
    # r49 修：这里原先把目标写死成 0.36（≈F 0.9），而 0.36 之所以会跳，是因为当年
    # 单票上限是固定的 0.50。HR-110 把上限改成 base×λ÷N 之后，0.36 下 reject 只掉
    # 4.1pp，**反例自己过期了**——脚本仍每天报「反例失效」，等于把一条失效的证明
    # 供在判据里。而同一张表里 reject 在 0.20 档从 29.89% 直接掉到 0.00%（29.89pp），
    # 说明跳变没消失，只是换了位置。
    # 所以改成「扫一遍目标值，找出 reject 掉得最狠那一档」——跳变点由数据决定，
    # 不由写死的常数决定。这样上限再次变更时，这条判据会自己跟过去，不会静默作废。
    ce = {}
    SCAN = [round(0.02 * i, 2) for i in range(1, 26)]     # 0.02 … 0.50
    for d in DATES:
        df = pd.read_parquet(QUANT / "d" / "out" / f"scores_{d.replace('-', '')}.parquet")
        worst = None
        for t in SCAN:
            rj = simulate(df, cfg, target_exposure=t, mode="reject")
            tr = simulate(df, cfg, target_exposure=t, mode="trim")
            # 欠量 = 目标 − 实际。整笔拒单的失效形态是「一刀切到远低于目标」，
            # 而不是「比上一个档位掉了多少」——后者在目标本身很小时必然很大，
            # 拿它判连续性是错的口径（r49 自己踩过这一脚）。
            under_rj = round(t * 100 - rj["exposure_pct"], 2)
            under_tr = round(t * 100 - tr["exposure_pct"], 2)
            rec = {"target": t, "reject": rj, "trim": tr,
                   "undershoot_reject_pp": under_rj, "undershoot_trim_pp": under_tr}
            if worst is None or under_rj > worst["undershoot_reject_pp"]:
                worst = rec
        ce[d] = worst
        if worst["undershoot_reject_pp"] <= 10.0:
            fails.append(f"C3 {d} 扫遍 0.02–0.50，reject 模式最深只欠 "
                         f"{worst['undershoot_reject_pp']}pp（@target {worst['target']}）"
                         f"——旧路径若真的不再整笔拒单，本反例应删除并重写理由，"
                         f"不许留一条永不触发的判据")
        if worst["undershoot_trim_pp"] > 5.0:
            fails.append(f"C3 {d} trim 模式在 target {worst['target']} 下欠 "
                         f"{worst['undershoot_trim_pp']}pp（>5pp）——按剩余 room 削减却没落到目标附近，"
                         f"trim 失去存在理由")

    print("-" * 70)
    print("反例（自动扫描 0.02–0.50，取 reject 欠量最深的那一档）：")
    for d, r in ce.items():
        print(f"  {d}  target {r['target']:.2f}  reject 敞口 {r['reject']['exposure_pct']:>5.1f}%"
              f"（欠 {r['undershoot_reject_pp']:>5.1f}pp）  trim 敞口 {r['trim']['exposure_pct']:>5.1f}%"
              f"（欠 {r['undershoot_trim_pp']:>5.1f}pp）")

    doc = {"generated_at": pd.Timestamp.now().strftime("%Y-%m-%dT%H:%M:%S"),
           "dates": DATES, "levels": LEVELS, "grid": out, "counterexample_scan": ce,
           "counterexample_note": "跳变点由扫描给出（r49 起），不再写死 0.36；"
                                  "写死会随单票上限派生规则变化而静默过期",
           "fails": fails}
    Path(a.json).write_text(json.dumps(doc, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"\n已写 {a.json}")
    if fails:
        print("\n[FAIL] 判据未过：")
        for f in fails:
            print("  -", f)
        return 1
    print("\n[PASS] C1 相邻档位差 ≤10pp / C2 单调不增 / C3 旧路径跳变已复现且 trim 连续")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
