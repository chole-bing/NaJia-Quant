# -*- coding: utf-8 -*-
"""DR13-01 · 迁移验证：run.kh 实例换一个"新机器根"后仍能读到。

2026-12-03 更新：包结构已从「c/packages/<pkg>/run.kh」改为「c/packages/<pkg>」
（package.json + strategy.py）+ 参数组合实例目录「c/out/sweep_r3*_runs/<pkg>_<参数>/」
（run.kh + strategy.py 同目录、strategy_file 为相对路径）。旧版硬编码
P20261117-C-0001~0003 早已不存在（FileNotFoundError，整支崩），本版改为
从 sweep 实例目录动态挑 3 份 run.kh（跨包优先；现存仅 2 个包，如实标注）。

做法（逐实例独立）：
 1. 造互不相同的假 kh 安装根 E:\\_NAJIA_TMP\\migrate\\<name>\\khQuant
    （各含 kh.exe 占位 + data/），模拟"换了一台机器"；
 2. 把该实例目录**整目录复制**到该根下（模拟随人搬走）；
 3. 设 KH_HOME=该根，重新 import d.kh_paths（清掉模块缓存），调 materialize_run_kh；
 4. 断言：strategy_file 解析到新位置且文件存在；userdata_path == 该根的 data；
    起始/结束日期等业务字段与**源 run.kh 逐字一致**（比硬编码日期更强的不变量）。
 5. 负向断言：KH_HOME 指到不存在的根时，必须抛 KhHomeNotFound（不静默兜底）。
"""
from __future__ import annotations

import importlib
import json
import os
import re
import shutil
import sys
from pathlib import Path

Q = Path(r"E:\Deepseek Harness Project\纳佳量化工作台\quant")
TMP = Path(r"E:\_NAJIA_TMP\migrate")
sys.path.insert(0, str(Q))

RUNS_DIRS = [Q / "c" / "out" / "sweep_r34b_runs", Q / "c" / "out" / "sweep_r34_runs"]
PKG_RE = re.compile(r"^(P\d{8}-C-\d{4})")
results = []
combos: list[Path] = []
seen_pkgs: list[str] = []

# 跨包优先挑 3 份实例；不够 3 个包时用同包其他组合补足（如实打印覆盖数）
for runs in RUNS_DIRS:
    if not runs.is_dir():
        continue
    for d in sorted(runs.iterdir()):
        if len(combos) >= 3:
            break
        if not (d.is_dir() and (d / "run.kh").is_file() and (d / "strategy.py").is_file()):
            continue
        m = PKG_RE.match(d.name)
        pkg = m.group(1) if m else d.name
        if pkg not in seen_pkgs:
            combos.append(d)
            seen_pkgs.append(pkg)
    if len(combos) >= 3:
        break
for runs in RUNS_DIRS:                      # 同包补足
    if not runs.is_dir():
        continue
    for d in sorted(runs.iterdir()):
        if len(combos) >= 3:
            break
        if d.is_dir() and (d / "run.kh").is_file() and (d / "strategy.py").is_file() and d not in combos:
            combos.append(d)
    if len(combos) >= 3:
        break

if len(combos) < 3:
    print(f"[BLOCKED] 现存 run.kh 实例只有 {len(combos)} 份，不足 3 份不下结论")
    raise SystemExit(1)

print(f"覆盖 {len(seen_pkgs)} 个包：{', '.join(seen_pkgs)}（现存仅 {len(seen_pkgs)} 个包有 run.kh 实例，如实标注）")


def fresh_kh_paths(home: Path):
    os.environ["KH_HOME"] = str(home)
    for m in [k for k in list(sys.modules) if k == "d.kh_paths" or k.startswith("d.kh_paths.")]:
        del sys.modules[m]
    return importlib.import_module("d.kh_paths")


ok_all = True
for i, combo in enumerate(combos, 1):
    name = combo.name
    root = TMP / name / "khQuant"
    if root.exists():
        shutil.rmtree(root)
    (root / "data").mkdir(parents=True)
    (root / "kh.exe").write_bytes(b"stub")          # 只做探测占位，不执行
    dst_pkg = TMP / name / "moved" / name
    if dst_pkg.parent.exists():
        shutil.rmtree(dst_pkg.parent)
    shutil.copytree(combo, dst_pkg)
    src_cfg = json.loads((combo / "run.kh").read_text(encoding="utf-8"))

    kh = fresh_kh_paths(root)
    out_dir = TMP / name / "resolved"
    try:
        resolved = kh.materialize_run_kh(dst_pkg / "run.kh", out_dir=out_dir)
        cfg = json.loads(Path(resolved).read_text(encoding="utf-8"))
        strat = Path(cfg["strategy_file"])
        c1 = strat.is_file() and strat.parent == dst_pkg.resolve()
        c2 = Path(cfg["system"]["userdata_path"]) == Path(kh.KH_DATA_ROOT).resolve()
        c3 = (cfg["backtest"]["start_time"] == src_cfg["backtest"]["start_time"]
              and cfg["backtest"]["end_time"] == src_cfg["backtest"]["end_time"])
        ok = c1 and c2 and c3
        print(f"[{'PASS' if ok else 'FAIL'}] 实例 {i}/3 {name}")
        print(f"       新机器根 KH_HOME = {root}")
        print(f"       run.kh(strategy_file={src_cfg['strategy_file']!r}) -> {strat}")
        print(f"       userdata_path -> {cfg['system']['userdata_path']}  区间 {cfg['backtest']['start_time']}~{cfg['backtest']['end_time']}（与源逐字一致={c3}）")
        results.append(ok)
    except Exception as exc:                          # noqa: BLE001
        print(f"[FAIL] 实例 {i}/3 {name}: {type(exc).__name__}: {exc}")
        results.append(False)

# 负向：探不到根必须抛，不许静默兜底
kh = fresh_kh_paths(TMP / "_ghost" / "khQuant")
try:
    kh.materialize_run_kh(combos[0] / "run.kh", out_dir=TMP / "_neg")
    print("[FAIL] 负向：探不到 kh 根却成功返回（静默兜底）")
    results.append(False)
except kh.KhHomeNotFound as exc:
    print(f"[PASS] 负向：探不到 kh 根 → KhHomeNotFound（{str(exc)[:60]}…）")
    results.append(True)

n = sum(1 for r in results if r)
print(f"\nRESULT: {n}/{len(results)} （3 个 run.kh 实例 + 1 个负向）")
print("MIGRATION 3/3 PASS" if all(results[:3]) else "MIGRATION NOT 3/3")
raise SystemExit(0 if all(results) else 1)
