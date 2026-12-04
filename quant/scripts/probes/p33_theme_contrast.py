# -*- coding: utf-8 -*-
"""P33 · 主题对比度检查必须每轮真跑，而不是「有人记得就验一下」。

为什么有这条
------------
`scripts/check_theme_contrast.py` 是 HR-67 的验收工具，但它此前**不在探针体系里**：
只有人想起来才跑一次。结果是 2026-12-02 截图验收通过之后，12-03 新增的
「质量闸门」卡在浅色主题下变成黑底黑字（1.06:1 / 1.35:1），整整一天无人发现
——工具是好的，但没人跑它（元规则 47：模块存在 ≠ 已接线）。

判据（三条，全绿才 GREEN）
--------------------------
  1. `check_theme_contrast.py --all` exit=0（五套主题全部达标）；
  2. `check_theme_contrast.py --selftest` exit=0（控制组 9 条全过，
     含「浅色主题漏定义 --head」「--head 设成深色必须红」两个真实事故形态）；
  3. 输出里不达标数必须为 0 —— 不只信 exit，避免脚本自己把 exit 改错。

BLOCKED：脚本或 tokens.css 不存在 → 判不出来，不许当绿。
"""
from __future__ import annotations

import json
import re
import subprocess
import sys
from pathlib import Path

QUANT = Path(__file__).resolve().parents[2]
CHK = QUANT / "scripts" / "check_theme_contrast.py"
TOKENS = QUANT / "ui" / "static" / "tokens.css"
REPRO = "python scripts/probes/p33_theme_contrast.py"


def emit(verdict: str, fact: str, extra: dict | None = None) -> None:
    d = {
        "probe": "p33_theme_contrast",
        "verdict": verdict,
        "title": "五套主题对比度（含组件背景与链接色）每轮真跑",
        "fact": fact,
        "expect": "--all exit=0 且不达标 0；--selftest exit=0",
        "actual": fact,
        "source": str(CHK),
        "repro": REPRO,
        "impact": ("主题在浅色下不可读时，老板看到的是黑底黑字；"
                   "旧版检查器只看文字对，会把这种情况报成 exit=0"),
    }
    if extra:
        d.update(extra)
    print(json.dumps(d, ensure_ascii=False))


def run(args: list[str], timeout: int = 120):
    cp = subprocess.run([sys.executable, str(CHK)] + args, cwd=str(QUANT),
                        capture_output=True, text=True, encoding="utf-8",
                        errors="replace", timeout=timeout)
    return cp.returncode, (cp.stdout or "") + (cp.stderr or "")


def main() -> int:
    if not CHK.is_file():
        emit("BLOCKED", f"找不到 {CHK}，判不出来（不当绿）")
        return 2
    if not TOKENS.is_file():
        emit("BLOCKED", f"找不到 {TOKENS}，判不出来（不当绿）")
        return 2

    try:
        rc_all, out_all = run(["--all"])
        rc_st, out_st = run(["--selftest"])
    except subprocess.TimeoutExpired:
        emit("RED", "检查脚本超时（>120s），无法确认主题对比度")
        return 1

    m = re.search(r"不达标\s*(\d+)", out_all)
    n_bad = int(m.group(1)) if m else None
    m2 = re.search(r"比对数\s*(\d+)", out_all)
    n_pairs = int(m2.group(1)) if m2 else None
    m3 = re.search(r"合计\s*PASS\s*(\d+)\s*/\s*FAIL\s*(\d+)", out_st)
    st_pass = int(m3.group(1)) if m3 else None
    st_fail = int(m3.group(2)) if m3 else None

    problems = []
    if rc_all != 0:
        problems.append(f"--all exit={rc_all}（应 0）")
    if n_bad is None:
        problems.append("--all 输出里解析不到「不达标 N」→ 不许当已验")
    elif n_bad != 0:
        problems.append(f"不达标 {n_bad} 项")
    if n_pairs is not None and n_pairs < 60:
        problems.append(f"比对数只有 {n_pairs}（应 ≥60，少了说明判据被裁）")
    if rc_st != 0:
        problems.append(f"--selftest exit={rc_st}（应 0）")
    if st_fail not in (0, None):
        problems.append(f"控制组 FAIL {st_fail} 条")

    if problems:
        emit("RED", "；".join(problems), {"all_exit": rc_all, "selftest_exit": rc_st})
        return 1

    emit("GREEN", f"5 套主题 / {n_pairs} 对比对 / 不达标 0；控制组 {st_pass} 条全过",
         {"all_exit": rc_all, "selftest_exit": rc_st})
    return 0


if __name__ == "__main__":
    sys.exit(main())
