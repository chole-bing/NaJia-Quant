# coding: utf-8
"""R34 AgentA TU-调优前置体检 · 第二轮真实参数 sweep（sweep_r34b）。

前置：scripts/audit_c_pkg_sha.py 实测 distinct_pkg_sha=12>1 → 允许真实调参。
做法：沿用 c/sweep_params.py 的同一管线（c.build 渲染 + c/w4/run_kh_c.py 真跑
kh 回测），本轮在 r34 网格基础上扩到 8 组参数（含新慢线 60 / 新快线 3 / 20），
覆盖 ma_cross 与 breakout 两类策略。结果落 quant/c/out/sweep_r34b.json，
每组带真实 exit_code 与 khQuant result_dir，可复核。

用法：cd quant && .venv/Scripts/python.exe c/sweep_params_r34b.py
"""
from __future__ import annotations

import copy
import json
import sys
from datetime import datetime
from pathlib import Path

C_ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(C_ROOT.parent))

from c import build as CB                       # noqa: E402
from c.render import render as R                # noqa: E402
from c.w4 import run_kh_c as K                  # noqa: E402

OUT_DIR = C_ROOT / "out"
WORK_DIR = OUT_DIR / "sweep_r34b_runs"

GRIDS = {
    "ma_cross": [
        ("fast3_slow20",  "CROSS(MA(CLOSE,3),MA(CLOSE,20))",  "CLOSE<MA(CLOSE,20)"),
        ("fast5_slow20",  "CROSS(MA(CLOSE,5),MA(CLOSE,20))",  "CLOSE<MA(CLOSE,20)"),
        ("fast10_slow30", "CROSS(MA(CLOSE,10),MA(CLOSE,30))", "CLOSE<MA(CLOSE,30)"),
        ("fast20_slow60", "CROSS(MA(CLOSE,20),MA(CLOSE,60))", "CLOSE<MA(CLOSE,60)"),
    ],
    "breakout": [
        ("hhv10_ma10", "CLOSE>REF(HHV(CLOSE,10),1)", "CLOSE<MA(CLOSE,10)"),
        ("hhv20_ma10", "CLOSE>REF(HHV(CLOSE,20),1)", "CLOSE<MA(CLOSE,10)"),
        ("hhv30_ma20", "CLOSE>REF(HHV(CLOSE,30),1)", "CLOSE<MA(CLOSE,20)"),
        ("hhv40_ma10", "CLOSE>REF(HHV(CLOSE,40),1)", "CLOSE<MA(CLOSE,10)"),
    ],
}

PACKAGES = [
    ("P20261130-C-0001", "ma_cross"),
    ("P20261130-C-0003", "breakout"),
]

BASELINE = {"pkg": "P20261130-C-0001", "params": "fast5_slow20"}   # r34 出包原参数


def score(m: dict | None) -> float:
    """选优口径：年化收益 − 最大回撤绝对值（缺指标判 -inf，不装好）。"""
    if not m:
        return float("-inf")
    return float(m.get("cagr", 0.0) or 0.0) - abs(float(m.get("mdd", 0.0) or 0.0))


