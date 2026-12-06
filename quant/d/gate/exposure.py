# -*- coding: utf-8 -*-
"""HR-103 · 总敞口档位（风险调节挂「暴露」，不挂「选择」）。

前因（2026-12-02 老板回执 D「另做风控层」，`DEC49-F-APPLY-MODE`）：
F 折减现在乘在个股分数上，实测把 F 从 1.0 打到 0.70、7 个交易日发单名单与金额
零变化——系数被 `min(w_target, 0.20)` 吃掉了。老板的裁定不是「把 F 乘到别处」，
而是**另做一层**：不动选股，只压「今天最多用多少比例的账户资金」。

本模块只做三件事，不碰任何选股/打分逻辑：
  1. 定义档位表（≥4 档、相邻 ≤10 个百分点）——`LEVELS`
  2. 由市场温度选出当日档位——`pick_level`
  3. 判每个档位「历史上触发过没有」——`tested` 标记（元规则 46）

为什么档位能切到 10pp（旧结论说只能切 3 档）：
旧结论的前提是**整笔拒单**——单票上限 0.20、总敞口 0.40 → 只能装 2 只 → 敞口只能
取 0/20/40。但 HR-103 同时落了 `limits.cap_weight_proportional`（按剩余额度比例削减），
一份 20% 的目标可以被削成 15%、12%……于是**档位粒度不再受持仓数限制**。
这条是本模块与 limits 那个函数必须一起看的原因：只加档位表、不改削减方式，
档位会像 F 一样「装了等于没装」（G29 判据 (a)）。

默认关闭：`d/gate/exposure_throttle.json` 的 `enabled=false`、`mode="reject"`。
关闭时 `effective_limits()` 原样返回输入，`run_day` 行为零变化（有 sha256 对照）。
"""
from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path

import pandas as pd

from .rebalance import plan_delta
from .vol_target import combine

QUANT = Path(__file__).resolve().parents[2]
CFG_PATH = Path(__file__).resolve().parent / "exposure_throttle.json"
F_DAILY = QUANT / "d" / "out" / "f_daily.parquet"

# 档位表：f_raw → 目标组合敞口。f_raw 是 F 的温度系数（1.0 正常 / 0.90 偏冷 /
# 0.85 冷 / 0.80 很冷）。用 f_raw 而不是另造一个指标，是为了让档位与现有市场
# 温度同源，避免出现「两套温度互相打架」。
# tested 不写死在这里，由 `level_status()` 拿 311 个交易日实测触发次数算。
# v2.8.29 / HR-107 + HR-108：档位从「绝对敞口小数」改成「满仓基准的系数 λ」。
# 老板 A2 选相对口径、A3 选中等四档、A1 声明满仓基准 100%。
# 单票上限 = full_exposure_base × λ ÷ holdings_n，见 derived_symbol_cap()。
LEVEL_TABLE = (
    {"level": "L4", "f_raw_at": 1.00, "lambda": 1.00, "label": "正常"},
    {"level": "L3", "f_raw_at": 0.90, "lambda": 0.85, "label": "偏冷"},
    {"level": "L2", "f_raw_at": 0.85, "lambda": 0.65, "label": "冷"},
    {"level": "L1", "f_raw_at": 0.80, "lambda": 0.50, "label": "很冷"},
)

# 兼容旧消费者：exposure 字段由 λ × 满仓基准算出（默认基准 1.0，故等于 λ）。
# 不要在别处写死 0.40/0.30/0.20/0.10——那是被废的绝对表口径。
def _lv_exposure(row: dict, base: float = 1.0) -> float:
    if "lambda" in row:
        return round(float(base) * float(row["lambda"]), 10)
    return float(row["exposure"])          # 兼容 L0 等仍用绝对值的特殊档


# 极端档：f_raw 之外再挂一条回撤闸，触发即 0 敞口。
# 为什么单列：0.80 档在 311 个交易日零触发，它和「回撤 10%」都是**设计值**，
# 没被历史验证过，必须单独标 untested（元规则 46），不能混进已验证档位里汇报。
EXTREME_LEVEL = {"level": "L0", "exposure": 0.00, "lambda": 0.0,
                 "label": "极端（回撤闸）", "trigger": "drawdown >= 0.10"}

