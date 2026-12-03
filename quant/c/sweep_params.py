# coding: utf-8
"""R34-A TU 参数调优最小闭环（HR-44：distinct_pkg_sha=12，允许真实调参）。

做什么
--------------------------------------------------------------------------
对 2 个不同 package 配置（C-0001 ma_cross / C-0003 breakout）各扫 3 组参数，
每组用 c.build 的同一渲染管线出 strategy.py，再用 c/w4/run_kh_c.py 的现有
kh 回测路径真跑（不是模拟、不是编数），逐组取同口径指标
（年化 / 最大回撤 / 交易次数，口径写死在 run_kh_c.metrics）。

结果落盘 quant/c/out/sweep_r34.json，带每组真实 exit_code 与 result_dir，
可复核（result_dir 就是 khQuant backtest_results 下的真实目录）。

用法
--------------------------------------------------------------------------
    cd quant && .venv/Scripts/python.exe c/sweep_params.py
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
WORK_DIR = OUT_DIR / "sweep_r34_runs"

# 参数网格：每组 (参数标签, entry 表达式, exit 表达式)
GRIDS = {
    "ma_cross": [
        ("fast5_slow20",  "CROSS(MA(CLOSE,5),MA(CLOSE,20))",  "CLOSE<MA(CLOSE,20)"),
        ("fast10_slow20", "CROSS(MA(CLOSE,10),MA(CLOSE,20))", "CLOSE<MA(CLOSE,20)"),
        ("fast10_slow30", "CROSS(MA(CLOSE,10),MA(CLOSE,30))", "CLOSE<MA(CLOSE,30)"),
    ],
    "breakout": [
        ("hhv20_ma10", "CLOSE>REF(HHV(CLOSE,20),1)", "CLOSE<MA(CLOSE,10)"),
        ("hhv30_ma10", "CLOSE>REF(HHV(CLOSE,30),1)", "CLOSE<MA(CLOSE,10)"),
        ("hhv20_ma20", "CLOSE>REF(HHV(CLOSE,20),1)", "CLOSE<MA(CLOSE,20)"),
    ],
}

PACKAGES = [
    ("P20261130-C-0001", "ma_cross"),
    ("P20261130-C-0003", "breakout"),
]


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
            K.acquire_lock(label=f"sweep_{pkg_id}_{label}")
            try:
                row = K.run(kh_cfg, label=f"sweep_{pkg_id}_{label}", timeout_s=600)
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
            print(f"[sweep] {pkg_id} {label}: exit={row['exit_code']} "
                  f"metrics={json.dumps(m, ensure_ascii=False) if m else '无结果目录'}",
                  flush=True)

    ok = [r for r in runs if r.get("metrics")]
    best = max(ok, key=lambda r: score(r["metrics"])) if ok else None
    out = {
        "route": "A", "task": "TU-sweep", "start": t0.isoformat(timespec="seconds"),
        "end": datetime.now().isoformat(timespec="seconds"),
        "score_rule": "cagr - abs(mdd)（run_kh_c.metrics 口径）",
        "n_runs": len(runs), "n_ok": len(ok),
        "runs": runs,
        "best": best and {
            "pkg": best["pkg"], "strategy_type": best["strategy_type"],
            "params": best["params"], "metrics": best["metrics"],
            "result_dir": best["result_dir"],
        },
    }
    OUT_DIR.mkdir(exist_ok=True)
    out_p = OUT_DIR / "sweep_r34.json"
    out_p.write_text(json.dumps(out, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"[sweep] 完成 {len(ok)}/{len(runs)} 组真实回测 → {out_p}")
    if best:
        m = best["metrics"]
        print(f"[sweep] 最优：{best['pkg']} {best['strategy_type']} {best['params']} "
              f"cagr={m.get('cagr')} mdd={m.get('mdd')} "
              f"trades={m.get('n_trades')}")
    return 0 if len(ok) >= 6 else 1


if __name__ == "__main__":
    sys.exit(main())
