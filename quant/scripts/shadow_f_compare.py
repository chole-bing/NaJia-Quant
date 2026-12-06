# -*- coding: utf-8 -*-
"""F 折减影子对拍：把 F_total 当参数，看「折减打开」到底改不改真实发单。

为什么需要它：HR-75 的观察台账只算了「多少只掉出 t_low」，那是**中间量**。
老板要判的是「打不打折对账户有什么不同」——而这个问题的答案在发单结果里，
不在分数里。台账没有这一层，观察 10 天和观察 0 天信息量相同。

做法：不碰生产文件、不改 config、不写 f_daily。
      从当日 scores_*.parquet 读真实的 s0 / e_score / watch，
      用与 d/gate/__init__.py::run_day 完全相同的函数（score_chain / cap_weight /
      order_layer / load_limits）重跑第 5–9 步，只把 F_total 换成指定值。
      除 F 之外每一步都是同一份实现，口径零漂移。

用法：
    python scripts/shadow_f_compare.py --date 2026-12-01
    python scripts/shadow_f_compare.py --date 2026-12-01 --levels 1.0,0.9,0.85,0.8
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import pandas as pd

QUANT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(QUANT))

from d.gate import (cap_weight, industry_of, load_config, order_layer,  # noqa: E402
                    score_chain, values)
from d.gate.limits import load_limits  # noqa: E402


def simulate(df: pd.DataFrame, f_total: float, cfg: dict, mode: str = "score") -> pd.DataFrame:
    """按 run_day 的第 5–9 步复算一遍，F_total 用传入值。

    mode="score"    ：现行实现，F 乘进 S_final（折减影响 t_low 准入 + 仓位）
    mode="position" ：候选修法，S_final 纯 alpha，F 只乘到 w_target（风控层调敞口）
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
    limits = load_limits()
    if mode == "exposure":
        # 候选修法二：F 不碰分数、不碰单票权重，只压「组合总敞口」
        limits = {**limits, "max_industry_pos": float(limits["max_industry_pos"]) * f_total}
        cash_budget = cash_budget * f_total

    rows = []
    for r in df.itertuples(index=False):
        f_into_score = f_total if mode == "score" else 1.0
        sc = score_chain(S0=float(r.s0), E_score=float(r.e_score),
                         WatchList_coeff=float(r.watch), F_total=f_into_score,
                         H_strategy=h_s, H_regime=h_r,
                         t_low=t_low, max_symbol_pos=max_pos)
        # 现行 = F 已在 S_final 里；候选 = S_final 不含 F，改在仓位层乘
        w_target = sc["w_target"] * (f_total if mode == "position" else 1.0)
        rows.append({"code": r.code, "name": getattr(r, "name", ""),
                     "price": float(r.price), "s0": float(r.s0),
                     "s_final": sc["S_final"], "w_target": w_target,
                     "t_low_pass": sc["t_low_pass"]})
    s = pd.DataFrame(rows)
    s = s.sort_values(["w_target", "s0"], ascending=[False, False]).reset_index(drop=True)

    cash_left = asset * cash_budget
    total_used = 0.0
    n_emit = 0
    out = []
    for r in s.itertuples(index=False):
        cash_usable = cash_left if cash_left >= min_amt else 0.0
        cash_ratio = (cash_usable / asset) if asset > 0 else 0.0
        cands = {"max_symbol_pos": max_pos, "industry_cap": industry_cap,
                 "cash_remaining": max(cash_ratio, 0.0)}
        w_final = min([float(r.w_target), *cands.values()])
        if r.w_target <= 0:
            reason = "zero_weight"
        elif abs(w_final - r.w_target) <= 1e-15:
            reason = ""
        else:
            reason = min(cands, key=lambda k: cands[k])

        w_gated, gate = cap_weight(w_final, industry=industry_of(r.code),
                                   total_used=total_used,
                                   industry_used=total_used, limits=limits)
        if gate is not None:
            w_final = 0.0
            reason = gate["gate"]

        if mode == "post_cap":
            # 候选修法三：先按单票/总敞口截断，再把 F 乘上去 —— 连续压缩，不跳变。
            # R59-F4（2026-12-06）：敞口门记账用乘 F 前的权重，与 run_day 修正保持
            # 同一口径——否则门看到折减腾出的敞口会放进新票把总敞口重新填满，
            # 传导被吃掉（实测聚合比 0.9885）。
            w_pre_f = w_final
            w_final = w_final * f_total
        else:
            w_pre_f = w_final
        o = order_layer(w_capped=w_final, total_asset=asset, price=float(r.price),
                        lot=lot, min_order_amount=min_amt)
        emitted = o["emitted"]
        sup = o["suppressed_reason"]
        if gate is not None:
            emitted, sup = False, gate["gate"]
        elif reason == "cash_remaining" and w_final <= 0:
            emitted, sup = False, "cash_exhausted"
        elif emitted and n_emit >= top_n:
            emitted, sup = False, "out_of_top_n"
        if emitted:
            cash_left -= o["amount"]
            total_used += w_pre_f if mode == "post_cap" else w_final
            n_emit += 1
        out.append({"code": r.code, "name": r.name, "s_final": r.s_final,
                    "t_low_pass": bool(r.t_low_pass),
                    "w_final": w_final, "qty": o["qty"], "amount": o["amount"],
                    "emitted": emitted, "reason": sup or reason})
    return pd.DataFrame(out)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--date", default="2026-12-01")
    ap.add_argument("--levels", default="1.0,0.9,0.85,0.8,0.75,0.7")
    ap.add_argument("--mode", default="score",
                    choices=["score", "position", "exposure", "post_cap"],
                    help="score=现行（F 乘进 S_final）；position=候选修法（F 只乘仓位）")
    ap.add_argument("--json", default="")
    a = ap.parse_args()

    p = QUANT / "d" / "out" / f"scores_{a.date.replace('-', '')}.parquet"
    if not p.is_file():
        print(f"[FAIL] 打分层不存在：{p}")
        return 2
    df = pd.read_parquet(p)
    cfg = load_config()
    levels = [float(x) for x in a.levels.split(",")]

    res = {}
    for f in levels:
        s = simulate(df, f, cfg, mode=a.mode)
        emit = s[s["emitted"]]
        res[f] = {
            "n_pool": int(len(s)),
            "n_pass_t_low": int(s["t_low_pass"].sum()),
            "n_emit": int(len(emit)),
            "emit_codes": sorted(emit["code"].tolist()),
            "emit_amount": round(float(emit["amount"].sum()), 2),
            "emit_weight": round(float(emit["w_final"].sum()), 6),
            "emit_score_sum": round(float(emit["s_final"].sum()), 6),
        }

    base = res[levels[0]]
    print(f"日期 {a.date}｜模式 {a.mode}｜池 {base['n_pool']} 只｜基准 F={levels[0]} 发单 {base['n_emit']} 只 "
          f"／占用 {base['emit_amount']:.0f} 元／总权重 {base['emit_weight']:.2f}")
    print()
    print(f"{'F':>6} {'过t_low':>7} {'发单':>5} {'占用资金':>10} {'变更笔数':>7} {'名单':>4}  说明")
    print("-" * 96)
    for f in levels:
        r = res[f]
        base_set, cur_set = set(base["emit_codes"]), set(r["emit_codes"])
        diff = len(base_set ^ cur_set)
        amt_chg = r["emit_amount"] - base["emit_amount"]
        if diff:
            note = f"换掉/新增 {diff} 只"
        elif abs(amt_chg) >= 1.0:
            note = f"名单不变，金额 {amt_chg:+.0f} 元（{amt_chg/base['emit_amount']:+.1%}）"
        else:
            note = "与基准完全一致"
        print(f"{f:>6.2f} {r['n_pass_t_low']:>7} {r['n_emit']:>5} "
              f"{r['emit_amount']:>10.0f} {diff:>7} {r['n_emit']:>4}  {note}")

    diff_any = any(
        len(set(base["emit_codes"]) ^ set(res[f]["emit_codes"])) > 0
        or abs(res[f]["emit_amount"] - base["emit_amount"]) >= 1.0
        for f in levels)
    print()
    if not diff_any:
        print("结论：在 1.0 → 0.70 的全部折减档位下，**实际发单名单与金额完全不变**。")
        print("      折减只影响了中间量（过 t_low 只数），对账户零影响。")
    else:
        chg = [f for f in levels
               if abs(res[f]["emit_amount"] - base["emit_amount"]) >= 1.0
               or len(set(base["emit_codes"]) ^ set(res[f]["emit_codes"])) > 0]
        print(f"结论：折减改变了发单结果，{len(chg)}/{len(levels)} 个档位与基准不同。")

    if a.json:
        Path(a.json).write_text(json.dumps(
            {"date": a.date, "levels": {str(k): v for k, v in res.items()},
             "emit_changed": diff_any}, ensure_ascii=False, indent=1), encoding="utf-8")
        print(f"\n已写 {a.json}")
    # 退出码：0 = 对拍跑完（无论结论是"零影响"还是"有差异"，都是正常产出）。
    # 判红靠调用方读 --json 的 emit_changed，不靠退出码 —— 这里返回 1 会让
    # 「发现缺陷」和「脚本坏了」混成一个信号。
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
