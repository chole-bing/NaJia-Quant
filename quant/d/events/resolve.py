# -*- coding: utf-8 -*-
"""事件层（P-D §六）：衰减、层内合成、E_score。

规则（逐条对应任务卡）：
  6.1 录入：event_id, theme_id, level, w_base, scope, symbols, effective_date, note
      —— 必须带 theme_id；同一 event_id 转载合并只计一次
  6.2 有效强度 = w_base × 0.8^(n−1) × 0.9^(距最后一次出现的天数)
      —— **"最后一次出现"按 effective_date 算，不是录入时间/CSV 行序**
      —— n = 该 theme 累计出现次数（第 1 次 1.0，第 2 次 0.8…）
      —— 单主题折减封顶：≤ 本层 W_Lx × 1.2
  6.3 Sum_w = min(Σ(wᵢ × decayᵢ), 1)
      Level_Lx = max(1 − Sum_w × W_Lx, 0)
      E_score = Π(有事件的 Level_Lx)   # 无事件的层从乘积里省略，不写 1
  D26：只做加载自检断言 Level_Lx ≥ 1 − W_L(前一层)，不新增公式。

用法：
  python -m d.events.resolve --as-of 2026-11-16
  python -m d.events.resolve --as-of 2026-11-16 --json
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
from pathlib import Path

import pandas as pd

EVENTS_CSV = Path(__file__).resolve().parent / "manual.csv"

LEVELS = ("L0", "L1", "L2", "L3")
# W_Lx 层级折减上限（P0 §2 锁定值，倒挂必须拒绝启动）
W_L = {"L0": 0.80, "L1": 0.40, "L2": 0.20, "L3": 0.10}
CAP_RATIO = 1.2          # 单主题封顶 = W_Lx × 1.2
RECUR = 0.8              # 同 theme 复发衰减底数
DAILY = 0.9              # 距最后一次出现的日衰减底数

COLUMNS = ["event_id", "theme_id", "level", "w_base", "scope",
           "symbols", "effective_date", "note"]
EXAMPLE_PREFIX = "example_"   # 示例事件的 theme_id 前缀（默认不参与计算）

# 层内单个事件 wᵢ 的下限（06 §11.2 / config.events.w_min）。
# 0.0 = 未设置：不额外裁剪，行为与历史逐位一致。生效值以 config 为准。
W_MIN_DEFAULT = 0.0


def _w_min(cfg: dict | None = None) -> float:
    """events.w_min 的生效值（config 是唯一来源，读不到即报错，不静默兜底）。

    运行时导入 d.gate.load_config：d.gate 在函数内反向导入本模块做镜像校验，
    模块级导入会成环。
    """
    if cfg is None:
        from ..gate import load_config
        cfg = load_config()
    return float(cfg["events"]["w_min"]["default"])


# ---------------------------------------------------------------- 加载与校验
def load_events(path: Path = EVENTS_CSV, allow_example: bool = False) -> pd.DataFrame:
    """读 manual.csv 并做加载自检（层级倒挂 / 字段非法 → 直接拒绝）。

    allow_example=False（默认）时忽略 theme_id 以 example_ 开头的事件——
    示例数据如果被算进 E_score，会给**所有标的**乘一个静默折价（实测 0.7692）。
    """
    if not path.exists():
        raise FileNotFoundError(f"事件表不存在：{path}")
    df = pd.read_csv(path, dtype=str).fillna("")
    missing = [c for c in COLUMNS if c not in df.columns]
    if missing:
        raise ValueError(f"事件表缺列：{missing}")

    # W_Lx 单调：W_L0 ≥ W_L1 ≥ W_L2 ≥ W_L3，倒挂拒绝
    seq = [W_L[lv] for lv in LEVELS]
    if any(a < b for a, b in zip(seq, seq[1:])):
        raise ValueError(f"W_Lx 倒挂（必须 W_L0≥W_L1≥W_L2≥W_L3）：{W_L}")

    bad_level = sorted(set(df["level"]) - set(LEVELS))
    if bad_level:
        raise ValueError(f"非法 level：{bad_level}（只允许 {LEVELS}）")
    empty_theme = df[df["theme_id"].str.strip() == ""]
    if len(empty_theme):
        raise ValueError(f"有 {len(empty_theme)} 条事件缺 theme_id（§6.1 强制）")

    df["effective_date"] = pd.to_datetime(df["effective_date"], errors="coerce")
    if df["effective_date"].isna().any():
        raise ValueError("有事件的 effective_date 无法解析")
    df["w_base"] = pd.to_numeric(df["w_base"], errors="coerce")
    if df["w_base"].isna().any() or (df["w_base"] < 0).any() or (df["w_base"] > 1).any():
        raise ValueError("w_base 必须是 [0,1] 数值")

    # 同一 event_id 转载合并，只计一次：保留 **effective_date 最早**的一条（不是 CSV 首个）
    df = (df.sort_values(["event_id", "effective_date"], kind="stable")
            .drop_duplicates(subset=["event_id"], keep="first"))

    # 示例过滤：theme_id 以 example_ 开头的一律忽略，否则会给所有标的静默打折。
    # 示例放在 manual.example.csv，正式表 manual.csv 只有表头。
    is_example = df["theme_id"].str.startswith(EXAMPLE_PREFIX)
    n_example = int(is_example.sum())
    if not allow_example:
        df = df[~is_example]
    df = df.reset_index(drop=True)
    df.attrs["n_example_ignored"] = n_example
    return df


# ---------------------------------------------------------------- 合成
def resolve(events: pd.DataFrame, as_of: str, n_example_ignored: int | None = None,
            w_min: float | None = None) -> dict:
    """算某一天的 E_score 与各层明细。

    n_example_ignored：被 load_events 过滤掉的示例条数（gate 侧要能读它做告警）。
    DataFrame.attrs 会被部分 pandas 操作丢掉，所以同时作为返回字段透出。

    w_min：层内单个事件 wᵢ 的下限（config.events.w_min）。None → 读配置；
    默认 0.0 时 max(w, 0.0) 与原值逐位相同，不改变任何历史结论。
    """
    if n_example_ignored is None:
        n_example_ignored = int(events.attrs.get("n_example_ignored", 0))
    if w_min is None:
        w_min = _w_min()
    w_min = float(w_min)
    as_of_d = dt.date.fromisoformat(as_of)
    df = events.copy()
    df["effective_date"] = pd.to_datetime(df["effective_date"])
    df = df[df["effective_date"].dt.date <= as_of_d]
    if df.empty:
        return {"as_of": as_of, "e_score": 1.0, "levels": {}, "events": [],
                "n_example_ignored": n_example_ignored, "w_min": w_min,
                "note": "当日无生效事件 → E_score=1.0（无事件的层从乘积省略）"}

    # 按 theme 聚合：组内按 (effective_date, event_id) 稳定排序（不是录入顺序）
    df = df.sort_values(["theme_id", "effective_date", "event_id"], kind="stable")
    theme_rows = []
    per_theme: dict[str, list[dict]] = {}
    warn_theme: list[str] = []
    for theme, g in df.groupby("theme_id", sort=False):
        # 同日同 theme 多事件必须靠 event_id 做 tiebreaker：默认 quicksort 不稳定，
        # 0.8^(n-1) 的 n 会被分到不同事件上，结果依赖 CSV 行序（审计实测 raw 0.98 vs 1.00）。
        g = g.sort_values(["effective_date", "event_id"], kind="stable")
        last_date = g["effective_date"].iloc[-1].date()
        # days 用**自然日**（含周末/长假），口径见 config.yaml events.decay_unit。
        # 国庆后首日 0.9^7≈0.478，强度掉一半——这是自然日衰减的固有行为，不是 bug。
        days = max((as_of_d - last_date).days, 0)
        daily = DAILY ** days
        effs, items = [], []
        for i, row in enumerate(g.itertuples(index=False), start=1):
            recur = RECUR ** (i - 1)                    # 第 n 次复发 → 0.8^(n-1)
            eff_raw = float(row.w_base) * recur * daily
            # 层内下限：wᵢ = max(wᵢ, w_min)。w_min=0.0 时钳制为空操作（逐位相同）。
            eff = max(eff_raw, w_min)
            effs.append(eff)
            items.append({"event_id": row.event_id, "n": i, "w_base": float(row.w_base),
                          "recur": round(recur, 6), "daily": round(daily, 6),
                          "effective_raw": round(eff_raw, 6),
                          "effective": round(eff, 6),
                          "w_min_clamped": eff > eff_raw})
        # 层级取**最近一次**；同一 theme 跨层（升/降级）属未定义行为：
        # 历史事件也按新层级的 cap 重算，折减会跳变。一期只报警告，不自动切分。
        levels_in_theme = sorted(set(g["level"]))
        level = str(g["level"].iloc[-1])
        if len(levels_in_theme) > 1:
            warn_theme.append(f"theme {theme} 跨层 {levels_in_theme} → 按最近层 {level} 计算")
        raw = sum(effs)
        cap = W_L[level] * CAP_RATIO
        capped = min(raw, cap)
        per_theme[theme] = [{"theme_id": theme, "level": level, "raw": round(raw, 6),
                             "cap": round(cap, 6), "effective": round(capped, 6),
                             "last_date": last_date.isoformat(), "days": days,
                             "recur_times": len(items), "items": items}]
        theme_rows.extend(per_theme[theme])

    # 层内合成
    levels: dict[str, dict] = {}
    for row in theme_rows:
        lv = row["level"]
        levels.setdefault(lv, {"themes": [], "sum_w": 0.0})
        levels[lv]["themes"].append(row)
        levels[lv]["sum_w"] += row["effective"]

    out_levels = {}
    for lv, info in levels.items():
        sum_w = min(info["sum_w"], 1.0)
        level_value = max(1.0 - sum_w * W_L[lv], 0.0)
        out_levels[lv] = {"sum_w": round(sum_w, 6), "w_lx": W_L[lv],
                          "level_value": round(level_value, 6),
                          "themes": info["themes"]}

    # D26 自检：有事件的层，Level_Lx ≥ 1 − W_L(前一层)。
    # "前一层"按 LEVELS 的真实相邻关系取，不是"有事件的层里排在前面的那个"——
    # 若 L1、L3 有事件而 L2 没有，L3 的前一层仍是 L2（W=0.20），不能拿 L1 顶替。
    warn = list(warn_theme)
    for i, lv in enumerate(LEVELS):
        if i == 0 or lv not in out_levels:
            continue
        prev = LEVELS[i - 1]
        floor = 1.0 - W_L[prev]
        if out_levels[lv]["level_value"] < floor - 1e-9:
            warn.append(f"{lv} 的 Level={out_levels[lv]['level_value']:.4f} "
                        f"< 1−W_L({prev})={floor:.4f}（D26 断言不成立）")

    # E_score = Π(有事件的层)，无事件的层省略（不写 1.0）
    ordered = [lv for lv in LEVELS if lv in out_levels]
    e_score = 1.0
    for lv in ordered:
        e_score *= out_levels[lv]["level_value"]

    return {"as_of": as_of, "e_score": round(e_score, 6), "levels": out_levels,
            "events": theme_rows, "warnings": warn,
            "n_example_ignored": n_example_ignored, "w_min": w_min}


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="事件层：算某日的 E_score")
    ap.add_argument("--as-of", default=dt.date.today().isoformat(), help="YYYY-MM-DD")
    ap.add_argument("--json", action="store_true", help="输出 JSON")
    ap.add_argument("--csv", default=str(EVENTS_CSV), help="事件表路径")
    ap.add_argument("--allow-example", action="store_true",
                    help="允许 example_ 前缀的示例事件参与计算（默认忽略）")
    args = ap.parse_args(argv)

    df = load_events(Path(args.csv), allow_example=args.allow_example)
    n_ignored = df.attrs.get("n_example_ignored", 0)
    if n_ignored:
        print(f"[events] 已忽略 {n_ignored} 条示例事件（theme_id 以 example_ 开头）")
    res = resolve(df, args.as_of)
    if args.json:
        print(json.dumps(res, ensure_ascii=False, indent=2, default=str))
        return 0

    print(f"as_of={res['as_of']}  E_score={res['e_score']:.4f}")
    for lv in LEVELS:
        if lv not in res["levels"]:
            continue
        info = res["levels"][lv]
        print(f"  {lv}: Sum_w={info['sum_w']:.4f} × W_Lx={info['w_lx']:.2f} "
              f"→ Level={info['level_value']:.4f}")
        for t in info["themes"]:
            print(f"      {t['theme_id']}: 原始 {t['raw']:.4f} 封顶 {t['cap']:.2f} "
                  f"→ {t['effective']:.4f}（出现 {t['recur_times']} 次，"
                  f"最后一次 {t['last_date']}，距 {t['days']} 天）")
    for w in res.get("warnings", []):
        print("  [WARN]", w)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
