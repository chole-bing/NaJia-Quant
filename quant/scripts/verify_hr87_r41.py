#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""HR-87 / FIX-R49-03 回归断言：r41 那条「顺延说明」到底还在不在 closed 里？

背景
----
FIX-R49-03（承 HR-87）的卡面原文是：
  「result_41.closed 里 'HR-65..77 applied=false 顺延(本轮入卡8+顺延7)' 是顺延说明却被
    计入闭环（25 条里 1 条假闭环），未修」
r50 实测：这句话**描述的是旧快照**。现盘 result_41.json 里
  · closed 15 条，无一条含「顺延」；
  · 该 id 只出现在 milestones[0].id（附 reason「说明类：把一句顺延交代当成一件活」）——
    这正是 HR-87 要求的归宿（非交付条目记 milestone/evidence，不进 closed）；
  · closed_count == len(set(closed)) == 15。
所以修法不是「再去删一次」，而是**把这条结论变成机器断言**，防止它被下一轮
凭旧快照重新出题。断言失败即说明有人又把说明类塞回 closed。

判据（四条全过才 exit 0）
  ① result_41.closed 无任何非交付字符（顺延/入卡/applied=false/说明）
  ② closed_count == len(set(closed))
  ③ 顺延 id 确实落在 milestones 里（不是被删掉灭迹）
  ④ G27 回放：喂现盘 closed → PASS；喂 r41 历史 10 条非交付形态 → FAIL 且点名说明类

用法：.venv/Scripts/python.exe scripts/verify_hr87_r41.py
"""
from __future__ import annotations

import importlib
import json
import sys
from pathlib import Path

QUANT = Path(__file__).resolve().parents[1]
SD = QUANT / "state" / "loop"
sys.path.insert(0, str(QUANT / "accept"))

_g = importlib.import_module("_loop_gate")  # noqa: E402

BAD_WORDS = ("顺延", "入卡", "applied=false", "applied = false", "说明")
TARGET_FRAG = "顺延(本轮入卡8+顺延7)"


def main() -> int:
    rs = json.loads((SD / "result_41.json").read_text(encoding="utf-8-sig"))
    closed = [str(x) for x in (rs.get("closed") or [])]
    cc = rs.get("closed_count")
    fails = []

    # ① closed 无非交付字符
    dirty = [c for c in closed if any(w in c for w in BAD_WORDS)]
    print(f"① closed 共 {len(closed)} 条；含非交付字符的 {len(dirty)} 条"
          f"{'：' + str(dirty) if dirty else '（0 条）'}")
    if dirty:
        fails.append("① closed 里又出现了非交付条目")

    # ② closed_count 与去重数恒等
    print(f"② closed_count={cc}；len(set(closed))={len(set(closed))}")
    if cc != len(set(closed)):
        fails.append("② closed_count 与 len(set(closed)) 不等")

    # ③ 顺延 id 落在 milestones（没被删掉灭迹）
    ms = rs.get("milestones") or []
    hit = [m for m in ms if isinstance(m, dict) and TARGET_FRAG in str(m.get("id") or "")]
    print(f"③ milestones 共 {len(ms)} 条；命中顺延 id 的 {len(hit)} 条"
          f"{'：' + str(hit[0].get('id')) if hit else ''}")
    if not hit:
        fails.append("③ 顺延 id 不在 milestones 里（可能被删掉灭迹，而非改归位）")

    # ④ G27 双向回放
    v_now, d_now = _g.g27_judge(closed, None, [], cc)
    print(f"④a G27 喂现盘 closed → {v_now}：{d_now[:120]}")
    if v_now != "PASS":
        fails.append(f"④a 现盘 closed 被 G27 判 {v_now}")

    legacy = [
        "FUNC-01", "FUNC-02",
        "HR-65..77 applied=false 顺延(本轮入卡8+顺延7)",
        "HR-76", "HR-77", "MC-RESTART-8877",
        "REG-KEEP41", "REG-BOARD41", "REG-LOST41", "REG-ISSGEN41",
    ]
    v_old, d_old = _g.g27_judge(legacy, None, [], len(legacy))
    named_word = "顺延(本轮入卡8+顺延7)" in d_old
    named_regmc = sum(1 for x in ("REG-KEEP41", "REG-BOARD41", "REG-LOST41",
                                  "REG-ISSGEN41", "MC-RESTART-8877") if x in d_old)
    print(f"④b G27 喂 r41 历史 10 条非交付形态 → {v_old}"
          f"（点名说明类={named_word}，点名 REG/MC={named_regmc} 条）")
    if v_old != "FAIL":
        fails.append("④b 历史形态未被 G27 判 FAIL")
    if not named_word:
        fails.append("④b 未点名那条顺延说明")
    if named_regmc < 5:
        fails.append(f"④b 点名的 REG/MC 类不足 5 条（实得 {named_regmc}）")

    print()
    if fails:
        print("RESULT=FAIL")
        for f in fails:
            print("  -", f)
        return 1
    print("RESULT=PASS：r41 的顺延说明只在 milestones、closed 干净，G27 双向红绿正确")
    return 0


if __name__ == "__main__":
    sys.exit(main())
