# -*- coding: utf-8 -*-
"""P34 · 派生件必须与真源一致（kh_plan 指纹 / limits 阶梯），每轮真跑。

为什么有这条（内部编号 NEW-SCRIPTS-UNWIRED）
--------------------------------------
第 内部轮次我写了两个校验脚本，然后在 issue 里自己承认：
`scripts/backfill_kh_plan_sha.py` 与 `scripts/check_ladder_limits.py` **只有人工在跑**，
既不在探针里也不在验收组里 —— 按元规则 47「模块存在 ≠ 已接线」，
这等于「把判据写好了但没人会再跑它」。本轮把这两条接上（探针 P34）。

两条判据（全过才 GREEN）
------------------------
1. kh_plan 真源指纹：24 份包的 `source_sha256` 必须齐全且与真源逐字节一致；
   漂移 = 有人改了参数源却没重建包 = 出包的 kh 参数与真源不符。
2. limits 阶梯自洽：档位单调不增、相邻差 ≤0.25、limits JSON 内部一致。

只认「不达标 0 / 24 份全一致 / [PASS]」这类可核对的字符串，不只看 exit ——
脚本把自己的 exit 改错是历史上真实发生过的事（内部编号 的 render_last_report 就是）。
"""
from __future__ import annotations

import json
import re
import subprocess
import sys
from pathlib import Path

QUANT = Path(__file__).resolve().parents[2]
KH = QUANT / "scripts" / "backfill_kh_plan_sha.py"
LAD = QUANT / "scripts" / "check_ladder_limits.py"
REPRO = "python scripts/probes/p34_derived_truth.py"


def emit(verdict: str, fact: str, extra: dict | None = None) -> None:
    d = {
        "probe": "p34_derived_truth",
        "verdict": verdict,
        "title": "派生件与真源一致（kh_plan 指纹 / limits 阶梯）",
        "fact": fact,
        "expect": "kh_plan 24/24 指纹一致；limits 阶梯单调且自洽",
        "actual": fact,
        "source": str(KH),
        "repro": REPRO,
        "impact": ("参数源改了但包没重建时，出包的 kh 参数与真源不符；"
                   "限额阶梯不自洽时敞口会跳变。两者都不会自己报错"),
    }
    if extra:
        d.update(extra)
    print(json.dumps(d, ensure_ascii=False))


def run(path: Path, timeout: int = 180):
    cp = subprocess.run([sys.executable, str(path)], cwd=str(QUANT),
                        capture_output=True, text=True, encoding="utf-8",
                        errors="replace", timeout=timeout)
    return cp.returncode, (cp.stdout or "") + (cp.stderr or "")


def main() -> int:
    for p in (KH, LAD):
        if not p.is_file():
            emit("BLOCKED", f"找不到 {p.name}，判不出来（不当绿）")
            return 2

    problems = []
    try:
        rc1, out1 = run(KH)
    except subprocess.TimeoutExpired:
        emit("RED", "kh_plan 指纹校验超时（>180s）")
        return 1
    m = re.search(r"一致\s*(\d+)\s*/\s*(\d+)", out1)
    m2 = re.search(r"漂移\s*(\d+)", out1)
    m3 = re.search(r"缺指纹\s*(\d+)", out1)
    if rc1 != 0:
        problems.append(f"kh_plan 校验 exit={rc1}（应 0）")
    if not m:
        problems.append("kh_plan 输出里解析不到「一致 N/N」→ 不许当已验")
    elif m.group(1) != m.group(2):
        problems.append(f"kh_plan 指纹只一致 {m.group(1)}/{m.group(2)}")
    if m2 is not None and int(m2.group(1)) != 0:
        problems.append(f"kh_plan 漂移 {m2.group(1)} 份")
    if m3 is not None and int(m3.group(1)) != 0:
        problems.append(f"kh_plan 缺指纹 {m3.group(1)} 份")

    try:
        rc2, out2 = run(LAD)
    except subprocess.TimeoutExpired:
        emit("RED", "limits 阶梯校验超时（>180s）")
        return 1
    if rc2 != 0:
        problems.append(f"limits 阶梯校验 exit={rc2}（应 0）")
    if "[PASS]" not in out2:
        problems.append("limits 输出里没有 [PASS] 结论行 → 不许当已验")

    if problems:
        emit("RED", "；".join(problems), {"kh_exit": rc1, "ladder_exit": rc2})
        return 1

    emit("GREEN",
         f"kh_plan 指纹一致 {m.group(1)}/{m.group(2)}（漂移 0 / 缺 0）；limits 阶梯自洽",
         {"kh_exit": rc1, "ladder_exit": rc2})
    return 0


if __name__ == "__main__":
    sys.exit(main())
