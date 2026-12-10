# -*- coding: utf-8 -*-
"""P42 · 看板「生成段」不许被下一次生成抹掉（内部编号 新增）。

为什么有这条
------------
内部编号 往三个页面里注入了「生成段」——help 的 8 张 SVG、params 的 0 基础表与跳转条、
overview 的术语速查。它们的共同风险是：**有人手改页面 / 重生成页面时，段被静默抹掉**，
而页面看上去仍然「正常」（只是少了一块，不报错）。这类丢失不会让任何命令变红，
所以必须有一台机器每轮点名。

判据（四个检查器逐一跑，全 exit=0 才算过）
------------------------------------------
  A help SVG：`scripts/check_help_svg.py`（8 张、箭头落边界、对比度、无溢出、统一画风）
  B params 0 基础表：`scripts/gen_param_plain.py --check`（sha 与真源一致、69 条、注入在位）
  C params 跳转条：`scripts/gen_params_nav.py --check`（6 锚点存在且唯一）
  D overview 术语速查：`scripts/gen_overview_glossary.py --check`（11 词、位于首屏）

RED 的 impact：生成段被抹掉后页面不会报错，但老板/审计看到的是「少了一块」的旧页面，
等于本轮交付被静默回退——比直接失败更难发现。
"""
from __future__ import annotations

import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _common import GREEN, QUANT, RED, emit  # noqa: E402

REPRO = "python scripts/probes/p42_ui_generated_blocks.py"
CHECKS = [
    ("A help SVG", ["scripts/check_help_svg.py"]),
    ("B params 0基础表", ["scripts/gen_param_plain.py", "--check"]),
    ("C params 跳转条", ["scripts/gen_params_nav.py", "--check"]),
    ("D overview 术语", ["scripts/gen_overview_glossary.py", "--check"]),
]


def main() -> int:
    problems, oks = [], []
    for name, argv in CHECKS:
        cp = subprocess.run([sys.executable] + argv, cwd=QUANT,
                            capture_output=True, text=True, encoding="utf-8", timeout=180)
        tail = (cp.stdout or "").strip().splitlines()[-2:]
        if cp.returncode != 0:
            problems.append(f"{name} exit={cp.returncode}: {' | '.join(tail)[:200]}")
        else:
            oks.append(name)

    if problems:
        emit("P42", RED, "看板生成段未被静默抹掉",
             fact="; ".join(problems)[:600],
             expect="四个检查器全 exit=0", actual=f"{len(oks)}/4 通过", source=str(QUANT),
             repro=REPRO,
             impact="生成段丢失不会报错，但等于本轮交付被静默回退")
        return 1

    emit("P42", GREEN, "看板生成段未被静默抹掉",
         fact=f"4/4 检查器 exit=0：{oks}（help 8 张 SVG / params 0基础表+跳转条 / overview 11 词）",
         expect="四个检查器全 exit=0", actual="4/4 通过", source=str(QUANT), repro=REPRO,
         impact="UI 生成段丢失会在当轮被点名，不会拖到下一轮才发现")
    return 0


if __name__ == "__main__":
    sys.exit(main())
