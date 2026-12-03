# -*- coding: utf-8 -*-
"""R53 · `d/frontier.py` 指纹缓存的控制组（不是「跑一遍没报错」那种）。

为什么要有这个脚本
------------------
缓存最容易骗人的两件事：① 声明加了、实际没命中（键恒变）；② 命中了、
但把**旧值**冻住（数据落了新 parquet，看板还显示昨天的前沿）。
所以这里验的不是「函数能跑」，而是四条能被证伪的行为：

  C1 值一致    `market_frontier()` 的四个字段 = 绕过缓存逐文件重算的结果
  C2 真命中    连续调用 hits 递增，且热路径 p50 ≤ 5 ms
  C3 变更即失效 触碰（utime）任一 parquet → 下一次调用必须 miss 并重算
  C4 污染可救   手动把缓存值改成 1990-01-01（指纹不变）→ 调用必须返回污染值
                （证明缓存真在服务），随后 touch → 必须恢复成真值
  C5 返回副本   调用方改返回 dict 不许污染缓存

用法：
    python scripts/test_frontier_cache.py           # 全过 exit=0，任一失败 exit=1
"""
from __future__ import annotations

import glob
import json
import os
import statistics
import sys
import time
from pathlib import Path

QUANT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(QUANT))

import d.frontier as F  # noqa: E402

FAILS: list[str] = []


def check(name: str, ok: bool, detail: str) -> None:
    print(("  PASS  " if ok else "  FAIL  ") + name + " :: " + detail)
    if not ok:
        FAILS.append(name + " :: " + detail)


def main() -> int:
    F.market_frontier()                       # 预热
    ext = sorted(glob.glob(str(QUANT / "d" / "data" / "daily_ext" / "*.parquet")))
    if not ext:
        print("  FAIL  C0 :: d/data/daily_ext 下没有 parquet，无法判定")
        return 1

    # ---- C1 值一致 -------------------------------------------------------
    cached = F.market_frontier()
    fresh = F.market_frontier(use_cache=False)
    keys = ("frontier", "calendar_end", "stale_days", "daily_ext_files")
    same = all(cached.get(k) == fresh.get(k) for k in keys)
    check("C1 值一致", same,
          "cached={0} vs fresh={1}".format(
              {k: cached.get(k) for k in keys}, {k: fresh.get(k) for k in keys}))

    # ---- C2 真命中 + 热路径耗时 -----------------------------------------
    h0 = F.cache_stats()["hits"]
    ts = []
    for _ in range(10):
        t = time.perf_counter()
        F.market_frontier()
        ts.append((time.perf_counter() - t) * 1000)
    p50 = statistics.median(ts)
    dh = F.cache_stats()["hits"] - h0
    check("C2 真命中", dh >= 10 and p50 <= 5.0,
          "hits +{0}（要求 ≥10）/ 热路径 p50={1:.2f} ms（要求 ≤5）".format(dh, p50))

    # ---- C3 变更即失效（touch 只改 mtime，不动内容）--------------------
    target = ext[-1]
    m0 = F.cache_stats()["misses"]
    before = F.market_frontier()
    st = os.stat(target)
    os.utime(target, ns=(st.st_atime_ns, st.st_mtime_ns + 1_000_000_000))
    after = F.market_frontier()
    dm = F.cache_stats()["misses"] - m0
    check("C3 变更即失效", dm >= 1 and after.get("frontier") == before.get("frontier"),
          "touch {0} → misses +{1}（要求 ≥1）/ frontier {2}→{3}（内容未变，值必须不变）".format(
              os.path.basename(target), dm, before.get("frontier"), after.get("frontier")))

    # ---- C4 污染可救 ----------------------------------------------------
    F.market_frontier()
    poisoned = dict(F._CACHE["value"])
    poisoned["frontier"] = "1990-01-01"
    F._CACHE["value"] = poisoned
    got = F.market_frontier()
    poison_served = got.get("frontier") == "1990-01-01"
    st = os.stat(target)
    os.utime(target, ns=(st.st_atime_ns, st.st_mtime_ns + 1_000_000_000))
    healed = F.market_frontier()
    check("C4 污染可救", poison_served and healed.get("frontier") != "1990-01-01",
          "指纹不变时返回污染值={0}（证明缓存真在服务）；touch 后恢复={1}".format(
              poison_served, healed.get("frontier")))

    # ---- C5 返回副本 ----------------------------------------------------
    d = F.market_frontier()
    d["frontier"] = "2999-12-31"
    again = F.market_frontier()
    check("C5 返回副本", again.get("frontier") != "2999-12-31",
          "改返回值后再次调用 = {0}（要求不等于 2999-12-31）".format(again.get("frontier")))

    print("-" * 66)
    print("缓存统计: " + json.dumps(F.cache_stats(), ensure_ascii=False))
    if FAILS:
        print("RESULT: FAIL（{0} 条）".format(len(FAILS)))
        return 1
    print("RESULT: PASS（5/5）")
    return 0


if __name__ == "__main__":
    sys.exit(main())
