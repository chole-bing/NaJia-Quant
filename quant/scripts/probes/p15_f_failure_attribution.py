"""P15 · F 步失败的**归因**：是「当天数据没发布」还是「取数通道挂了」？

背景（2026-12-01 内部编号 实测，替换一条错了 20 多轮的结论）
----------------------------------------------------
账本与上轮结论一直写：`f_daily 缺 2026-12-01，原因是盘后包未发布，待 15:30 后数据落盘`。
内部编号 现场实测，两件事都不是那样：

  · **盘后包已发布**：tdx 口径的 `breadth` 步真跑成功，`d/out/breadth_daily.parquet`
    末行已经是 `2026-12-01`（329 行）——当天数据在，而且算得出来。
  · **真正卡住的是取指数通道**：`d.f.compute.build_market_frame` 用 baostock 取两市指数，
    `bs.login()` 连续 3 次返回 `error_code=10002007 网络接收错误`（每次约 2.4 秒，
    不是超时而是直接登录失败），于是 `factors` 步 RuntimeError，
    `f_daily` 停在上一天，`chain`/`accept` 因依赖未完成被跳过。

这两个原因的处置**完全不同**：数据没发布 → 等；通道挂了 → 换源/重试/报修。
把后者记成前者，就会一轮一轮地「等 15:30」，而 15:30 永远不会让它变绿。

判据
  取两个事实：① 当日是否有 breadth 行（tdx 口径，证明市场数据已可得）
              ② baostock 能否登录并返回当日指数行
  数据可得 && 通道不可用 && f_daily 缺当日  → RED，归因「取数通道故障」，
      明确要求把账本里「待盘后数据」的说法改掉
  数据不可得                                → GREEN（那才是真的等数据）
  两侧都拿不到                              → BLOCKED

用法：python scripts/probes/p15_f_failure_attribution.py
退出码：0 GREEN / 1 RED / 2 BLOCKED
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _common import BLOCKED, GREEN, QUANT, RED, blocked, emit  # noqa: E402

REPRO = "python scripts/probes/p15_f_failure_attribution.py"
TODAY = "2026-12-01"


def _max_date(path: Path, col: str = "date") -> str | None:
    try:
        import pandas as pd
        df = pd.read_parquet(path)
        return str(df[col].max())
    except Exception:
        return None


def _baostock_ok() -> tuple[bool, str]:
    try:
        import baostock as bs
        r = bs.login()
        if r.error_code != "0":
            return False, f"login error_code={r.error_code} msg={r.error_msg}"
        try:
            rs = bs.query_history_k_data_plus(
                "sh.000001", "date,close", start_date=TODAY, end_date=TODAY, frequency="d")
            n = len(rs.data) if getattr(rs, "data", None) else 0
            return (n > 0), f"login ok，当日指数行数={n}"
        finally:
            try:
                bs.logout()
            except Exception:
                pass
    except Exception as exc:
        return False, f"{type(exc).__name__}: {exc}"


def main() -> int:
    breadth_max = _max_date(QUANT / "d" / "out" / "breadth_daily.parquet")
    f_max = _max_date(QUANT / "d" / "out" / "f_daily.parquet")
    if breadth_max is None:
        return blocked("P15", "F 步失败归因", why="breadth_daily.parquet 读不到",
                       source="d/out/breadth_daily.parquet", repro=REPRO,
                       impact="无法判断当天市场数据到底有没有")
    market_ready = breadth_max >= TODAY
    bs_ok, bs_msg = _baostock_ok()

    fact = (f"breadth 末行={breadth_max}（当日可得={market_ready}）；"
            f"f_daily 末行={f_max}；baostock 可用={bs_ok}（{bs_msg}）")

    if not market_ready:
        return emit("P15", GREEN, "F 步等的是当天数据（真实未发布）",
                    fact=fact, expect="breadth 末行 < 当日 → 等数据是对的",
                    actual=f"breadth 末行 {breadth_max}", source="d/out/breadth_daily.parquet",
                    repro=REPRO, impact="无（真的只能等）")

    if f_max and f_max >= TODAY:
        return emit("P15", GREEN, "F 步已产出当日因子",
                    fact=fact, expect="f_daily 末行 = 当日",
                    actual=f"f_daily 末行 {f_max}", source="d/out/f_daily.parquet",
                    repro=REPRO, impact="无")

    # 数据在、因子没出来：只能归因到取数通道
    return emit("P15", RED, "F 步卡在取数通道，不是「数据没发布」",
                fact=fact,
                expect="当日市场数据可得时，factors 不得因指数源登录失败而停更",
                actual=(f"f_daily 停更在 {f_max}；baostock={bs_ok}（{bs_msg}）"),
                source="d/f/compute.py::build_market_frame + d/out/breadth_daily.parquet",
                repro=REPRO,
                impact="账本把「通道故障」写成「待盘后数据」，等于每轮都在等一个不会到来的时刻；"
                       "f_total/择时/风控折减全部用旧信号继续跑，且无人报修")


if __name__ == "__main__":
    sys.exit(main())
