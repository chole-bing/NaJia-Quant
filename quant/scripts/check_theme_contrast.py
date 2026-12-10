# -*- coding: utf-8 -*-
"""看板主题对比度检查（内部编号 验收项）：`python scripts/check_theme_contrast.py --all`

为什么要有这个脚本
------------------
内部编号 原文：「每套主题过对比度检查：正文与背景 ≥4.5:1，**脚本计算不许眼看**」。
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
# 内部编号：全局默认层。tokens.css 的主题块只覆盖一部分令牌，没覆盖的会继承 ui_common.css 的
# :root 值（那是一套深色值）——旧版只看 tokens.css，于是「继承到深色」这件事从来没被检查过。
COMMON = QUANT / "ui" / "static" / "ui_common.css"

# (前景令牌, 背景令牌, 最低比值, 类别)
PAIRS = [
    ("--t1", "--bg", 4.5, "正文"),
    ("--t1", "--card", 4.5, "正文"),
    ("--t2", "--bg", 4.5, "正文"),
    ("--t2", "--card", 4.5, "正文"),
    ("--acc-fg", "--acc", 4.5, "强调按钮"),
    ("--t3", "--bg", 3.0, "辅助"),
    ("--t3", "--card", 3.0, "辅助"),
    # 内部编号 新增：组件背景与链接/状态色。
    # 旧版完全没有这几对，所以 paper/tool 的卡头黑底黑字（1.06:1）能一路报绿 exit=0。
    ("--t1", "--head", 4.5, "正文·卡头"),
    ("--t2", "--head", 4.5, "次文·卡头"),
    ("--link", "--bg", 4.5, "链接"),
    ("--link", "--card", 4.5, "链接"),
    ("--p1", "--card", 4.5, "强调"),
    ("--ok", "--card", 3.0, "状态·ok"),
    ("--bad", "--card", 3.0, "状态·bad"),
    # 内部编号 新增：NF65 红灯横幅（overview/risk 顶部那条「正在读取探针结论」）。
    # 它原来是行内写死的 background:#4a4a1f + color:#fff，内部编号 改成 --warn-bg/--warn-ink；
    # 而 --warn-ink 在亮色主题里若不定义会回退到锁死的暗色 --sem-warn:#FFA630
    # （白底 1.9:1）—— 这对正是当年「横幅看不清」投诉的复现路径，必须上秤。
    ("--warn-ink", "--warn-bg", 4.5, "警示横幅"),
]
INFO_PAIRS = [("--line", "--bg", "分隔线（非文字，只报数）")]

# 内部编号：这些令牌必须由每个主题**自己**定义，不许靠继承。
# 理由：它们只在 ui_common.css 的深色 :root 里存在，浅色主题一继承就必然不可读
# （实测 --head 黑底黑字 1.06:1、--link 1.20:1）。算比值是事后验证，「有没有显式定义」是事前防线。
REQUIRED_EXPLICIT = {
    "--head": "卡头/表头/按钮hover/进度条轨背景",
    "--link": "链接文字色",
    "--p1": "强调文字色",
    "--ok": "成功状态色",
    "--bad": "失败状态色",
}

THEME_RE = re.compile(r':root\[data-theme="([a-z0-9_-]+)"\]\s*\{(.*?)\}', re.S)
ROOT_RE = re.compile(r":root\s*\{(.*?)\}", re.S)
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


def parse_global_base(css: str) -> dict:
    """从 ui_common.css 的 `:root{...}` 读「主题没覆盖时实际生效的值」。

    内部编号 为什么必须有这层：主题块只写自己关心的令牌，其余靠继承。
    旧版只解析 tokens.css，等于把「继承来的深色 --head」当成不存在，于是永不判红。
    """
    m = ROOT_RE.search(css)
    if not m:
        return {}
    return {k.lower(): v.strip() for k, v in TOKEN_RE.findall(m.group(1))}


def is_light_theme(toks: dict, base: dict) -> bool | None:
    """按 --bg 的相对亮度判明暗。None = 判不出来（--bg 缺失或非法），不许当安全。

    内部编号 为什么要这个：第一版判据是「五个令牌必须显式定义」，结果把 ink/neon/ocean
    三个深色主题也判红了——它们继承的正是同色系的深色值，实测 15.96:1 完全可读。
    过严的判据等于制造假红，和漏判一样有害。真正的事故形态只有一种：**浅色主题继承深色值**。
    """
    merged = dict(base)
    merged.update(toks)
    bg = merged.get("--bg")
    if not bg:
        return None
    try:
        return rel_lum(parse_hex(bg)) > 0.5
    except ValueError:
        return None


def merge_layers(base_themes: dict, layer_css: str) -> dict:
    """把补丁层的 `:root[data-theme=x]` 令牌**叠加**到已解析的主题上（内部编号）。

    为什么必须叠加：内部编号 起 `ui/static/nj_ui_patch.css` 在 tokens.css **之后**加载，
    它定义的 --t1/--bg/--acc 会覆盖前者 —— 只查 tokens.css 等于查了一个浏览器不再
    使用的旧值，是最典型的「量具量错了对象」。层里出现的新主题（如 amber）也一并纳入。
    """
    out = {k: dict(v) for k, v in base_themes.items()}
    for tid, body in THEME_RE.findall(layer_css):
        toks = {k.lower(): v.strip() for k, v in TOKEN_RE.findall(body)}
        out.setdefault(tid, {}).update(toks)
    return out


def check(themes: dict, only: str | None = None,
          base: dict | None = None) -> tuple[int, list[dict], list[str]]:
    base = base or {}
    rows, errs = [], []
    for tid, toks in themes.items():
        if only and tid != only:
            continue
        # 显式定义防线：只对浅色主题强制。深色主题继承深色值是合理的。
        light = is_light_theme(toks, base)
        for tok, why in REQUIRED_EXPLICIT.items():
            if tok in toks:
                continue
            if light is True:
                errs.append(f"{tid}: 浅色主题缺显式定义的 {tok}（{why}）"
                            f"——继承的全局值是深色，必然不可读")
            elif light is None:
                errs.append(f"{tid}: 判不出明暗（--bg 缺失或非法），不能假设继承安全：{tok}")
        merged = dict(base)
        merged.update(toks)
        for fg, bg, need, kind in PAIRS:
            miss = [t for t in (fg, bg) if t not in merged]
            if miss:
                errs.append(f"{tid}: 缺令牌 {miss}")
                continue
            try:
                ratio = contrast(parse_hex(merged[fg]), parse_hex(merged[bg]))
            except ValueError as exc:
                errs.append(f"{tid}: {exc}")
                continue
            rows.append({"theme": tid, "fg": fg, "bg": bg, "kind": kind,
                         "ratio": ratio, "need": need, "ok": ratio >= need,
                         "inherited": fg not in toks or bg not in toks})
        for fg, bg, note in INFO_PAIRS:
            if fg in merged and bg in merged:
                try:
                    rows.append({"theme": tid, "fg": fg, "bg": bg, "kind": note,
                                 "ratio": contrast(parse_hex(merged[fg]), parse_hex(merged[bg])),
                                 "need": None, "ok": True, "inherited": False})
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
            "--line": "#111111",
            # 内部编号：REQUIRED_EXPLICIT 的五个令牌也要在夹具里，否则控制组会先被「缺定义」判红，
            # 掩盖掉它本来要验的比值判据。
            "--head": "#000000", "--link": "#000000", "--p1": "#000000",
            "--ok": "#000000", "--bad": "#000000",
            # 内部编号：内部编号 新增的「警示横幅」对（--warn-ink/--warn-bg）也要进夹具，
            # 否则控制组① 会先被「缺令牌」判红，掩盖掉它本来要验的比值判据
            # （实测 内部编号 加对之后 --selftest exit=1，控制组①② 双双 FAIL）。
            "--warn-bg": "#000000", "--warn-ink": "#000000"}
    rc, rows, errs = check({"black": base})
    expect("控制组① 黑底黑字必须 FAIL", rc == 1 and not errs, f"rc={rc}")
    expect("控制组① 比值应恰为 1.0",
           all(r["ratio"] == 1.0 for r in rows if r["kind"] != "分隔线（非文字，只报数）"),
           f"{[r['ratio'] for r in rows][:3]}")

    white = dict(base, **{"--t1": "#FFFFFF", "--t2": "#FFFFFF", "--t3": "#FFFFFF",
                          "--acc": "#FFFFFF", "--acc-fg": "#000000",
                          "--link": "#FFFFFF", "--p1": "#FFFFFF",
                          "--ok": "#FFFFFF", "--bad": "#FFFFFF",
                          "--warn-ink": "#FFFFFF"})
    rc2, rows2, errs2 = check({"white": white})
    expect("控制组② 黑底白字必须 PASS", rc2 == 0 and not errs2, f"rc={rc2} errs={errs2[:1]}")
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

    # ---- 内部编号 新增两组：专打「浅色主题继承深色值」这个真实事故形态 ----
    shallow = {"--bg": "#FAFAF8", "--card": "#FFFFFF", "--t1": "#2C2C2A", "--t2": "#5F5E5A",
               "--t3": "#888780", "--acc": "#534AB7", "--acc-fg": "#FFFFFF"}
    dark_base = {"--head": "#0E1210", "--link": "#C9F16A", "--p1": "#8FD9C8",
                 "--ok": "#35E08A", "--bad": "#FF5C7A"}
    rc5, _r5, errs5 = check({"fake_paper": shallow}, base=dark_base)
    n_missing = sum("缺显式定义" in e for e in errs5)
    expect("控制组⑤ 浅色主题漏定义 --head/--link/--p1/--ok/--bad → 必须报 5 条缺定义",
           rc5 == 1 and n_missing == 5, f"rc={rc5} 缺定义={n_missing}")

    inherited_bad = dict(shallow, **{"--head": "#0E1210", "--link": "#3F388F",
                                     "--p1": "#0F6E56", "--ok": "#0F6E56", "--bad": "#A32D2D"})
    rc6, rows6, _e6 = check({"fake_paper_darkhead": inherited_bad})
    h = [r for r in rows6 if r["fg"] == "--t1" and r["bg"] == "--head"]
    expect("控制组⑥ 浅色主题把 --head 设成深色 → 必须红（这正是 内部编号 之前的真实状态）",
           rc6 == 1 and bool(h) and h[0]["ratio"] < 4.5,
           f"rc={rc6} t1/head={h[0]['ratio'] if h else None}")

    # 控制组⑦（防过严）：深色主题继承深色全局值，不许被判「缺显式定义」。
    # 第一版判据没有这条，把 ink/neon/ocean 全打红了——假红比漏判更浪费人。
    dark_only = {"--bg": "#0A0C0B", "--card": "#111614", "--t1": "#E9EDE9", "--t2": "#A8B3AD",
                 "--t3": "#6D7873", "--acc": "#C9F16A", "--acc-fg": "#0A0C0B"}
    rc7, _r7, errs7 = check({"fake_ink": dark_only}, base=dark_base)
    n7 = sum("缺显式定义" in e for e in errs7)
    expect("控制组⑦ 深色主题继承深色值 → 不许报「缺显式定义」（防判据过严）",
           n7 == 0, f"误报 {n7} 条")

    print(f"\n合计 PASS {ok} / FAIL {fail}")
    return 0 if fail == 0 else 1


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--all", action="store_true", help="检查 tokens.css 里全部主题")
    ap.add_argument("--theme", help="只查一个主题 id")
    ap.add_argument("--json", action="store_true", help="输出机器可读结果")
    ap.add_argument("--selftest", action="store_true", help="跑控制组")
    ap.add_argument("--layer-file", default="",
                    help="覆盖补丁层路径（默认 ui/static/nj_ui_patch.css；传 none 关闭叠加，供反例使用）")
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
    # 内部编号：叠加运行期补丁层（nj_ui_patch.css 在 tokens.css 之后加载，实际生效的是它）
    if args.layer_file == "none":
        LAYER = Path("__disabled__")        # 显式关闭叠加（反例/回归用）
    elif args.layer_file:
        LAYER = Path(args.layer_file)
    else:
        LAYER = QUANT / "ui" / "static" / "nj_ui_patch.css"
    if LAYER.is_file():
        before = sum(len(v) for v in themes.values())
        themes = merge_layers(themes, LAYER.read_text(encoding="utf-8"))
        after = sum(len(v) for v in themes.values())
        print(f"[LAYER] 已叠加 {LAYER.name}：令牌 {before} → {after}，主题 {len(themes)} 套")
    else:
        print(f"[LAYER] 无补丁层 {LAYER}（按 tokens.css 单层判定）")
    if not args.all and not args.theme:
        print("用法：--all（全部主题） / --theme <id> / --selftest")
        return 2

    # 内部编号：必须带全局默认层，否则「主题漏定义 → 继承深色」永远查不出来
    if not COMMON.is_file():
        print(f"[BLOCKED] 读不到全局默认层 {COMMON} → 无法判断主题是否漏定义，不许当绿")
        return 2
    base = parse_global_base(COMMON.read_text(encoding="utf-8"))
    if not base:
        print(f"[BLOCKED] {COMMON} 里解析不到 :root 全局默认 → 不许当绿")
        return 2
    rc, rows, errs = check(themes, only=args.theme, base=base)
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
