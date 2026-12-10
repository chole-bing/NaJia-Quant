#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""K8 · 幽灵 CSS 变量扫描（内部编号⑥ · 老板 2026-12-10 10:06 二次取证）

背景（真实事故，不是假想）：
  说明页「参数分组芯片」在深海蓝/青柠/霓虹三个深色主题下变成一排白底白字空白胶囊，
  实测对比度 ink 1.09:1 / ocean 1.09:1 / neon 1.02:1。根因不是配色方案，是一个
  **从未定义过的变量名**：

      help.html:326  chip.style.cssText = '...;background:var(--bg-2,#f6f6f6)'
      全站 3 个 CSS 里从来没有 --bg-2（真变量 --bg2，芯片专用 --chip-bg）

  于是兜底值 #f6f6f6 恒定生效（浅色块），而该芯片又没设 color，文字继承深色主题的
  浅色 → 白底白字。同一个病全站 6 处：help.html:326/212、overview.html:254、
  params.html:2034/2057/2106。

判据（静态可判，不靠肉眼）：
  defined = 所有 .css/.html/.js 里出现的 `--xxx:` 声明名（含 style="--x:1" 与 setProperty）
  usage   = 所有 var(--xxx[, fallback]) 引用
  幽灵    = usage - defined - 逐元素内联白名单
  分级    ：
    blocker : 幽灵 + 浅色兜底（#fff/#f6f6f6/#fafafa…）→ 深色主题下必然白底白字/白块
    major   : 幽灵 + 兜底为空 → 整条声明失效
    minor   : 幽灵 + 变量兜底或透明兜底 → 语义可能仍对，但引用名是错的

退出码：0 通过 / 1 有幽灵（blocker/major）/ 2 无法判定（目录不存在或 0 个文件，绝不当绿）

用法：
  .venv/Scripts/python.exe scripts/check_css_vars.py                 # 扫 ui/static
  .venv/Scripts/python.exe scripts/check_css_vars.py --root <dir> --json out.json
  .venv/Scripts/python.exe scripts/check_css_vars.py --selftest      # 5 组控制组
