"""P08 · f_daily 新鲜度（元规则 35 固化探针）。

为什么需要
----------
2026-11-30 17:34 实战踩过：d/f 步在源数据未发布时**静默少行仍 exit 0**——
baostock 当日尚未发布指数，f_daily.parquet 止于 11-27，直到自检 44/45 才暴露。
对外看 f 步「成功」，实际少了一整天的因子行。

判据
----
交易日历里最新「已收盘」的交易日 T（当前时间 > T 当日 15:30）：
  · 现在 > T+15:30 → f_daily.parquet 必须含 T 当日行，否则 RED；
  · 当前时间不满足任何盘后条件（如刚开盘/盘前，无已收盘交易日之后的新要求）→ 按下面规则给态：
      - T = 日历里最后一个满足 now>当日15:30 的交易日；日历为空/缺文件 → BLOCKED；
  · f_daily.parquet 缺失/不可解析/空 → BLOCKED（不许静默绿）；
  · 含 T 行 → GREEN。

退出码三态沿用 _common 硬规矩：0=GREEN 1=RED 2=BLOCKED。
"""
from __future__ import annotations

import datetime as _dt
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _common import BLOCKED, GREEN, QUANT, RED, blocked, emit  # noqa: E402

REPRO = "python scripts/probes/p08_f_daily_freshness.py"
CAL_P = QUANT / "data" / "trade_cal.parquet"
FD_P = Path(os.environ.get("NAJIA_F_DAILY", str(QUANT / "d" / "out" / "f_daily.parquet")))
CLOSE_GUARD = "15:30"  # T 盘后判定阈值：now > T 当日 15:30 才要求 T 行
#: 启用因子（与 d/f/compute.py DEFAULT_ENABLED 同口径）。内部编号 加：只查「有没有这一天」
#: 挡不住「这天在、因子全空」——2026-12-09 实测就是 breadth 源缺包导致 F_breadth/
#: F_limit 双 NULL 而探针仍 GREEN。空壳行比缺行更坏：下游拿到 1.0 假信号还不知道。
ENABLED_FACTORS = ("F_volume", "F_breadth", "F_limit")


def _closed_trade_days(cal_dates, trade_days, now):
    """日历交易日里，所有满足 now > 当日15:30 的日期，返回升序列表。"""
    out = []
    for d in sorted(trade_days):
        hh, mm = CLOSE_GUARD.split(":")
        close_at = _dt.datetime.strptime(d, "%Y-%m-%d").replace(
            hour=int(hh), minute=int(mm))
        if now > close_at:
            out.append(d)
    return out


def _factor_holes(fd, t: str) -> tuple[list[str], str]:
    """T 当日行里**启用了却为空**的因子列（内部编号 新增判据）。

    为什么必须查这一层：2026-12-09 实测 f_daily 有 T 行，但 F_breadth / F_limit 双 NULL
    （广度源当日缺包），探针按旧判据照样 GREEN —— 下游 f_total 用 min(启用因子) 得到 0.9，
    看起来"算过了"，实际少了两路判断。这是 2026-11-30「静默少行」的同款病，粒度更细。
    """
    import pandas as pd
    if "date" not in fd.columns or not len(fd):
        return [], ""
    d = pd.to_datetime(fd["date"]).dt.strftime("%Y-%m-%d")
    row = fd.loc[d == t]
    if row.empty:
        return [], ""
    holes = [c for c in ENABLED_FACTORS if c in fd.columns and pd.isna(row.iloc[0][c])]
    vals = " / ".join(f"{c}={'NULL' if pd.isna(row.iloc[0][c]) else row.iloc[0][c]}"
                      for c in ENABLED_FACTORS if c in fd.columns)
    return holes, vals


