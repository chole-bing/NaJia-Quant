#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
G2 v3 独立复算（第二方，**不 import** dsh 的 engine.gates）

问题：G2 v2 = 「有效交易日 ÷ 挖掘窗口交易日 ≥ 0.85」。
      分子受池宽约束（2019 年池宽中位 19 只，低于最小截面 20），分母是日历天数，
      **分子分母不同源** ⇒ 实测覆盖率上限 84.5% < 85% ⇒ 任何因子都过不去。
v3 改为直接判「IC 是否显著不为 0」，样本不足由 t 自动惩罚（T 小 ⇒ SE 大 ⇒ t 小）。

口径（P-A §四「G2 v3 计算口径」，必须逐字一致）：
  IC_t   = 第 t 日全池 RankIC；池内 < 20 只的日子跳过
  T      = IC_t 非空天数
  L      = floor(4 * (T/100) ** (2/9))          # Newey-West 自动带宽，无自由参数
  γ_k    = (1/T) Σ_{t=k+1..T} (IC_t - mean)(IC_{t-k} - mean)
  NW_Var = γ_0 + 2 * Σ_{k=1..L} (1 - k/(L+1)) * γ_k
  t_IC   = mean(IC) / sqrt(NW_Var / T)
  判定    t_IC > 2.0 且 T >= 120