"""
from __future__ import annotations

import argparse
import json
import re
import sys
import tempfile
from pathlib import Path

QUANT = Path(__file__).resolve().parents[1]
DEFAULT_ROOT = QUANT / "ui" / "static"

SUFFIX = (".css", ".html", ".js")
# 浅色兜底：深色主题下必然形成浅色块
LIGHT = {"#fff", "#ffffff", "#fafafa", "#f6f6f6", "#f5f5f5", "#f8f8f8",
         "#fbfaf7", "#fffdf8", "#f4f4f5", "white", "#eee", "#eeeeee", "#f0f0f0"}
# 由 JS/CSS 逐元素内联定义、静态扫描看不到 :root 声明的变量（本项目实际用到的不多）
INLINE_WHITELIST: set[str] = set()
VAR_RE = re.compile(r"var\(\s*(--[A-Za-z0-9_-]+)\s*(?:,\s*([^()]*(?:\([^()]*\)[^()]*)*))?\)")
DEF_RE = re.compile(r"(--[A-Za-z0-9_-]+)\s*:")


COMMENT_RE = re.compile(r"/\*.*?\*/|<!--.*?-->|(?<![:\w])//[^\n]*", re.S)


def strip_comments(text: str) -> str:
    """注释里的 var() 不是活声明，不许算幽灵（否则「文档里提一句」就被判红）。

    这不是放宽判据：CG6 控制组证明「注释里不报 / 注释外必报」两侧都对。
    替换成等长空白而非删除，保证行号不变（站点定位要按行号读）。
    """
    return COMMENT_RE.sub(lambda m: re.sub(r"[^\n]", " ", m.group(0)), text)


PROBE_SKIPPED: list[str] = []


def _iter_files(root: Path):
    PROBE_SKIPPED.clear()
    for p in sorted(root.rglob("*")):
        if not p.is_file() or p.suffix.lower() not in SUFFIX:
            continue
        # 备份/归档不进判据：它们不是线上被加载的资产
        if any(part.startswith("_bak") or part == "_archive" for part in p.parts):
            continue
        if p.name.startswith("_bak"):
            continue
        # 反例夹具不进判据：_probe_*.html 是**故意写坏**的控制组（要复刻
        # 「var(--bg-2,#f6f6f6) → 白底白字」的事故现场，证明量法能抓到病）。
        # 把体温计插进冰水然后宣布病人退烧，是这套项目里最典型的自欺。
        # CG7 控制组保证：同一幽灵出现在非探针文件里仍然必红。
        if p.name.startswith("_probe_"):
            PROBE_SKIPPED.append(str(p.relative_to(root)).replace("\\", "/"))
            continue
        yield p


def collect(root: Path):
    files = list(_iter_files(root))
    defined: set[str] = set()
    inline: set[str] = set()
    for p in files:
        txt = strip_comments(p.read_text(encoding="utf-8-sig", errors="ignore"))
        for m in DEF_RE.finditer(txt):
            defined.add(m.group(1))
            head = txt[max(0, m.start() - 48):m.start()]
            if "style=" in head or "style='" in head or 'style="' in head:
                inline.add(m.group(1))
        for m in re.finditer(r"setProperty\(\s*[\"'](--[A-Za-z0-9_-]+)", txt):
            inline.add(m.group(1))
    return files, defined, inline


def _sev(fallbacks: set[str]) -> str:
    flat = " ".join(sorted(fallbacks)).lower()
    if any(light in flat for light in LIGHT):
        return "blocker"
    if "" in fallbacks:
        return "major"
    return "minor"


def scan(root: Path):
    files, defined, inline = collect(root)
    if not files:
        return None
    ghosts: dict[str, dict] = {}
    for p in files:
        txt = strip_comments(p.read_text(encoding="utf-8-sig", errors="ignore"))
        for m in VAR_RE.finditer(txt):
            name = m.group(1)
            if name in defined or name in inline or name in INLINE_WHITELIST:
                continue
            fb = (m.group(2) or "").strip()
            ln = txt[:m.start()].count("\n") + 1
            g = ghosts.setdefault(name, {"name": name, "count": 0, "fallbacks": {}, "sites": []})
            g["count"] += 1
            g["fallbacks"][fb] = g["fallbacks"].get(fb, 0) + 1
            g["sites"].append("%s:%d" % (p.relative_to(root).as_posix(), ln))
    out = []
    for g in ghosts.values():
        g["severity"] = _sev(set(g["fallbacks"]))
        out.append(g)
    order = {"blocker": 0, "major": 1, "minor": 2}
    out.sort(key=lambda x: (order.get(x["severity"], 3), -x["count"]))
    return {
        "root": str(root),
        "files": len(files),
        "css_files": len([p for p in files if p.suffix.lower() == ".css"]),
        "defined_count": len(defined),
        "inline_whitelist": sorted(inline | INLINE_WHITELIST),
        "ghosts": out,
        "ghost_count": len(out),
        "blocker": [g["name"] for g in out if g["severity"] == "blocker"],
        "major": [g["name"] for g in out if g["severity"] == "major"],
        "minor": [g["name"] for g in out if g["severity"] == "minor"],
    }


def run_real(root: Path, as_json: str) -> int:
    rep = scan(root)
    if rep is None:
        print(f"[FATAL] {root} 下没有任何 .css/.html/.js → 无法判定（不许当绿）")
        return 2
    print("=== K8 幽灵 CSS 变量扫描 ===")
    print(f"扫描根 {rep['root']} · 文件 {rep['files']} 个（css {rep['css_files']}）"
          f" · 已定义变量 {rep['defined_count']} 个")
    if PROBE_SKIPPED:
        print(f"反例夹具 {len(PROBE_SKIPPED)} 个（故意含缺陷，不计入判据）：{PROBE_SKIPPED}")
    if not rep["ghosts"]:
        print("[PASS] 无幽灵变量：所有 var(--x) 都能在已定义集合里找到")
        print("RESULT=PASS 0 幽灵")
        if as_json:
            Path(as_json).write_text(json.dumps(rep, ensure_ascii=False, indent=2), encoding="utf-8")
        return 0
    for g in rep["ghosts"]:
        fbs = ", ".join(f"{k or '(空)'}×{v}" for k, v in g["fallbacks"].items())
        print(f"[{g['severity'].upper():7s}] {g['name']} ×{g['count']} 兜底[{fbs}]")
        for s in g["sites"][:8]:
            print(f"          {s}")
        if len(g["sites"]) > 8:
            print(f"          …另 {len(g['sites']) - 8} 处")
    hard = len(rep["blocker"]) + len(rep["major"])
    print(f"RESULT={'FAIL' if hard else 'WARN'} blocker={len(rep['blocker'])} "
          f"major={len(rep['major'])} minor={len(rep['minor'])}")
    if as_json:
        Path(as_json).write_text(json.dumps(rep, ensure_ascii=False, indent=2), encoding="utf-8")
    return 1 if hard else 0


# ---------------------------------------------------------------- 控制组
def _write(p: Path, s: str) -> None:
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(s, encoding="utf-8")


def run_selftest() -> int:
    """5 组控制组：真数据 / 空输入 / 注入必红 / 正常引用零误报 / 内联白名单不误报。

    铁律：控制组必须同时含真数据与空输入，不许空输入把真 bug 掩盖成绿。
    """
    groups = []
    tmp = Path(tempfile.mkdtemp(prefix="k8_"))

    # CG1 真数据：扫项目 ui/static，必须能给出「扫过多少文件」而不是空转
    real = scan(DEFAULT_ROOT)
    if real is None:
        groups.append(("CG1 真数据可扫", False, "扫不到任何文件"))
    else:
        groups.append(("CG1 真数据可扫", real["files"] >= 10,
                       f"files={real['files']} defined={real['defined_count']} ghosts={real['ghost_count']}"))

    # CG2 空输入：空目录必须返回 None（exit 2），不许当绿
    empty = tmp / "empty"
    empty.mkdir(parents=True, exist_ok=True)
    groups.append(("CG2 空输入必判无法判定", scan(empty) is None, "scan()=None → exit 2"))

    # CG3 注入 --not-exist-xyz：必须被抓到，且带浅色兜底判 blocker
    inj = tmp / "inj"
    _write(inj / "a.css", ":root{--real:1px}\n.x{background:var(--not-exist-xyz,#f6f6f6)}\n")
    r3 = scan(inj)
    hit = [g for g in (r3 or {}).get("ghosts", []) if g["name"] == "--not-exist-xyz"]
    groups.append(("CG3 注入幽灵必红(blocker)", bool(hit) and hit[0]["severity"] == "blocker",
                   f"{hit[0]['severity'] if hit else 'MISS'}"))

    # CG4 正常引用零误报
    good = tmp / "good"
    _write(good / "b.css", ":root{--a:#111;--b:#222}\n.y{color:var(--a);background:var(--b)}\n")
    r4 = scan(good)
    groups.append(("CG4 正常引用零误报", (r4 or {}).get("ghost_count") == 0,
                   f"ghosts={(r4 or {}).get('ghost_count')}"))

    # CG5 逐元素内联定义不误报（style="--x:1" / setProperty）
    inl = tmp / "inl"
    _write(inl / "c.html", '<div style="--pct:42%">x</div><script>el.style.setProperty("--h","3px")</script>'
                           "<style>.z{width:var(--pct);height:var(--h)}</style>")
    r5 = scan(inl)
    groups.append(("CG5 内联定义不误报", (r5 or {}).get("ghost_count") == 0,
                   f"ghosts={(r5 or {}).get('ghost_count')}"))

    # CG6 注释里不报 / 注释外必报（两侧都要对，证明剥注释没把判据弄瞎）
    cmt = tmp / "cmt"
    _write(cmt / "d.css", "/* 文档里提一句 var(--ghost-in-comment,#fff) 不算活声明 */\n"
                         ":root{--real:1px}\n.ok{color:var(--real)}\n")
    r6 = scan(cmt)
    groups.append(("CG6a 注释内幽灵不误报", (r6 or {}).get("ghost_count") == 0,
                   f"ghosts={(r6 or {}).get('ghost_count')}"))
    _write(cmt / "e.css", ".live{background:var(--ghost-in-comment,#fff)}\n")
    r6b = scan(cmt)
    groups.append(("CG6b 注释外同一幽灵必红", any(g["name"] == "--ghost-in-comment"
                                                for g in (r6b or {}).get("ghosts", [])),
                   f"ghosts={[(g['name'], g['severity']) for g in (r6b or {}).get('ghosts', [])]}"))

    # CG7 探针排除的两侧都要对：探针里的缺陷不报，同一缺陷挪到正式文件必报
    pr = tmp / "probe"
    _write(pr / "ok.css", ":root{--a:#111}\n.k{color:var(--a)}\n")
    _write(pr / "_probe_fixture.html",
           '<div style="background:var(--bg-2,#f6f6f6)">旧写法复刻</div>')
    r7 = scan(pr)
    groups.append(("CG7a 探针夹具不计入判据", (r7 or {}).get("ghost_count") == 0,
                   f"ghosts={(r7 or {}).get('ghost_count')} skipped={len(PROBE_SKIPPED)}"))
    _write(pr / "real.css", ".live{background:var(--bg-2,#f6f6f6)}\n")
    r7b = scan(pr)
    groups.append(("CG7b 同一幽灵挪出探针必红",
                   any(g["name"] == "--bg-2" for g in (r7b or {}).get("ghosts", [])),
                   f"ghosts={[(g['name'], g['severity']) for g in (r7b or {}).get('ghosts', [])]}"))

    print("=== check_css_vars 控制组 ===")
    for name, ok, detail in groups:
        print(f"[{'PASS' if ok else 'FAIL'}] {name} | {detail}")
    ok = all(g[1] for g in groups)
    print(f"RESULT={'PASS' if ok else 'FAIL'} {sum(1 for g in groups if g[1])}/{len(groups)}")
    return 0 if ok else 1


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", default=str(DEFAULT_ROOT))
    ap.add_argument("--json", default="")
    ap.add_argument("--selftest", action="store_true")
    a = ap.parse_args()
    if a.selftest:
        return run_selftest()
    return run_real(Path(a.root), a.json)


if __name__ == "__main__":
    raise SystemExit(main())
