# -*- coding: utf-8 -*-
"""P44 · 美术补丁注入完整性（内部编号 新增）。

为什么要有：美术补丁是**外挂层**（nj_ui_patch.css + 两行标记），最容易被
「重建页面 / 拉代码 / 手改 HTML」静默冲掉，而页面照样能打开 —— 坏掉的只是眼睛能看见
的那一层，没有任何入口会报错。本探针把「注入还在、剥离仍可逆、语义色没被对调」变成每轮必查。

判据（全绿才 GREEN）：
  1. `ui/static/nj_ui_patch.css` 存在且 > 20KB（小于 = 被截断/换成了占位）
  2. NOISE15/NOISE12 占位符残留 = 0（漏替换 → 噪点材质静默失效）
  3. `--sem-up:#FF5C7A` / `--sem-down:#35E08A` 原样存在（红涨绿跌不许对调）
  4. 10 个页面都带 `nj_ui_patch.css` 与 `nj_steps.js` 标记
  5. `build_ui_patch_r83.py --peel-check` exit=0（可剥离，不是不可逆写入）
BLOCKED：补丁或备份目录不存在（判不出来，不许当绿）。
"""
from __future__ import annotations

import subprocess
import sys
from pathlib import Path

QUANT = Path(__file__).resolve().parents[2]
CSS = QUANT / "ui" / "static" / "nj_ui_patch.css"
BAK = QUANT / "_bak_r83"
PAGES = QUANT / "ui" / "static" / "pages"
KEYS = ["overview", "mining", "convert", "pitch", "trace",
        "review", "admin", "risk", "params", "help"]
REPRO = "python scripts/probes/p44_art_injection.py"


def emit(verdict: str, fact: str, expect: str, actual: str, extra: dict | None = None) -> None:
    import json
    d = {"probe": "P44", "verdict": verdict,
         "title": "美术补丁注入完整性（外挂层不许静默丢失）",
         "fact": fact, "expect": expect, "actual": actual,
         "source": "ui/static/nj_ui_patch.css + ui/static/pages/*.html + quant/_bak_r83/",
         "repro": REPRO, "impact": "补丁丢失 = 十屏回到原版外观，且不会有任何报错"}
    if extra:
        d.update(extra)
    print(json.dumps(d, ensure_ascii=False))


def main() -> int:
    if not CSS.is_file():
        emit("BLOCKED", f"缺 {CSS}", "补丁文件存在", "不存在")
        return 2
    css = CSS.read_text(encoding="utf-8", errors="replace")
    size = len(CSS.read_bytes())
    residue = css.count("NOISE15") + css.count("NOISE12")
    sem = ("--sem-up:#FF5C7A" in css) and ("--sem-down:#35E08A" in css)
    missing = []
    for k in KEYS:
        p = PAGES / f"{k}.html"
        t = p.read_text(encoding="utf-8", errors="replace") if p.exists() else ""
        for mark in ("nj_ui_patch.css", "nj_steps.js"):
            if mark not in t:
                missing.append(f"{k}:{mark}")
    peel = subprocess.run([sys.executable, "scripts/build_ui_patch_r83.py", "--peel-check"],
                          cwd=str(QUANT), capture_output=True, text=True,
                          encoding="utf-8", errors="replace")
    facts = (f"css={size}B 占位符残留={residue} 语义色={sem} 缺标记页={len(missing)} "
             f"peel_exit={peel.returncode}")
    ok = size > 20000 and residue == 0 and sem and not missing and peel.returncode == 0
    if ok:
        emit("GREEN", facts, "大小>20KB / 残留0 / 语义色原值 / 10 页标记齐 / peel exit=0",
             "全部满足")
        return 0
    reason = []
    if size <= 20000:
        reason.append(f"css 仅 {size}B")
    if residue:
        reason.append(f"占位符残留 {residue}")
    if not sem:
        reason.append("语义色丢失或对调")
    if missing:
        reason.append(f"缺标记 {missing[:5]}")
    if peel.returncode != 0:
        reason.append("剥离校验失败")
    emit("RED", facts, "五项全绿", "；".join(reason))
    return 1


if __name__ == "__main__":
    sys.exit(main())
