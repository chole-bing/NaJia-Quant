# coding: utf-8
"""参数平原：MA 长度 {5,10,20,30,60} 两两组合共 10 组，逐组真跑 kh。

为什么必须逐组真跑，不许"调一下参数估一下"
--------------------------------------------------------------------------
单点回测（只报 5+20）无法区分"这组参数有效"和"这组参数恰好在这段历史上有效"。
平原的作用是看**邻域**：如果 5+20 最优、而 5+30 和 10+20 都衰减过半，
那 5+20 就是临界拟合出来的一个尖峰，不能进 official。

口径固定项（10 组必须完全一致，否则不是平原）
--------------------------------------------------------------------------
- 入场 `CROSS(MA(CLOSE,a),MA(CLOSE,b))`，出场 `CROSS(MA(CLOSE,b),MA(CLOSE,a))`
  —— 严格对应原话"金叉买、死叉卖"，不夹带别的出场条件
- 同一份 costs 槽位、同一区间、同一初始资金、同一标的
- 每一组都走 `c.build`（唯一落盘入口），再拿它的 strategy.py 进 kh；
  不手写策略源码，也不手改渲染结果

`filters` 槽位在这一层**不生效**：single_timing 骨架只把 FILTERS 赋值，
从不读取（详见报告里的合同缺口 R-2）。所以平原数字是"无趋势过滤"的。
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

from c.build import build as do_build
from c.w4 import session as S
from c.w4 import run_kh_c as K

C_ROOT = Path(__file__).resolve().parents[1]
OUT = C_ROOT / "w4" / "plain"
LENGTHS = (5, 10, 20, 30, 60)
BASE_CASE = C_ROOT / "w4" / "cases" / "caseB_final.json"


def combos() -> list[tuple[int, int]]:
    return [(a, b) for i, a in enumerate(LENGTHS) for b in LENGTHS[i + 1:]]


def cfg_for(a: int, b: int, base: dict) -> dict:
    cfg = json.loads(json.dumps(base, ensure_ascii=False))
    for key, expr in (("entry", f"CROSS(MA(CLOSE,{a}),MA(CLOSE,{b}))"),
                      ("exit", f"CROSS(MA(CLOSE,{b}),MA(CLOSE,{a}))")):
        cfg["slots"][key]["value"] = expr
        cfg["slots"][key]["why_default"] = (
            f"用户未指定双均线天数；{a}/{b} 是参数平原里的一组，作 baseline 用")
    return cfg


def main() -> int:
    case = S.load_case(BASE_CASE)
    base = S.to_config(case, "ma_cross")
    costs = base["slots"]["costs"]["value"]
    tc = K.cost_from_slot(costs, is_etf=True)

    rows = []
    K.acquire_lock("plain-10-combos")
    try:
        for a, b in combos():
            label = f"MA{a}-{b}"
            cfg = cfg_for(a, b, base)
            cpath = OUT / label / "config.json"
            cpath.parent.mkdir(parents=True, exist_ok=True)
            cpath.write_text(json.dumps(cfg, ensure_ascii=False, indent=2) + "\n",
                            encoding="utf-8")
            rc, s = do_build(cfg, package=False, verbose=False)
            if rc != 0:
                print(f"!! {label} build 失败 rc={rc} {s}")
                return rc
            strat = Path(s["work_dir"]) / "strategy.py"
            khc = K.make_kh_cfg(strat, OUT / label / "run.kh",
                               stock_list=["510300.SH"], trade_cost=tc)
            r = K.run(khc, label=label)
            if r["exit_code"] != 0 or not r["result_dir"]:
                print(f"!! {label} kh 失败 {r['tail'][-300:]}")
                rows.append({"label": label, "a": a, "b": b, "error": r["tail"][-200:]})
                continue
            m = K.metrics(Path(r["result_dir"]))
            rows.append({"label": label, "a": a, "b": b,
                         "cagr": m["cagr"], "mdd": m["mdd"], "n_trades": m["n_trades"],
                         "equity_end": m["equity_end"], "cfg_id": s["cfg_id"],
                         "result_dir": r["result_dir"]})
            print(f"{label:>9}  年化 {m['cagr']*100:6.2f}%  回撤 {m['mdd']*100:6.2f}%  "
                  f"交易 {m['n_trades']:3d} 次")
    finally:
        K.release_lock()

    (OUT / "plain.json").write_text(
        json.dumps({"costs_used": tc, "rows": rows}, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8")
    print(f"\n已写 {OUT / 'plain.json'}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
