# coding: utf-8
"""R35-A TU 调优 · 第三轮真实参数 sweep（sweep_r35）。

前置：distinct_pkg_sha=12>1（2026-12-01 实测，见 evidence_r35_agentA.json）。
与 r34 / r34b 的区别——**换参数维度**，避免重复扫：
  r34 扫了 MA 窗口（fast 5/10，slow 20/30），r34b 扩到 fast 3/20、slow 60、
  breakout HHV 10/20/30/40，退出一律是「收盘跌破 MA」这一种语义。
  本轮扫【退出语义 + 均线类型】维度：
    ① 死叉退出：CROSS(MA(快),MA(慢)) 快线下穿慢线（对称退出）
    ② 吊灯退出：CLOSE < REF(LLV(CLOSE,N),1)（N 日最低点跟踪止损）
    ③ EMA 替代 MA：入场/退出全部换成 EMA
管线与 r34b 完全一致：c.build 渲染 + c/w4/run_kh_c.py 真跑 kh 回测。
结果落 quant/c/out/sweep_r35.json；摘要另写 state/loop/tu_sweep_35.json。

用法：cd quant && .venv/Scripts/python.exe c/sweep_params_r35.py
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
WORK_DIR = OUT_DIR / "sweep_r35_runs"

# r35 维度：退出语义 + 均线类型（r34/r34b 没扫过的组合）
GRIDS = {
    "ma_cross": [
        ("fast5_slow20_BASE", "CROSS(MA(CLOSE,5),MA(CLOSE,20))",
         "CLOSE<MA(CLOSE,20)"),                        # ⓪ 出包原参数（基准组）
        ("ma10_20_death10_20", "CROSS(MA(CLOSE,10),MA(CLOSE,20))",
         "CROSS(MA(CLOSE,20),MA(CLOSE,10))"),          # ① 死叉退出=慢线上穿快线
        ("ma10_30_death10_30", "CROSS(MA(CLOSE,10),MA(CLOSE,30))",
         "CROSS(MA(CLOSE,30),MA(CLOSE,10))"),          # ① 死叉退出（r34 最优 entry）
        ("ema5_20",  "CROSS(EMA(CLOSE,5),EMA(CLOSE,20))",
         "CLOSE<EMA(CLOSE,20)"),                          # ③ EMA 替代 MA
        ("ema10_30", "CROSS(EMA(CLOSE,10),EMA(CLOSE,30))",
         "CLOSE<EMA(CLOSE,30)"),                          # ③ EMA 替代 MA
    ],
    "breakout": [
        ("hhv20_death5_10",  "CLOSE>REF(HHV(CLOSE,20),1)",
         "CROSS(MA(CLOSE,5),MA(CLOSE,10))"),             # ① 死叉退出
        ("hhv20_chandelier10", "CLOSE>REF(HHV(CLOSE,20),1)",
         "CLOSE<REF(LLV(CLOSE,10),1)"),                  # ② 吊灯退出（10 日低点）
        ("hhv20_chandelier20", "CLOSE>REF(HHV(CLOSE,20),1)",
         "CLOSE<REF(LLV(CLOSE,20),1)"),                  # ② 吊灯退出（20 日低点）
        ("hhv30_chandelier10", "CLOSE>REF(HHV(CLOSE,30),1)",
         "CLOSE<REF(LLV(CLOSE,10),1)"),                  # ①+② 组合
    ],
}

PACKAGES = [
    ("P20261130-C-0001", "ma_cross"),
    ("P20261130-C-0003", "breakout"),
]

BASELINE = {"pkg": "P20261130-C-0001", "params": "fast5_slow20_BASE"}   # 出包原参数
R34B_BEST = {"pkg": "P20261130-C-0001", "params": "fast10_slow30"}  # r34b 最优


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
                sv["assumed"] = True   # 调参扫的是假设参数，按 V16 如实标注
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
            K.acquire_lock(label=f"sweep35_{pkg_id}_{label}")
            try:
                row = K.run(kh_cfg, label=f"sweep35_{pkg_id}_{label}", timeout_s=900)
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
            print(f"[sweep35] {pkg_id} {label}: exit={row['exit_code']} "
                  f"metrics={json.dumps(m, ensure_ascii=False) if m else '无结果目录'}",
                  flush=True)

    ok = [r for r in runs if r.get("metrics")]
    best = max(ok, key=lambda r: score(r["metrics"])) if ok else None
    base = next((r for r in ok if r["pkg"] == BASELINE["pkg"]
                 and r["params"] == BASELINE["params"]), None)
    out = {
        "route": "A", "task": "TU-sweep-r35",
        "precondition": "distinct_pkg_sha=12>1（2026-12-01 实测 distinct_pkg_sha=12）",
        "dimension_note": "r35 新维度：退出语义（死叉/吊灯）+ 均线类型（EMA）；"
                          "r34/r34b 已扫的 MA 窗口与 HHV 窗口×跌破退出不再重复",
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
    (OUT_DIR / "sweep_r35.json").write_text(
        json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"\n[sweep35] {len(ok)}/{len(runs)} 组真跑成功 → c/out/sweep_r35.json")
    if best:
        print(f"[sweep35] best={best['params']} score={score(best['metrics']):.4f}")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
