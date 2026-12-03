# -*- coding: utf-8 -*-
"""三层突变检测 + tracking 状态机（P-D §五）。

三层公式严格照抄 §5.1，**不给任何一层加绝对值以外的变体**：

  单日      z_t      = (x_t − μ60) / σ60                触发 |z| ≥ 3
  持续漂移  CUSUM_t  = max(0, CUSUM_(t−1) + z_t − 0.5)   触发 CUSUM ≥ 4
  N 日累积  drift_t  = (x_t / x_(t−N) − 1) / (σ_daily·√N) 触发 drift ≥ 3

口径说明（写死，不留二义）：
  - μ60 / σ60 是**滚动窗口**（默认 60，config.anomaly.z_window），σ 用 ddof=1。
  - σ_daily 是该序列**日收益率**的滚动标准差（同窗口），不是价格标准差。
    §5.1 写 σ_daily，用「乘 √N」的标准化形式，只有收益率标准差量纲才对得上。
  - CUSUM 只累积正向（公式没有下侧臂）；`cusum` 列是公式原值，
    但 `hit_cusum` 取「首次越过阈值」（回落后再上穿才重报），否则长期高位的
    成交量序列会天天报、等于不报。公式本身未改。
  - drift 公式也**没有绝对值**，
    所以 `hit_drift` 按字面只认正漂移。为避免下跌突变漏报，额外给出
    `hit_drift_down`（drift ≤ −阈值）作为**告警字段**，不改变三层公式本身。
  - σ = 0（常数序列）→ z / drift 记 NaN 而非 inf，避免除零造假信号。

tracking（P0 第 22 项）：
  快 3 / 中 5 / 慢 10 / 极慢 20 天，档位来自 d/sources/registry.yaml 的
  `tracking_days`（只读）。**同 theme 快慢共存取最长**。

自证（§5.2）：首日 +10%、之后每天 +3% 的假数据必须同时报出
single / cusum / drift 三类，且 tracking 天数取该源的档位。
"""
from __future__ import annotations

import math

import numpy as np
import pandas as pd
import yaml
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]          # quant/
# 宪法默认路径；生效值以 config.anomaly.sources_registry 为准（相对路径按 quant/ 解析）
SOURCES_REG = ROOT / "d" / "sources" / "registry.yaml"

# 宪法默认（P0 第 22 项），生效值以 config 为准
TIER_DAYS = {"fast": 3, "mid": 5, "slow": 10, "very_slow": 20}
TRACKING_FIELDS = ("active", "trigger_date", "end_date", "active_days", "remaining_days",
                   "n_triggers", "tier_days")


# ---------------------------------------------------------------- 配置
def _sources_reg_path(cfg: dict | None = None) -> Path:
    """anomaly.sources_registry 的生效路径（相对路径按 quant/ 解析）。

    以前这里是模块级硬编码，参数台上改它毫无反应——「看着像开关其实写死」。
    """
    val = str(_p(_cfg(cfg), "anomaly.sources_registry") or SOURCES_REG)
    p = Path(val)
    return p if p.is_absolute() else ROOT / p


def load_source_tiers(path: Path | str | None = None, cfg: dict | None = None) -> dict[str, int]:
    """34 源 → tracking_days（只读 registry.yaml，不改它）。

    未显式给 path 时读 config.anomaly.sources_registry；cfg 已加载时传进来避免重复读盘。
    """
    p = Path(path) if path is not None else _sources_reg_path(cfg)
    if not p.exists():
        return {}
    raw = yaml.safe_load(p.read_text(encoding="utf-8")) or {}
    out: dict[str, int] = {}
    for src in raw.get("sources") or []:
        sid = src.get("sid")
        days = src.get("tracking_days")
        if sid and isinstance(days, int):
            out[sid] = days
    return out


def _cfg(cfg: dict | None) -> dict:
    if cfg is not None:
        return cfg
    from ..gate import load_config        # 运行时导入，避免 d.gate ↔ d.f.anomaly 循环
    return load_config()


def _p(cfg: dict, key: str):
    node = cfg
    for part in key.split("."):
        node = node[part]
    return node["default"]


