# -*- coding: utf-8 -*-
"""_r49_equiv_check.py · 复算 r49 的 equivalent_closed（result.equivalence_cmd 指向本文件）

为什么必须有它
--------------
`equivalent_closed` 是 G23 唯一的推进门槛。如果它只是 result 里一个手写的整数，
那它和「自称干了 12 件」没有区别 —— 谁都能填。这里把口径写成可重跑的命令：
读 result_49.closed，扣掉 MERGED_INTO 里声明的并件，剩下的就是等效交付数。

MERGED_INTO 的每一条都必须写清「为什么两件事算一件」，否则就是拿并件洗产量。

用法：
  .venv/Scripts/python.exe scripts/_r49_equiv_check.py            # 复算 + 对账
  .venv/Scripts/python.exe scripts/_r49_equiv_check.py --selftest # 控制组
退出码 0 = 复算值与 result 一致；1 = 不一致或控制组失败
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

QUANT = Path(__file__).resolve().parent.parent
SD = QUANT / "state" / "loop"

# 并件：{被并掉的 id: (并进哪个 id, 为什么算一件)}
MERGED_INTO = {
    "AUDIT-MIRROR-OUT": ("STILL-OPEN-RECOMPUTE",
                         "同一件 HR-89 账目活：同一次复算、同一次复核、同一条新口径"),
}
FLOOR = 12      # v2.8.26 门槛（03 §二）


def compute(closed):
    merged = [c for c in closed if c in MERGED_INTO]
    eq = len(closed) - len(merged)
    return eq, merged


def run(path: Path):
    doc = json.loads(path.read_text(encoding="utf-8-sig"))
    closed = [str(x) for x in (doc.get("closed") or [])]
    eq, merged = compute(closed)
    want = doc.get("equivalent_closed")
    print("closed_count      =", len(closed))
    print("distinct          =", len(set(closed)))
    print("并件（不计入等效）=", merged)
    for m in merged:
        print("  -", m, "→ 并入", MERGED_INTO[m][0], "｜", MERGED_INTO[m][1])
    print("复算 equivalent   =", eq, "｜result 里写的是", want,
          "｜门槛", FLOOR, "→", "达标" if eq >= FLOOR else "未达标")
    if eq != want:
        print("[FAIL] 复算与 result 不一致：回填或解释，不许改门槛")
        return 1
    if eq < FLOOR:
        print("[FAIL] 等效交付不足门槛 %d" % FLOOR)
        return 1
    print("[OK] 复算一致且达标")
    return 0


def selftest() -> int:
    cases = [
        ("C1 13 条含 1 条并件 → 12", [f"X{i}" for i in range(12)] + ["AUDIT-MIRROR-OUT"], 12),
        ("C2 13 条无并件 → 13", [f"X{i}" for i in range(13)], 13),
        ("C3 空 → 0", [], 0),
    ]
    bad = 0
    for name, closed, want in cases:
        eq, _m = compute(closed)
        ok = eq == want
        print("[%s] %s → %d（期望 %d）" % ("OK  " if ok else "FAIL", name, eq, want))
        if not ok:
            bad += 1
    print("-" * 60)
    print("控制组 %d 个，失败 %d 个" % (len(cases), bad))
    return 0 if bad == 0 else 1


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--selftest", action="store_true")
    a = ap.parse_args()
    if a.selftest:
        sys.exit(selftest())
    sys.exit(run(SD / "result_49.json"))
