# -*- coding: utf-8 -*-
"""_stage_hr117_snapshot_1206.py · 用 HR-117 新配置重算 limits 快照（只写快照，不动其他产物）。

write=False 的 run_day 是纯计算（不落 scores/orders/alerts、不发单），
快照单独落盘——这是 p29 教训的合规版：不动日更账，只产出独立凭据文件。
"""
from __future__ import annotations

import json
import shutil
import sys
from pathlib import Path

QUANT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(QUANT))

AS_OF = "2026-12-03"            # 与现有最新快照 limits_20261203.json 同日
DAILY = QUANT / "data" / "etf_daily_full_archive.parquet"

# 旧快照备份
out_dir = QUANT / "d" / "out"
old = out_dir / f"limits_{AS_OF.replace('-', '')}.json"
bak = QUANT / "_bak" / "limits_20261203_before_hr117.json"
if old.exists() and not bak.exists():
    shutil.copyfile(old, bak)
    print("旧快照备份 ->", bak.name)

from d.gate import run_day
from d.gate import plan_snapshot as psnap

res = run_day(AS_OF, write=False, daily_path=str(DAILY))
snap = res["limits_snapshot"]
# 瞬时锁规避：写 .new 再原子替换（重试 3 次，每次间隔 2 秒）
import os, time
target = out_dir / ("limits_" + snap["as_of"].replace("-", "") + ".json")
tmp = out_dir / (target.name + ".new")
tmp.write_text(json.dumps(snap, ensure_ascii=False, indent=2, default=str),
               encoding="utf-8")
p = target
for _i in range(3):
    try:
        os.replace(tmp, target)
        break
    except PermissionError as e:
        if _i == 2:
            raise
        print(f"替换被锁（第 {_i+1} 次），2 秒后重试: {e}")
        time.sleep(2)
print("新快照 ->", p)

lad = snap["ladder_effect"]
print("ladder_effective =", lad.get("ladder_effective"))
for r in lad.get("rows", []):
    print(f"  {r['level']}: 意图 {r['intended_exposure']:.2%} 实际 {r['applied_exposure']:.2%} "
          f"单票 {r['symbol_cap']:.4f} 截断={r['truncated']}")
eff = snap["limits"]["effective"]
hard = snap["limits"]["hard"]
print("hard:", hard)
print("effective:", eff)
th = snap.get("throttle") or {}
print("档位:", th.get("level"), "敞口:", th.get("exposure"),
      "capped:", th.get("derived_capped_by_floor"),
      "raw:", th.get("derived_symbol_cap_raw"))

# 断言（HR-117 验收①：四档实际敞口=意图值；单票 N=4 不触硬顶）
ok = True
for r in lad.get("rows", []):
    if abs(r["applied_exposure"] - r["intended_exposure"]) > 1e-9:
        ok = False
        print(f"[FAIL] {r['level']} 敞口被截")
assert hard.get("max_symbol_pos") == 0.40, "单票硬顶未入快照"
assert hard.get("max_industry_pos") == 1.0, "全局门未回归满仓基准"
assert lad.get("ladder_effective") is True, "ladder_effective 未转 true"
assert ok, "四档敞口与意图不符"
print("[PASS] HR-117 验收①：ladder_effective=true，四档敞口=意图值，硬顶已入快照")
