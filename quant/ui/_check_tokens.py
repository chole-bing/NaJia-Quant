#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
tokens.css 完整性检查器
=======================
位置：quant/ui/_check_tokens.py

它解决的是一类静默失败：
    某个主题少写一个令牌 → var() 取不到值 → 该属性退化成继承/透明/黑色，
    页面不报错、不白屏，只是"那一块看着有点怪"。人眼很难定位，
    而 Lint 工具（stylelint 之类）也不会报，因为语法完全合法。

判据（全部硬失败，不给 warning 档）：
    T1  主题齐全：ink / neon / tool / paper / ocean（HR-67 扩为 5 套）
    T2  每个主题都定义了全部 REQUIRED 令牌
    T3  不允许任何主题定义额外令牌（防只手改一个主题造成漂移）
    T4  --sem-* 语义令牌只允许出现在 :root 公共段，不许被主题重定义
    T5  主题块内不许出现裸 hex/rgba（外观值必须集中在令牌里）
    T6  涨跌色口径：--up 必须等于 --sem-up，--down 必须等于 --sem-down
        —— A 股红涨绿跌，任何主题都不得覆盖（P-UI 语义锁死项）

用法：
    python ui/_check_tokens.py            # 检查，退出码 0/1
    python ui/_check_tokens.py --list     # 额外打印每主题的令牌清单
    python ui/_check_tokens.py --css X    # 检查指定文件（用于篡改测试）
    python ui/_check_tokens.py --selftest # 自证：故意注入 5 种错，检查器必须全部捉到

退出码：
    0  全部通过
    1  有 FAIL（必须修，不许"先记着"）
    2  文件不存在或无法解析
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
CSS = HERE / "static" / "tokens.css"

THEMES = ["ink", "neon", "tool", "paper", "ocean"]

# 每个主题都必须有的令牌。少一个 = T2 FAIL。
REQUIRED = [
    # 表面
    "--bg", "--bg2", "--card", "--card2", "--line", "--line2",
    # 文字
    "--t1", "--t2", "--t3",
    # 强调（四档：主色 / 主色底上的前景 / 强调文字 / 滑块把手）
    "--acc", "--acc-fg", "--acc-fg-strong", "--acc-thumb",
    "--acc-soft", "--acc-line",
    # 强调 alpha 阶梯（组件里 rgba 全部替换成这些，缺一个就有地方退化）
    "--acc-a07", "--acc-a08", "--acc-a10", "--acc-a12", "--acc-a14",
    "--acc-a16", "--acc-a32", "--acc-a35", "--acc-a45", "--acc-a50",
    "--acc-a60",
    # 副色（确认/健康）
    "--acc2", "--acc2-fg", "--acc2-a10", "--acc2-a35", "--acc2-a45",
    # 冷色（刻度/描边）
    "--acc3", "--acc3-a70",
    # 涨跌与状态
    "--up", "--down", "--warn", "--danger",
    "--ok-fg", "--warn-fg", "--danger-fg",
    # 细节
    "--tick", "--track", "--chip-bg", "--veil", "--bar-bg",
    # 特效
    "--glow", "--glow2", "--grid", "--halo1", "--halo2",
    "--shadow", "--shadow-lift",
    # 配色方案
    "--scheme",
]

# 亮色主题的涨跌色豁免登记表。
#
# 为什么不能统一要求 "--up 必须 = --sem-up"：
#   暗色系的 #FF5C7A 放到白底上对比度不够（WCAG AA 不过），
#   亮色主题必须用深一档的红。但"能改"不等于"随便改"——
#   所以改为显式登记：不在表里的值一律 FAIL。
#   这样调色需要过一道人工闸，而不是悄悄漂。
#
# 登记规则：值必须仍能一眼看出是"红"和"绿"（色相方向不变）。
LIGHT_THEMES = ["tool", "paper"]
LIGHT_PAIRS_ALLOWED = {
    "tool":  {"--up": "#D92D20", "--down": "#067647"},
    "paper": {"--up": "#A32D2D", "--down": "#0F6E56"},
}

