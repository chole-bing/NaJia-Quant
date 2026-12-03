#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""HR-89 ④ / FIX-R49-02 回归断言：still_open_count 与 equivalent_closed 是否算得出来。

背景
----
FIX-R49-02 的卡面原文是：
  「HR-89 ④ still_open_count=79 仍 > 要求 73，且 still_open_basis 未写明算法」
r50 实测：现盘 result_42/43 的 still_open_count 都是 **73**，basis 里写了完整算式
（「issues 总 N 条 − 状态∈{closed,closed_by_dev} 的 M 条 = 73」）。所以这条也是**旧快照**。

但「字段里写了 73」不等于「73 是对的」，本脚本做的是**独立复算**：
不看 basis 的文字，直接数 issues_<NN>.json 的状态分布，与 result 里的数比对；
再跑 equivalence_cmd 验证 equivalent_closed 幂等。

判据（五条全过才 exit 0）
  ① result_42.still_open_count == 独立复算值，且 == 73（HR-89 基线）
  ② result_43 同上
  ③ 两轮 still_open_basis 都非空且含「总」「−」「=」三要素（真写了算式，不是一句话）
  ④ equivalence_cmd 可重跑且退出码 0（幂等）
  ⑤ result_42/43.equivalent_closed 分别 == 10 / 6（HR-89 基线）

用法：.venv/Scripts/python.exe scripts/verify_hr89_ledger.py
"""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

QUANT = Path(__file__).resolve().parents[1]
SD = QUANT / "state" / "loop"
BASELINE = {42: (73, 10), 43: (73, 6)}


def _j(p: Path):
    return json.loads(p.read_text(encoding="utf-8-sig"))


def main() -> int:
    fails = []
    for n, (exp_open, exp_equiv) in BASELINE.items():
        iss = _j(SD / f"issues_{n}.json").get("issues") or []
        n_closed = sum(1 for i in iss
                       if str(i.get("status") or "").lower() in ("closed", "closed_by_dev"))
        recomputed = len(iss) - n_closed
        rs = _j(SD / f"result_{n}.json")
        got_open = rs.get("still_open_count")
        got_equiv = rs.get("equivalent_closed")
        basis = str(rs.get("still_open_basis") or "")

        ok1 = (got_open == recomputed == exp_open)
        print(f"① result_{n}.still_open_count = {got_open}；独立复算 {len(iss)}−{n_closed}={recomputed}；"
              f"HR-89 基线 {exp_open} → {'OK' if ok1 else 'MISMATCH'}")
        if not ok1:
            fails.append(f"① result_{n} still_open 不符（字段 {got_open} / 复算 {recomputed} / 基线 {exp_open}）")

        ok3 = all(k in basis for k in ("总", "−", "=")) and len(basis) >= 20
        print(f"③ result_{n}.still_open_basis 写了算式：{'OK' if ok3 else 'NO'} → {basis[:90]}")
        if not ok3:
            fails.append(f"③ result_{n} still_open_basis 未写明算法")

        ok5 = (got_equiv == exp_equiv)
        print(f"⑤ result_{n}.equivalent_closed = {got_equiv}；HR-89 基线 {exp_equiv} → {'OK' if ok5 else 'MISMATCH'}")
        if not ok5:
            fails.append(f"⑤ result_{n} equivalent_closed 不符（实得 {got_equiv}）")

    cmd = str(_j(SD / "result_42.json").get("equivalence_cmd") or "")
    r = subprocess.run([str(QUANT / ".venv" / "Scripts" / "python.exe"), *cmd.split()[1:]],
                       cwd=str(QUANT), capture_output=True, text=True)
    ok4 = (r.returncode == 0 and "幂等" in r.stdout)
    print(f"④ equivalence_cmd 重跑 exit={r.returncode}；含「幂等」={'幂等' in r.stdout} → "
          f"{'OK' if ok4 else 'FAIL'}")
    if not ok4:
        fails.append(f"④ equivalence_cmd 重跑不幂等（exit={r.returncode}）")

    print()
    if fails:
        print("RESULT=FAIL")
        for f in fails:
            print("  -", f)
        return 1
    print("RESULT=PASS：still_open 独立复算与字段一致（73/73），equivalent_closed 幂等（10/6）")
    return 0


if __name__ == "__main__":
    sys.exit(main())
