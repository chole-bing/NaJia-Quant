# -*- coding: utf-8 -*-
"""敞口档位实测对照（HR-103 · 四档 λ → 组合敞口百分比，不许贴设计值）

真源：`docs/exposure_levels_bench.json`（scripts/bench_exposure_levels.py 跑出来的
逐日逐档逐模式实测：n_emit / amount / exposure_pct / trims）。本模块只做汇总与判读，
不重算回测、不改数字。

为什么必须分 reject / trim 两种模式报
------------------------------------
2026-12-03 实测（7 个交易日）：
  · trim 路径：40 / 30 / 20 / 10 / 0%，相邻档差恒为 10pp —— 符合「≤10pp」；
  · reject 路径：40% / 29.89% / **0%** / 0% / 0% —— λ=0.2 时没有任何单票能过
    20% 单票上限，整批被拒，敞口断崖到 0，相邻差 29.89pp。

这不是数据脏，是 reject 语义（全收或全拒）在低档位的必然结果。
把它平均成一个「敞口 20%」才是假账——那正是 HR-103 要防的东西。
所以本模块给出两列，并直接判 reject 不适合低敞口，不给它洗白。
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))  # quant/ui
from presenter import pct_num as _pct_num  # noqa: E402  ×100 只在 presenter 里做
from typing import Any, Dict, List, Optional

ROOT = Path(__file__).resolve().parents[2]          # quant/
BENCH = ROOT / "docs" / "exposure_levels_bench.json"
REPRO = ("cd quant && .venv/Scripts/python.exe scripts/bench_exposure_levels.py"
         "  # 重算 docs/exposure_levels_bench.json")

MAX_ADJ = 10.0     # 相邻档差上限（pp），HR-103 原文


def _err(msg: str, code: str = "EXPOSURE_BENCH_MISSING") -> Dict[str, Any]:
    return {"ok": False, "error_code": code, "message": msg, "levels": [], "modes": {}}


def get_levels(_params: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    if not BENCH.is_file():
        return _err("敞口实测文件缺失：docs/exposure_levels_bench.json。"
                    "先跑 scripts/bench_exposure_levels.py，不许手填。")
    try:
        doc = json.loads(BENCH.read_text(encoding="utf-8-sig"))
    except (OSError, ValueError) as e:
        return _err("敞口实测文件读不了：{0}".format(e))

    grid = doc.get("grid") or {}
    dates = list(grid.keys())
    if not dates:
        return _err("敞口实测文件里没有 grid（逐日数据），无法汇总")

    levels = sorted({k for v in grid.values() for k in v}, key=float, reverse=True)
    modes: Dict[str, List[Dict[str, Any]]] = {}
    for mode in ("trim", "reject"):
        rows: List[Dict[str, Any]] = []
        prev = None
        for lv in levels:
            vals = [v[lv][mode]["exposure_pct"]
                    for v in grid.values() if lv in v and mode in v[lv]]
            if not vals:
                continue
            mean = round(sum(vals) / len(vals), 2)   # vals 已是百分比，无需换算
            diff = None if prev is None else round(prev - mean, 2)
            rows.append({
                "lambda": float(lv),
                "mean_pct": mean,
                "min_pct": round(min(vals), 2),
                "max_pct": round(max(vals), 2),
                "n_days": len(vals),
                "adjacent_diff_pp": diff,
                "adjacent_ok": None if diff is None else abs(diff) <= MAX_ADJ,
            })
            prev = mean
        bad = [r for r in rows if r["adjacent_ok"] is False]
        # 退化档位：相邻两档的实测敞口几乎相同（<1pp）→ 这两档在老板眼里是一档。
        # 为什么单列这个数：老板看到的是一根 5 档滑条，若 20/10/0 三档敞口都是 0%，
        # 他以为自己有 5 档、实际只有 2 档。这属于「控件在说谎」，必须显式报出来，
        # 不许用「语义如此」一句话带过去——那句话老板看不到。
        degenerate = [
            {"lambda_hi": rows[i - 1]["lambda"], "lambda_lo": rows[i]["lambda"],
             "pct_hi": rows[i - 1]["mean_pct"], "pct_lo": rows[i]["mean_pct"],
             "diff_pp": round(abs(rows[i - 1]["mean_pct"] - rows[i]["mean_pct"]), 2)}
            for i in range(1, len(rows))
            if abs(rows[i - 1]["mean_pct"] - rows[i]["mean_pct"]) < 1.0
        ]
        distinct = sorted({round(r["mean_pct"], 1) for r in rows})
        modes[mode] = rows
        modes[mode + "_verdict"] = {
            "max_adjacent_diff_pp": max(
                [abs(r["adjacent_diff_pp"]) for r in rows if r["adjacent_diff_pp"] is not None],
                default=None),
            "violations": [{"lambda": r["lambda"], "diff_pp": r["adjacent_diff_pp"]} for r in bad],
            "ok": not bad,
            "declared_levels": len(rows),
            "effective_levels": len(distinct),
            "distinct_pcts": distinct,
            "degenerate_pairs": degenerate,
            "ladder_note": (
                "{0} 档声明值里只有 {1} 档产出不同敞口{2}".format(
                    len(rows), len(distinct),
                    "；退化区间：" + "、".join(
                        "λ{0}→{1}（{2}% vs {3}%）".format(
                            d["lambda_hi"], d["lambda_lo"], d["pct_hi"], d["pct_lo"])
                        for d in degenerate)
                    if degenerate else "，每档都不同")
            ),
        }

    observed = (doc.get("dates") or dates)
    return {
        "ok": True,
        "levels": [float(x) for x in levels],
        "modes": modes,
        "max_adjacent_pp": MAX_ADJ,
        "days_observed": len(observed),
        "observed_from": min(observed) if observed else None,
        "observed_to": max(observed) if observed else None,
        "generated_at": doc.get("generated_at"),
        "src": "docs/exposure_levels_bench.json",
        "repro": REPRO,
        "note": ("相邻档差按「各档 7 日均值」的差算，不是设计值之差。"
                 "reject 模式在 λ=0.2 断崖为 0 是语义结果（单票全拒），"
                 "不是算错；低敞口只能用 trim。"),
    }


# ---------------------------------------------------------------------------
# 解释链路（R50-05）：λ 是怎么变成最终组合敞口的
#
# 为什么需要它：上面那张表只给「λ=0.3 → 29.98%」这个结果。老板看到的是一张
# 结果表，中间的三道门（杠杆硬顶 / 行业未知 / 总敞口门）全部不可见。于是
# 「为什么 0.3 是 29.98 而不是 30」「为什么 0.2 直接是 0」只能靠猜。
# 一条没有中间步骤的数字，等于一个不可反驳的数字。
#
# 数据来源（全部现场读，不写死）：
#   · 三道门的判定顺序与阈值：d/gate/limits.py 的注释与 load_limits()
#   · 每档实测敞口：docs/exposure_levels_bench.json 的 grid
#   · 最深欠量点：同文件 counterexample_scan（脚本扫 0.02–0.50 得出，不写死）
# ---------------------------------------------------------------------------
LIMITS_SRC = ROOT / "d" / "gate" / "limits.py"
GATES = [
    {"n": 1, "name": "杠杆硬顶", "rule": "持仓市值 / 权益 > max_total_pos → 整笔拒（不许削减）",
     "kind": "reject_always"},
    {"n": 2, "name": "行业未知", "rule": "industry == unknown → 整笔拒（保守分支，不许削减放行）",
     "kind": "reject_always"},
    {"n": 3, "name": "总敞口门",
     "rule": "已用 + 本笔 > 目标敞口 → reject 整笔拒 / trim 按剩余 room 削减",
     "kind": "mode_dependent"},
]


def _real_limits() -> Dict[str, Any]:
    """读 limits.py 的真实阈值。读不到就返回空，由调用方标 missing，不猜默认值。"""
    try:
        sys.path.insert(0, str(ROOT))
        from d.gate.limits import load_limits          # type: ignore
        lim = load_limits()
        return {"max_total_pos": float(lim["max_total_pos"]),
                "max_industry_pos": float(lim["max_industry_pos"]),
                "src": "d/gate/limits.py::load_limits()", "missing": False}
    except Exception as exc:                            # noqa: BLE001
        return {"missing": True, "reason": "读不到 d/gate/limits.py：{0}".format(exc)}


def chain(_params: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    """GET /api/exposure/chain → λ 到组合敞口的逐步推导（每步带真源）。"""
    base = get_levels()
    if not base.get("ok"):
        return {"ok": False, "error_code": base.get("error_code"),
                "message": base.get("message"), "steps": []}

    lim = _real_limits()
    if lim.get("missing"):
        return {"ok": False, "error_code": "LIMITS_UNREADABLE",
                "message": lim["reason"], "steps": []}

    try:
        doc = json.loads(BENCH.read_text(encoding="utf-8-sig"))
    except (OSError, ValueError) as e:
        return {"ok": False, "error_code": "EXPOSURE_BENCH_MISSING",
                "message": "同一份实测文件读不了：{0}".format(e), "steps": []}

    cap = lim["max_industry_pos"]
    ladder = []
    for lv in base["levels"]:
        eff = min(cap, lv)                 # 生效上限：min(组合上限, 档位系数)
        row = {"lambda": lv, "effective_cap_pct": _pct_num(eff),
               "cap_binding": "max_industry_pos" if lv > cap else "lambda",
               "modes": {}}
        for mode in ("reject", "trim"):
            vals = [v[str(lv) if str(lv) in v else "{0:.2f}".format(lv)][mode]["exposure_pct"]
                    for v in (doc.get("grid") or {}).values()
                    if (str(("{0:.2f}".format(lv))) in v)]
            if not vals:
                continue
            mean = round(sum(vals) / len(vals), 2)   # vals 已是百分比，无需换算
            row["modes"][mode] = {
                "exposure_pct": mean,
                "undershoot_pp": _pct_num(eff) - mean,
                "days": len(vals),
            }
        ladder.append(row)

    scan = doc.get("counterexample_scan") or {}
    worst = None
    for day, rec in scan.items():
        u = rec.get("undershoot_reject_pp")
        if u is None:
            continue
        if worst is None or u > worst.get("undershoot_reject_pp", -1e9):
            worst = {"date": day, "target_pct": _pct_num(rec["target"]),
                     "reject_pct": rec["reject"]["exposure_pct"],
                     "reject_emit": rec["reject"].get("n_emit"),
                     "undershoot_reject_pp": u,
                     "trim_pct": rec["trim"]["exposure_pct"],
                     "trim_emit": rec["trim"].get("n_emit"),
                     "undershoot_trim_pp": rec["undershoot_trim_pp"]}

    steps = [
        {"step": 1, "title": "档位系数 λ", "detail": "老板/配置给出的目标敞口（0–1）",
         "src": "config → target_exposure 入参"},
        {"step": 2, "title": "生效上限 = min(max_industry_pos, λ)",
         "detail": "组合敞口上限 max_industry_pos={0:.2f} 与 λ 取小；λ 更大时上限被 0.40 咬住"
                   .format(cap),
         "src": "{0}（load_limits 实测 max_industry_pos={1}）".format(lim["src"], cap)},
        {"step": 3, "title": "过三道门（顺序固定）",
         "detail": "；".join("{0}. {1}：{2}".format(g["n"], g["name"], g["rule"])
                            for g in GATES),
         "src": "d/gate/limits.py:128-136（互斥与优先级写死在该段注释，有单测断言）"},
        {"step": 4, "title": "成交与敞口", "detail": "逐笔下单，累计 total_used / 权益 → 组合敞口%",
         "src": "scripts/bench_exposure_levels.py::simulate（重跑第 5–9 步）"},
    ]

    conclusion = None
    if worst:
        conclusion = (
            "扫描 0.02–0.50 后，reject 模式最深欠量出现在 target {0:.0f}%（{1}）："
            "实际敞口 {2:.1f}%，欠 {3:.1f}pp，当日成交 {4} 笔——"
            "因为单票目标就超过该上限，第 3 道门整笔拒且不削减，于是敞口归零。"
            "同一天 trim 模式敞口 {5:.1f}%（欠 {6:.1f}pp），按剩余 room 削减到贴着目标。"
        ).format(worst["target_pct"], worst["date"], worst["reject_pct"],
                 worst["undershoot_reject_pp"], worst["reject_emit"],
                 worst["trim_pct"], worst["undershoot_trim_pp"])

    return {
        "ok": True,
        "limits": lim,
        "steps": steps,
        "ladder": ladder,
        "worst_case": worst,
        "conclusion": conclusion,
        "gates": GATES,
        "src": "docs/exposure_levels_bench.json + d/gate/limits.py",
        "repro": "curl 'http://127.0.0.1:8877/api/exposure/chain'",
        "note": "每一步都指到文件/函数，不给「综合来看」这类没有中间步骤的结论。",
    }
