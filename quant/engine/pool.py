"""P-A.1 时点池构建。

规则（P-A 卡 §三 P-A.1，全部满足才入池）：
  category = '股票'
  is_cross_border = false
  list_date <= t - 250 个交易日           # 上市满 250 个交易日
  过去 250 日日均成交额 > 5000 万
  当日有成交（volume > 0）

产出：runs/RUN-001/pool_snapshot.parquet  (date, code, amount_ma250, in_pool)

测试集隔离：本模块只读 date <= 切分点（`data/_split.yaml` 的 cutover_date，
当前 2023-12-29）的数据，切分点之后一行不进内存。终点由 `_cutover_ts()` 派生，
**不许在这里写死年份**（内部编号 修）。
"""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]  # quant/
DATA = ROOT / "data"
RUN_ID = "RUN-001"
OUT_DIR = ROOT / "runs" / RUN_ID

# 训练+验证区间（P0 §2 决策 11 **v2（2026-11-16 定夺 A）**：
#   2019–2021 / 2022–2023 / 2024–2025H1；原 2017 起点因 2017–2018 股票型 ETF
#   池仅 6–10 只（日均成交额过 5000 万只有 4 只）、截面无统计意义而下移）
OUT_START = pd.Timestamp("2019-01-01")


def _cutover_ts() -> pd.Timestamp:
    """区间终点 = 切分点（`data/_split.yaml`），不写死。

    R47（2026-12-01）修复：原写死 `pd.Timestamp("2023-12-31")`，与
    `d/data_root.cutover_date()`（2023-12-29）构成双真源。见 engine/panel.py 同名函数。
    """
    from d import data_root

    return pd.Timestamp(data_root.cutover_date())


OUT_END = _cutover_ts()

MIN_LIST_TRADING_DAYS = 250     # 上市满 250 个交易日
AMOUNT_WINDOW = 250             # 过去 250 日日均成交额
AMOUNT_MIN = 5e7                # 5000 万


def load_inputs(end: pd.Timestamp = OUT_END) -> tuple[pd.DataFrame, pd.DataFrame]:
    """读元数据与日线（只读 <= end 的行，2024+ 物理上不进内存）。"""
    etf = pd.read_parquet(DATA / "etf_list.parquet")
    dly = pd.read_parquet(
        DATA / "etf_daily.parquet",
        columns=["date", "code", "volume", "amount"],
        filters=[("date", "<=", end.to_datetime64())],
    )
    dly["date"] = pd.to_datetime(dly["date"])
    return etf, dly


def eligible_date_map(list_dates: pd.Series, calendar: pd.DatetimeIndex) -> pd.Series:
    """每只票「上市满 250 个交易日」后第一个可入池的交易日。

    list_date <= t - 250 个交易日  <=>  t 在交易日历中的序号 >= list_date 序号 + 250
    """
    pos = pd.Series(np.arange(len(calendar)), index=calendar)
    idx = pd.to_datetime(list_dates).map(pos)
    target = idx + MIN_LIST_TRADING_DAYS
    # 超出日历末尾的票 → NaT（永不入池）
    out = pd.Series(
        [calendar[int(v)] if pd.notna(v) and int(v) < len(calendar) else pd.NaT for v in target],
        index=list_dates.index,
    )
    return out


