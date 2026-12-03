# coding: utf-8
"""R36-A TU 调优 · 第四轮真实参数 sweep（sweep_r36）。

前置：distinct_pkg_sha=12>1（2026-12-01 实测，HR-44 体检）。
与 r34/r34b/r35 的区别——**换参数维度**：
  r34/r34b 扫 MA 窗口与 HHV 窗口×跌破退出，r35 扫退出语义（死叉/吊灯）+ 均线类型（EMA）。
  本轮扫【持仓周期】：BARSLAST(入场信号) >= N（入场后持有满 N 日退出，N=5/10/15/20），
  外加 r35 未扫过的 5 日吊灯跟踪止损（CLOSE<REF(LLV(CLOSE,5),1)）作对照。
管线与 r35 完全一致：c.build.validate_cfg + c.render.render + c/w4/run_kh_c.py 真跑 kh 回测。
结果落 quant/c/out/sweep_r36.json（评分口径与 r34b/r35 相同：cagr - abs(mdd)）。

用法：cd quant && .venv/Scripts/python.exe c/sweep_params_r36.py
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
WORK_DIR = OUT_DIR / "sweep_r36_runs"

PKG = "P20261130-C-0001"        # ma_cross 包（r35 同源，可与其 BASE 直接对照）
ENTRY = "CROSS(MA(CLOSE,5),MA(CLOSE,20))"

# r36 维度：持仓周期 + 5 日吊灯对照
GRIDS = [
    ("fast5_slow20_BASE", "CLOSE<MA(CLOSE,20)"),                          # ⓪ 基准组（出包原参数）
    ("hold5",  "BARSLAST(CROSS(MA(CLOSE,5),MA(CLOSE,20)))>=5"),           # ① 持有 5 日退出
    ("hold10", "BARSLAST(CROSS(MA(CLOSE,5),MA(CLOSE,20)))>=10"),          # ① 持有 10 日退出
    ("hold15", "BARSLAST(CROSS(MA(CLOSE,5),MA(CLOSE,20)))>=15"),          # ① 持有 15 日退出
    ("hold20", "BARSLAST(CROSS(MA(CLOSE,5),MA(CLOSE,20)))>=20"),          # ① 持有 20 日退出
    ("chandelier5", "CLOSE<REF(LLV(CLOSE,5),1)"),                         # ② 5 日吊灯（r35 只扫过 10/20）
]


def score(m: dict | None) -> float:
    if not m:
        return float("-inf")
    return float(m.get("cagr", 0.0) or 0.0) - abs(float(m.get("mdd", 0.0) or 0.0))


def main() -> int:
    t0 = datetime.now()
    pkg = C_ROOT / "packages" / PKG
    cfg0 = json.loads((pkg / "config.json").read_text(encoding="utf-8-sig"))
    plan = json.loads((pkg / "kh_plan.json").read_text(encoding="utf-8-sig"))
    bt = plan["backtest"]
    runs = []
    for label, exit_ in GRIDS:
        cfg = copy.deepcopy(cfg0)
        for key, expr in (("entry", ENTRY), ("exit", exit_)):
            sv = copy.deepcopy(cfg["slots"][key])
            sv["value"] = expr
            sv["assumed"] = True   # 调参扫的是假设参数，按 V16 如实标注
            cfg["slots"][key] = sv
        errs = CB.validate_cfg(cfg)
        if errs:
            runs.append({"pkg": PKG, "params": label, "skip": "validate",
                         "errors": errs, "exit_code": -1})
            print(f"[sweep36] {label}: validate 未过 {errs}", flush=True)
            continue
        res = R.render(cfg)
        d = WORK_DIR / f"{PKG}_{label}"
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
        K.acquire_lock(label=f"sweep36_{PKG}_{label}")
        try:
            row = K.run(kh_cfg, label=f"sweep36_{PKG}_{label}", timeout_s=900)
        finally:
            K.release_lock()
        m = K.metrics(Path(row["result_dir"])) if row["result_dir"] else None
        runs.append({
            "pkg": PKG, "params": label, "entry": ENTRY, "exit": exit_,
            "exit_code": row["exit_code"], "elapsed_s": row["elapsed_s"],
            "result_dir": row["result_dir"], "metrics": m,
            "strategy_sha256": res.sha256,
        })
        print(f"[sweep36] {label}: exit={row['exit_code']} "
              f"metrics={json.dumps(m, ensure_ascii=False) if m else '无结果目录'}",
              flush=True)

    ok = [r for r in runs if r.get("metrics")]
    best = max(ok, key=lambda r: score(r["metrics"])) if ok else None
    base = next((r for r in ok if r["params"] == "fast5_slow20_BASE"), None)
    out = {
        "route": "A", "round": 36, "task": "TU-sweep-r36",
        "precondition": "distinct_pkg_sha=12>1（2026-12-01 实测）",
        "dimension_note": "r36 新维度：持仓周期 BARSLAST(entry)>=N（5/10/15/20）"
                          "+ 5 日吊灯对照；r34/r34b 扫 MA/HHV 窗口、r35 扫退出语义+EMA，均不重复",
        "start": t0.isoformat(timespec="seconds"),
        "end": datetime.now().isoformat(timespec="seconds"),
        "score_rule": "cagr - abs(mdd)（run_kh_c.metrics 口径，与 r34b/r35 一致）",
        "n_runs": len(runs), "n_ok": len(ok),
        "runs": runs,
        "best": best and {
            "pkg": best["pkg"], "params": best["params"],
            "exit": best["exit"], "metrics": best["metrics"],
            "result_dir": best["result_dir"], "score": score(best["metrics"]),
        },
        "baseline": base and {
            "params": base["params"], "metrics": base["metrics"],
            "score": score(base["metrics"]),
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
    (OUT_DIR / "sweep_r36.json").write_text(
        json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"\n[sweep36] {len(ok)}/{len(runs)} 组真跑成功 → c/out/sweep_r36.json")
    if best:
        print(f"[sweep36] best={best['params']} score={score(best['metrics']):.4f}")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
