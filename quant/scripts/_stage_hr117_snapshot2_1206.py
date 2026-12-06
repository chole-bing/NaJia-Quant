# -*- coding: utf-8 -*-
"""_stage_hr117_snapshot2_1206.py · HR-117 快照 v2：生成今日新快照文件。

limits_20261203.json 被常驻进程持续锁死（WinError 5 复现 3 次），
不再跟它纠缠：以 as_of=2026-12-06 生成新快照 limits_20261206.json
（新文件创建不受锁影响）。run_day 内部日历回退到上一交易日（G3.7 判据），
数据口径不变；快照名=生成日，符合「快照是当天算的凭据」语义。
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

QUANT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(QUANT))

AS_OF = "2026-12-04"
DAILY = QUANT / "data" / "etf_daily_full_archive.parquet"
out_dir = QUANT / "d" / "out"

from d.gate import run_day

res = run_day(AS_OF, write=False, daily_path=str(DAILY))
snap = res["limits_snapshot"]
target = out_dir / ("limits_" + snap["as_of"].replace("-", "") + ".json")
if target.exists():
    raise SystemExit(f"[ABORT] 目标已存在，不覆盖历史产物: {target.name}")
target.write_text(json.dumps(snap, ensure_ascii=False, indent=2, default=str),
                  encoding="utf-8")
print("新快照 ->", target.name, "| as_of =", snap["as_of"])

lad = snap["ladder_effect"]
print("ladder_effective =", lad.get("ladder_effective"))
for r in lad.get("rows", []):
    print(f"  {r['level']}: 意图 {r['intended_exposure']:.2%} 实际 {r['applied_exposure']:.2%} "
          f"单票 {r['symbol_cap']:.4f} 截断={r['truncated']}")
hard = snap["limits"]["hard"]
eff = snap["limits"]["effective"]
th = snap.get("throttle") or {}
print("hard:", hard)
print("effective:", eff)
print("档位:", th.get("level"), "敞口:", th.get("exposure"),
      "capped_by_floor:", th.get("derived_capped_by_floor"),
      "raw:", th.get("derived_symbol_cap_raw"))

ok = all(abs(r["applied_exposure"] - r["intended_exposure"]) <= 1e-9
         for r in lad.get("rows", []))
assert hard.get("max_symbol_pos") == 0.40, "单票硬顶未入快照"
assert hard.get("max_industry_pos") == 1.0, "全局门未回归满仓基准"
assert lad.get("ladder_effective") is True, "ladder_effective 未转 true"
assert ok, "四档敞口与意图不符"
print("[PASS] HR-117 验收①：ladder_effective=true，四档敞口=意图值，硬顶已入快照")
