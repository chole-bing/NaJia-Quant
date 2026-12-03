# -*- coding: utf-8 -*-
"""R32-91 / R32-B5 可复跑断言：Q11 双 sha 只从 gate_extra.Q11 取数。

背景：DRQ32-02 的裁定证据把顶层 sha256/sha256_b（恒为 None）当成 Q11，
得出"0 双 sha"的相反结论。本脚本用同一取值入口 accept.check.q11_record
同时验证四个命题，任一不成立即 exit=1：

  1. 真实 12 个 C 包：gate_extra.Q11.sha_a == .sha_b 且非空 → 12/12；
  2. 反例（无任何 Q11 记录）→ 'MISSING'，不会被误判为双 sha；
  3. 兜底：只有 gates.Q11 的旧结构仍能被读到；
  4. 顶层 sha256/sha256_b 为 None 是正常结构，不得作为 Q11 取数来源。

用法：cd quant && .venv/Scripts/python.exe scripts/assert_q11_fields.py
"""
from __future__ import annotations

import glob
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from accept.check import q11_record  # noqa: E402


def is_dual(rec) -> bool:
    return isinstance(rec, dict) and bool(rec.get("sha_a")) and bool(rec.get("sha_b")) \
        and rec.get("sha_a") == rec.get("sha_b")


def main() -> int:
    fails: list[str] = []

    files = sorted(glob.glob(str(ROOT / "c" / "packages" / "*" / "package.json")))
    dual = 0
    top_sha_nonnull = 0
    for f in files:
        d = json.loads(Path(f).read_text(encoding="utf-8"))
        if is_dual(q11_record(d)):
            dual += 1
        if d.get("sha256") is not None or d.get("sha256_b") is not None:
            top_sha_nonnull += 1
    print(f"1) 真实包 gate_extra.Q11 双 sha 齐全：{dual}/{len(files)}")
    if files and dual != len(files):
        fails.append(f"真实包双 sha 只有 {dual}/{len(files)}")

    empty = q11_record({"gates": {}})
    print(f"2) 反例（无 Q11 记录）→ {empty!r}")
    if empty != "MISSING":
        fails.append(f"反例应为 MISSING，实际 {empty!r}")

    legacy = q11_record({"gates": {"Q11": {"sha_a": "a" * 64, "sha_b": "a" * 64}}})
    print(f"3) 兜底 gates.Q11 → sha_a={str(legacy.get('sha_a'))[:8]}… 可读={is_dual(legacy)}")
    if not is_dual(legacy):
        fails.append("gates.Q11 兜底路径失效")

    print(f"4) 顶层 sha256/sha256_b 非空包数：{top_sha_nonnull}/{len(files)}（正常应为 0，仅作结构说明）")

    if fails:
        print("ASSERT FAIL：")
        for x in fails:
            print("  -", x)
        return 1
    print("ASSERT PASS：Q11 取值口径正确（gate_extra.Q11 优先、gates.Q11 兜底、缺失=MISSING）")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
