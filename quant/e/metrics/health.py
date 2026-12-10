# -*- coding: utf-8 -*-
"""verdict 判定（healthy / warmup / watch / degraded / broken）。

三条不可违反的规则（写死在代码里，不靠调用方自觉）：
  1. **冷启动**：策略上线 < 20 个交易日 → 强制 `warmup`（权重 1.0），
     reasons 写「样本不足 N=…，暂不判定」。样本不足时**不许**判 degraded。
  2. **降权必须有原因**：`weight_coeff < 1.0` 而 `reasons` 为空 → 直接抛 AssertionError。
  3. **broken 只能人工恢复**：broken 之后即便指标回升也不许自升，必须 `resume`（写 operator）。

`health_report.json` 的字段名严格按 P-E §3.1，`validate_report()` 会在写盘前拦下任何改名/缺字段。
"""
from __future__ import annotations

from e.config import CFG

REPORT_KEYS = ("date", "account", "strategies", "account_level")
STRATEGY_KEYS = ("strategy_id", "verdict", "weight_coeff", "rolling_ir_20d",
                 "rolling_ir_60d", "mdd_60d", "consecutive_losses", "reasons", "since",
                 "weight_basis")
WEIGHT_BASIS_KEYS = ("value", "source", "excluded", "excluded_reason")
ACCOUNT_LEVEL_KEYS = ("mdd", "exposure")


class HealthError(AssertionError):
    pass


def _reason_mdd(val: float, thresh: float) -> str:
    return f"60日MDD {val:+.2%} 超阈 {-thresh:.0%}"


def _reason_ir(val: float) -> str:
    return f"20日IR转负({val:+.2f})"


def _reason_ir_slip(slope: float, now: float, prev: float) -> str:
    return f"60日IR 由 {prev:+.2f} 下滑至 {now:+.2f}（Δ{slope:+.2f}）"


def classify(m: dict, n_trading_days: int, broken_locked: bool = False,
             since_broken: str | None = None) -> dict:
    """单策略判定。m 为 perf.metrics(strategy_id=...) 的返回。

    返回 {'verdict','weight_coeff','reasons'}，顺序即优先级：broken > degraded > watch > healthy。
    """
    ir20 = m.get("rolling_ir_20d")
    ir60 = m.get("rolling_ir_60d")
    mdd = float(m.get("mdd_60d") or 0.0)
    consec = int(m.get("consecutive_losses") or 0)
    slope = m.get("ir_slope")

    # ---- 冷启动（最高优先级，先于一切指标判定）
    if n_trading_days < CFG.WARMUP_MIN_TRADING_DAYS:
        return {
            "verdict": "warmup",
            "weight_coeff": CFG.WEIGHT_COEFF["warmup"],
            "reasons": [f"样本不足 N={n_trading_days}，暂不判定"
                        f"（阈值 {CFG.WARMUP_MIN_TRADING_DAYS} 个交易日）"],
        }

    # ---- broken 锁（人工恢复前不许自升）
    if broken_locked:
        return {
            "verdict": "broken",
            "weight_coeff": CFG.WEIGHT_COEFF["broken"],
            "reasons": [f"已于 {since_broken or '此前'} 判 broken，需人工恢复"
                        f"（写 operator 执行 resume）后才回升"],
        }

    reasons: list[str] = []

    # ---- broken
    if mdd <= -CFG.MDD_BROKEN:
        reasons.append(f"60日MDD {mdd:+.2%} 越过硬线 {-CFG.MDD_BROKEN:.0%}")
    if consec >= CFG.CONSEC_BROKEN:
        reasons.append(f"连亏{consec}笔 ≥{CFG.CONSEC_BROKEN}")
    if reasons:
        return {"verdict": "broken", "weight_coeff": CFG.WEIGHT_COEFF["broken"],
                "reasons": reasons}

    # ---- degraded
    if ir20 is not None and ir20 <= CFG.IR_NEGATIVE:
        reasons.append(_reason_ir(ir20))
    if consec >= CFG.CONSEC_DEGRADED:
        reasons.append(f"连亏{consec}笔")
    if mdd <= -CFG.MDD_DEGRADED:
        reasons.append(_reason_mdd(mdd, CFG.MDD_DEGRADED))
    if reasons:
        return {"verdict": "degraded", "weight_coeff": CFG.WEIGHT_COEFF["degraded"],
                "reasons": reasons}

    # ---- watch
    if consec >= CFG.CONSEC_WATCH:
        reasons.append(f"连亏{consec}笔")
    if mdd <= -CFG.MDD_WATCH:
        reasons.append(_reason_mdd(mdd, CFG.MDD_WATCH))
    if slope is not None and slope <= -CFG.IR_SLIP:
        reasons.append(_reason_ir_slip(slope, ir60 or 0.0, (ir60 or 0.0) - slope))
    if reasons:
        return {"verdict": "watch", "weight_coeff": CFG.WEIGHT_COEFF["watch"],
                "reasons": reasons}

    ir20_txt = f"{ir20:+.2f}" if ir20 is not None else "样本不足"
    ir60_txt = f"{ir60:+.2f}" if ir60 is not None else "样本不足"
    return {"verdict": "healthy", "weight_coeff": CFG.WEIGHT_COEFF["healthy"],
            "reasons": [f"20日IR {ir20_txt}，60日IR {ir60_txt}，连亏{consec}笔"
                        f"（<{CFG.CONSEC_WATCH} 阈），60日MDD {mdd:+.2%}"
                        f"（未破 {-CFG.MDD_WATCH:.0%} 阈）"]}


