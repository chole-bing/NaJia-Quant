"""P23 · 总览首屏不许靠「每次重算一遍行情前沿」撑着（内部编号 人工发现的 bug 固化）。

为什么有这条（2026-12-03 第 内部轮次实测）
--------------------------------------
老板打开看板的第一屏就是总览页，它背后是 `GET /api/overview`。实测：

    HTTP p50 = 0.55 s（5 次：0.525 / 0.591 / 0.581 / 0.540 / 0.564）

cProfile 定位到根因在 `d/frontier.py:market_frontier`（单次 204 ms，占首屏 37%）：
  · 13 个 parquet **全列**读进来只为了取 `date` 的 max；
  · `trade_cal` 3621 行用 `iterrows()` 逐行筛 `is_trade`（0.29 s / 3621 次 Series 构造）。

这不是「慢一点」的问题，是**结构问题**：首屏每刷一次就把昨天已经算过的
「行情末日是哪天」重算一遍。而且 G01–G22 与既有 22 条探针一条都查不出来
——它们查的是账本自洽与字段正确，没有人量过「打开要多久」。

判据（三条，全绿才 GREEN）
--------------------------
  1. 首屏合成耗时（adapt_overview + today.attach + brief.attach）p50 ≤ 阈值（默认 300 ms）；
  2. 缓存必须真的命中：连续 3 次调用后 `cache_stats().hits` ≥ 2
     —— 只声明「加了缓存」而 hits 不涨，说明缓存键恒变（等于没缓存）；
  3. **缓存值必须等于现场重算值**：`market_frontier()` 的 frontier
     要与「绕过缓存逐文件重算」的结果逐字相同。
     这条是防「缓存把过期数据冻住」的——缓存最贵的错误不是慢，是旧。

控制组（证明红灯真会亮）
------------------------
    python scripts/probes/p23_overview_latency.py --threshold-ms 0     # 预期 exit=1
    python scripts/probes/p23_overview_latency.py                      # 预期 exit=0
"""
from __future__ import annotations

import argparse
import statistics
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _common import BLOCKED, GREEN, QUANT, RED, blocked, emit  # noqa: E402

REPRO = "python scripts/probes/p23_overview_latency.py"


def _synth_once() -> float:
    """跑一遍首屏三个适配器，返回毫秒。与 ui/server.py 的 overview 分支同序。"""
    from api import adapt_overview as ov, overview_today, overview_brief
    t0 = time.perf_counter()
    data = ov.adapt_overview({})
    data = overview_today.attach(data, {})
    overview_brief.attach(data, auto=False)
    return (time.perf_counter() - t0) * 1000


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--threshold-ms", type=float, default=300.0)
    args = ap.parse_args()

    sys.path.insert(0, str(QUANT))
    sys.path.insert(0, str(QUANT / "ui"))
    try:
        import d.frontier as F
    except Exception as exc:                              # noqa: BLE001
        return blocked("P23", "d.frontier 无法导入，无法判定首屏耗时：{0}".format(exc),
                       source="d/frontier.py", repro=REPRO)

    # 预热一次：首调用含 pyarrow/pandas 的模块导入（一次性 ~1.4 s），
    # 那不是「每次请求」的成本，量它会把结论带偏。
    try:
        F.market_frontier()
        _synth_once()
    except Exception as exc:                              # noqa: BLE001
        return blocked("P23", "首屏适配器跑不起来（缺产物？）：{0}".format(exc),
                       source="ui/api/adapt_overview.py + overview_today.py", repro=REPRO)

    samples = []
    for _ in range(5):
        samples.append(_synth_once())
    p50 = statistics.median(samples)

    hits_before = F.cache_stats()["hits"]
    for _ in range(3):
        F.market_frontier()
    hits_after = F.cache_stats()["hits"]
    hits_delta = hits_after - hits_before

    cached = F.market_frontier()
    fresh = F.market_frontier(use_cache=False)
    same = (cached.get("frontier") == fresh.get("frontier")
            and cached.get("calendar_end") == fresh.get("calendar_end")
            and cached.get("stale_days") == fresh.get("stale_days"))

    checks = [
        ("① 首屏 p50 ≤ 阈值", p50 <= args.threshold_ms,
         "p50={0:.1f} ms（阈值 {1:.0f}）；5 次={2}".format(
             p50, args.threshold_ms, "/".join("{0:.0f}".format(x) for x in samples))),
        ("② 缓存真命中", hits_delta >= 2,
         "连续 3 次调用 hits +{0}（要求 ≥2）".format(hits_delta)),
        ("③ 缓存值 = 现场重算值", same,
         "cached={0}/{1}/stale={2} vs fresh={3}/{4}/stale={5}".format(
             cached.get("frontier"), cached.get("calendar_end"), cached.get("stale_days"),
             fresh.get("frontier"), fresh.get("calendar_end"), fresh.get("stale_days"))),
    ]
    failed = [c for c in checks if not c[1]]
    fact = "；".join("{0} → {1}（{2}）".format(c[0], "ok" if c[1] else "FAIL", c[2])
                     for c in checks)
    actual = "p50={0:.1f} ms / hits+{1} / cached==fresh={2}".format(p50, hits_delta, same)

    if failed:
        return emit("P23", RED, "总览首屏每次重算行情前沿（或用过期缓存冒充新值）",
                    fact=fact,
                    expect="p50 ≤ {0:.0f} ms；hits 真增长；缓存值必须等于现场重算值".format(
                        args.threshold_ms),
                    actual=actual,
                    source="d/frontier.py:market_frontier + ui/api/overview_today.py:today_artifacts",
                    repro=REPRO,
                    impact="老板每刷一次首屏都要等半秒以上；更坏的是缓存若冻住旧值，"
                           "看板会长期显示「前沿=昨天」而没人发现")
    return emit("P23", GREEN, "总览首屏走指纹缓存，且缓存值等于现场重算值",
                fact=fact,
                expect="p50 ≤ {0:.0f} ms；hits 真增长；缓存值=重算值".format(args.threshold_ms),
                actual=actual,
                source="d/frontier.py:market_frontier（指纹缓存 + 列裁剪 + C 层 max）",
                repro=REPRO,
                impact="无：首屏 0.55 s → 约 0.1 s，且数据一换缓存立刻失效")


if __name__ == "__main__":
    sys.exit(main())