def build_pool_snapshot(
    out_start: pd.Timestamp = OUT_START,
    out_end: pd.Timestamp = OUT_END,
    out_path: Path | None = None,
    verbose: bool = True,
) -> tuple[pd.DataFrame, dict]:
    etf, dly = load_inputs(out_end)

    # ---- 1. 类别过滤 ----
    cb = etf["is_cross_border"].fillna(False).astype(bool)
    meta = etf[(etf["category"] == "股票") & (~cb)].copy()
    codes = set(meta["code"])
    if verbose:
        print(f"[pool] category=股票 且 非跨境: {len(meta)} 只")
        print(f"[pool] 加载日线 <= {out_end.date()}: {len(dly):,} 行, {dly['code'].nunique()} 只")
    dly = dly[dly["code"].isin(codes)].copy()

    # ---- 2. 交易日历（数据内全部 date，<= out_end） ----
    calendar = pd.DatetimeIndex(sorted(dly["date"].unique()))
    if verbose:
        print(f"[pool] 交易日历: {calendar[0].date()} ~ {calendar[-1].date()} 共 {len(calendar)} 天")

    # ---- 3. 过去 250 日日均成交额（按票内部时序，严格 250 个交易日） ----
    dly = dly.sort_values(["code", "date"], kind="mergesort").reset_index(drop=True)
    ma = (
        dly.groupby("code", sort=False)["amount"]
        .rolling(AMOUNT_WINDOW, min_periods=AMOUNT_WINDOW)
        .mean()
        .reset_index(level=0, drop=True)
    )
    dly["amount_ma250"] = ma.astype("float64")

    # ---- 4. 上市满 250 个交易日 ----
    first_trade = dly.groupby("code")["date"].min()          # 实际首根日线
    list_date = meta.set_index("code")["list_date"].reindex(first_trade.index)
    # 元数据缺失时回落到实际首根日线
    list_date = pd.to_datetime(list_date).fillna(first_trade)
    elig = eligible_date_map(list_date, calendar)
    dly["eligible_from"] = dly["code"].map(elig)

    # ---- 5. 入池判定 ----
    has_trade = dly["volume"] > 0
    listed_ok = dly["date"] >= dly["eligible_from"]
    liquid_ok = dly["amount_ma250"] > AMOUNT_MIN
    dly["in_pool"] = (has_trade & listed_ok & liquid_ok).fillna(False).astype(bool)

    # ---- 6. 只保留输出区间 ----
    snap = dly.loc[
        (dly["date"] >= out_start) & (dly["date"] <= out_end),
        ["date", "code", "amount_ma250", "in_pool"],
    ].copy()

    widths = snap.groupby("date")["in_pool"].sum()
    stats = {
        "run_id": RUN_ID,
        "out_start": str(out_start.date()),
        "out_end": str(out_end.date()),
        "universe_stock_non_cb": int(len(meta)),
        "calendar_days": int(len(calendar)),
        "snapshot_rows": int(len(snap)),
        "days": int(len(widths)),
        "first_day": str(widths.index[0].date()),
        "first_day_width": int(widths.iloc[0]),
        "last_day": str(widths.index[-1].date()),
        "last_day_width": int(widths.iloc[-1]),
        "q25": float(widths.quantile(0.25)),
        "q50": float(widths.quantile(0.50)),
        "q75": float(widths.quantile(0.75)),
        "mean": float(widths.mean()),
        "min": int(widths.min()),
        "max": int(widths.max()),
    }

    if out_path is not None:
        out_path = Path(out_path)
        out_path.parent.mkdir(parents=True, exist_ok=True)
        snap.to_parquet(out_path, index=False)
        stats["out_path"] = str(out_path)

    if verbose:
        print("\n=== P-A.1 自证 ===")
        print(f"首个交易日 {stats['first_day']} 池子数量 = {stats['first_day_width']}")
        print(f"末个交易日 {stats['last_day']} 池子数量 = {stats['last_day_width']}")
        print(f"全区间每日池子数量分位: 25%={stats['q25']:.0f}  50%={stats['q50']:.0f}  75%={stats['q75']:.0f}")
        print(f"均值={stats['mean']:.1f}  最小={stats['min']}  最大={stats['max']}  交易日数={stats['days']}")
        ok = 40 <= stats["q50"] <= 100
        print(f"\n判定: 中位数={stats['q50']:.0f} 只 → {'✅ PASS (在 40–100)' if ok else '❌ FAIL (不在 40–100)'}")
        print("逐年池宽中位数:")
        yearly = widths.groupby(widths.index.year).median()
        for y, v in yearly.items():
            print(f"  {y}: {v:.0f}")

    return snap, stats


if __name__ == "__main__":
    snap, st = build_pool_snapshot(out_path=OUT_DIR / "pool_snapshot.parquet")
    (OUT_DIR / "pool_stats.json").write_text(
        json.dumps(st, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    print(f"\n[pool] 已写 {OUT_DIR / 'pool_snapshot.parquet'} ({len(snap):,} 行)")
