#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""内部编号 A · FIX-CHECK-B1：给 b/packages official 包回填 gates（8 键 G1–G8，G2=RETIRED）。

根因：b/batch.py emit_kh 出包只写 gate_report(Q7/Q9) 与 gate_extra.Q11，不写
P-Z B1 要求的 G 门块；包升 official 后 B1 判「gates 键数=0（应 8）」FAIL。
修法与 c/build.py:385-398（内部编号 01 裁定 A_8keys_rebuild）完全同一模式：
    G1/G3–G8 = ACTIVE + passed=None（出包时尚未判定，没有记录 ≠ 通过）
    G2       = RETIRED + passed=None（2026-11-16 裁撤，记录保留）
幂等：gates 已是 8 键且 G2=RETIRED+null 的包原样跳过、不重写文件。

用法：
    python -m c.backfill_b_gates            # 扫 b/packages/*/package.json
"""
from __future__ import annotations

import json
import sys
from datetime import datetime
from pathlib import Path

Q = Path(__file__).resolve().parents[1]

G2_NOTE = "G2 与 G4 判同一 RankIC t，G4⊇G2、独家拦下 0 条（2026-11-16 裁撤）"
NOTE = "出包时尚未判定（没有记录 ≠ 通过）"


def wanted_gates() -> dict:
    g = {f"G{i}": {"gate_id": f"G{i}", "status": "ACTIVE", "passed": None,
                   "value": None, "threshold": None, "note": NOTE}
         for i in (1, 3, 4, 5, 6, 7, 8)}
    g["G2"] = {"gate_id": "G2", "status": "RETIRED", "passed": None,
               "value": None, "threshold": None, "note": G2_NOTE}
    return g


def already_ok(gates: dict) -> bool:
    w = wanted_gates()
    if set(gates.keys()) != set(w.keys()):
        return False
    for k, v in w.items():
        cur = gates.get(k, {})
        if cur.get("status") != v["status"] or cur.get("passed") is not None:
            return False
    return True


def main() -> int:
    roots = sorted(Q.glob("b/packages/*/package.json"))
    if not roots:
        print("b/packages 无 package.json")
        return 1
    n_fix = n_skip = 0
    for p in roots:
        d = json.loads(p.read_text(encoding="utf-8-sig"))
        gates = d.get("gates") or {}
        if str(d.get("rank", "")).lower() != "official":
            print(f"skip  {p.relative_to(Q)} rank={d.get('rank')!r} 非 official，不动")
            n_skip += 1
            continue
        if already_ok(gates):
            print(f"skip  {p.relative_to(Q)} gates 已是 8 键且 G2=RETIRED+null")
            n_skip += 1
            continue
        d["gates"] = wanted_gates()
        d["gates_backfill"] = {
            "reason": "内部编号 A FIX-CHECK-B1：b/batch.emit_kh 出包缺 G 门块，"
                      "按 c/build.py 内部编号 01 裁定 A_8keys_rebuild 同一模式回填",
            "backfilled_at": datetime.now().isoformat(timespec="seconds"),
            "backfilled_by": "c.backfill_b_gates",
        }
        p.write_text(json.dumps(d, ensure_ascii=False, indent=2) + "\n",
                     encoding="utf-8")
        print(f"fix   {p.relative_to(Q)} gates 0→8 键，G2=RETIRED+null 已写入")
        n_fix += 1
    print(f"\n回填 {n_fix} 个包，跳过 {n_skip} 个")
    return 0


if __name__ == "__main__":
    sys.exit(main())
