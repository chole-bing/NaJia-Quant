# -*- coding: utf-8 -*-
"""限制 / 计划 / 分析 三联快照（HR-116 · 2026-12-03）。

## 为什么要有这个文件

老板 2026-12-03：「每次限制、计划、分析情况都要在看板上可以看出来。」

此前这三种信息散在三处、且两处根本不存在：
  · **限制**：档位决策只活在 run_day 的返回值里，进程一退就没了；`d/out/` 只有
    orders / scores / alerts 三件套，没有一份「今天按什么规则限制」的凭据。
  · **计划**：买单在 orders_*.csv，卖单（主动调仓）连文件都没有——`plan_sell_down`
    写完后从未被 run_day 调用，是**死代码**（2026-12-03 实测 grep 只有定义没有调用）。
  · **分析**：为什么落到这个档位、单票上限怎么算出来、被哪条硬顶截断，全靠人问。

本模块把三者落成一份 `d/out/limits_YYYYMMDD.json`，看板只读这一份。
**所有数字都在这里当场算**，页面不许写死任何值（写死就会和配置漂移）。

## 一个必须被看见的计算：硬顶截断

v2.8.31 / HR-117（老板 2026-12-04 两点口径）落地后：
  · 单票门：chain.max_symbol_pos default 0.40——单票占比不得超过总仓位（所有资金）
    的 40%；档位派生值 base×λ÷N 同样被它截顶（N=2 满仓 0.50 → 0.40）。
  · 全局累计门：chain.max_industry_pos default 1.0——不再承担「总敞口门」角色，
    四档目标总敞口回归 full_exposure_base×λ（100%/85%/65%/50% 真正生效）；
    禁杠杆由 max_total_pos=1.0 把守。

`level_effect()` 仍逐档算 `min(硬顶, base×λ)`：四档结果相同就置
`ladder_effective=false` 并写明原因，看板据此显示黄条——这条自证逻辑保留，
防止将来有人把全局门改回去时悄悄复发。
"""
from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path
from typing import Any

QUANT = Path(__file__).resolve().parents[2]
OUT_DIR = QUANT / "d" / "out"
SCHEMA = 1


def _now() -> str:
    return datetime.now().strftime("%Y-%m-%dT%H:%M:%S")


def level_effect(throttle: dict | None, base: float, hard_cap: float,
                 holdings_n: int, sym_floor: float | None = None) -> dict:
    """逐档算「意图敞口 vs 实际生效敞口」，判断档位是否真的改变了总敞口。"""
    if not throttle:
        return {"available": False, "reason": "档位未开启（exposure_throttle.enabled=false）",
                "ladder_effective": None, "rows": []}
    from .exposure import LEVEL_TABLE, derived_symbol_cap
    rows = []
    for r in LEVEL_TABLE:
        lam = float(r["lambda"])
        intended = round(base * lam, 10)
        applied = round(min(hard_cap, intended), 10)
        rows.append({
            "level": r["level"], "label": r["label"], "lambda": lam,
            "intended_exposure": intended, "applied_exposure": applied,
            "symbol_cap": (min(sym_floor, derived_symbol_cap(base, lam, holdings_n))
                           if sym_floor is not None
                           else derived_symbol_cap(base, lam, holdings_n)),
            "truncated": applied < intended - 1e-9,
        })
    distinct = {r["applied_exposure"] for r in rows}
    ok = len(distinct) > 1
    out = {
        "available": True,
        "base": base, "hard_cap": hard_cap, "holdings_n": holdings_n,
        "rows": rows,
        "ladder_effective": ok,
        "distinct_applied": sorted(distinct, reverse=True),
    }
    if not ok:
        out["reason"] = (
            f"四档目标总敞口全部被 max_industry_pos={hard_cap:.0%} 截断为同一值 "
            f"{rows[0]['applied_exposure']:.0%}：档位只改变单票上限分配，"
            "不改变「总共投多少钱」。要让档位真的降总敞口，须把硬顶提到满仓基准"
            f"{base:.0%}（宪法参数，待老板裁定 HR-117）。"
        )
    return out


