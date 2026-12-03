# -*- coding: utf-8 -*-
"""第 48 轮等价交付复算器（HR-89 口径，幂等）。

判据：equivalent_closed = len(closed) − 非新交付条目数。
非新交付的判定必须写死成清单（不是「我觉得」），否则每轮都能把半步算成交付。
重跑本脚本得到同一个数才算合格 —— `--check` 模式下不一致直接 exit=1。
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path  # noqa: E402

QUANT = Path(__file__).resolve().parents[1]
SD = QUANT / "state" / "loop"
NN = 48

# 非新交付清单：唯一真源是 state/loop/equiv_rules_48.json（生成器与校验器同读一份，
# 否则「哪些算交付」会有两套判据——那正是 r48 第一次尝试要修的病）
RULES = Path(__file__).resolve().parents[1] / "state" / "loop" / "equiv_rules_48.json"
NON_DELIVERY = json.loads(RULES.read_text(encoding="utf-8-sig"))


def compute() -> tuple[int, int, list[str], list[str]]:
    res = json.loads((SD / f"result_{NN}.json").read_text(encoding="utf-8-sig"))
    closed = [str(x) for x in res.get("closed") or []]
    dedup = sorted(set(closed))
    nondel = [i for i in dedup if i in NON_DELIVERY]
    unknown = [i for i in dedup if i not in NON_DELIVERY]
    return len(dedup), len(dedup) - len(nondel), nondel, unknown


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--check", action="store_true")
    a = ap.parse_args()
    res = json.loads((SD / f"result_{NN}.json").read_text(encoding="utf-8-sig"))
    n_closed, equiv, nondel, delivery = compute()
    print(f"len(set(closed))={n_closed} − 非交付 {len(nondel)} 条 {nondel} = {equiv}")
    print(f"计为交付的：{delivery}")
    if a.check:
        got = res.get("equivalent_closed")
        ok = got == equiv and res.get("closed_count") == n_closed
        print(f"result.equivalent_closed={got} / 复算={equiv} → {'一致' if ok else '不一致'}")
        return 0 if ok else 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