本脚本做三件事：
  1. 自检：合成序列验证 NW 实现（白噪声应近似 N(0,1)；AR(1) 上朴素 t 必然高估，NW 必须明显更低）
  2. 复算：读 runs/<RUN>/ic/*.parquet，逐 trial 算 T / L / t_IC / 判定
  3. 对拍：若 gate_report.json 里有 G2 记录，逐条比对；不一致逐行列出

用法：
  python check_g2_ic_t.py --quant "E:/Deepseek Harness Project/纳佳量化工作台/quant" --run RUN-001
退出码：0 = 自检过且全部对拍一致 / 1 = 有不一致 / 2 = IC 序列未落盘（无法复算）
"""
from __future__ import annotations

import argparse
import glob
import json
import math
import os
import sys

import numpy as np
import pandas as pd

T_MIN = 2.0
N_MIN = 120


# ----------------------------------------------------------------- 核心 ----
def nw_bandwidth(T: int) -> int:
    """Newey-West 自动带宽：floor(4 × (T/100)^(2/9))，下限 1。"""
    if T <= 1:
        return 0
    return max(1, int(math.floor(4.0 * (T / 100.0) ** (2.0 / 9.0))))


def nw_tstat(x: np.ndarray, L: int | None = None) -> tuple[float, int, float]:
    """返回 (t_IC, L, NW_Var)。x 为日频 IC 序列，NaN 自动剔除。"""
    x = np.asarray(x, dtype=float)
    x = x[~np.isnan(x)]
    T = int(x.size)
    if T < 3:
        return float("nan"), 0, float("nan")
    if L is None:
        L = nw_bandwidth(T)
    L = max(1, min(L, T - 1))

    d = x - x.mean()
    var = float((d * d).mean())
    for k in range(1, L + 1):
        gamma_k = float((d[k:] * d[:-k]).mean())
        var += 2.0 * (1.0 - k / (L + 1.0)) * gamma_k
    if not np.isfinite(var) or var <= 0:
        return float("nan"), L, var
    return float(x.mean() / math.sqrt(var / T)), L, var


def naive_tstat(x: np.ndarray) -> float:
    x = np.asarray(x, dtype=float)
    x = x[~np.isnan(x)]
    if x.size < 2:
        return float("nan")
    sd = x.std(ddof=1)
    if sd <= 0:
        return float("nan")
    return float(x.mean() / (sd / math.sqrt(x.size)))


# --------------------------------------------------------------- 自检 ----
def selftest(verbose: bool = True) -> bool:
    rng = np.random.default_rng(20261116)
    ok = True

    # A. 白噪声：NW t 的分布应近似标准正态（均值≈0、标准差≈1）
    ts = [nw_tstat(rng.normal(0.0, 1.0, 1000))[0] for _ in range(300)]
    ts = np.array([v for v in ts if np.isfinite(v)])
    mu, sd = ts.mean(), ts.std(ddof=1)
    a_ok = abs(mu) < 0.25 and 0.75 < sd < 1.30
    ok &= a_ok
    if verbose:
        print(f"  [A] 白噪声 T=1000 × 300 次：t 均值 {mu:+.3f}（应≈0）、标准差 {sd:.3f}（应≈1）"
              f" → {'PASS' if a_ok else 'FAIL'}")

    # B. AR(1) 正自相关 + 正漂移：朴素 t 必然高估，NW 必须明显更低
    T, rho, mu_x, sd_e = 1000, 0.30, 0.10, 1.0
    e = rng.normal(0, sd_e, T)
    x = np.zeros(T)
    x[0] = rng.normal(0, sd_e / math.sqrt(1 - rho ** 2))
    for t in range(1, T):
        x[t] = rho * x[t - 1] + e[t]
    x = x + mu_x
    t_nw, L, _ = nw_tstat(x)
    t_naive = naive_tstat(x)
    b_ok = np.isfinite(t_nw) and np.isfinite(t_naive) and t_nw < t_naive
    ok &= b_ok
    if verbose:
        print(f"  [B] AR(1) ρ={rho} 漂移={mu_x}：朴素 t={t_naive:.2f}、NW t={t_nw:.2f}（L={L}）"
              f" → {'PASS（NW 收敛了虚假显著性）' if b_ok else 'FAIL（NW 未生效！）'}")

    # C. 带宽公式：T=1000 → L=6；T=120 → L=4
    l1000, l120 = nw_bandwidth(1000), nw_bandwidth(120)
    c_ok = (l1000, l120) == (6, 4)
    ok &= c_ok
    if verbose:
        print(f"  [C] 带宽公式：T=1000 → L={l1000}（应 6）、T=120 → L={l120}（应 4）"
              f" → {'PASS' if c_ok else 'FAIL'}")

    # D. 常量序列：方差为 0，必须返回 NaN 而不是伪大 t
    t_const, _, _ = nw_tstat(np.full(300, 0.01))
    d_ok = not np.isfinite(t_const)
    ok &= d_ok
    if verbose:
        print(f"  [D] 常量序列（方差 0）：t={t_const} → {'PASS（返回 NaN）' if d_ok else 'FAIL（伪大 t）'}")

    return bool(ok)


# --------------------------------------------------------------- 主流程 ----
def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--quant", default=".", help="dsh 的 quant 工作根")
    ap.add_argument("--run", default="RUN-001")
    ap.add_argument("--quiet", action="store_true")
    a = ap.parse_args()
    q = os.path.abspath(a.quant)

    print("=" * 84)
    print("G2 v3 独立复算（第二方）  阈值 t_IC > %.1f 且 T >= %d" % (T_MIN, N_MIN))
    print("=" * 84)

    print("\n[1/3] 实现自检")
    if not selftest(verbose=not a.quiet):
        print("\n自检失败：NW 实现不可信，后续结论一律作废。")
        return 1

    ic_dir = os.path.join(q, "runs", a.run, "ic")
    files = sorted(glob.glob(os.path.join(ic_dir, "*.parquet")))
    print(f"\n[2/3] 复算  IC 序列目录：{ic_dir}")
    if not files:
        print("  未找到任何 IC 序列文件。")
        print("  → 说明 dsh 还没按 P-A §四 落盘日频 IC（runs/<RUN>/ic/<trial_id>.parquet）。")
        print("  → **无法复算 t_IC**：results 表里的 ic_mean / icir 是自报聚合值，不含日频序列，不可核。")
        print("  → 先让 dsh 补落盘，再跑本脚本。")
        return 2

    rows = []
    for fp in files:
        tid = os.path.splitext(os.path.basename(fp))[0]
        df = pd.read_parquet(fp)
        col = "rank_ic" if "rank_ic" in df.columns else ("ic" if "ic" in df.columns else None)
        if col is None:
            print(f"  ! {tid}: 缺 rank_ic / ic 列，跳过（列={list(df.columns)}）")
            continue
        x = pd.to_numeric(df[col], errors="coerce").to_numpy()
        T = int(np.isfinite(x).sum())
        t_ic, L, _ = nw_tstat(x)
        passed = bool(np.isfinite(t_ic) and t_ic > T_MIN and T >= N_MIN)
        rows.append({
            "trial_id": tid, "col": col, "T": T, "L": L,
            "mean_ic": float(np.nanmean(x)) if T else float("nan"),
            "t_ic": t_ic, "naive_t": naive_tstat(x),
            "pass": passed,
            "why": "" if passed else ("T<120" if T < N_MIN else f"t={t_ic:.2f}≤{T_MIN}"),
        })

    df = pd.DataFrame(rows).sort_values("t_ic", ascending=False)
    show = df.copy()
    for c in ("mean_ic", "t_ic", "naive_t"):
        show[c] = show[c].map(lambda v: f"{v:.4f}" if np.isfinite(v) else "nan")
    print(show.to_string(index=False))
    n_pass, n_all = int(df["pass"].sum()), len(df)
    print(f"\n  合计 {n_all} 条，G2 v3 通过 {n_pass} 条（{n_pass / max(n_all, 1):.1%}）")
    print(f"  对照：朴素 t 与 NW t 之差的中位数 = {float(np.nanmedian(df['naive_t'] - df['t_ic'])):+.3f}"
          f"（正值说明 IC 有正自相关，简单 t 会高估显著性）")

    out = os.path.join(q, "runs", a.run, "g2_v3_recheck.csv")
    df.to_csv(out, index=False, encoding="utf-8-sig")
    print(f"  明细已写：{out}")

    print("\n[3/3] 与 dsh 的 gate_report 对拍")
    bad = 0
    gr_path = os.path.join(q, "runs", a.run, "gate_report.json")
    if not os.path.exists(gr_path):
        print("  未找到 gate_report.json —— 跳过对拍（只出复算表）")
    else:
        gr = json.load(open(gr_path, encoding="utf-8"))
        mine = dict(zip(df["trial_id"].astype(str), df["pass"]))
        checked = 0
        skipped_retired = 0
        would_mismatch = 0
        for item in (gr if isinstance(gr, list) else gr.get("items", [])):
            tid = str(item.get("trial_id", ""))
            gates = item.get("gates", {})
            g2 = gates.get("G2") if isinstance(gates, dict) else None
            if g2 is None or tid not in mine:
                continue
            # 2026-11-16 起 G2 已裁撤（D29）：报告里 status=RETIRED / passed=null。
            # 那不是「判定为 False」，而是「不再判定」——按契约跳过对拍，
            # 只统计「若仍按 v3 口径会不一致多少条」作为信息披露，不计入失败。
            if g2.get("status") == "RETIRED":
                skipped_retired += 1
                if bool(mine[tid]):
                    would_mismatch += 1
                continue
            checked += 1
            theirs = bool(g2.get("passed"))
            if theirs != mine[tid]:
                bad += 1
                print(f"  ! {tid}: dsh G2={theirs}、第二方={mine[tid]}（dsh value={g2.get('value')}）")
        if skipped_retired:
            print(f"  检测到 {skipped_retired} 条 G2 已裁撤（status=RETIRED / passed=null）→ 按 D29 跳过对拍")
            print(f"  参考：若仍按 v3 口径（t>2.0 且 T>=120），其中 {would_mismatch} 条会被判过 —— 仅披露，不作为 FAIL")
        print(f"  对拍 {checked} 条有效门记录，不一致 {bad} 条 → {'PASS' if bad == 0 else 'FAIL'}")

    print("\n结论：" + ("G2 v3 复算与对拍均通过" if bad == 0 else "存在不一致，见上"))
    return 0 if bad == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