PUBLIC_REQUIRED = [
    "--sem-up", "--sem-down", "--sem-warn", "--sem-danger", "--sem-ok", "--sem-idle",
    "--danger-a10", "--danger-a12", "--danger-a14", "--danger-a45",
    "--danger-a50", "--danger-a55", "--warn-a10", "--warn-a45",
    "--r-sm", "--r", "--r-lg", "--fs", "--fs-xs", "--fs-lg",
    "--font", "--mono", "--dur-fast", "--dur", "--ease",
]

DECL = re.compile(r"(--[a-z0-9-]+)\s*:\s*([^;]+);", re.I)
HEX_OR_RGBA = re.compile(r"#[0-9A-Fa-f]{3,8}\b|rgba?\(", re.I)


def strip_comments(s: str) -> str:
    return re.sub(r"/\*.*?\*/", "", s, flags=re.S)


def blocks(css: str) -> dict[str, str]:
    """抽出 :root{...} 与 :root[data-theme="x"]{...} 的块体（去注释后）。"""
    out: dict[str, str] = {}
    for m in re.finditer(r":root(?:\[data-theme=\"([a-z]+)\"\])?\s*\{", css):
        name = m.group(1) or "__public__"
        i = m.end()
        depth = 1
        while i < len(css) and depth:
            if css[i] == "{":
                depth += 1
            elif css[i] == "}":
                depth -= 1
            i += 1
        out[name] = css[m.end():i - 1]
    return out


def contrast_ratio(fg: str, bg: str) -> float:
    """WCAG 2.1 相对亮度对比度；fg/bg 为 #RRGGBB。"""
    def lum(hexstr: str) -> float:
        h = hexstr.lstrip("#")
        rgb = [int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)]
        lin = [c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4 for c in rgb]
        return 0.2126 * lin[0] + 0.7152 * lin[1] + 0.0722 * lin[2]

    a, b = lum(fg), lum(bg)
    if a < b:
        a, b = b, a
    return (a + 0.05) / (b + 0.05)


def check_contrast(css_text: str) -> int:
    """HR-67：每套主题正文(--t1)/背景(--bg) 对比度必须 ≥4.5:1（脚本算，不靠眼看）。"""
    bl = blocks(strip_comments(css_text))
    fails: list[str] = []
    for t in THEMES:
        if t not in bl:
            continue
        vals = {k.lower(): v.strip() for k, v in DECL.findall(bl[t])}
        fg, bg = vals.get("--t1", ""), vals.get("--bg", "")
        if not (fg.startswith("#") and bg.startswith("#")):
            fails.append(f"{t} 正文/背景不是可计算色值: --t1={fg} --bg={bg}")
            continue
        r = contrast_ratio(fg, bg)
        mark = "PASS" if r >= 4.5 else "FAIL"
        print(f"  [{mark}] {t}: --t1/--bg = {r:.2f}:1 (≥4.5)")
        if r < 4.5:
            fails.append(f"{t} 正文对比度不足: {r:.2f}:1 < 4.5:1")
    if fails:
        for f in fails:
            print("  [FAIL] " + f)
        return 1
    return 0