# v2.8.29 / HR-108：老板要求「保留大盘见底信号提高仓位的窗口，之后再做」。
# 本轮只预留 schema 与校验，**enabled=false 不生效**。任何把它打开的行为
# 都必须另有老板裁定 + 控制组，不能被当成普通参数顺手改。
UPSIDE_WINDOW = {
    "enabled": False,
    "trigger": None,             # 待定：大盘见底信号的权威定义
    "coefficient": None,         # 待定：提高多少仓位
    "tested": False,
    "untested_reason": "老板 2026-12-02 要求预留窗口、之后再做；本轮无信号定义、无系数、无历史验证",
}


def derived_symbol_cap(base: float, lambda_coef: float, n: int) -> float:
    """单票**派生值** = 满仓基准 × 档位系数 ÷ 持仓只数（HR-106/107/110）。

    本函数只算纯派生值，不含硬顶；**生效值必须再对 chain.max_symbol_pos
    兜底硬顶取 min（v2.8.31 / HR-117，老板 2026-12-04：单票占比不能超过
    总仓位/所有资金的 40%）**。硬顶 0.40 时最终生效值：
      base=1.0, λ=1.00, N=2 → 派生 0.50，被硬顶截住 → 生效 0.40
      base=1.0, λ=1.00, N=4 → 派生 0.25 → 生效 0.25
      base=1.0, λ=0.80, N=2 → 派生 0.40 → 生效 0.40
      base=1.0, λ=0.80, N=4 → 派生 0.20 → 生效 0.20
    生效值统一走 effective_symbol_cap()（唯一逻辑源），不许各处内联 min。
    N 缺失或非正 → 抛错，不静默兜底成旧的 0.20。
    """
    if not isinstance(n, int) or isinstance(n, bool) or n <= 0:
        raise ThrottleConfigError(f"holdings_n 非法：{n!r}（必须正整数）")
    return round(float(base) * float(lambda_coef) / n, 10)


def effective_symbol_cap(limits: dict, base: float, lambda_coef: float,
                         n: int) -> tuple[float, float, bool]:
    """单票**生效**上限 = min(兜底硬顶, base×λ÷N)（v2.8.31 / HR-117 · 唯一逻辑源）。

    返回 (生效值, 纯派生值, 是否被硬顶截断)。effective_limits / 快照 / 探针复算
    一律走本函数，不许各自内联 min——口径分叉就是假账的开始。
    """
    raw = derived_symbol_cap(base, lambda_coef, n)
    floor = float(limits["max_symbol_pos"])
    return min(floor, raw), raw, raw > floor + 1e-12


class ThrottleConfigError(RuntimeError):
    pass


def load_throttle(path: str | Path | None = None) -> dict:
    """读档位配置。缺文件 → 抛错，不静默兜底（与 limits.load_limits 同纪律）。"""
    p = Path(path) if path else CFG_PATH
    if not p.is_file():
        raise ThrottleConfigError(f"档位配置不存在：{p}")
    doc = json.loads(p.read_text(encoding="utf-8"))
    for key in ("enabled", "mode", "levels"):
        if key not in doc:
            raise ThrottleConfigError(f"{p} 缺少字段 {key}")
    if doc["mode"] not in ("reject", "trim"):
        raise ThrottleConfigError(f"mode 只允许 reject/trim，读到 {doc['mode']!r}")
    return doc


@lru_cache(maxsize=1)
def _f_raw_counts() -> dict[float, int]:
    """311 个交易日里每个 f_raw 取值出现几次 —— tested 判据的唯一来源。"""
    if not F_DAILY.is_file():
        return {}
    df = pd.read_parquet(F_DAILY, columns=["date", "f_raw"])
    df = df.dropna(subset=["f_raw"])
    return {round(float(k), 2): int(v) for k, v in df["f_raw"].value_counts().items()}


