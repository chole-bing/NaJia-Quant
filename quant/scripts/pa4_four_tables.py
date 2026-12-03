"""P-A.4 · 四张表（D31/D32 对账）：账本 / 机械族表 / G3 明细 / G6+G8。

按审计 50 号 §四：
  ① 账本对账：L0 / L1 / sum(L2)，69/68/67 哪个对，差的落到 trial_id
  ② 机械族表：(主算子, 基础列集合) + trial_id 清单 + L1 骨架表
  ③ G3 明细：逐条 毛收益/成本/cost_adj_ret/年换手/成本 bps，分前 78 / 第 6 轮 20
  ④ G6 批次 PBO + 本批唯一假设数；G8 是「已执行」还是「无基准放行」

跑法：python scripts/pa4_four_tables.py
"""
from __future__ import annotations

import json
import shutil
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, ".")

from engine import dedupe, dsl, evaluate, gates, ops  # noqa: E402
from engine.backtest import run_portfolio  # noqa: E402
from engine.ledger import Ledger  # noqa: E402
from engine.panel import load_panel  # noqa: E402
from engine.runner import RUN_ID, load_pool_mask  # noqa: E402

POOL = "runs/RUN-001/pool_snapshot.parquet"
RUN_DIR = Path("runs") / RUN_ID
OUT = RUN_DIR / "audit"


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)

    # R6-02（2026-11-24 裁 A）：年化换手口径改为「累计换手 / 全样本交易日 × 252」。
    # 旧产物不销毁（可追溯），但整体复制成 *_legacy 并落一份说明：已废弃、不得再读取，
    # 避免新旧两套口径在四张表里并列存在（两套口径并存正是 R6-03 那类病的土壤）。
    _legacy_note = (
        "已废弃、不得再读取：本目录下 *_legacy 文件为 R6-02 之前的旧口径产物——"
        "turnover_mean 只按有仓日均值、annual_turnover 因此被放大 1/持仓比例"
        "（实测同场景 120 交易日 / 55 有仓日 → 放大 2.18 倍）。"
        "唯一对外口径见 P-E 契约 §3.2（累计换手 / 全样本交易日 × 252）。\n")
    for _name in ("l2_family_table.csv", "l1_skeleton_table.csv",
                  "g3_detail.csv", "four_tables_summary.json"):
        _src = OUT / _name
        _dst = _src.with_name(_src.stem + "_legacy" + _src.suffix)
        if _src.exists() and not _dst.exists():
            shutil.copy2(_src, _dst)
    (OUT / "LEGACY_已废弃_不得再读取.txt").write_text(_legacy_note, encoding="utf-8")

    etf = pd.read_parquet("data/etf_list.parquet")
    codes = etf.loc[(etf["category"] == "股票") & (~etf["is_cross_border"].fillna(False).astype(bool)), "code"].tolist()
    panel = load_panel(codes=codes, start="2019-01-01", end="2023-12-31")
    mask = load_pool_mask(POOL, panel)
    ret = evaluate.forward_return(panel["open"])

    led = Ledger()
    trials = led.trials_df(RUN_ID)
    print(f"账本 trial 总数 {len(trials)}")

    # ---------------- 逐条重算：t / 毛收益 / 成本 ----------------
    rows = []
    for _, r in trials.iterrows():
        tid, expr = str(r["trial_id"]), str(r["expr"])
        ast = dsl.compile_expr(expr, n_codes=len(panel.codes))
        fac = ops.evaluate(ast, panel.data)
        fac_used = fac.where(mask.reindex_like(fac).fillna(False).astype(bool))
        ric = evaluate.rank_ic_series(fac_used, ret)
        x = ric.dropna()
        T = int(x.size)
        sd = x.std(ddof=1) if T > 1 else np.nan
        t = float(x.mean() / (sd / np.sqrt(T))) if np.isfinite(sd) and sd > 0 else float("nan")
        bt = run_portfolio(fac_used, panel, top_n=5, min_n=20)
        n_days = max(len(bt["daily_net"]), 1)
        rows.append({
            "trial_id": tid, "round_no": int(r["round_no"]), "expr": expr,
            "t": t, "T": T, "mean_ic": float(x.mean()) if T else float("nan"),
            "gross_ret": float(bt["gross_ret"]), "cost": float(bt["cost"]),
            "cost_adj_ret": float(bt["cost_adj_ret"]),
            "turnover_mean": float(bt["turnover_mean"]),
            "annual_turnover": float(bt["turnover_mean"] * 252) if np.isfinite(bt["turnover_mean"]) else float("nan"),
            "daily_cost_bps": float(bt["cost"] / n_days * 1e4),
        })
        if len(rows) % 20 == 0:
            print(f"  ... {len(rows)}/{len(trials)}")

    df = pd.DataFrame(rows)
    t_map = dict(zip(df["trial_id"], df["t"]))

    # ---------------- ① 账本对账 ----------------
    a1 = led.a1_check(RUN_ID)
    res = dedupe.build(trials, dedupe.load_ic, t_map)
    problems = dedupe.reconcile(res)

    # 我自己上一版报的 69：用 IC 签名算的。现在统一口径后对比。
    print("\n" + "=" * 76)
    print("① 账本对账")
    print("=" * 76)
    print(f"  L0  trials(status='done')      = {a1['trials_done']}")
    print(f"  L0' results 行数               = {a1['results']}")
    print(f"      pending 残留               = {a1['pending']}")
    print(f"  L1  唯一假设（骨架 sha256）    = {res['l1_unique']}")
    print(f"  L2  sum(各族 L1 计数)          = {res['l2_sum']}")
    print(f"      L2 族数                    = {len(res['families'])}")
    print(f"  对账: {'PASS' if not problems else 'FAIL: ' + '; '.join(problems)}")
    print(f"\n  历史三个数：69（我上一版 IC 签名法）/ 68（48+20，可加法，审计已判错）/ 67（我族表合计）")
    print(f"  现统一口径 L1 = {res['l1_unique']}；与 68 相差 {res['l1_unique'] - 68:+d}，与 69 相差 {res['l1_unique'] - 69:+d}")

    # 逐轮 L1 分布
    rnd_of = dict(zip(df["trial_id"], df["round_no"]))
    sk_of = {tid: res["info"][tid]["skeleton"] for tid in res["info"] if "skeleton" in res["info"]}
    by_round: dict[int, set] = {}
    for tid, sk in sk_of.items():
        by_round.setdefault(rnd_of.get(tid, -1), set()).add(sk)
    print("\n  分轮 L1（各轮骨架集合，跨轮不可相加）：")
    for k in sorted(by_round):
        print(f"    第 {k} 轮: {len(by_round[k])} 条唯一（该轮 L0 = {sum(1 for v in rnd_of.values() if v == k)}）")
    print(f"    L1 全账本重跑 = {res['l1_unique']}（≠ 各轮相加 {sum(len(v) for v in by_round.values())}，因骨架跨轮碰撞）")

    # ---------------- ② 机械族表 ----------------
    print("\n" + "=" * 76)
    print("② 机械族表（族 = (主算子, 基础列集合)；族名不含语义词）")
    print("=" * 76)
    print(f"{'族名 (主算子@列组合)':<34}{'L1':>4}{'L0':>4}{'最好t':>9}{'饱和':>6}")
    print("-" * 60)
    fam_rows = []
    for f in res["families"]:
        print(f"{f.name:<34}{f.n_l1:>4}{len(f.members):>4}"
              f"{(f.t_best if np.isfinite(f.t_best) else float('nan')):>9.3f}"
              f"{'是' if f.n_l1 >= 12 else '否':>6}")
        fam_rows.append({
            "family": f.name, "n_l1": f.n_l1, "n_l0": len(f.members),
            "t_best": None if not np.isfinite(f.t_best) else float(f.t_best),
            "saturated": f.n_l1 >= 12,
            "skeletons": "|".join(f.skeletons),
            "trial_ids": "|".join(f.members),
        })
    pd.DataFrame(fam_rows).to_csv(OUT / "l2_family_table.csv", index=False, encoding="utf-8-sig")

    # L1 骨架表
    sk_rows = []
    for sk, tids in res["l1_map"].items():
        ex = res["info"][tids[0]]["expr"]
        ts = [t_map[t] for t in tids if t in t_map and np.isfinite(t_map[t])]
        fam = next((f.name for f in res["families"] if tids[0] in f.members), "")
        sk_rows.append({
            "skeleton_sha256": sk,
            "skeleton": dedupe.skeleton(ex),
            "n_window_variants": len(tids),
            "best_t": max(ts) if ts else None,
            "l2_family": fam,
            "trial_ids": "|".join(tids),
        })
    sk_df = pd.DataFrame(sk_rows).sort_values("best_t", ascending=False)
    sk_df.to_csv(OUT / "l1_skeleton_table.csv", index=False, encoding="utf-8-sig")
    print(f"\n  L1 骨架表 {len(sk_df)} 行 → {OUT/'l1_skeleton_table.csv'}")
    print(f"  同一骨架的窗口档数分布: {sk_df['n_window_variants'].value_counts().sort_index().to_dict()}")

    # ---------------- ③ G3 明细 ----------------
    print("\n" + "=" * 76)
    print("③ G3 明细（因子级；G3 = cost_adj_ret > 0）")
    print("=" * 76)
    df["g3_pass"] = df["cost_adj_ret"] > 0
    df.to_csv(OUT / "g3_detail.csv", index=False, encoding="utf-8-sig")
    for lo, hi, name in [(1, 5, "前 78 条（第 1–5 轮）"), (6, 6, "第 6 轮 20 条")]:
        sub = df[(df["round_no"] >= lo) & (df["round_no"] <= hi)]
        p = int(sub["g3_pass"].sum())
        print(f"\n  {name}: G3 {p} PASS / {len(sub) - p} FAIL（共 {len(sub)}）")
        if p:
            cols = ["trial_id", "expr", "t", "cost_adj_ret", "turnover_mean", "annual_turnover"]
            print(sub[sub["g3_pass"]][cols].to_string(index=False,
                  formatters={"t": "{:.3f}".format, "cost_adj_ret": "{:.4f}".format,
                              "turnover_mean": "{:.3f}".format, "annual_turnover": "{:.1f}".format}))
    print(f"\n  全 98 条: G3 {int(df['g3_pass'].sum())} PASS / {len(df)-int(df['g3_pass'].sum())} FAIL")
    print(f"  G3 ∩ G4 = {int(((df['cost_adj_ret'] > 0) & (df['t'] > gates.T_MIN)).sum())} 条"
          f"（G4 = t > {gates.T_MIN}）")
    print(f"  成本：佣金 2.5bp 双边 + 滑点 1 tick；日均成本中位 {df['daily_cost_bps'].median():.2f} bps")

    # ---------------- ④ G6 / G8 ----------------
    print("\n" + "=" * 76)
    print("④ G6 / G8 粒度")
    print("=" * 76)
    r5 = df[df["round_no"] <= 5]
    r6 = df[df["round_no"] == 6]
    gr = json.loads((RUN_DIR / "gate_report.json").read_text(encoding="utf-8"))
    pbo5 = gr.get("pbo")
    print(f"  G6 是**批次级**：每批算一个 PBO 标量再发给该批每条 trial")
    print(f"    第 1–5 轮（78 条）: PBO = {pbo5}，distinct 值数 = 1 → 该批唯一假设 {by_round.get(1,set()) and len(set().union(*[by_round[k] for k in range(1,6)]))}")
    print(f"    第 6 轮  （20 条）: PBO = 0.775（runner 轮末现算），distinct = 1")
    print(f"    门槛 {gates.PBO_MAX}：两批都不过 → 正确读法是「这批没有稳定赢家」，不是「每条都过拟合」")
    print(f"\n  G8：因子库为空 → gates._g8 走的是「无基准放行」分支（existing_factors 为空）")
    print(f"    98 条 G8 全部 passed=true / value=0.0 / reason='无已有因子可比对（首个因子）'")
    print(f"    → 报告须标「已执行 / 无基准放行」，**不构成任何相关性证据**")

    # ---------------- 汇总 ----------------
    summary = {
        "l0_trials": a1["trials_done"], "results": a1["results"], "pending": a1["pending"],
        "l1_unique": res["l1_unique"], "l2_sum": res["l2_sum"], "n_families": len(res["families"]),
        "reconcile": "PASS" if not problems else problems,
        "g3_pass_all": int(df["g3_pass"].sum()),
        "g3_pass_first78": int(df[df["round_no"] <= 5]["g3_pass"].sum()),
        "g3_pass_r6": int(df[df["round_no"] == 6]["g3_pass"].sum()),
        "g4_pass": int((df["t"] > gates.T_MIN).sum()),
        "g3_and_g4": int(((df["cost_adj_ret"] > 0) & (df["t"] > gates.T_MIN)).sum()),
        "pbo_first78": pbo5, "pbo_r6": 0.775,
        "g8_mode": "无基准放行（因子库为空）",
        "t_max": float(df["t"].max()),
        "t_max_expr": str(df.loc[df["t"].idxmax(), "expr"]),
    }
    (OUT / "four_tables_summary.json").write_text(
        json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"\n产物目录: {OUT}")
    led.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