def main() -> int:
    if not CAL_P.is_file():
        return blocked("P08", "f_daily 新鲜度", why=f"缺 {CAL_P.name}",
                       source=str(CAL_P), repro=REPRO,
                       impact="无法判定最新已收盘交易日 → f 步少行可被静默放过")
    if not FD_P.is_file():
        return blocked("P08", "f_daily 新鲜度", why=f"缺 {FD_P.name}（d/f 步从未产出）",
                       source=str(FD_P), repro=REPRO,
                       impact="因子日表缺失，下游 f_total/择时全部无输入，但 d/f 步可能仍报成功")
    try:
        import pandas as pd
        cal = pd.read_parquet(CAL_P)
        fd = pd.read_parquet(FD_P)
    except Exception as e:
        return blocked("P08", "f_daily 新鲜度", why=f"读取失败 {e}",
                       source=str(CAL_P), repro=REPRO, impact="无法判定")

    cal_dates = pd.to_datetime(cal["date"]).dt.strftime("%Y-%m-%d")
    trade_days = (set(cal_dates[cal["is_trade"].astype(bool)])
                  if "is_trade" in cal else set(cal_dates))
    if not trade_days:
        return blocked("P08", "f_daily 新鲜度", why="交易日历为空",
                       source=str(CAL_P), repro=REPRO, impact="无法判定")

    now = _dt.datetime.now()
    closed = _closed_trade_days(cal_dates, trade_days, now)
    if not closed:
        return blocked("P08", "f_daily 新鲜度",
                       why=f"当前 {now:%Y-%m-%d %H:%M} 尚无任何已收盘交易日可要求",
                       source=str(CAL_P), repro=REPRO, impact="无可判定的新鲜度要求")

    t = closed[-1]  # 最新已收盘交易日
    if "date" not in fd.columns or len(fd) == 0:
        return blocked("P08", "f_daily 新鲜度", why="f_daily 无 date 列或 0 行",
                       source=str(FD_P), repro=REPRO,
                       impact="f 步产物结构损坏，无法判定是否静默少行")

    fd_dates = pd.to_datetime(fd["date"]).dt.strftime("%Y-%m-%d")
    fd_max = max(fd_dates) if len(fd_dates) else ""
    has_t = t in set(fd_dates)
    fact = (f"最新已收盘交易日 T={t}（阈值：now > T 15:30，now={now:%Y-%m-%d %H:%M}）；"
            f"f_daily 最新行 {fd_max}（共 {len(fd)} 行）；日历交易日 {len(trade_days)} 天")

    if not has_t:
        # 只报 f_daily 最新行之后缺失的交易日（避免把建库前的历史日全列出来撑爆输出）
        missing_days = [d for d in closed if d > fd_max] or [t]
        return emit("P08", RED, "f_daily 缺最新已收盘交易日（d/f 步静默少行）",
                    fact=fact, expect=f"f_daily 必须含 T={t} 当日行",
                    actual=f"缺 {missing_days}（最新行止于 {fd_max}）→ 正是 2026-11-30 "
                           "baostock 未发布指数时 f 步 exit0 少行的同款缺陷",
                    source="quant/d/out/f_daily.parquet vs data/trade_cal.parquet",
                    repro=REPRO,
                    impact="f 步『成功』是假的：少一整天因子行，f_total/择时用旧信号继续跑")

    holes, vals = _factor_holes(fd, t)
    if holes:
        return emit("P08", RED, "f_daily 当日行在、启用因子却是空壳（粒度更细的静默少行）",
                    fact=fact, expect=f"T={t} 当日 {list(ENABLED_FACTORS)} 全都有值",
                    actual=f"{t} 实测 {vals} → 空列 {holes}",
                    source=str(FD_P), repro=REPRO,
                    impact="f_total 用 min(启用因子) 算，空一路就等于少一路判断，"
                           "下游看到 0.9 还以为三路都算过（2026-12-09 广度源缺包即是此病）")

    return emit("P08", GREEN, "f_daily 覆盖最新已收盘交易日",
                fact=fact, expect=f"含 T={t} 当日行", actual=f"已含，最新行 {fd_max}",
                source="quant/d/out/f_daily.parquet", repro=REPRO, impact="无")


if __name__ == "__main__":
    sys.exit(main())