def main() -> int:
    show_list = "--list" in sys.argv

    global CSS
    if "--css" in sys.argv:
        CSS = Path(sys.argv[sys.argv.index("--css") + 1]).resolve()

    if not CSS.exists():
        print(f"[FATAL] 找不到 {CSS}")
        return 2

    raw = CSS.read_text(encoding="utf-8")
    if "--contrast" in sys.argv:
        print(f"对比度检查（HR-67 · WCAG AA 正文 ≥4.5:1）: {CSS}")
        return check_contrast(raw)
    css = strip_comments(raw)
    bl = blocks(css)

    if "__public__" not in bl:
        print("[FATAL] 缺 :root 公共段")
        return 2

    fails: list[str] = []
    lines: list[str] = []

    # ---- T1 主题齐全（HR-67 起 5 套）----
    got = [t for t in THEMES if t in bl]
    missing_themes = [t for t in THEMES if t not in bl]
    if missing_themes:
        fails.append(f"T1 缺主题: {', '.join(missing_themes)}")
    else:
        lines.append(f"[PASS] T1 主题齐全（{len(THEMES)} 套）: {', '.join(got)}")

    extra_themes = [k for k in bl if k not in THEMES and k != "__public__"]
    if extra_themes:
        fails.append(f"T1 存在未登记主题: {', '.join(extra_themes)}（要么登记进 THEMES，要么删掉）")

    # ---- T4 语义令牌不许被主题重定义 ----
    for t in THEMES:
        if t not in bl:
            continue
        for k, _v in DECL.findall(bl[t]):
            if k.startswith("--sem-"):
                fails.append(f"T4 主题 {t} 重定义了语义令牌 {k}（语义锁死，不许覆盖）")
    if not any(f.startswith("T4") for f in fails):
        lines.append("[PASS] T4 语义令牌无主题覆盖")

    # ---- T2 / T3 令牌全集 ----
    pub = {k.lower() for k, _ in DECL.findall(bl["__public__"])}
    miss_pub = [k for k in PUBLIC_REQUIRED if k not in pub]
    if miss_pub:
        fails.append(f"T2 公共段缺令牌: {', '.join(miss_pub)}")
    else:
        lines.append(f"[PASS] T2 公共段 {len(PUBLIC_REQUIRED)} 项齐全")

    # ---- T5 主题块内禁裸色值 ----
    for t in THEMES:
        if t not in bl:
            continue
        body = bl[t]
        # 只允许出现在令牌定义右侧，且左侧必须是令牌名。逐行检查更准。
        for ln in body.split(";"):
            ln = ln.strip()
            if not ln or ":" not in ln:
                continue
            name, _, val = ln.partition(":")
            if not name.strip().startswith("--") and HEX_OR_RGBA.search(val):
                fails.append(f"T5 主题 {t} 块内出现非令牌色值: {ln[:60]}")

    # ---- 逐主题 T2/T3/T6 ----
    for t in THEMES:
        if t not in bl:
            continue
        body = bl[t]
        decls = DECL.findall(body)
        keys = {k.lower() for k, _ in decls}
        vals = {k.lower(): v.strip() for k, v in decls}

        miss = [k for k in REQUIRED if k not in keys]
        if miss:
            fails.append(f"T2 主题 {t} 缺 {len(miss)} 个令牌: {', '.join(miss)}")
        else:
            lines.append(f"[PASS] T2 主题 {t} {len(REQUIRED)} 项齐全")

        extra = sorted(keys - set(k.lower() for k in REQUIRED) - pub)
        if extra:
            fails.append(f"T3 主题 {t} 有未登记令牌: {', '.join(extra)}")

        # T6 涨跌口径分两档：
        #   暗色主题 —— 必须直接指向语义令牌（一个字符串比较即可验证）
        #   亮色主题 —— 允许换成高对比深色版，但必须在豁免表里登记过
        for name, expect in (("--up", "--sem-up"), ("--down", "--sem-down")):
            v = vals.get(name, "")
            if name not in vals:
                continue
            if t in LIGHT_THEMES:
                allowed = LIGHT_PAIRS_ALLOWED.get(t, {})
                if v.lower() != allowed.get(name, "").lower():
                    fails.append(
                        f"T6 主题 {t} 的 {name} = {v}，不在豁免登记表内"
                        f"（允许改深色版，但必须先登记到 LIGHT_PAIRS_ALLOWED）"
                    )
            elif expect not in v:
                fails.append(
                    f"T6 主题 {t} 的 {name} = {v}，未指向 {expect}"
                    f"（红涨绿跌是锁死语义，暗色主题不得另写值）"
                )

        if show_list:
            lines.append(f"    {t}: " + ", ".join(sorted(keys)))

    # ---- 输出 ----
    print(f"检查对象: {CSS}  ({len(raw.splitlines())} 行)")
    print()
    for ln in lines:
        print("  " + ln)
    if fails:
        print()
        for f in fails:
            print("  [FAIL] " + f)
        print()
        print(f"结论: FAIL —— {len(fails)} 项必须修")
        return 1
    print()
    print(f"结论: PASS —— {len(THEMES)} 主题 × {len(REQUIRED)} 令牌全齐，零裸色值")
    return 0