def main() -> int:
    t0 = datetime.now()
    runs = []
    for pkg_id, stype in PACKAGES:
        pkg = C_ROOT / "packages" / pkg_id
        cfg0 = json.loads((pkg / "config.json").read_text(encoding="utf-8-sig"))
        plan = json.loads((pkg / "kh_plan.json").read_text(encoding="utf-8-sig"))
        bt = plan["backtest"]
        for label, entry, exit_ in GRIDS[stype]:
            cfg = copy.deepcopy(cfg0)
            for key, expr in (("entry", entry), ("exit", exit_)):
                sv = copy.deepcopy(cfg["slots"][key])
                sv["value"] = expr
                sv["assumed"] = True   # 调参扫的是假设参数，原话里没有这些数字，按 V16 如实标注
                cfg["slots"][key] = sv
            errs = CB.validate_cfg(cfg)
            if errs:
                runs.append({"pkg": pkg_id, "strategy_type": stype, "params": label,
                             "skip": "validate", "errors": errs, "exit_code": -1})
                continue
            res = R.render(cfg)
            d = WORK_DIR / f"{pkg_id}_{label}"
            d.mkdir(parents=True, exist_ok=True)
            strat = d / "strategy.py"
            strat.write_text(res.code, encoding="utf-8", newline="\n")
            kh_cfg = K.make_kh_cfg(
                strat, d / "run.kh",
                stock_list=plan["stock_list"],
                start=bt.get("start_time", "20200101"), end=bt["end_time"],
                kline_period=plan["kline_period"],
                init_capital=bt.get("init_capital", 100000.0),
                benchmark=bt.get("benchmark", "sh.000300"),
                trade_cost=plan["trade_cost"])
            K.acquire_lock(label=f"sweepb_{pkg_id}_{label}")
            try:
                row = K.run(kh_cfg, label=f"sweepb_{pkg_id}_{label}", timeout_s=600)
            finally:
                K.release_lock()
            m = K.metrics(Path(row["result_dir"])) if row["result_dir"] else None
            runs.append({
                "pkg": pkg_id, "strategy_type": stype, "params": label,
                "entry": entry, "exit": exit_,
                "exit_code": row["exit_code"], "elapsed_s": row["elapsed_s"],
                "result_dir": row["result_dir"], "metrics": m,
                "strategy_sha256": res.sha256,
            })
            print(f"[sweepb] {pkg_id} {label}: exit={row['exit_code']} "
                  f"metrics={json.dumps(m, ensure_ascii=False) if m else '无结果目录'}",
                  flush=True)

    ok = [r for r in runs if r.get("metrics")]
    best = max(ok, key=lambda r: score(r["metrics"])) if ok else None
    base = next((r for r in ok if r["pkg"] == BASELINE["pkg"]
                 and r["params"] == BASELINE["params"]), None)
    out = {
        "route": "A", "task": "TU-sweep-r34b",
        "precondition": "distinct_pkg_sha=12>1（scripts/audit_c_pkg_sha.py 实测）",
        "start": t0.isoformat(timespec="seconds"),
        "end": datetime.now().isoformat(timespec="seconds"),
        "score_rule": "cagr - abs(mdd)（run_kh_c.metrics 口径）",
        "n_runs": len(runs), "n_ok": len(ok),
        "runs": runs,
        "best": best and {
            "pkg": best["pkg"], "strategy_type": best["strategy_type"],
            "params": best["params"], "metrics": best["metrics"],
            "result_dir": best["result_dir"], "score": score(best["metrics"]),
        },
        "baseline": base and {
            "pkg": base["pkg"], "params": base["params"],
            "metrics": base["metrics"], "score": score(base["metrics"]),
        },
        "best_vs_baseline": (best and base and {
            "score_best": round(score(best["metrics"]), 6),
            "score_baseline": round(score(base["metrics"]), 6),
            "delta_score": round(score(best["metrics"]) - score(base["metrics"]), 6),
            "delta_cagr": round(float(best["metrics"].get("cagr") or 0.0)
                                - float(base["metrics"].get("cagr") or 0.0), 6),
            "delta_mdd": round(abs(float(best["metrics"].get("mdd") or 0.0))
                               - abs(float(base["metrics"].get("mdd") or 0.0)), 6),
        }),
    }
    OUT_DIR.mkdir(exist_ok=True)
    out_p = OUT_DIR / "sweep_r34b.json"
    out_p.write_text(json.dumps(out, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"[sweepb] 完成 {len(ok)}/{len(runs)} 组真实回测 → {out_p}")
    if best and base:
        print(f"[sweepb] 最优：{best['pkg']} {best['strategy_type']} {best['params']} "
              f"score={out['best_vs_baseline']['score_best']} "
              f"vs 基准 {base['params']} score={out['best_vs_baseline']['score_baseline']} "
              f"(Δscore={out['best_vs_baseline']['delta_score']})")
    return 0 if len(ok) >= 4 else 1


if __name__ == "__main__":
    sys.exit(main())
