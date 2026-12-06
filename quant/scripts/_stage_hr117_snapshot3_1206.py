# -*- coding: utf-8 -*-
"""_stage_hr117_snapshot3_1206.py · HR-117 快照 v3：as_of=2026-12-03（F 有账的最后一天）。

12-04 的 F 行缺失（f_daily.parquet 止于 12-03），诚实硬失败不兜底；
故用 12-03 重算快照并尝试替换 limits_20261203.json（旧件已备份 _bak）。
若常驻锁仍不放 → 如实退出非零，验收证据降级为 level_effect 单元级证明。
"""
from __future__ import annotations

import json
import os
import sys
import time
from pathlib import Path

QUANT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(QUANT))

AS_OF = "2026-12-03"
DAILY = QUANT / "data" / "etf_daily_full_archive.parquet"
out_dir = QUANT / "d" / "out"

from d.gate import run_day

res = run_day(AS_OF, write=False, daily_path=str(DAILY))
snap = res["limits_snapshot"]
target = out_dir / ("limits_" + snap["as_of"].replace("-", "") + ".json")
tmp = out_dir / (target.name + ".new")
tmp.write_text(json.dumps(snap, ensure_ascii=False, indent=2, default=str),
               encoding="utf-8")
replaced = False
for i in range(3):
    try:
        os.replace(tmp, target)
        replaced = True
        break
    except PermissionError as e:
        print(f"替换被锁（第 {i+1} 次），2 秒后重试: {e}")
        time.sleep(2)
if not replaced:
    raise SystemExit("[FAIL] limits_20261203.json 常驻锁不放行——快照未替换，"
                     "验收降级为单元级证明；.new 文件保留待人工处置")
print("新快照已替换 ->", target.name, "| as_of =", snap["as_of"])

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
