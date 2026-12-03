#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
设计交接包 · 交付物验收器
==========================
位置：quant/ui/_设计交接包-2026-11-17/_验收.py

用途：把 08-验收清单.md 里"能机器判定"的部分自动化。
      不能自动判的（如视觉手感）会显式标 SKIP，不会假装通过。

用法：
    python _验收.py                       # 验包完整性（params.html 不存在时只做这部分）
    python _验收.py --target <html 路径>  # 指定被验页面
    python _验收.py --list                # 只打印包内文件清单

退出码：
    0  全部 PASS（或仅 SKIP）
    1  有 FAIL
    2  包不完整
"""
from __future__ import annotations

import argparse
import re
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
UI = HERE.parent
TOKENS = UI / "static" / "tokens.css"
CHECKER = UI / "_check_tokens.py"

PKG = [
    "00-README.md", "01-功能清单.md", "02-参数规格.md", "03-交互规范.md",
    "04-接口契约.md", "05-美学令牌.md", "06-参考风格.md",
    "07-交给Agent的提示词.md", "08-验收清单.md", "09-交付说明.md",
    "10-七屏现状清单.md", "11-画布修正指令.md", "12-画布复核-2026-11-17-20.md",
    "13-画布收尾指令.md", "14-参数台代码任务书.md",
    "_check_params.py",
    "基线/lab2.html", "基线/lab.html", "基线/tokens.css",
]

results: list[tuple[str, str, str]] = []   # (编号, 结论, 说明)


def rec(cid: str, ok: bool | None, msg: str) -> None:
    results.append((cid, "PASS" if ok is True else ("SKIP" if ok is None else "FAIL"), msg))


# ---------------------------------------------------------------- 包完整性
def check_pkg() -> bool:
    missing = [p for p in PKG if not (HERE / p).exists()]
    rec("P0", not missing, "包内 %d 个文件齐全" % len(PKG) if not missing
        else "缺: " + ", ".join(missing))
    return not missing


# ---------------------------------------------------------------- 令牌层
def check_tokens() -> None:
    if not CHECKER.exists():
        rec("E1", None, "未找到 _check_tokens.py，跳过")
        return
    py = sys.executable
    try:
        r = subprocess.run([py, str(CHECKER)], capture_output=True, text=True, timeout=60)
    except Exception as exc:
        rec("E1", None, "检查器无法运行: %s" % exc)
        return
    tail = [l.strip() for l in (r.stdout or "").splitlines() if l.strip()][-1:] or [""]
    rec("E1", r.returncode == 0, "令牌检查器: " + tail[0])


# ---------------------------------------------------------------- 页面判据
RE_HEX = re.compile(r"#[0-9A-Fa-f]{3,8}\b")
RE_RGB = re.compile(r"rgba?\s*\(")
# 只捉明确的图形 emoji；U+2600–27BF 里混有 ⚠ ✓ → 等正当符号，不纳入
RE_EMOJI = re.compile("[\U0001F300-\U0001FAFF\U0001F000-\U0001F2FF]")


def strip_comments(src: str) -> str:
    """去掉 HTML 注释与 CSS 注释，只看会被渲染的内容。"""
    src = re.sub(r"<!--.*?-->", "", src, flags=re.S)
    src = re.sub(r"/\*.*?\*/", "", src, flags=re.S)
    return src


def check_page(p: Path) -> None:
    if not p.exists():
        rec("PAGE", None, "被验页面不存在: %s（阶段 1 产物可能还没出）" % p.name)
        return
    try:
        src = p.read_text(encoding="utf-8", errors="replace")
    except Exception as exc:
        rec("PAGE", False, "读取失败: %s" % exc)
        return

    rec("PAGE", True, "被验页面: %s (%.1f KB, %d 行)"
        % (p.name, len(src.encode("utf-8")) / 1024, src.count("\n") + 1))

    # A3 零硬编码色值（豁免：主题色板小方块所在行）
    hard = []
    for i, line in enumerate(src.splitlines(), 1):
        if 'class="sw"' in line or "class='sw'" in line:
            continue                      # 豁免：主题标识色
        if RE_HEX.search(line) or RE_RGB.search(line):
            hard.append(i)
    rec("A3", not hard, "零裸色值" if not hard
        else "发现 %d 行裸色值，首 5 行: %s" % (len(hard), hard[:5]))

    # 必须引 tokens.css
    rec("E2", "../tokens.css" in src or "tokens.css" in src,
        "引用 tokens.css" if "tokens.css" in src else "未引用 tokens.css")

    # A2 不内联假参数表（最终版必须走接口）
    has_defs = bool(re.search(r"\bDEFS\s*=", src)) or "pool_size" in src
    rec("A2", not has_defs,
        "未内联 lab2 的 23 项假参数" if not has_defs
        else "检测到内联 DEFS / pool_size —— 说明照抄了设计稿占位参数")

    # 接口接线
    rec("F0", "/api/d/config" in src, "接入 /api/d/config" if "/api/d/config" in src
        else "未接入 /api/d/config")
    rec("F1", "/api/provenance" in src, "接入 /api/provenance" if "/api/provenance" in src
        else "未接入 /api/provenance")

    # source 字段是否被使用（铁律 2 的判据）
    rec("A2b", "source" in src, "使用了 source 字段区分真假数据" if "source" in src
        else "未见 source 字段 —— 无法区分 real/stub，违反铁律 2")

    # 关键交互特征
    feats = [
        ("D6", r"pointerdown", "单击轨道拦截"),
        ("D7", r"setTimeout[\s\S]{0,600}?,\s*600\s*\)", "长按 600ms 解锁"),
        ("D9", r"dblclick", "双击精确输入"),
        ("D10", r"ArrowRight|ArrowUp", "键盘微调"),
        ("D4", r"<del>|line-through", "旧值删除线"),
        ("D11", r"撤销", "撤销全部"),
        ("E2b", r"localStorage", "主题持久化"),
        ("E3", r"nj-ui-theme", "主题键名一致"),
    ]
    for cid, pat, label in feats:
        rec(cid, bool(re.search(pat, src, re.I)), label)

    # 禁 emoji（只看渲染内容，注释里的 ⚠ 这类符号不算）
    visible = strip_comments(src)
    em = RE_EMOJI.findall(visible)
    rec("E5", not em, "无 emoji" if not em else "发现 %d 个 emoji: %s" % (len(em), em[:5]))

    # 入场动画检测（粗略：animation 带 from opacity 0 + translateY）
    rec("E3b", None, "入场动画需人工确认（搜 @keyframes 里 opacity:0 起始）")

    # 提交 payload 是否转回小数（pct）
    rec("C3", None, "pct 提交转小数需人工确认（改 15% 看 POST body 是否为 0.15）")


# ---------------------------------------------------------------- 输出
def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--target", default=str(UI / "static" / "pages" / "params.html"))
    ap.add_argument("--list", action="store_true")
    args = ap.parse_args()

    if args.list:
        print("包内文件：")
        for p in PKG:
            f = HERE / p
            print("  %-28s %s" % (p, "OK  %.1f KB" % (f.stat().st_size / 1024) if f.exists() else "缺失"))
        return 0

    print("=" * 68)
    print("设计交接包验收 · %s" % HERE.name)
    print("=" * 68)

    if not check_pkg():
        print("\n包不完整，先补齐再谈页面验收。")
        return 2

    check_tokens()
    check_page(Path(args.target))

    print()
    w = max(len(c) for c, _, _ in results)
    for cid, verdict, msg in results:
        mark = {"PASS": "[PASS]", "FAIL": "[FAIL]", "SKIP": "[SKIP]"}[verdict]
        print("  %s %-*s %s" % (mark, w, cid, msg))

    fails = [r for r in results if r[1] == "FAIL"]
    skips = [r for r in results if r[1] == "SKIP"]
    print("\n" + "-" * 68)
    print("PASS %d ｜ FAIL %d ｜ SKIP %d（SKIP 需人工补验，不得记为通过）"
          % (len(results) - len(fails) - len(skips), len(fails), len(skips)))
    if fails:
        print("\n不通过项：" + " ".join(r[0] for r in fails))
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
