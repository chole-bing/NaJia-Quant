# coding: utf-8
"""R37-A TU 调优 · 第四维度真实参数 sweep（sweep_r37）。

前置：distinct_pkg_sha=12>1（2026-12-01 实测，HR-44 体检）。
历史维度不许重复：r34/r34b=MA/HHV 窗口、r35=退出语义+EMA、r36=持仓周期 BARSLAST+5日吊灯(LLV)。
本轮换【止损宽度】维度：HHV(20) 吊灯跟踪止损的**回撤宽度** x%——
  exit = CLOSE < REF(HHV(CLOSE,20),1)*(1-x)，x=0/0.03/0.05/0.08/0.12。
  与 r36 的 5 日 LLV 吊灯不同：参照系是 20 日高点（HHV）且第一次显式扫"宽度"这个旋钮。
  函数 HHV/REF 均在渲染白名单（c/render/render.py _TDX_ALIAS），算术为受限 eval 原生支持。
管线与 r36 完全一致：c.build.validate_cfg + c.render.render + c/w4/run_kh_c.py 真跑 kh 回测。
结果落 quant/c/out/sweep_r37.json（评分口径不变：cagr - abs(mdd)）。
产物 assumed=true：只供数，不擅改包。

用法：cd quant && .venv/Scripts/python.exe c/sweep_params_r37.py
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
WORK_DIR = OUT_DIR / "sweep_r37_runs"

PKG = "P20261130-C-0001"        # ma_cross 包（r35/r36 同源，可与 BASE 直接对照）
ENTRY = "CROSS(MA(CLOSE,5),MA(CLOSE,20))"

# r37 维度：HHV(20) 吊灯止损宽度 x（0% = 触碰 20 日高点回撤即出，作宽度下界对照）
GRIDS = [
    ("fast5_slow20_BASE", "CLOSE<MA(CLOSE,20)"),                      # ⓪ 基准组（出包原参数）
    ("hhv20_w000", "CLOSE<REF(HHV(CLOSE,20),1)*(1-0.00)"),            # ① 宽度 0%
    ("hhv20_w003", "CLOSE<REF(HHV(CLOSE,20),1)*(1-0.03)"),            # ② 宽度 3%
    ("hhv20_w005", "CLOSE<REF(HHV(CLOSE,20),1)*(1-0.05)"),            # ③ 宽度 5%
    ("hhv20_w008", "CLOSE<REF(HHV(CLOSE,20),1)*(1-0.08)"),            # ④ 宽度 8%
    ("hhv20_w012", "CLOSE<REF(HHV(CLOSE,20),1)*(1-0.12)"),            # ⑤ 宽度 12%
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
            print(f"[sweep37] {label}: validate 未过 {errs}", flush=True)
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
        K.acquire_lock(label=f"sweep37_{PKG}_{label}")
        try:
            row = K.run(kh_cfg, label=f"sweep37_{PKG}_{label}", timeout_s=900)
        finally:
            K.release_lock()
        m = K.metrics(Path(row["result_dir"])) if row["result_dir"] else None
        runs.append({
            "pkg": PKG, "params": label, "entry": ENTRY, "exit": exit_,
            "exit_code": row["exit_code"], "elapsed_s": row["elapsed_s"],
            "result_dir": row["result_dir"], "metrics": m,
            "strategy_sha256": res.sha256,
        })
        print(f"[sweep37] {label}: exit={row['exit_code']} "
              f"metrics={json.dumps(m, ensure_ascii=False) if m else '无结果目录'}",
              flush=True)

    ok = [r for r in runs if r.get("metrics")]
    best = max(ok, key=lambda r: score(r["metrics"])) if ok else None
    base = next((r for r in ok if r["params"] == "fast5_slow20_BASE"), None)
    out = {
        "route": "A", "round": 37, "task": "TU-sweep-r37",
        "precondition": "distinct_pkg_sha=12>1（2026-12-01 实测）",
        "dimension_note": "r37 新维度：HHV(20) 吊灯止损宽度 (1-x)，x=0/3/5/8/12%；"
                          "r34/r34b 扫 MA/HHV 窗口、r35 扫退出语义+EMA、"
                          "r36 扫持仓周期 BARSLAST+5日LLV吊灯，均不重复",
        "start": t0.isoformat(timespec="seconds"),
        "end": datetime.now().isoformat(timespec="seconds"),
        "score_rule": "cagr - abs(mdd)（run_kh_c.metrics 口径，与 r34b/r35/r36 一致）",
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
    (OUT_DIR / "sweep_r37.json").write_text(
        json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"\n[sweep37] {len(ok)}/{len(runs)} 组真跑成功 → c/out/sweep_r37.json")
    if best:
        print(f"[sweep37] best={best['params']} score={score(best['metrics']):.4f}")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
