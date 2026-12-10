# -*- coding: utf-8 -*-
"""P46 · 补丁层不许污染亮色主题（内部编号 新增）。

风险形态：`nj_ui_patch.css` 在 `tokens.css` **之后**加载，它的 B 块定义了
ink/ocean/neon/amber 四套暗色 token。如果哪天有人顺手把 `:root{--bg:#0A0C0B}`
写进补丁，tool/paper 两个亮色主题会被静默拉黑 —— 页面仍能打开，只是白底变黑底，
而现有探针都不会报错。

判据（三条全绿）：
  1. 补丁的**裸 `:root{}` 块**里不得定义任何主题令牌（`--bg` / `--t1` / `--card` …）。
     裸块里定义语义色（`--sem-up` 等）、字号圆角字体（`--fs` / `--r` / `--font`）是合法的。
  2. 补丁不得定义 `:root[data-theme="tool"|"paper"]{…}` **令牌块**（亮色主题沿用 tokens.css）。
     `::before` / `::after` / `body::before` / `body::after` 上的背景材质属合法，不算覆盖。
  3. 叠加补丁层后跑 `check_theme_contrast.py --all`，tool/paper 必须仍被判为亮色且达标。

判据同源（元规则 51）：主题令牌名单在运行时从 `ui/static/tokens.css` 的
`:root[data-theme=...]` 块里提取，不在这里硬编码 —— tokens.css 增删令牌时本探针自动跟随。

`--selftest` 跑 4 组控制组，证明本探针有区分力（而不是永远 GREEN 的摆设）。
"""
from __future__ import annotations

import json
import re
import subprocess
import sys
from pathlib import Path

QUANT = Path(__file__).resolve().parents[2]
CSS = QUANT / "ui" / "static" / "nj_ui_patch.css"
TOKENS = QUANT / "ui" / "static" / "tokens.css"
REPRO = "python scripts/probes/p46_patch_light_theme.py"
REPRO_SELFTEST = REPRO + " --selftest"

LIGHT_THEMES = ("tool", "paper")
# 伪元素后缀：材质层，不是令牌覆盖
PSEUDO = re.compile(r"::(before|after)\b|\bbody::(before|after)\b")


def emit(verdict, fact, actual, extra=None):
    d = {"probe": "P46", "verdict": verdict,
         "title": "补丁层不许污染亮色主题（tool/paper 沿用 tokens.css）",
         "fact": fact,
         "expect": "补丁裸 :root 块不含主题令牌；不定义 tool/paper 令牌块；亮色对比度仍达标",
         "actual": actual, "source": "ui/static/nj_ui_patch.css × ui/static/tokens.css × check_theme_contrast.py",
         "repro": REPRO, "impact": "补丁污染主题令牌会把 tool/paper 拉黑，且不会有任何报错"}
    if extra:
        d.update(extra)
    print(json.dumps(d, ensure_ascii=False))


def strip_comments(css: str) -> str:
    return re.sub(r"/\*.*?\*/", "", css, flags=re.S)


def load_theme_tokens() -> set[str]:
    """从 tokens.css 的 :root[data-theme="x"]{...} 块提取主题令牌名（判据同源）。"""
    body = strip_comments(TOKENS.read_text(encoding="utf-8", errors="replace"))
    names: set[str] = set()
    for m in re.finditer(r':root\[data-theme="\w+"\]\s*\{', body):
        blk = extract_block(body, m.end() - 1)
        names.update(re.findall(r"(--[\w-]+)\s*:", blk))
    return names


def extract_block(text: str, brace_pos: int) -> str:
    """从 `{` 位置起按花括号配平取出整块内容（含花括号）。"""
    depth = 0
    for i in range(brace_pos, len(text)):
        ch = text[i]
        if ch == "{":
            depth += 1
        elif ch == "}":
            depth -= 1
            if depth == 0:
                return text[brace_pos:i + 1]
    return text[brace_pos:]


def iter_rules(body: str):
    """粗略遍历 CSS 规则：产出 (selector, block)。跳过 @media 等嵌套体内部。"""
    i, n = 0, len(body)
    sel_start = 0
    while i < n:
        if body[i] == "{":
            selector = body[sel_start:i].strip()
            blk = extract_block(body, i)
            yield selector, blk
            i += len(blk)
            sel_start = i
            continue
        if body[i] == "}":
            sel_start = i + 1
        i += 1


