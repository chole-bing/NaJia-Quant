# -*- coding: utf-8 -*-
"""_stage_hr117_asof_fix.py · snapshot2 驱动的 AS_OF 改为 2026-12-04（上一交易日）。"""
from pathlib import Path

p = Path(__file__).resolve().parents[1] / "scripts" / "_stage_hr117_snapshot2_1206.py"
src = p.read_text(encoding="utf-8-sig")
old = 'AS_OF = "2026-12-06"'
new = 'AS_OF = "2026-12-04"'
assert src.count(old) == 1, f"锚点失配 count={src.count(old)}"
p.write_text(src.replace(old, new), encoding="utf-8")
print("[OK] AS_OF -> 2026-12-04")
