"""R28-01 执行脚本：把 C 包 gates 收敛到契约要求的 8 键（G1–G8，G2=RETIRED）。

依据：09-契约-统一Schema §155/§175 + P-Z B1（gates 键数合计 8，G2 必须 status=RETIRED、
passed=null）。当前写入侧写的是 Q1..Q8,Q11,Q12 共 10 键，故 B1 FAIL。

本脚本只改**数据产物**（package.json），不改任何判定逻辑：
  · Q1..Q8 → G1..G8，值原样搬过去（不新造任何通过/失败结论）
  · G2 写成 RETIRED 记录（passed/value/threshold 全 null），附契约依据
  · Q11/Q12 不删，移到顶层 gate_extra —— 数据保留，只是不占 gates 的 8 个名额
改前整目录备份到 c/packages/_bak_g10/。

用法：
  .venv/Scripts/python.exe scripts/pkg_gates_8keys.py            # 干跑，只报差异
  .venv/Scripts/python.exe scripts/pkg_gates_8keys.py --apply    # 真写
"""
from __future__ import annotations

import argparse
import json
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PKGS = ROOT / "c" / "packages"
BAK = PKGS / "_bak_g10"
G2_NOTE = "G2 于 2026-11-16 裁撤（P-A §G2）：与 G4 判同一条 RankIC 序列的 t，G4⊇G2、独家拦下 0 条"


def conv(pj: dict) -> tuple[dict, list[str]]:
    gates = pj.get("gates") or {}
    notes: list[str] = []
    new: dict = {}
    for i in range(1, 9):
        if i == 2:
            new["G2"] = {"gate_id": "G2", "status": "RETIRED", "passed": None,
                         "value": None, "threshold": None, "note": G2_NOTE}
            continue
        src = gates.get(f"Q{i}", gates.get(f"G{i}"))
        if isinstance(src, dict):
            new[f"G{i}"] = {**src, "gate_id": f"G{i}"}
        else:
            new[f"G{i}"] = {"gate_id": f"G{i}", "status": "ACTIVE", "passed": src,
                            "value": None, "threshold": None,
                            "note": f"由旧键 Q{i} 迁移（R28-01 A_8keys_rebuild），值未改"}
        if f"Q{i}" in gates:
            notes.append(f"Q{i}→G{i}")
    extra = dict(pj.get("gate_extra") or {})
    for k in ("Q11", "Q12"):
        if k in gates:
            extra[k] = gates[k]
            notes.append(f"{k}→gate_extra")
    pj["gates"] = new
    if extra:
        pj["gate_extra"] = extra
    return pj, notes


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--apply", action="store_true")
    a = ap.parse_args()
    files = sorted(PKGS.glob("*/package.json"))
    changed = 0
    for f in files:
        if f.parent.parent.name == "_bak_g10":
            continue
        pj = json.loads(f.read_text(encoding="utf-8-sig"))
        if len(pj.get("gates") or {}) == 8 and (pj["gates"].get("G2") or {}).get("status") == "RETIRED":
            continue
        pj, notes = conv(pj)
        changed += 1
        print(f"{f.parent.name}: {len(notes)} 项迁移 -> gates={list(pj['gates'])} "
              f"G2={pj['gates']['G2']['status']}")
        if a.apply:
            dst = BAK / f.parent.name
            if not dst.exists():
                shutil.copytree(f.parent, dst)
            f.write_text(json.dumps(pj, ensure_ascii=False, indent=2) + "\n",
                         encoding="utf-8")
    print(f"待改 {changed} 个包；{'已写入' if a.apply else '干跑未写'}；备份目录 {BAK}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