def scan(css_text: str, theme_tokens: set[str]) -> dict:
    """返回污染明细：裸 :root 里的主题令牌、tool/paper 令牌块里的主题令牌。"""
    body = strip_comments(css_text)
    nude_hits: list[dict] = []
    light_hits: list[dict] = []
    for selector, blk in iter_rules(body):
        toks = sorted(set(re.findall(r"(--[\w-]+)\s*:", blk)))
        polluted = [t for t in toks if t in theme_tokens]
        if not polluted:
            continue
        sel = selector.split(",")[-1].strip()
        # 裸 :root{（不带任何 [data-theme] 限定，也不带伪元素）
        if re.fullmatch(r":root", sel):
            nude_hits.append({"selector": sel, "tokens": polluted})
        # :root[data-theme="tool"|"paper"]{（非伪元素）
        m = re.fullmatch(r':root\[data-theme="(\w+)"\]', sel)
        if m and m.group(1) in LIGHT_THEMES:
            light_hits.append({"theme": m.group(1), "tokens": polluted})
    return {"nude": nude_hits, "light": light_hits}


def summarize(result: dict) -> str:
    nude_tok = sorted({t for h in result["nude"] for t in h["tokens"]})
    light_tok = sorted({t for h in result["light"] for t in h["tokens"]})
    return f"裸:root主题令牌 {nude_tok or '无'}；tool/paper令牌块 {light_tok or '无'}"


def selftest() -> int:
    """4 组控制组：证明探针能抓住真污染、也不冤枉合法写法。"""
    tokens = load_theme_tokens()
    if not tokens:
        print(json.dumps({"probe": "P46", "verdict": "BLOCKED",
                          "fact": "tokens.css 未解析出主题令牌", "repro": REPRO}, ensure_ascii=False))
        return 2
    base = strip_comments(CSS.read_text(encoding="utf-8", errors="replace"))
    cases = [
        ("C1 现状补丁必须干净", base, False),
        ("C2 裸 :root 塞 --bg 必被抓", base + "\n:root{--bg:#0A0C0B;}", True),
        ("C3 tool 令牌块塞 --card 必被抓", base + '\n:root[data-theme="tool"]{--card:#000;}', True),
        ("C4 tool 材质伪元素不许误报", base + '\n:root[data-theme="tool"]::before{background:#000;}', False),
    ]
    fails = 0
    for name, text, expect_bad in cases:
        r = scan(text, tokens)
        bad = bool(r["nude"] or r["light"])
        ok = bad == expect_bad
        fails += 0 if ok else 1
        print(f"  [{'PASS' if ok else 'FAIL'}] {name} → 检出={'污染' if bad else '干净'}"
              f" 期望={'污染' if expect_bad else '干净'}")
        if bad:
            print(f"        明细：{summarize(r)}")
    print(json.dumps({"probe": "P46", "verdict": "GREEN" if fails == 0 else "RED",
                      "mode": "selftest", "cases": len(cases), "failed": fails,
                      "repro": REPRO_SELFTEST}, ensure_ascii=False))
    return 0 if fails == 0 else 1


def main() -> int:
    if "--selftest" in sys.argv:
        return selftest()
    if not CSS.is_file() or not TOKENS.is_file():
        emit("BLOCKED", "补丁或 tokens.css 不存在", "两者均存在")
        return 2
    theme_tokens = load_theme_tokens()
    if not theme_tokens:
        emit("BLOCKED", "tokens.css 未解析出主题令牌", "≥1 个令牌名")
        return 2

    result = scan(CSS.read_text(encoding="utf-8", errors="replace"), theme_tokens)
    facts = summarize(result) + f"（同源令牌 {len(theme_tokens)} 个）"
    if result["nude"] or result["light"]:
        emit("RED", facts, "补丁用裸 :root 或 tool/paper 令牌块覆盖了主题令牌",
             {"nude": result["nude"][:3], "light": result["light"][:3]})
        return 1

    r = subprocess.run([sys.executable, "scripts/check_theme_contrast.py", "--all"],
                       cwd=str(QUANT), capture_output=True, text=True,
                       encoding="utf-8", errors="replace")
    out = (r.stdout or "") + (r.stderr or "")
    light_ok = all(f"--- {t}" in out for t in LIGHT_THEMES) and "不达标 0" in out
    if r.returncode != 0 or not light_ok:
        emit("RED", facts + f"；对比度 exit={r.returncode}",
             "叠加后亮色主题不达标", {"tail": out[-300:]})
        return 1
    emit("GREEN", facts + "；叠加后 tool/paper 对比度不达标 0（exit=0）", "三条全绿")
    return 0


if __name__ == "__main__":
    sys.exit(main())