def level_status() -> list[dict]:
    """档位表 + 每档实测触发次数 + tested 标记。"""
    counts = _f_raw_counts()
    out = []
    for row in LEVEL_TABLE:
        n = counts.get(round(float(row["f_raw_at"]), 2), 0)
        out.append({**row, "f_raw_hits": n, "tested": n > 0})
    out.append({**EXTREME_LEVEL, "f_raw_hits": 0, "tested": False,
                "untested_reason": "回撤闸在 311 个交易日的可用样本里从未触发（无净值序列可回放）"})
    return out


def pick_level(f_raw: float | None, drawdown: float | None = None) -> dict:
    """按当日 f_raw 选档；给了 drawdown 且 ≥0.10 则直接打到 0 敞口。

    f_raw 缺失 → 抛错。这里**不许兜底成 1.0**：静默按「正常」放行，正是
    「行情差就少买」失效的经典形态（P11 的教训）。
    """
    if drawdown is not None and float(drawdown) >= 0.10:
        st = {r["level"]: r for r in level_status()}["L0"]
        return {**st, "basis": f"drawdown={float(drawdown):.4f} >= 0.10"}
    if f_raw is None:
        raise ThrottleConfigError("f_raw 缺失：档位无依据，拒绝兜底成 L4")
    f = round(float(f_raw), 2)
    st = {r["level"]: r for r in level_status()}
    # 取「不高于当前温度」的最低档：f_raw=0.87 落在 0.85~0.90 之间 → 用 0.85 那档（更保守）
    chosen = None
    # 取「温度已经跌到的那一档」＝阈值中**不大于 f 的最大者**：
    # f_raw=0.87 落在 0.85~0.90 之间 → 用 0.85 那档（0.20，更保守）。
    # 反向写法（f <= 阈值就选）会把 0.87 判成 0.90 档（0.30），即温度更冷反而少减，
    # 方向是反的 —— T12 单测就是抓这个的（首版确实写反了，已修）。
    for row in LEVEL_TABLE:
        if row["f_raw_at"] <= f + 1e-9:
            if chosen is None or row["f_raw_at"] > chosen["f_raw_at"]:
                chosen = row
    if chosen is None:                      # f < 0.80 → 极端档
        return {**st["L0"], "basis": f"f_raw={f:.2f} < 0.80，落到极端档"}
    return {**st[chosen["level"]], "basis": f"f_raw={f:.2f} → 阈值 {chosen['f_raw_at']:.2f}"}