def resolve_since(prev: dict | None, verdict: str, report_date: str) -> str:
    """verdict 起始日：与上一份报告相同则沿用，否则从今天起算。"""
    if prev and prev.get("verdict") == verdict and prev.get("since"):
        return prev["since"]
    return report_date


def entry(strategy_id: str, verdict_info: dict, m: dict, since: str) -> dict:
    coeff = verdict_info["weight_coeff"]
    reasons = list(verdict_info["reasons"])
    if coeff < 1.0 and not reasons:      # 硬规则：降权必写原因
        raise HealthError(f"E_REASON_REQUIRED: {strategy_id} 降权到 {coeff} 但没有 reasons")
    if verdict_info["verdict"] == "warmup" and coeff != 1.0:
        raise HealthError("E_WARMUP_WEIGHT: warmup 权重必须 1.0")
    if coeff != CFG.WEIGHT_COEFF[verdict_info["verdict"]]:
        raise HealthError(f"E_WEIGHT_TABLE: {verdict_info['verdict']} 权重被改动")
    warm = verdict_info["verdict"] == "warmup"
    # 内部编号 06=A（内部编号③）：weight_basis —— 权重值旁的「值/来源/是否被置零及原因」列。
    # 置 0（明确排除）时 excluded_reason 必须有内容（validate_report 会拦）。
    excluded = coeff <= 0.0
    return {
        "strategy_id": strategy_id,
        "verdict": verdict_info["verdict"],
        "weight_coeff": coeff,
        # 冷启动期「2 个样本算出的 IR 没有意义」（P-E §3.1），写 null 而不是写一个会被误读的数字
        "rolling_ir_20d": None if warm else _num(m.get("rolling_ir_20d")),
        "rolling_ir_60d": None if warm else _num(m.get("rolling_ir_60d")),
        "mdd_60d": _num(m.get("mdd_60d")),
        "consecutive_losses": int(m.get("consecutive_losses") or 0),
        "reasons": reasons,
        "since": since,
        "weight_basis": {
            "value": coeff,
            "source": f"e/config.py::WEIGHT_COEFF[{verdict_info['verdict']}]",
            "excluded": excluded,
            "excluded_reason": list(reasons) if excluded else [],
        },
    }


def _num(v):
    if v is None:
        return None
    return round(float(v), 4)


def account_level(curve: list[dict]) -> dict:
    from e.metrics.perf import max_drawdown

    if not curve:
        return {"mdd": 0.0, "exposure": 0.0}
    return {"mdd": max_drawdown([c["equity"] for c in curve]),
            "exposure": round(float(curve[-1]["exposure"]), 4)}