# ---------------------------------------------------------------- 三层
def three_layer(s: pd.Series, cfg: dict | None = None, *,
                n_window: int | None = None, z_threshold: float | None = None,
                cusum_k: float | None = None, cusum_h: float | None = None,
                drift_n: int | None = None, drift_threshold: float | None = None) -> pd.DataFrame:
    """逐日算三层指标与触发标记。输入 index 必须是按时间升序的日期。"""
    cfg = _cfg(cfg)
    n_window = int(n_window if n_window is not None else _p(cfg, "anomaly.z_window"))
    z_threshold = float(z_threshold if z_threshold is not None else _p(cfg, "anomaly.z_threshold"))
    cusum_k = float(cusum_k if cusum_k is not None else _p(cfg, "anomaly.cusum_k"))
    cusum_h = float(cusum_h if cusum_h is not None else _p(cfg, "anomaly.cusum_h"))
    drift_n = int(drift_n if drift_n is not None else _p(cfg, "anomaly.drift_n"))
    drift_threshold = float(drift_threshold if drift_threshold is not None
                            else _p(cfg, "anomaly.drift_threshold"))

    s = pd.Series(s).astype(float)
    if not s.index.is_monotonic_increasing:
        s = s.sort_index()

    # ---- 单日 z
    mu = s.rolling(n_window, min_periods=n_window).mean()
    sd = s.rolling(n_window, min_periods=n_window).std(ddof=1)
    sd = sd.where(sd > 0)                      # σ=0 → NaN，不造 inf 信号
    z = (s - mu) / sd

    # ---- CUSUM（只累积正向，遇 NaN 视为 0，不回退已累积量）
    cusum = np.zeros(len(s), dtype=float)
    prev = 0.0
    for i, zi in enumerate(z.to_numpy(dtype=float)):
        step = 0.0 if (zi is None or not np.isfinite(zi)) else zi
        prev = max(0.0, prev + step - cusum_k)
        cusum[i] = prev

    # ---- N 日累积
    ret = s.pct_change()
    sig_daily = ret.rolling(n_window, min_periods=n_window).std(ddof=1)
    sig_daily = sig_daily.where(sig_daily > 0)
    base = s.shift(drift_n)
    drift = (s / base - 1.0) / (sig_daily * math.sqrt(drift_n))

    out = pd.DataFrame({
        "value": s,
        "z": z,
        "cusum": cusum,
        "drift": drift,
        "sigma60": sd,
        "sigma_daily": sig_daily,
    }, index=s.index)
    out["hit_single"] = out["z"].abs() >= z_threshold
    # CUSUM 是**累积状态**，不是逐日事件：一旦长期处于高位（真实成交额序列有 10 年趋势，
    # 实测 2012–2023 窗口里 cusum 常年 >10），「cusum ≥ 4」每天都成立 → 变成永久告警，
    # 等于没有告警。所以 `cusum` 列保留公式原值，而 `hit_cusum` 定义为**首次越过阈值的
    # 那一天**（事件语义）；回落到阈值以下后再次上穿会重新报一次。公式本身一字未改。
    above = out["cusum"] >= cusum_h
    prev_below = ~above.shift(1, fill_value=False).astype(bool)
    out["hit_cusum"] = above & prev_below
    out["hit_drift"] = out["drift"] >= drift_threshold
    out["hit_drift_down"] = out["drift"] <= -drift_threshold     # 仅告警，不并入三层
    out["any_hit"] = out[["hit_single", "hit_cusum", "hit_drift"]].any(axis=1)
    return out


# ---------------------------------------------------------------- tracking
def tracking_state(dates: pd.Index, hit: pd.Series, tier_days: int) -> dict:
    """触发日起 tier_days 个交易日为该源的 tracking 期（含触发日）。"""
    tier_days = int(tier_days)
    idx = list(dates)
    hit_values = list(pd.Series(hit).reindex(dates).fillna(False).to_numpy())
    hit_pos = [i for i, h in enumerate(hit_values) if bool(h)]

    if not hit_pos or not idx:
        return {"active": False, "trigger_date": None, "end_date": None,
                "active_days": 0, "remaining_days": 0, "n_triggers": len(hit_pos),
                "tier_days": tier_days}

    last = hit_pos[-1]
    elapsed = len(idx) - 1 - last                  # 距最后一次触发过了几个交易日
    remaining = max(tier_days - elapsed, 0)
    end_pos = min(last + tier_days - 1, len(idx) - 1)
    return {
        "active": remaining > 0,
        "trigger_date": str(pd.Timestamp(idx[last]).date()),
        "end_date": str(pd.Timestamp(idx[end_pos]).date()),
        "active_days": remaining,
        "remaining_days": remaining,
        "n_triggers": len(hit_pos),
        "tier_days": tier_days,
    }


def tracking_span(theme_tiers: dict[str, int]) -> int:
    """同一 theme 快慢共存 → 取最长（P-D §5.2）。"""
    return max(theme_tiers.values()) if theme_tiers else 0


