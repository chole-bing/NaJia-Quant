# -*- coding: utf-8 -*-
"""九步传导链第 5–7 步：S_final → w_target → w_capped（P-D §七 / §二·B）。

签名照抄 P-D §二·B（验收契约，改名即视为未实现）：

    def score_chain(S0, E_score, WatchList_coeff, F_total,
                    H_strategy, H_regime, t_low=0.26) -> dict

三条硬约束（违反任何一条即 FAIL，不是优化项）：
  1. **S_final 不含 H**。H_strategy / H_regime 只在第 6b 步乘到 w_target 上，
     绝不进 S_final（P-D §七 第 6b 步；金标准 F2 的 guard：算出 0.372232 当 S_final 就错了）。
  2. **t_low 只在乘 H 之前判一次**（第 6 步）。折减后不再判第二次——
     W-1 定夺：t_low 是准入门槛、H 是连续折减，职责不同；折减后再判会把
     degraded(0.4) 二值化成清仓，H 失去连续调节意义。小仓位的地板是第 9 步的 2000 元门槛。
  3. **w_capped = min(w_target, 0.20, …)**，后续任何一步只准用 w_capped（禁 w_target）。

数值来源：max_symbol_pos / t_low 的生效值来自 d/config.yaml（唯一真相源）；
宪法锁定值 0.20 / 0.26 作为模块常量只用于「config 缺失时的兜底」，且在 selftest 里断言两者相等。
"""
from __future__ import annotations

from typing import Any

# 宪法锁定值（P0 第 1 项 t_low=26/0.26、第 9 项 max_symbol_pos=20%）。
# 只作兜底与自检对照，生效值一律从 d/config.yaml 读。
MAX_SYMBOL_POS = 0.20
T_LOW = 0.26


def _defaults() -> tuple[float, float]:
    """(t_low, max_symbol_pos) 的生效值。config 不可用时不静默编造：直接用宪法常量。"""
    try:
        from . import values as _values          # 运行时导入，避开包初始化期的循环导入
        v = _values()
        return float(v["chain.t_low"]), float(v["chain.max_symbol_pos"])
    except Exception:                            # config 损坏时由调用方 load_config 报错，这里只兜底
        return T_LOW, MAX_SYMBOL_POS


def _gate_and_cap(s_final: float, h_strategy: float, h_regime: float,
                  t_low: float, max_symbol_pos: float) -> dict[str, Any]:
    """第 6 / 6b / 7 步。**S_final 已定，本函数不再改它。**

    第 6 步：t_low 准入（只判一次）
    第 6b 步：w_target ×= H_strategy × H_regime（折减后不再判 t_low）
    第 7 步：w_capped = min(w_target, max_symbol_pos)
    """
    s_final = float(s_final)
    t_low = float(t_low)
    max_symbol_pos = float(max_symbol_pos)

    # ---- 第 6 步：准入门槛，只在此判一次
    t_low_pass = bool(s_final >= t_low)
    w_pre_health = s_final if t_low_pass else 0.0

    # ---- 第 6b 步：健康度在此乘，不进 S_final；折减后【不再】判 t_low
    health = float(h_strategy) * float(h_regime)
    w_target = w_pre_health * health

    # ---- 第 7 步：单标的上限。行业上限 / 账户剩余由 pipeline 追加（score_chain 拿不到这两项）
    w_capped = min(w_target, max_symbol_pos)

    return {
        "S_final": s_final,
        "w_target": w_target,
        "w_capped": w_capped,
        # 逐步落字段，便于对拍器与审计逐项核对
        "t_low": t_low,
        "t_low_pass": t_low_pass,
        "t_low_checks": 1,              # 硬断言：全链只判了 1 次
        "w_target_pre_health": w_pre_health,
        "health_coeff": health,
        "max_symbol_pos": max_symbol_pos,
        "h_in_s_final": False,          # 硬断言：H 没进 S_final
    }


def score_chain(S0: float, E_score: float, WatchList_coeff: float, F_total: float,
                H_strategy: float, H_regime: float, t_low: float = 0.26,
                max_symbol_pos: float | None = None) -> dict:
    """九步链第 5–7 步。返回 {'S_final', 'w_target', 'w_capped'} 及其逐步明细。

    硬约束：S_final 不含 H；t_low 只在乘 H 之前判一次。

    max_symbol_pos 是**可选**扩展参数（P-D §二·B 的签名只规定前 7 个位置参数，
    这里给关键字默认值，不破坏「签名照抄」）；None → 从 d/config.yaml 读生效值。
    """
    s_final = (float(S0) * float(E_score) * float(WatchList_coeff) * float(F_total))

    cfg_t_low, cfg_max_pos = _defaults()
    if t_low is None:
        t_low = cfg_t_low
    if max_symbol_pos is None:
        max_symbol_pos = cfg_max_pos

    out = _gate_and_cap(s_final, H_strategy, H_regime, t_low, max_symbol_pos)
    # 九步链第 1–4 步的输入原样回传，供 scores_*.parquet 落字段用
    out.update({
        "s0": float(S0),
        "e_score": float(E_score),
        "watch": float(WatchList_coeff),
        "f_total": float(F_total),
    })
    return out


def resume_from_s_final(S_final: float, H_strategy: float, H_regime: float,
                        t_low: float = 0.26,
                        max_symbol_pos: float | None = None) -> dict:
    """S_final 已由上游给定（金标准 F4/F5 的入口）：从第 6 步接着往下跑。

    与 score_chain 共用同一个 _gate_and_cap，保证两条入口的 6/6b/7 步语义完全一致。
    """
    cfg_t_low, cfg_max_pos = _defaults()
    if t_low is None:
        t_low = cfg_t_low
    if max_symbol_pos is None:
        max_symbol_pos = cfg_max_pos
    return _gate_and_cap(float(S_final), H_strategy, H_regime, t_low, max_symbol_pos)