def build_report(date: str, account: str, entries: list[dict], level: dict) -> dict:
    rep = {"date": date, "account": account,
           "strategies": list(entries), "account_level": level}
    validate_report(rep)
    return rep


def validate_report(rep: dict) -> None:
    """字段名/类型严格按 P-E §3.1 —— D 依赖它，改名即失败。"""
    if tuple(rep.keys()) != REPORT_KEYS:
        raise HealthError(f"E_REPORT_SCHEMA: 顶层字段必须为 {REPORT_KEYS}，实际 {tuple(rep.keys())}")
    if not isinstance(rep["strategies"], list):
        raise HealthError("E_REPORT_SCHEMA: strategies 必须是数组")
    for s in rep["strategies"]:
        if tuple(s.keys()) != STRATEGY_KEYS:
            raise HealthError(f"E_REPORT_SCHEMA: 策略字段必须为 {STRATEGY_KEYS}，"
                              f"实际 {tuple(s.keys())}")
        v = s["verdict"]
        if v not in CFG.WEIGHT_COEFF:
            raise HealthError(f"E_REPORT_SCHEMA: 非法 verdict {v!r}")
        if float(s["weight_coeff"]) != CFG.WEIGHT_COEFF[v]:
            raise HealthError(f"E_REPORT_SCHEMA: {v} 的 weight_coeff 必须 "
                              f"{CFG.WEIGHT_COEFF[v]}，实际 {s['weight_coeff']}")
        if float(s["weight_coeff"]) < 1.0 and not s["reasons"]:
            raise HealthError(f"E_REASON_REQUIRED: {s['strategy_id']} 降权无 reasons")
        if not isinstance(s["reasons"], list) or not all(isinstance(x, str) for x in s["reasons"]):
            raise HealthError("E_REPORT_SCHEMA: reasons 必须是字符串数组")
        # 内部编号 06=A（内部编号③）：weight_basis 校验 —— 置 0 必须带非空 excluded_reason
        wb = s.get("weight_basis")
        if not isinstance(wb, dict) or tuple(wb.keys()) != WEIGHT_BASIS_KEYS:
            raise HealthError(f"E_REPORT_SCHEMA: weight_basis 必须为 {WEIGHT_BASIS_KEYS}，"
                              f"实际 {wb!r}")
        if float(wb["value"]) != float(s["weight_coeff"]):
            raise HealthError(f"E_REPORT_SCHEMA: {s['strategy_id']} weight_basis.value "
                              f"必须等于 weight_coeff")
        if bool(wb["excluded"]) != (float(s["weight_coeff"]) <= 0.0):
            raise HealthError(f"E_REPORT_SCHEMA: {s['strategy_id']} weight_basis.excluded "
                              f"必须与「weight_coeff≤0（明确排除）」一致")
        if wb["excluded"] and (
                not isinstance(wb["excluded_reason"], list)
                or not wb["excluded_reason"]
                or not all(isinstance(x, str) and x.strip() for x in wb["excluded_reason"])):
            raise HealthError(f"E_REASON_REQUIRED: {s['strategy_id']} 置 0（明确排除，"
                              f"内部编号 06=A）必须有非空 excluded_reason，不许无说明的 0.0")
        for k in ("rolling_ir_20d", "rolling_ir_60d", "mdd_60d"):
            if s[k] is not None and not isinstance(s[k], (int, float)):
                raise HealthError(f"E_REPORT_SCHEMA: {k} 必须是数字或 null")
        if not isinstance(s["consecutive_losses"], int):
            raise HealthError("E_REPORT_SCHEMA: consecutive_losses 必须是整数")
        if not (isinstance(s["since"], str) and len(s["since"]) == 10):
            raise HealthError("E_REPORT_SCHEMA: since 必须是 YYYY-MM-DD")
    lv = rep["account_level"]
    if tuple(lv.keys()) != ACCOUNT_LEVEL_KEYS:
        raise HealthError(f"E_REPORT_SCHEMA: account_level 字段必须为 {ACCOUNT_LEVEL_KEYS}")
