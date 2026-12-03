# -*- coding: utf-8 -*-
"""F 因子的方向验证：触发「冷市」之后，市场到底跌不跌？

为什么必须先做这一步：d/f/registry.yaml 的 F_breadth 上挂着
`pending_direction_check: true` —— 方向（折减 vs 加分）写的是「dry 期攒够样本后再定」。
311 个交易日的样本早就够了，但从没人算过。没算过方向就转正，等于把一个
「可能是反的」信号接进生产。

口径：用 ETF 池自身的等权日收益（不是沪深300），因为组合持有的就是这个池，
它才是账户真正承担的 beta。

输出：触发组 vs 未触发组在 T+1..T+5 / T+10 / T+20 的前瞻收益对比。
      若触发组显著更低 → 折减方向成立；若无差异 → 因子无信息量，折减是安慰剂。
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

import numpy as np
import pandas as pd

QUANT = Path(__file__).resolve().parents[1]
HORIZONS = (5, 10, 20)


def load_pool_returns() -> pd.Series:
    d = pd.read_parquet(QUANT / "data" / "etf_daily_full_archive.parquet",
                        columns=["date", "code", "close"])
    d["date"] = pd.to_datetime(d["date"]).dt.normalize()
    d = d.sort_values(["code", "date"])
    d["ret"] = d.groupby("code")["close"].pct_change()
    # 每日等权：先按日求横截面均值，避免单只异常值主导
    r = d.groupby("date")["ret"].mean().dropna()
    return r.sort_index()


def forward_ret(r: pd.Series, days: int) -> pd.Series:
    """T 日信号 → T+1..T+days 的累计收益（信号在收盘后产生，收益从次日算起）。"""
    fwd = (1 + r).rolling(days).apply(np.prod, raw=True).shift(-days) - 1
    return fwd


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--json", default="")
    a = ap.parse_args()

    fd = pd.read_parquet(QUANT / "d" / "out" / "f_daily.parquet",
                         columns=["date", "f_raw", "alerts", "alerts_count"])
    fd["date"] = pd.to_datetime(fd["date"]).dt.normalize()
    fd = fd.dropna(subset=["f_raw"]).sort_values("date").set_index("date")

    r = load_pool_returns()
    df = fd.join(r.rename("ret"), how="inner")

    # 事件聚类：连续触发算一个事件，避免同一段行情被重复计数（否则 97 天其实是十几段）
    trig = df["f_raw"] < 1.0
    grp = (trig != trig.shift()).cumsum()
    events = []
    for _, block in df[trig].groupby(grp[trig]):
        events.append(block.index[0])

    print(f"样本：{len(df)} 个交易日（{df.index.min().date()} ~ {df.index.max().date()}）")
    print(f"触发日 {int(trig.sum())} 个（{trig.mean():.1%}），聚成 {len(events)} 段独立事件")
    print()

    rows = []
    for h in HORIZONS:
        df[f"fwd{h}"] = forward_ret(df["ret"], h)
    print(f"{'前瞻窗口':<10}{'触发组均值':>12}{'未触发均值':>12}{'差(触发-未)':>14}"
          f"{'触发组胜率':>12}{'样本':>7}")
    print("-" * 70)
    for h in HORIZONS:
        col = f"fwd{h}"
        t = df.loc[trig, col].dropna()
        n = df.loc[~trig, col].dropna()
        rows.append({"horizon": h, "trig_mean": float(t.mean()), "nontrig_mean": float(n.mean()),
                     "diff": float(t.mean() - n.mean()),
                     "trig_winrate": float((t > 0).mean()), "n_trig": int(len(t))})
        print(f"T+1..T+{h:<4}{t.mean():>12.2%}{n.mean():>12.2%}"
              f"{t.mean()-n.mean():>14.2%}{(t > 0).mean():>12.1%}{len(t):>7}")

    print()
    print("分档（按折减深度）：")
    print(f"{'f_raw':<8}{'T+5 均值':>11}{'T+10 均值':>11}{'T+20 均值':>11}{'样本':>7}")
    print("-" * 50)
    for v in sorted(df["f_raw"].unique()):
        sub = df[df["f_raw"] == v]
        print(f"{v:<8.2f}{sub['fwd5'].mean():>11.2%}{sub['fwd10'].mean():>11.2%}"
              f"{sub['fwd20'].mean():>11.2%}{len(sub):>7}")

    print()
    print("独立事件（每段取首个触发日，避免重叠样本放大显著性）：")
    ev = df.loc[[e for e in events]].dropna(subset=["fwd5"])
    print(f"  {len(ev)} 段；T+5 均值 {ev['fwd5'].mean():.2%}，"
          f"胜率 {(ev['fwd5'] > 0).mean():.1%}")

    if a.json:
        Path(a.json).write_text(json.dumps(
            {"n_days": len(df), "n_trig": int(trig.sum()), "n_events": len(events),
             "by_horizon": rows,
             "events_fwd5": float(ev["fwd5"].mean())}, ensure_ascii=False, indent=1),
            encoding="utf-8")
        print(f"\n已写 {a.json}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
