#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""gen_param_docs.py（HR-69 原文名的兼容入口）与真源 gen_params_doc.py 必须完全等价。

判据（四条全过 exit=0）
  ① 两个入口 `--check` 的退出码相同
  ② 两个入口 `--check` 的 stdout 逐字节相同（不是「差不多」）
  ③ 兼容入口不含业务逻辑：不出现 yaml/json 读写、不出现 param_docs 路径拼接
  ④ 反例：真源被临时改名 → 兼容入口必须 exit=2 并报「真源生成器缺失」，不许静默 0

用法：.venv/Scripts/python.exe scripts/selftest_param_docs_alias.py
"""
from __future__ import annotations

import hashlib
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

QUANT = Path(__file__).resolve().parents[1]
PY = QUANT / ".venv" / "Scripts" / "python.exe"
REAL = QUANT / "scripts" / "gen_params_doc.py"
ALIAS = QUANT / "scripts" / "gen_param_docs.py"


def _run(script: Path, *args: str):
    r = subprocess.run([str(PY), str(script), *args], cwd=str(QUANT),
                       capture_output=True, text=True)
    return r.returncode, r.stdout, r.stderr


def main() -> int:
    fails = []
    rc_r, out_r, _ = _run(REAL, "--check")
    rc_a, out_a, _ = _run(ALIAS, "--check")

    print(f"① 退出码：真源 {rc_r} / 兼容入口 {rc_a} → {'OK' if rc_r == rc_a else 'MISMATCH'}")
    if rc_r != rc_a:
        fails.append(f"① 退出码不同（{rc_r} vs {rc_a}）")

    h_r = hashlib.sha256(out_r.encode()).hexdigest()[:16]
    h_a = hashlib.sha256(out_a.encode()).hexdigest()[:16]
    print(f"② stdout sha256：真源 {h_r} / 兼容入口 {h_a} → {'OK' if out_r == out_a else 'MISMATCH'}")
    if out_r != out_a:
        fails.append("② 两个入口 stdout 不一致（有人往兼容入口里塞了逻辑）")

    src = ALIAS.read_text(encoding="utf-8")
    # 去掉 docstring 再查：docstring 里解释了为什么不重复实现，会自然出现这些词
    body = src.split('"""', 2)[-1]
    bad = [w for w in ("yaml.safe_load", "json.dump", "json.load", "param_docs.json")
           if w in body]
    print(f"③ 兼容入口正文无业务逻辑：{'OK' if not bad else 'HIT ' + str(bad)}")
    if bad:
        fails.append(f"③ 兼容入口正文出现业务逻辑痕迹 {bad}")

    tmpd = Path(tempfile.mkdtemp(prefix="alias_selftest_"))
    try:
        scripts = tmpd / "scripts"
        scripts.mkdir(parents=True)
        shutil.copy(ALIAS, scripts / "gen_param_docs.py")
        rc, _, err = subprocess.run([str(PY), str(scripts / "gen_param_docs.py"), "--check"],
                                    cwd=str(tmpd), capture_output=True, text=True).returncode, "", ""
        r = subprocess.run([str(PY), str(scripts / "gen_param_docs.py"), "--check"],
                           cwd=str(tmpd), capture_output=True, text=True)
        print(f"④ 真源缺失时兼容入口 exit={r.returncode}（期望 2）；提示含「真源生成器缺失」="
              f"{'真源生成器缺失' in r.stderr or '真源生成器缺失' in r.stdout}")
        if r.returncode != 2:
            fails.append(f"④ 真源缺失时 exit={r.returncode}，应为 2")
        if "真源生成器缺失" not in (r.stderr + r.stdout):
            fails.append("④ 真源缺失时未给出明确提示")
    finally:
        shutil.rmtree(tmpd, ignore_errors=True)

    print()
    if fails:
        print("RESULT=FAIL")
        for f in fails:
            print("  -", f)
        return 1
    print("RESULT=PASS：兼容入口与真源逐字节等价，且不承载任何业务逻辑")
    return 0


if __name__ == "__main__":
    sys.exit(main())