def effective_limits(limits: dict, throttle: dict, *, f_raw: float | None = None,
                     drawdown: float | None = None,
                     vol_exp: float | None = None,
                     current_exposure: float | None = None,
                     base: float | None = None,
                     holdings_n: int | None = None) -> tuple[dict, dict | None]:
    """把档位（及可选的波动率层）折进两道限额里。关闭时原样返回，**不做任何换算**。

    返回 (limits_eff, decision)。decision 是这次折算的可回读凭证（写进产物），
    不是日志——没有它在产物里，事后无法回答「那天为什么只买了 20%」。

    两层结构（HR-103 must_do 2）：
      第一层 波动率目标（`vol_exp`，连续） × 第二层 回撤/温度阶梯（离散档位）
    两层都开启才相乘；**任一开启而值为空 → 抛错**，不许把缺层当 1.0 放行。
    """
    if not throttle.get("enabled"):
        return dict(limits), None
    lv = pick_level(f_raw, drawdown)
    industry_cap = float(limits["max_industry_pos"])
    # v2.8.29：满仓基准来自 d/config.yaml 的 chain.full_exposure_base（老板 A1=100%）。
    _base = float(base) if base is not None else 1.0
    lv_exposure = _lv_exposure(lv, _base)
    target = min(industry_cap, lv_exposure)

    vol_cfg = throttle.get("vol_layer") or {}
    vol_on = bool(vol_cfg.get("enabled"))
    if vol_on:
        if vol_exp is None:
            raise ThrottleConfigError(
                "vol_layer.enabled=true 但没有给 vol_exp：波动率层缺值不许当 1.0")
        combined = combine(lv_exposure, float(vol_exp))
        target = min(industry_cap, combined)

    # v2.8.29 / HR-110：派生单票上限 = base × λ ÷ N。
    # N 缺失时抛错，不静默退回旧 0.20（「找不到就当老值」正是最贵的洞）。
    if holdings_n is None:
        raise ThrottleConfigError("holdings_n 缺失：档位开启后单票上限必须由 base×λ÷N 派生，不许退回旧常量")
    # v2.8.31 / HR-117（老板 2026-12-04）：派生值之上还有单票硬顶这道门——
    # 占总仓位（所有资金）的比例不得超过 max_symbol_pos（default 0.40）。
    # N=2 满仓派生 0.50 → 截到 0.40；N≥3 时派生值自然低于硬顶，min 不变。
    sym_cap, sym_raw, sym_capped = effective_symbol_cap(
        limits, _base, float(lv.get("lambda", 0.0)), int(holdings_n))

    decision = {"level": lv["level"], "exposure": target, "base_cap": industry_cap,
                "tested": bool(lv["tested"]), "basis": lv["basis"],
                "mode": throttle.get("mode"),
                "full_exposure_base": _base, "holdings_n": int(holdings_n),
                "lambda": float(lv.get("lambda", 0.0)),
                "derived_symbol_cap": sym_cap,
                "derived_symbol_cap_raw": sym_raw,
                "derived_capped_by_floor": sym_capped,
                "derived_formula": f"{_base:.2f} × {float(lv.get('lambda', 0.0)):.2f} ÷ {int(holdings_n)}",
                "upside_window": UPSIDE_WINDOW}
    if vol_on:
        decision.update({"vol_exp": float(vol_exp), "two_layer": True,
                         "level_exposure": lv_exposure,
                         "combined": round(lv_exposure * float(vol_exp), 6)})
    if current_exposure is not None:
        # 容差带：目标与现状差 <2pp 就不动手（否则档位在边界抖动时天天整仓调）。
        plan = plan_delta(float(current_exposure), target)
        decision["rebalance"] = plan
        if not plan["act"]:
            target = float(current_exposure)
            decision["exposure"] = target
            decision["held_by_tolerance"] = True
    # 派生单票上限随 limits 一起返回，调用方必须用它替换 max_pos。
    return ({**limits,
             "max_industry_pos": target,
             "max_symbol_pos_derived": sym_cap}, decision)


def ladder_gap(base: float = 1.0) -> list[float]:
    """相邻档位的敞口差（**小数**，不是百分点）。

    这里不乘 100：`d/gate/**` 属于分数链代码区，A8 判据把代码级 `*100` 视为
    分数链换算泄漏（红线）。百分比格式化只在 scripts/ 层做——那一层才允许打印。

    2026-12-03 修复：v2.8.29 把 LEVEL_TABLE 从绝对敞口（0.40/0.30/0.20/0.10）
    改成 λ 系数（1.00/0.85/0.65/0.50）后，本函数仍按 `r["exposure"]` 取值 →
    每次调用都 KeyError。`scripts/test_exposure_trim.py` 因此整支崩在第 85 行，
    T8/T9/T12 三条自 λ 改口径起**从未执行过**（测试不可跑 ≠ 测试通过）。
    现统一走 `_lv_exposure`：λ 口径按 base 折算，L0 仍用绝对 exposure=0。

    **只算常规档（L4–L1），不含 L0。** L0 是回撤熔断（直接 0 敞口），不是
    「温度档」；把它并进相邻差会让 L1→L0 的 50% 跳变逼着把 L1 压到 0.01，
    那是为了让指标好看而改产品。P11 的 MAX_GAP 也只算 λ>0 的档（HR-114）。
    """
    caps = [_lv_exposure(r, base) for r in LEVEL_TABLE]
    caps = sorted(set(caps), reverse=True)
    return [round(a - b, 6) for a, b in zip(caps, caps[1:])]
