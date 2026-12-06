# -*- coding: utf-8 -*-
"""_stage_hr117_limits_1206.py · M2 组合限额升级为三道门（HR-117 单票硬顶入列）。"""
from __future__ import annotations

import shutil
import sys
from pathlib import Path

QUANT = Path(__file__).resolve().parents[1]


def patch(path: Path, pairs: list[tuple[str, str]], label: str) -> None:
    src = path.read_text(encoding="utf-8-sig")
    for old, new in pairs:
        n = src.count(old)
        if n != 1:
            sys.exit(f"[ABORT] {label} 锚点失配 count={n}: {old[:70]!r}")
        src = src.replace(old, new)
    bak = QUANT / "_bak" / f"{path.stem}_{path.name.split('_')[0]}_{path.suffix}"
    bak = QUANT / "_bak" / f"{path.name}.bak_hr117_20261206"
    if not bak.exists():
        shutil.copyfile(path, bak)
        print("备份 ->", bak.name)
    path.write_text(src, encoding="utf-8")
    print("[OK]", label)


# 1. limits.py：LIMIT_KEYS 加单票硬顶；两道门文案 → 三道门
patch(QUANT / "d" / "gate" / "limits.py", [
    ('LIMIT_KEYS = ("chain.max_total_pos", "chain.max_industry_pos")',
     '# v2.8.31 / HR-117（老板 2026-12-04）：单票硬顶 40% 升级为 M2 第三道门，\n'
     '# 与总敞口门、禁杠杆门同源同审——缺一道都算配置残缺，直接抛错。\n'
     'LIMIT_KEYS = ("chain.max_total_pos", "chain.max_industry_pos", "chain.max_symbol_pos")'),
    ('    """从 accept/params.yaml 读两道组合限额。缺项/类型错 → 抛错，绝不回落到常量。"""',
     '    """从 accept/params.yaml 读三道组合限额（禁杠杆/总敞口/单票硬顶）。\n'
     '    缺项/类型错 → 抛错，绝不回落到常量。"""'),
    ('            raise LimitConfigError(f"{p} 缺少参数 {key}（M2 两道门必须从真源读数）")',
     '            raise LimitConfigError(f"{p} 缺少参数 {key}（M2 三道门必须从真源读数）")'),
], label="limits.py")

# 2. __init__.py：注释同步
patch(QUANT / "d" / "gate" / "__init__.py", [
    ('    limits = load_limits()          # M2：两道组合限额，唯一来源 accept/params.yaml',
     '    limits = load_limits()          # M2：三道组合限额（禁杠杆/总敞口/单票硬顶·HR-117），唯一来源 accept/params.yaml'),
], label="__init__.py")

# 3. test_exposure_trim.py：两个夹具补 max_symbol_pos（0.40 与派生值不冲突，断言不变）
patch(QUANT / "scripts" / "test_exposure_trim.py", [
    ('LIM = {"max_total_pos": 1.0, "max_industry_pos": 0.40}',
     'LIM = {"max_total_pos": 1.0, "max_industry_pos": 0.40, "max_symbol_pos": 0.40}'),
    ('LIM_OPEN = {"max_total_pos": 1.0, "max_industry_pos": 1.0}',
     'LIM_OPEN = {"max_total_pos": 1.0, "max_industry_pos": 1.0, "max_symbol_pos": 0.40}'),
], label="test_exposure_trim.py")

import py_compile
for f in ("d/gate/limits.py", "d/gate/__init__.py", "scripts/test_exposure_trim.py"):
    py_compile.compile(str(QUANT / f), doraise=True)
    print("[COMPILE OK]", f)
print("[DONE]")
