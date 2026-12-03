# -*- coding: utf-8 -*-
"""看板主题对比度检查（HR-67 验收项）：`python scripts/check_theme_contrast.py --all`

为什么要有这个脚本
------------------
HR-67 原文：「每套主题过对比度检查：正文与背景 ≥4.5:1，**脚本计算不许眼看**」。
眼睛看会骗人——`ink` 的 --t3(#6D7873) 在深底上「看着还行」，实算只有 4 点几；
`paper` 的暖底配 --t2 更是容易掉到 4 以下。手工挑色必然反复，必须机器判。

真源
----
`ui/static/tokens.css` 里的 `:root[data-theme="<id>"]{...}` 块。本脚本**只读不写**，
不在这里维护第二份色表（第二份真源 = 迟早与 CSS 不一致）。

判据（WCAG 2.1 相对亮度公式）
----
· 正文/背景：--t1 on --bg、--t1 on --card、--t2 on --bg、--t2 on --card  ≥ 4.5
· 强调文字：--acc-fg on --acc  ≥ 4.5（按钮文字压在强调色上）
· 辅助文字：--t3 on --bg  ≥ 3.0（次要信息，WCAG 对大字号/非正文的下限）
· 分隔线：--line on --bg 只报数不判（线不是文字，3:1 是 UI 组件口径，单列给人看）

退出码：0=全部达标 / 1=有主题不达标（列出每一对的实际比值）/ 2=无法判定（解析失败）。
不给「2 当绿」的余地：解析不到就是解析不到。

控制组（反例，在 --selftest 里跑）
----
· 纯黑底 + 纯黑字 → 必须判 FAIL（比值 1.00）
· 纯黑底 + 纯白字 → 必须 PASS（比值 21.00）
· 只给一个主题且缺 --t2 → 必须报「缺令牌」而不是静默跳过
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

QUANT = Path(__file__).resolve().parents[1]
TOKENS = QUANT / "ui" / "static" / "tokens.css"

# (前景令牌, 背景令牌, 最低比值, 类别)
PAIRS = [
    ("--t1", "--bg", 4.5, "正文"),
    ("--t1", "--card", 4.5, "正文"),
    ("--t2", "--bg", 4.5, "正文"),
    ("--t2", "--card", 4.5, "正文"),
    ("--acc-fg", "--acc", 4.5, "强调按钮"),
    ("--t3", "--bg", 3.0, "辅助"),
    ("--t3", "--card", 3.0, "辅助"),
]
INFO_PAIRS = [("--line", "--bg", "分隔线（非文字，只报数）")]

THEME_RE = re.compile(r':root\[data-theme="([a-z0-9_-]+)"\]\s*\{(.*?)\}', re.S)
TOKEN_RE = re.compile(r"(--[a-z0-9-]+)\s*:\s*([^;]+);", re.I)
HEX_RE = re.compile(r"^#([0-9a-fA-F]{3}|[0-9a-fA-F]{6}|[0-9a-fA-F]{8})$")


def parse_hex(value: str):
    """#abc / #aabbcc / #aabbccdd → (r,g,b)。不认 rgb()：tokens.css 只写 hex，
    出现别的写法要报错而不是猜——猜错会静默算出个假比值。"""
    v = value.strip()
    m = HEX_RE.match(v)
    if not m:
        raise ValueError(f"不是 hex 颜色：{v!r}")
    h = m.group(1)
    if len(h) == 3:
        h = "".join(c * 2 for c in h)
    return int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16)


def _lin(c: int) -> float:
    s = c / 255.0
    return s / 12.92 if s <= 0.03928 else ((s + 0.055) / 1.055) ** 2.4


def rel_lum(rgb) -> float:
    r, g, b = (_lin(x) for x in rgb)
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def contrast(fg, bg) -> float:
    a, b = rel_lum(fg), rel_lum(bg)
    hi, lo = max(a, b), min(a, b)
    return round((hi + 0.05) / (lo + 0.05), 2)


def parse_themes(css: str) -> dict:
    out = {}
    for tid, body in THEME_RE.findall(css):
        toks = {k.lower(): v.strip() for k, v in TOKEN_RE.findall(body)}
        out[tid] = toks
    return out


def check(themes: dict, only: str | None = None) -> tuple[int, list[dict], list[str]]:
    rows, errs = [], []
    for tid, toks in themes.items():
        if only and tid != only:
            continue
        for fg, bg, need, kind in PAIRS:
            miss = [t for t in (fg, bg) if t not in toks]
            if miss:
                errs.append(f"{tid}: 缺令牌 {miss}")
                continue
            try:
                ratio = contrast(parse_hex(toks[fg]), parse_hex(toks[bg]))
            except ValueError as exc:
                errs.append(f"{tid}: {exc}")
                continue
            rows.append({"theme": tid, "fg": fg, "bg": bg, "kind": kind,
                         "ratio": ratio, "need": need, "ok": ratio >= need})
        for fg, bg, note in INFO_PAIRS:
            if fg in toks and bg in toks:
                try:
                    rows.append({"theme": tid, "fg": fg, "bg": bg, "kind": note,
                                 "ratio": contrast(parse_hex(toks[fg]), parse_hex(toks[bg])),
                                 "need": None, "ok": True})
                except ValueError as exc:
                    errs.append(f"{tid}: {exc}")
    bad = [r for r in rows if not r["ok"]]
    return (1 if (bad or errs) else 0), rows, errs


def selftest() -> int:
    """控制组：造两个假主题，验「黑底黑字必红 / 黑底白字必绿 / 缺令牌必报」。"""
    ok = 0
    fail = 0

    def expect(name, cond, extra=""):
        nonlocal ok, fail
        if cond:
            ok += 1
            print(f"[PASS] {name} {extra}")
        else:
            fail += 1
            print(f"[FAIL] {name} {extra}")

    base = {"--bg": "#000000", "--card": "#000000", "--t1": "#000000",
            "--t2": "#000000", "--t3": "#000000", "--acc": "#000000", "--acc-fg": "#000000",
            "--line": "#111111"}
    rc, rows, errs = check({"black": base})
    expect("控制组① 黑底黑字必须 FAIL", rc == 1 and not errs, f"rc={rc}")
    expect("控制组① 比值应恰为 1.0",
           all(r["ratio"] == 1.0 for r in rows if r["kind"] != "分隔线（非文字，只报数）"),
           f"{[r['ratio'] for r in rows][:3]}")

    white = dict(base, **{"--t1": "#FFFFFF", "--t2": "#FFFFFF", "--t3": "#FFFFFF",
                          "--acc": "#FFFFFF", "--acc-fg": "#000000"})
    rc2, rows2, errs2 = check({"white": white})
    expect("控制组② 黑底白字必须 PASS", rc2 == 0 and not errs2, f"rc={rc2}")
    t1 = [r["ratio"] for r in rows2 if r["fg"] == "--t1" and r["bg"] == "--bg"]
    expect("控制组② 比值应恰为 21.0", t1 and t1[0] == 21.0, f"{t1}")

    broken = dict(base)
    broken.pop("--t2")
    rc3, _rows3, errs3 = check({"broken": broken})
    expect("控制组③ 缺 --t2 必须报缺令牌且判 FAIL",
           rc3 == 1 and any("缺令牌" in e for e in errs3), f"errs={errs3[:1]}")

    # 控制组④：真实 tokens.css 能被解析出 ≥5 个主题（防止正则被改坏后「0 个主题 = 0 条不达标 = 绿」）
    themes = parse_themes(TOKENS.read_text(encoding="utf-8")) if TOKENS.is_file() else {}
    expect("控制组④ 真源解析出 ≥5 个主题", len(themes) >= 5, f"themes={sorted(themes)}")

    print(f"\n合计 PASS {ok} / FAIL {fail}")
    return 0 if fail == 0 else 1


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--all", action="store_true", help="检查 tokens.css 里全部主题")
    ap.add_argument("--theme", help="只查一个主题 id")
    ap.add_argument("--json", action="store_true", help="输出机器可读结果")
    ap.add_argument("--selftest", action="store_true", help="跑控制组")
    args = ap.parse_args()

    if args.selftest:
        return selftest()
    if not TOKENS.is_file():
        print(f"[BLOCKED] 找不到真源 {TOKENS}")
        return 2
    themes = parse_themes(TOKENS.read_text(encoding="utf-8"))
    if not themes:
        print(f"[BLOCKED] {TOKENS} 里解析不到任何 :root[data-theme=...] 块")
        return 2
    if not args.all and not args.theme:
        print("用法：--all（全部主题） / --theme <id> / --selftest")
        return 2

    rc, rows, errs = check(themes, only=args.theme)
    if args.json:
        print(json.dumps({"ok": rc == 0, "rows": rows, "errors": errs},
                         ensure_ascii=False, indent=1))
        return rc

    cur = None
    for r in rows:
        if r["theme"] != cur:
            cur = r["theme"]
            print(f"\n--- {cur} " + "-" * 46)
        if r["need"] is None:
            print(f"  {r['kind']:<22} {r['fg']}/{r['bg']:<9} {r['ratio']:>6.2f}")
        else:
            flag = "PASS" if r["ok"] else "FAIL"
            print(f"  [{flag}] {r['kind']:<10} {r['fg']}/{r['bg']:<9} "
                  f"{r['ratio']:>6.2f}  需 ≥{r['need']}")
    for e in errs:
        print(f"[ERROR] {e}")
    bad = [r for r in rows if not r["ok"]]
    print("\n" + "=" * 60)
    print(f"主题 {len({r['theme'] for r in rows})} 套 / 比对数 {len(rows)} / 不达标 {len(bad)}")
    if bad:
        for b in bad:
            print(f"  ✗ {b['theme']} {b['fg']} on {b['bg']}：{b['ratio']} < {b['need']}（{b['kind']}）")
    return rc


if __name__ == "__main__":
    sys.exit(main())
