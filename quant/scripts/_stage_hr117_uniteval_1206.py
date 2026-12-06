# -*- coding: utf-8 -*-
"""_stage_hr117_uniteval_1206.py · HR-117 单元级验收证据（新旧配置对照）。"""
import sys
from pathlib import Path

QUANT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(QUANT))

from d.gate.plan_snapshot import level_effect
from d.gate.exposure import effective_symbol_cap

th = {"enabled": True, "mode": "trim", "level": "L3"}

print("== 新配置（全局门 1.0 / 单票硬顶 0.40 / N=4）==")
lad = level_effect(th, base=1.0, hard_cap=1.0, holdings_n=4, sym_floor=0.40)
print("ladder_effective =", lad["ladder_effective"])
for r in lad["rows"]:
    print(f"  {r['level']}: 意图 {r['intended_exposure']:.0%} 实际 {r['applied_exposure']:.0%} "
          f"单票 {r['symbol_cap']:.4f} 截断={r['truncated']}")

print("== effective_symbol_cap 单票生效值（唯一逻辑源）==")
lim = {"max_symbol_pos": 0.40}
for lam, n, tag in [(1.0, 2, "N=2 满仓（老板点名场景）"), (1.0, 4, "N=4"),
                    (0.85, 4, "L3 实档"), (0.50, 4, "L1")]:
    eff, raw, capped = effective_symbol_cap(lim, 1.0, lam, n)
    print(f"  {tag}: λ={lam} 派生 {raw:.4f} → 生效 {eff:.4f} 截顶={capped}")

print("== 旧配置对照（证明病根已除）==")
lad_old = level_effect(th, base=1.0, hard_cap=0.40, holdings_n=4, sym_floor=0.50)
print("ladder_effective =", lad_old["ladder_effective"],
      "（四档全 40%，正是 HR-117 要修的病）")

assert lad["ladder_effective"] is True
assert lad_old["ladder_effective"] is False
eff2, raw2, cap2 = effective_symbol_cap(lim, 1.0, 1.0, 2)
assert abs(eff2 - 0.40) < 1e-12 and abs(raw2 - 0.50) < 1e-12 and cap2
print("[PASS] 单元级验收：新配置四档敞口=意图值；N=2 满仓 0.50→0.40；旧配置复现病根")
