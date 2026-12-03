"""F 折减影响对照材料 + 观察期台账（HR-75 / NF75）。

这份东西回答老板那句「什么时候真打折」，而不是替老板打折
------------------------------------------------------------
HR-75 的两件事分开做，不许混：
  1) **观察期台账**（state/loop/f_reduction_observation.json）：从红灯上线次日起，
     每个交易日记一行 —— 这天该不该折减、触发源是哪几个因子、折减对当日选股的影响。
     台账每天追加，10 个交易日后才算齐；未齐之前不许报「已完成」。
  2) **对照材料**（docs/f_reduction_impact_<NN>.md）：用**历史已有打分层**回算
     「折减 vs 不折减」的候选池差异，让老板在拍板前就能看到代价，而不是拍完才知道。

数据全部现场从真源算，不写死任何数：
  d/out/f_daily.parquet            → f_raw / f_dry_run / 哪些 F_* 因子 <1
  d/out/scores_<YYYYMMDD>.parquet  → s_final（当前 dry 口径，f_total 恒 1.0）
                                    s_final_if_live（若折减生效的口径）、t_low、emitted
两个口径的差就是折减的真实影响：差异条数 / 越过 t_low 的条数 / 分数变化幅度。

用法
----
    python scripts/build_f_obs_ledger.py --write            # 追加今日 + 重算对照，写台账与 md
    python scripts/build_f_obs_ledger.py --check            # 复算比对，不一致 exit=1（幂等判据）
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import pandas as pd

QUANT = Path(__file__).resolve().parent.parent
OUT = QUANT / "state" / "loop" / "f_reduction_observation.json"
DOCS = QUANT / "docs"
F_DAILY = QUANT / "d" / "out" / "f_daily.parquet"
SCORES = QUANT / "d" / "out"
REPRO = "python scripts/build_f_obs_ledger.py --write"

FACTOR_COLS = ["F_volume", "F_breadth", "F_limit", "F_oil", "F_fx", "F_rate", "F_credit",
               "F_vix", "F_commodity", "F_north", "F_margin", "F_news", "F_liquid",
               "F_share", "F_valuation", "F_basis"]


def _days_from_faily() -> pd.DataFrame:
    df = pd.read_parquet(F_DAILY)
    df["date"] = df["date"].astype(str).str[:10]
    return df.sort_values("date").reset_index(drop=True)


def _score_dates() -> list[str]:
    out = []
    for p in sorted(SCORES.glob("scores_*.parquet")):
        stem = p.stem.split("_", 1)[1]
        if len(stem) == 8 and stem.isdigit():
            out.append(f"{stem[:4]}-{stem[4:6]}-{stem[6:]}")
    return out


def _impact(date: str) -> dict | None:
    """某日「折减 vs 不折减」的候选池差异。缺打分层返回 None（调用方显式记 missing）。"""
    p = SCORES / f"scores_{date.replace('-', '')}.parquet"
    if not p.is_file():
        return None
    s = pd.read_parquet(p)
    need = {"s_final", "s_final_if_live", "t_low"}
    if not need.issubset(s.columns):
        return None
    d = (s["s_final_if_live"] - s["s_final"]).abs()
    diff_rows = int((d > 1e-12).sum())
    pass_now = s["s_final"] >= s["t_low"]
    pass_live = s["s_final_if_live"] >= s["t_low"]
    cross_down = int((pass_now & ~pass_live).sum())     # 折减后掉出阈值的票
    cross_up = int((~pass_now & pass_live).sum())       # 折减后反而进来的（理论上 0）
    return {
        "date": date,
        "symbols": int(len(s)),
        "score_changed": diff_rows,
        "crossed_below_t_low": cross_down,
        "crossed_above_t_low": cross_up,
        "max_abs_delta": round(float(d.max()) if len(d) else 0.0, 6),
        "mean_abs_delta": round(float(d.mean()) if len(d) else 0.0, 6),
        "emitted_now": int(s["emitted"].astype(bool).sum()) if "emitted" in s.columns else None,
    }


def build() -> dict:
    fd = _days_from_faily()
    dry_start = None
    # 红灯上线起点：f_dry_run 为 True 且已进入「超期」的连续段的起点。
    flags = fd["f_dry_run"].astype(bool).tolist()
    run_start = None
    for i, v in enumerate(flags):
        if v and run_start is None:
            run_start = i
        elif not v:
            run_start = None
    if run_start is not None:
        dry_start = str(fd.iloc[run_start]["date"])
    last = str(fd.iloc[-1]["date"])

    # 观察期从「红灯上线次日」起 = 2026-12-01 之后；首日 12-01 本身作为基线日单列
    obs_days = []
    for _, row in fd.iterrows():
        d = str(row["date"])
        if d < "2026-12-01":
            continue
        fired = [c for c in FACTOR_COLS if pd.notna(row.get(c)) and float(row[c]) < 1.0 - 1e-12]
        rec = {
            "date": d,
            "should_reduce": bool(float(row["f_raw"]) < 1.0 - 1e-12),
            "f_raw": round(float(row["f_raw"]), 6),
            "f_total_current": round(float(row["f_total"]), 6),
            "alerts_count": int(row["alerts_count"]),
            "alert_sources": fired,
            "f_dry_run": bool(row["f_dry_run"]),
        }
        imp = _impact(d)
        if imp is None:
            rec["impact"] = "missing"
            rec["impact_reason"] = f"d/out/scores_{d.replace('-', '')}.parquet 无打分层（当日未跑选股）"
        else:
            rec["impact"] = {k: imp[k] for k in
                             ("symbols", "score_changed", "crossed_below_t_low",
                              "crossed_above_t_low", "max_abs_delta", "mean_abs_delta")}
        obs_days.append(rec)

    # 对照材料用全部有打分层的日子（历史 7 天），这是老板拍板要看的代价
    all_imp = [x for x in (_impact(d) for d in _score_dates()) if x]
    doc = {
        "_doc": "F 折减观察期台账（HR-75）。obs_days 每日追加，10 个交易日后才算齐；"
                "未齐前 status=observing，禁止报「已完成」。",
        "generated_by": REPRO,
        "dry_run_start": dry_start,
        "latest_f_daily": last,
        "observation_since": "2026-12-01",
        "required_trading_days": 10,
        "observed_trading_days": len(obs_days),
        "status": "observing" if len(obs_days) < 10 else "complete",
        "obs_days": obs_days,
        "impact_all_dates": all_imp,
        "guardrails": ["f_dry_run 保持 true（HR-75 观察期内禁止改）",
                       "不改 f 折减公式", "不用「大致/估计」代替实测数"],
    }
    return doc


def _render_md(doc: dict) -> str:
    L = []
    L.append("# F 折减影响对照材料（自动生成，勿手改）\n")
    L.append(f"- 生成命令：`{REPRO}`")
    L.append(f"- f_dry_run 连续 dry 起点：{doc['dry_run_start']}；f_daily 最新：{doc['latest_f_daily']}")
    L.append(f"- 观察期：自 {doc['observation_since']} 起，需 {doc['required_trading_days']} 个交易日，"
             f"已记 {doc['observed_trading_days']} 天 → **status={doc['status']}**\n")
    L.append("## 一、折减若生效的真实代价（按已有打分层回算）\n")
    L.append("| 交易日 | 标的数 | 分数变化的票 | 掉出 t_low | 反而进池 | 最大单票变化 | 平均变化 |")
    L.append("|---|---|---|---|---|---|---|")
    for r in doc["impact_all_dates"]:
        L.append(f"| {r['date']} | {r['symbols']} | {r['score_changed']} | "
                 f"{r['crossed_below_t_low']} | {r['crossed_above_t_low']} | "
                 f"{r['max_abs_delta']:.4f} | {r['mean_abs_delta']:.4f} |")
    L.append("")
    L.append("读法：`掉出 t_low` = 折减生效后当日会少选的票数；`最大单票变化` = s_final 被压低的绝对幅度。"
             "**这两个数就是「不打折」的机会成本 vs 「打折」的漏选代价。**\n")
    L.append("## 二、观察期台账（每日一行）\n")
    L.append("| 交易日 | 该不该折减 | f_raw | 当前 f_total | 触发源 | 折减影响 |")
    L.append("|---|---|---|---|---|---|")
    for r in doc["obs_days"]:
        imp = r["impact"]
        if imp == "missing":
            cell = f"未算（{r['impact_reason']}）"
        else:
            cell = f"变化 {imp['score_changed']} 票 / 掉出 {imp['crossed_below_t_low']} 票"
        src = ",".join(r["alert_sources"]) or "无"
        L.append(f"| {r['date']} | {'是' if r['should_reduce'] else '否'} | {r['f_raw']:.2f} | "
                 f"{r['f_total_current']:.2f} | {src} | {cell} |")
    L.append("")
    L.append("## 三、观察期护栏（HR-75 原文，观察期内不许破）\n")
    for g in doc["guardrails"]:
        L.append(f"- {g}")
    L.append("\n> 转正不在本脚本职责内：需老板书面批 + 记录日期 + 同轮升协议版本（HR-65 原文）。")
    return "\n".join(L) + "\n"


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--write", action="store_true")
    ap.add_argument("--check", action="store_true")
    ap.add_argument("--round", default="48")
    args = ap.parse_args()

    doc = build()
    md = _render_md(doc)
    md_path = DOCS / f"f_reduction_impact_{args.round}.md"

    if args.check:
        if not OUT.is_file():
            print(f"[FAIL] 台账不存在：{OUT}")
            return 1
        old = json.loads(OUT.read_text(encoding="utf-8-sig"))
        a, b = old.get("obs_days"), doc["obs_days"]
        if json.dumps(a, ensure_ascii=False, sort_keys=True) != json.dumps(b, ensure_ascii=False, sort_keys=True):
            print("[FAIL] 重算结果与台账不一致（台账被手改或有新数据未入库）")
            return 1
        print(f"[OK] 幂等：重算与台账一致（{len(b)} 天，status={doc['status']}）")
        return 0

    if args.write:
        OUT.write_text(json.dumps(doc, ensure_ascii=False, indent=1), encoding="utf-8")
        DOCS.mkdir(parents=True, exist_ok=True)
        md_path.write_text(md, encoding="utf-8")
        print(f"已写 {OUT.relative_to(QUANT)}（{len(doc['obs_days'])} 天，status={doc['status']}）")
        print(f"已写 {md_path.relative_to(QUANT)}")
        red = [d for d in doc["obs_days"] if d["should_reduce"]]
        print(f"观察期内「该折减」的交易日 {len(red)} 天：{[d['date'] for d in red]}")
        for r in doc["impact_all_dates"][-3:]:
            print(f"  影响 {r['date']}：变化 {r['score_changed']}/{r['symbols']} 票，"
                  f"掉出 t_low {r['crossed_below_t_low']} 票，最大变化 {r['max_abs_delta']:.4f}")
        return 0

    print(json.dumps({k: v for k, v in doc.items() if k != "obs_days"}, ensure_ascii=False, indent=1)[:1500])
    return 0


if __name__ == "__main__":
    sys.exit(main())