def build_snapshot(*, as_of: str, limits: dict, limits_eff: dict,
                   throttle: dict | None, account: dict, plan: dict,
                   broker: dict, base: float, holdings_n: int,
                   sell_plan: dict | None = None,
                   price_source: str | None = None) -> dict:
    """把一轮的 限制 / 计划 / 分析 组装成可回读的 JSON（纯函数，不落盘）。"""
    hard_cap = float(limits["max_industry_pos"])
    eff_cap = float(limits_eff.get("max_industry_pos", hard_cap))
    sym_cap = limits_eff.get("max_symbol_pos_derived")
    sym_cap_eff = sym_cap if sym_cap is not None else limits_eff.get("max_symbol_pos_effective")

    ladder = level_effect(throttle, base, hard_cap, holdings_n,
                          sym_floor=float(limits["max_symbol_pos"]))

    # 截断判定取「档位本来的意图」，不是 decision["exposure"]——后者在容差带生效时
    # 已被替换成当前敞口（0.3895），拿它比会算出「没截断」，把 40% 硬顶藏掉。
    trunc = None
    if throttle and ladder.get("available"):
        row = next((r for r in ladder["rows"] if r["level"] == throttle.get("level")), None)
        if row and row["truncated"]:
            trunc = {"by": "max_industry_pos", "intended": row["intended_exposure"],
                     "applied": row["applied_exposure"],
                     "note": (f"档位 {row['level']} 目标 {row['intended_exposure']:.0%} 被总敞口硬顶 "
                              f"{hard_cap:.0%} 截断，实际最多 {row['applied_exposure']:.0%}"
                              + (f"；容差带再保持当前 {float(throttle.get('exposure')):.2%}"
                                 if throttle.get("held_by_tolerance") else ""))}

    analysis: list[dict] = []
    if throttle:
        _row = next((r for r in ladder.get("rows", [])
                     if r["level"] == throttle.get("level")), {})
        analysis.append({"key": "档位", "value": f"{throttle.get('level')} · "
                          f"{throttle.get('label', '')}".strip(" ·"),
                          "why": throttle.get("basis")})
        analysis.append({"key": "档位系数 λ", "value": f"{throttle.get('lambda')}",
                          "why": (f"满仓基准 {throttle.get('full_exposure_base')} × λ = "
                                  f"意图总敞口 {_row.get('intended_exposure', 0):.0%}；"
                                  f"硬顶 {hard_cap:.0%} → 实际 {_row.get('applied_exposure', 0):.0%}")})
        analysis.append({"key": "单票上限",
                          "value": f"{float(sym_cap_eff):.2%}" if sym_cap_eff else "未派生",
                          "why": (f"base {base:.2f} × λ ÷ N{holdings_n} = "
                                  f"{throttle.get('derived_formula')}")
                          if sym_cap is not None else
                          (f"档位未开启 → 取 min(兜底, base÷N{holdings_n}) = "
                           f"{float(sym_cap_eff):.2%}" if sym_cap_eff else
                           "档位未开启且取不到 N，无法派生")})
        analysis.append({"key": "持仓只数 N", "value": str(holdings_n),
                          "why": "控制台可调（chain.holdings_n）；N 决定单票上限的分母"})
        if throttle.get("tested") is False:
            analysis.append({"key": "档位是否被历史验证", "value": "未触发（untested）",
                              "why": "元规则 46：该档在 311 个交易日从未触发，是设计值不是验证值"})
        if throttle.get("held_by_tolerance"):
            analysis.append({"key": "容差带", "value": f"保持当前 {float(throttle.get('exposure')):.2%}",
                              "why": "目标与现状差 <2pp，不动手；否则档位在边界抖动时会天天整仓调仓"})
    else:
        analysis.append({"key": "档位", "value": "未开启",
                          "why": "exposure_throttle.enabled=false，本次只按固定限额执行"})

    analysis.append({"key": "总敞口硬顶", "value": f"{hard_cap:.0%}",
                      "why": "accept/params.yaml 的 chain.max_industry_pos（全局累计口径，"
                             "DR23-01=B）；它高于档位目标时不起作用，低于时截断"})
    analysis.append({"key": "账户资金口径", "value": f"{account.get('total_asset', 0):,.0f} 元",
                      "why": f"可用现金 {account.get('cash_left', 0):,.0f} 元；"
                             f"当前敞口 {account.get('current_exposure_disp', '未知')}"})
    if sell_plan is not None:
        analysis.append({"key": "主动调仓", "value": ("需减仓" if sell_plan.get("act") else "不动"),
                          "why": (f"当前 {sell_plan.get('current', 0):.1%} → 目标 "
                                  f"{sell_plan.get('target', 0):.1%}，"
                                  f"削减比例 {sell_plan.get('cut_ratio', 0):.1%}；"
                                  "容差带 2pp 内不动")
                          if sell_plan.get("act") else
                          str((sell_plan.get("plan") or {}).get("reason")
                              or sell_plan.get("direction") or "无需减仓")})

    return {
        "schema": SCHEMA,
        "as_of": as_of,
        "generated_at": _now(),
        "limits": {
            "hard": {"max_total_pos": limits["max_total_pos"],
                     "max_industry_pos": hard_cap,
                     "max_symbol_pos": float(limits["max_symbol_pos"])},
            "effective": {"max_industry_pos": eff_cap,
                          "max_symbol_pos": sym_cap_eff},
            "truncated": trunc,
        },
        "throttle": throttle,
        "ladder_effect": ladder,
        "account": account,
        "plan": plan,
        "sell_plan": ({k: v for k, v in sell_plan.items()
                       if k in ("act", "direction", "current", "target", "cut_ratio",
                                "orders", "suppressed", "post_exposure_est", "plan")}
                      if sell_plan else None),
        "broker": broker,
        "analysis": analysis,
        "price_source": price_source,
    }


def write_snapshot(snap: dict, out_dir: Path | None = None) -> Path:
    d = Path(out_dir) if out_dir else OUT_DIR
    d.mkdir(parents=True, exist_ok=True)
    p = d / f"limits_{snap['as_of'].replace('-', '')}.json"
    p.write_text(json.dumps(snap, ensure_ascii=False, indent=2, default=str),
                 encoding="utf-8")
    return p


def load_snapshot(date_stamp: str | None = None, out_dir: Path | None = None) -> dict | None:
    """读最新（或指定日期）快照。读不到返回 None，由调用方显式说明缺什么。"""
    d = Path(out_dir) if out_dir else OUT_DIR
    if date_stamp:
        p = d / f"limits_{date_stamp}.json"
        files = [p] if p.is_file() else []
    else:
        files = sorted(d.glob("limits_*.json"))
    if not files:
        return None
    try:
        return json.loads(files[-1].read_text(encoding="utf-8"))
    except Exception:
        return None