# ---------------------------------------------------------------- 单序列
def detect_series(name: str, s: pd.Series, cfg: dict | None = None, *,
                  tier_days: int | None = None, desc: str = "",
                  recent_days: int = 90, max_hits: int = 200) -> dict:
    """一条序列的三层检测 + tracking 状态，输出可直接写 alerts_*.json。"""
    cfg = _cfg(cfg)
    if tier_days is None:
        tier_days = int(_p(cfg, "anomaly.tracking_fast"))
    layer = three_layer(s, cfg)
    layer = layer.dropna(subset=["value"])

    hits = []
    warns: list[dict] = []
    tail = layer.tail(recent_days)
    for ts, row in tail.iterrows():
        d = str(pd.Timestamp(ts).date())
        common = {"date": d, "value": float(row["value"])}
        if bool(row["hit_single"]):
            hits.append({**common, "type": "single", "z": round(float(row["z"]), 4)})
        if bool(row["hit_cusum"]):
            hits.append({**common, "type": "cusum", "cusum": round(float(row["cusum"]), 4)})
        if bool(row["hit_drift"]):
            hits.append({**common, "type": "drift", "drift": round(float(row["drift"]), 4)})
        if bool(row["hit_drift_down"]):
            # 仅告警：不并入三层。单独放 warns，避免下游用 len(hit_types)>=3 判断
            # 「三层齐发」时被第四种类型干扰（审计 2026-11-17）。
            warns.append({**common, "type": "drift_down", "drift": round(float(row["drift"]), 4)})
        if len(hits) >= max_hits:
            break

    tk = tracking_state(layer.index, layer["any_hit"], tier_days)
    last = layer.iloc[-1] if len(layer) else None
    status = "alert" if hits else ("tracking" if tk["active"] else "normal")
    return {
        "name": name,
        "desc": desc,
        "points": int(len(layer)),
        "first_date": str(pd.Timestamp(layer.index[0]).date()) if len(layer) else None,
        "last_date": str(pd.Timestamp(layer.index[-1]).date()) if len(layer) else None,
        "last_value": None if last is None else float(last["value"]),
        "last_z": None if last is None else (None if pd.isna(last["z"]) else round(float(last["z"]), 4)),
        "last_cusum": None if last is None else round(float(last["cusum"]), 4),
        "last_drift": None if last is None else (None if pd.isna(last["drift"]) else round(float(last["drift"]), 4)),
        "hits": hits,
        "warns": warns,
        "hit_types": sorted({h["type"] for h in hits}),
        "warn_types": sorted({w["type"] for w in warns}),
        "tracking": tk,
        "status": status,
    }


# ---------------------------------------------------------------- 自证
def synthetic_spike(n: int = 200, base: float = 100.0, amp: float = 0.5,
                    jump: float = 0.10, daily: float = 0.03,
                    jump_at: int = 180) -> pd.Series:
    """§5.2 指定假数据：前段平稳（正弦微幅波动，保证 σ>0），
    第 jump_at 日 +10%，之后每天 +3%。确定性，无随机。"""
    vals: list[float] = []
    for i in range(n):
        if i < jump_at:
            vals.append(base + amp * math.sin(i))
        elif i == jump_at:
            vals.append(vals[-1] * (1.0 + jump))
        else:
            vals.append(vals[-1] * (1.0 + daily))
    idx = pd.bdate_range("2025-01-01", periods=n)
    return pd.Series(vals, index=idx)


def main(argv: list[str] | None = None) -> int:
    import argparse
    ap = argparse.ArgumentParser(description="三层突变检测自证（假数据）")
    ap.add_argument("--tier", default="fast", choices=sorted(TIER_DAYS))
    a = ap.parse_args(argv)

    cfg = _cfg(None)
    s = synthetic_spike()
    tier_days = {"fast": _p(cfg, "anomaly.tracking_fast"), "mid": _p(cfg, "anomaly.tracking_mid"),
                 "slow": _p(cfg, "anomaly.tracking_slow"),
                 "very_slow": _p(cfg, "anomaly.tracking_very_slow")}[a.tier]
    res = detect_series("synthetic_spike", s, cfg, tier_days=tier_days,
                        desc="首日 +10% 后每天 +3%（§5.2 指定假数据）")
    print(f"序列 {res['points']} 点 | 触发类型 {res['hit_types']} | "
          f"tracking {res['tracking']['tier_days']} 天")
    for t in res["hit_types"]:
        first = next(h for h in res["hits"] if h["type"] == t)
        print(f"  {t:11s} 首次 {first['date']}  {first}")
    ok = all(t in res["hit_types"] for t in ("single", "cusum", "drift"))
    print(f"三层齐触发：{'PASS' if ok else 'FAIL'}（tracking={res['tracking']['tier_days']}）")
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
