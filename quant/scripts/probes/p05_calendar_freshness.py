"""P05 · 交易日历新鲜度（**控制组探针，正常情况下必须 GREEN**）。

为什么需要一条「本来就该绿」的探针
--------------------------------
如果探针集合永远全红，没人能判断「红是因为产品坏了」还是「探针写坏了」。
所以必须有一条已知成立的不变量，用来证明 runner 会给出 GREEN。

判据：行情数据里最新的交易日，必须存在于 trade_cal 且 is_trade=1。
      否则日历过期 → 首屏会显示「非交易日」、回测切点错、净值停更。
（2026-11-30 实战踩过：日历缺当天，首屏直接显示「非交易日」）
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _common import BLOCKED, GREEN, QUANT, RED, blocked, emit  # noqa: E402

REPRO = "python scripts/probes/p05_calendar_freshness.py"


def main() -> int:
    cal_p = QUANT / "data" / "trade_cal.parquet"
    bar_p = QUANT / "data" / "etf_daily.parquet"
    for f in (cal_p, bar_p):
        if not f.is_file():
            return blocked("P05", "交易日历新鲜度", why=f"缺 {f.name}",
                           source=str(f), repro=REPRO, impact="日历是否覆盖最新行情无法判定")
    try:
        import pandas as pd
        cal = pd.read_parquet(cal_p)
        bars = pd.read_parquet(bar_p, columns=["date"])
    except Exception as e:
        return blocked("P05", "交易日历新鲜度", why=f"读取失败 {e}",
                       source=str(cal_p), repro=REPRO, impact="无法判定")

    cal_dates = pd.to_datetime(cal["date"]).dt.strftime("%Y-%m-%d")
    trade_days = set(cal_dates[cal["is_trade"].astype(bool)]) if "is_trade" in cal else set(cal_dates)
    bar_max = pd.to_datetime(bars["date"]).max()
    bar_max_s = bar_max.strftime("%Y-%m-%d")
    cal_max_s = max(cal_dates) if len(cal_dates) else ""

    fact = (f"行情最新日 {bar_max_s}；日历覆盖到 {cal_max_s}；"
            f"日历交易日 {len(trade_days)} 天")

    if bar_max_s not in trade_days:
        return emit("P05", RED, "行情最新日不在交易日历里",
                    fact=fact, expect=f"{bar_max_s} 在 trade_cal 中且 is_trade=1",
                    actual="不在日历中 → 首屏会判「非交易日」",
                    source="quant/data/etf_daily.parquet vs trade_cal.parquet",
                    repro=REPRO,
                    impact="日历过期：首屏显示非交易日、净值停更、回测按错误日期切分")

    return emit("P05", GREEN, "交易日历覆盖最新行情日",
                fact=fact, expect=f"{bar_max_s} 在日历中",
                actual="已覆盖", source="quant/data/trade_cal.parquet",
                repro=REPRO, impact="无")


if __name__ == "__main__":
    sys.exit(main())