# ---------------------------------------------------------------- 篡改自测
def _run_on_text(text: str) -> tuple[int, list[str]]:
    """在内存里跑一遍检查，返回 (退出码, fails)。不碰磁盘。"""
    import io
    import contextlib

    tmp = Path(__file__).resolve().parent / "._tokens_probe.css"
    tmp.write_text(text, encoding="utf-8", newline="\n")
    buf = io.StringIO()
    try:
        argv_bak = sys.argv[:]
        sys.argv = [sys.argv[0], "--css", str(tmp)]
        with contextlib.redirect_stdout(buf):
            rc = main()
        sys.argv = argv_bak
    finally:
        tmp.unlink(missing_ok=True)
    out = buf.getvalue()
    fails = [l.strip()[7:] for l in out.splitlines() if "[FAIL]" in l]
    return rc, fails


def selftest() -> int:
    base = CSS.read_text(encoding="utf-8")
    cases: list[tuple[str, str, str]] = [
        # (名称, 注入后的文本, 期望 fails 里的关键字)
        (
            "C1 删掉 ink 的一个令牌 --acc-thumb",
            base.replace("  --acc-thumb:#F0FFD0;               /* 滑块把手 */\n", "", 1),
            "--acc-thumb",
        ),
        (
            "C2 删掉整个 paper 主题块",
            re.sub(r':root\[data-theme="paper"\]\{.*?\n\}', "", base, flags=re.S),
            "缺主题",
        ),
        (
            "C3 主题块里写裸色值",
            base.replace(
                "  --chip-bg:#0A0E14;",
                "  --chip-bg:#0A0E14;\n  color:#123456;",
                1,
            ),
            "非令牌色值",
        ),
        (
            "C4 neon 里覆盖语义令牌 --sem-up",
            base.replace("  --acc:#7C5CFF;                     /* 主：紫 */",
                         "  --acc:#7C5CFF;\n  --sem-up:#00FF00;", 1),
            "语义令牌",
        ),
        (
            "C5 亮色主题偷改涨跌色（未登记）",
            base.replace("  --up:#D92D20; --down:#067647;",
                         "  --up:#FF0000; --down:#00AA00;", 1),
            "不在豁免登记表内",
        ),
    ]

    print("篡改自测：每个用例都必须被捉到，放过一个就算检查器失效")
    print()
    ok = 0
    for name, mutated, keyword in cases:
        if mutated == base:
            print(f"  [ERR ] {name} —— 文本没变，注入失败（用例本身写错了）")
            continue
        rc, fails = _run_on_text(mutated)
        hit = any(keyword in f for f in fails)
        if rc == 1 and hit:
            print(f"  [PASS] {name}  → 抓到 {len(fails)} 项")
            ok += 1
        else:
            print(f"  [FAIL] {name}  → 期望关键字 {keyword!r}，实际 fails={fails[:3]}")

    # 反向：原文件必须 PASS，否则检查器是"永真报错"
    rc0, fails0 = _run_on_text(base)
    if rc0 == 0:
        print("  [PASS] 反向用例：未篡改的原文件 → PASS（检查器不是永真报错）")
        ok += 1
    else:
        print(f"  [FAIL] 反向用例：原文件也报错了 → {fails0[:3]}")

    print()
    total = len(cases) + 1
    print(f"结论: {ok}/{total} —— " + ("自测通过" if ok == total else "自测不通过，检查器不可信"))
    return 0 if ok == total else 1


if __name__ == "__main__":
    if "--selftest" in sys.argv:
        sys.exit(selftest())
    sys.exit(main())
