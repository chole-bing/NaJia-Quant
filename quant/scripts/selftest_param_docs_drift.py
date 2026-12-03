#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""HR-69 反例：改了真源却不重生成文档 → `gen_param_docs.py --check` 必须 exit=1 并点名。

为什么必须单独测
----------------
HR-69 的验收里「--check → exit=0」只证明「现在一致」，证明不了「以后不一致能被抓」。
一个恒 exit=0 的检查器和没有检查器是同一件事。所以这里造一次真实漂移：
在 `accept/params.yaml` 里把某条参数的 `value` 改掉（**只改值，不重生成**），
`--check` 必须 exit=1 且输出里出现该参数名；随后**按字节恢复**（sha256 校验），
再跑一次必须回 exit=0（证明红不是恒红）。

安全措施（这是高风险操作，必须有）
  · 全程按 **bytes** 读写，不经 text 模式：`utf-8-sig` 读进来会吃掉 BOM，
    回写时 BOM 就没了 —— 那会造出一次「文件没改内容但 sha 变了」的假漂移。
  · `finally` 里无条件把原始字节写回，并断言 sha256 与开始时一致；
    恢复失败打印 FAIL 并 exit 2，绝不悄悄留在半改状态。

用法：.venv/Scripts/python.exe scripts/selftest_param_docs_drift.py
"""
from __future__ import annotations

import hashlib
import re
import subprocess
import sys
from pathlib import Path

QUANT = Path(__file__).resolve().parents[1]
PY = QUANT / ".venv" / "Scripts" / "python.exe"
PARAMS = QUANT / "accept" / "params.yaml"
CHECK = QUANT / "scripts" / "gen_param_docs.py"
TARGET = "chain.t_low"          # 台账里必定存在、且在 param_docs.json 里被覆盖
FAKE = b"0.987654"


def _sha(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def _check() -> tuple[int, str]:
    r = subprocess.run([str(PY), str(CHECK), "--check"], cwd=str(QUANT),
                       capture_output=True, text=True)
    return r.returncode, r.stdout + r.stderr


def main() -> int:
    raw = PARAMS.read_bytes()
    before = _sha(raw)
    rc0, out0 = _check()
    print(f"基线：--check exit={rc0}（期望 0）；params.yaml sha256={before[:16]}…")
    if rc0 != 0:
        print("基线就不绿，反例无从判定 → 先修基线")
        return 1

    fails = []
    # 行尾必须是 `\r?\n`：本仓 params.yaml 是 CRLF，只写 `\n` 会一条都匹配不到
    # （r50 首跑实测：直接报「找不到 chain.t_low 的 value 行」）。
    pat = re.compile(rb"(- path: " + re.escape(TARGET.encode()) + rb"\r?\n(?:.*\r?\n)*?  value: )([^\r\n]+)")
    m = pat.search(raw)
    if not m:
        print(f"找不到 {TARGET} 的 value 行，反例无法构造")
        return 1
    drifted = raw[:m.start(2)] + FAKE + raw[m.end(2):]

    try:
        PARAMS.write_bytes(drifted)
        rc1, out1 = _check()
        named = TARGET in out1
        print(f"反例：把 {TARGET}.value 改成 {FAKE.decode()}，不重生成文档")
        print(f"      --check exit={rc1}（期望 1）；输出点名该参数={named}")
        for line in out1.strip().splitlines()[:4]:
            print("      " + line)
        if rc1 != 1:
            fails.append(f"反例未判红（exit={rc1}）——检查器对真源漂移不敏感")
        if not named:
            fails.append(f"反例输出未点名 {TARGET}——红条不可诊断")
    finally:
        PARAMS.write_bytes(raw)
        after = _sha(PARAMS.read_bytes())
        if after != before:
            print(f"\n[FAIL] 恢复失败：sha256 {after[:16]}… ≠ 原 {before[:16]}… → 必须人工修回")
            return 2
        print(f"\n【恢复】accept/params.yaml 已按字节还原，sha256={after[:16]}…（与原一致）")

    rc2, _ = _check()
    print(f"对照：恢复后 --check exit={rc2}（期望 0，证明红不是恒红）")
    if rc2 != 0:
        fails.append(f"恢复后仍不绿（exit={rc2}）——红可能是恒红，反例无效")

    print()
    if fails:
        print("RESULT=FAIL")
        for f in fails:
            print("  -", f)
        return 1
    print("RESULT=PASS：真源漂移能被 --check 抓住并点名，恢复后即回绿")
    return 0


if __name__ == "__main__":
    sys.exit(main())
