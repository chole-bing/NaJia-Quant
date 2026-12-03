# -*- coding: utf-8 -*-
"""契约留痕双轨断言（UNFREEZE-R15-05 第 2 轨收尾，r36 dev-A）。

可复跑命令：
    .venv/Scripts/python.exe accept/_baseline_assert.py

双轨：
  1. accept/_check_baseline.sha256（单 sha，历史格式）必须等于当前 accept/check.py 的 sha256；
  2. accept/_accept_manifest.sha256（逐文件清单）每一行 `<sha256>  accept/<name>`
     必须与盘上文件实际 sha256 一致，缺文件也算 FAIL。

基线不匹配即 exit=1；全对 exit=0。
"""
import hashlib
import sys
from pathlib import Path

ACC = Path(__file__).resolve().parent
bad = []

# 轨 1：check.py 独立基线
base_file = ACC / "_check_baseline.sha256"
expect = base_file.read_text(encoding="utf-8").strip()
actual = hashlib.sha256((ACC / "check.py").read_bytes()).hexdigest()
if expect != actual:
    bad.append(f"_check_baseline.sha256={expect} ≠ check.py 实际 {actual}")
else:
    print(f"OK   | _check_baseline.sha256 == sha256(check.py) = {actual[:16]}…")

# 轨 2：逐文件清单
manifest = ACC / "_accept_manifest.sha256"
n = 0
for line in manifest.read_text(encoding="utf-8").splitlines():
    line = line.strip()
    if not line or line.startswith("#"):
        continue
    sha, _, rel = line.partition("  ")
    p = ACC.parent / rel.strip()
    if not p.exists():
        bad.append(f"{rel} 缺文件")
        continue
    got = hashlib.sha256(p.read_bytes()).hexdigest()
    if got != sha.strip():
        bad.append(f"{rel} sha256={got} ≠ 清单 {sha.strip()}")
    else:
        n += 1
print(f"OK   | {n} 个清单文件 sha256 全部一致（accept/_accept_manifest.sha256）")

if bad:
    for b in bad:
        print(f"FAIL | {b}")
    print(f"结论：契约基线不匹配，{len(bad)} 条漂移 → exit 1")
    sys.exit(1)
print("结论：契约基线一致 → exit 0")
sys.exit(0)
