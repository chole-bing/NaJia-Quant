# -*- coding: utf-8 -*-
"""DR13-01=A · 3/3 迁移验证：三个 C 包各自换一个"新机器根"后仍能读到。

做法（逐包独立）：
 1. 造 3 个互不相同的假 kh 安装根 E:\\_NAJIA_TMP\\migrate\\<pkg>\\khQuant
    （各含 kh.exe 占位 + data/），模拟"换了一台机器"；
 2. 把包**整目录复制**到该根下的不同路径（模拟包随人搬走）；
 3. 设 KH_HOME=该根，重新 import d.kh_paths（清掉模块缓存），调 materialize_run_kh；
 4. 断言：strategy_file 解析到新位置的 strategy.py 且文件存在；userdata_path == 该根的 data；
    起始日期等业务字段原样；并把解析后的配置打印出来。
 5. 负向断言：KH_HOME 指到不存在的根时，必须抛 KhHomeNotFound（不静默兜底）。
"""
from __future__ import annotations

import importlib
import json
import os
import shutil
import sys
from pathlib import Path

Q = Path(r"E:\Deepseek Harness Project\纳佳量化工作台\quant")
TMP = Path(r"E:\_NAJIA_TMP\migrate")
sys.path.insert(0, str(Q))

PKGS = ["P20261117-C-0001", "P20261117-C-0002", "P20261117-C-0003"]
results = []


def fresh_kh_paths(home: Path):
    os.environ["KH_HOME"] = str(home)
    for m in [k for k in list(sys.modules) if k == "d.kh_paths" or k.startswith("d.kh_paths.")]:
        del sys.modules[m]
    return importlib.import_module("d.kh_paths")


ok_all = True
for i, name in enumerate(PKGS, 1):
    root = TMP / name / "khQuant"
    if root.exists():
        shutil.rmtree(root)
    (root / "data").mkdir(parents=True)
    (root / "kh.exe").write_bytes(b"stub")          # 只做探测占位，不执行
    dst_pkg = TMP / name / "moved" / name
    if dst_pkg.parent.exists():
        shutil.rmtree(dst_pkg.parent)
    shutil.copytree(Q / "c" / "packages" / name, dst_pkg)

    kh = fresh_kh_paths(root)
    out_dir = TMP / name / "resolved"
    try:
        resolved = kh.materialize_run_kh(dst_pkg / "run.kh", out_dir=out_dir)
        cfg = json.loads(Path(resolved).read_text(encoding="utf-8"))
        strat = Path(cfg["strategy_file"])
        c1 = strat.is_file() and strat.parent == dst_pkg.resolve()
        c2 = Path(cfg["system"]["userdata_path"]) == Path(kh.KH_DATA_ROOT).resolve()
        c3 = cfg["backtest"]["start_time"] == "20200101" and cfg["backtest"]["end_time"] == "20231229"
        ok = c1 and c2 and c3
        print(f"[{'PASS' if ok else 'FAIL'}] 包 {i}/3 {name}")
        print(f"       新机器根 KH_HOME = {root}")
        print(f"       run.kh(strategy_file={json.loads((dst_pkg/'run.kh').read_text(encoding='utf-8'))['strategy_file']!r}) -> {strat}")
        print(f"       userdata_path -> {cfg['system']['userdata_path']}  区间 {cfg['backtest']['start_time']}~{cfg['backtest']['end_time']}")
        results.append(ok)
    except Exception as exc:                          # noqa: BLE001
        print(f"[FAIL] 包 {i}/3 {name}: {type(exc).__name__}: {exc}")
        results.append(False)

# 负向：探不到根必须抛，不许静默兜底
bad_root = TMP / "_no_such_root"
ghost = TMP / "_ghost" / "khQuant"
kh = fresh_kh_paths(ghost)
try:
    kh.materialize_run_kh(Q / "c" / "packages" / PKGS[0] / "run.kh", out_dir=TMP / "_neg")
    print("[FAIL] 负向：探不到 kh 根却成功返回（静默兜底）")
    results.append(False)
except kh.KhHomeNotFound as exc:
    print(f"[PASS] 负向：探不到 kh 根 → KhHomeNotFound（{str(exc)[:60]}…）")
    results.append(True)

n = sum(1 for r in results if r)
print(f"\nRESULT: {n}/{len(results)} （3 个包 + 1 个负向）")
print("MIGRATION 3/3 PASS" if all(results[:3]) else "MIGRATION NOT 3/3")
raise SystemExit(0 if all(results) else 1)
