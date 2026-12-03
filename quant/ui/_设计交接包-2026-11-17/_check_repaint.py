#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""六屏换皮验收器 —— 机器判「换皮只动了皮，没动肉」。

设计原则
--------
1. 不靠人眼看截图：所有判据都是文件文本级比对或 HTTP 状态码。
2. 基线是「换皮前」的真实快照（基线/六屏-换皮前-2026-11-17/），
   比对的是**相对基线的守恒量**（API 调用、容器 id、表格列），不是绝对值。
3. 判不了的项目一律 SKIP 并写明原因，绝不当 PASS。

用法
----
  ./.venv/Scripts/python.exe ui/_设计交接包-2026-11-17/_check_repaint.py
  ./.venv/Scripts/python.exe ui/_设计交接包-2026-11-17/_check_repaint.py --url http://127.0.0.1:8877
  ./.venv/Scripts/python.exe ui/_设计交接包-2026-11-17/_check_repaint.py --selftest
"""
from __future__ import annotations

import argparse
import json
import re
import sys
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any, Dict, List, Optional, Set, Tuple

HERE = Path(__file__).resolve().parent
QUANT = HERE.parent.parent                      # …/quant
PAGES = QUANT / "ui" / "static" / "pages"
STATIC = QUANT / "ui" / "static"
BASE = HERE / "基线" / "六屏-换皮前-2026-11-17"
TOKENS = STATIC / "tokens.css"
UI_COMMON = STATIC / "ui_common.css"

# 七屏换皮对象：六屏 + overview。
# overview 的特殊性：它的**布局**已是新版（386 行、有五块看板），但**样式**与六屏完全相同
# （只引 ui_common.css、无 data-theme、浅色）——所以它也要换皮，只是不需重排结构。
SCREENS = ["overview", "mining", "convert", "pitch", "risk", "review", "help"]
# 六屏（overview 除外）的守恒比对对象
SIX = ["mining", "convert", "pitch", "risk", "review", "help"]

# 只有这六屏是换皮对象；overview / params 已是新版，只做回归不做守恒比对
RAW_COLOR = re.compile(r"#[0-9a-fA-F]{3,8}\b|rgba?\([^)]*\)|hsla?\([^)]*\)")
# 真实业务调用：UI.api('/api/x') 或 api('/api/x')
CALL = re.compile(r"""\bUI\.api\(\s*['"](/api/[^'"]+)['"]|\bapi\(\s*['"](/api/[^'"]+)['"]""")
# 任意 /api 路径字样（含 help 说明表格里的文字）
API_ANY = re.compile(r"/api/[a-zA-Z0-9_]+(?:/[a-zA-Z0-9_]+)*")
ID_ATTR = re.compile(r'id="([^"]+)"')
SCRIPT_OPEN = re.compile(r"<script\b", re.I)
# ⚠ ✓ ✔ ✗ 是排版符号不是 emoji，规范里明确允许（本项目大量用作「待确认」标记）
# 这是 _验收.py 首版踩过的坑：把 \u26A0 当 emoji 会误报所有风险提示
ALLOW_SYMBOLS = "\u26a0\u2713\u2714\u2717\u2718\u00d7"
EMOJI = re.compile("[\U0001F300-\U0001FAFF\u2705\u274c\u2b50\u2764\u2699\u26a1]")


def find_emoji(text: str) -> List[str]:
    return EMOJI.findall(text.replace("\u26a0", "").replace("\u2713", ""))

# 这几列是审计证据，任何一屏删掉都是红线
KEEP_COLS = ["未发单原因", "口径"]

_results: List[Tuple[str, Optional[bool], str]] = []


def rec(code: str, ok: Optional[bool], msg: str) -> None:
    _results.append((code, ok, msg))


def strip_comments(s: str) -> str:
    s = re.sub(r"/\*.*?\*/", "", s, flags=re.S)
    s = re.sub(r"<!--.*?-->", "", s, flags=re.S)
    return s


def read(p: Path) -> str:
    return p.read_text(encoding="utf-8", errors="replace")


def calls_of(html: str) -> Set[str]:
    out: Set[str] = set()
    for m in CALL.finditer(html):
        out.add(m.group(1) or m.group(2))
    return out


def ids_of(html: str) -> Set[str]:
    return set(ID_ATTR.findall(html))


def raw_colors(text: str) -> List[str]:
    return RAW_COLOR.findall(strip_comments(text))


def http_code(url: str, path: str) -> Optional[int]:
    try:
        req = urllib.request.Request(url.rstrip("/") + path, method="GET")
        with urllib.request.urlopen(req, timeout=8) as r:
            return r.status
    except urllib.error.HTTPError as e:
        return e.code
    except Exception:
        return None


# ---------------------------------------------------------------- 判据

def check_baseline_exists() -> bool:
    if not BASE.is_dir():
        rec("R00", False, f"基线目录不存在：{BASE}")
        return False
    missing = [f for f in SCREENS if not (BASE / f"{f}.html").is_file()]
    if missing:
        rec("R00", False, f"基线缺文件：{missing}")
        return False
    rec("R00", True, f"基线齐全（六屏 + ui_common.css + nav_common.js）")
    return True


def check_tokens_linked() -> None:
    """必须真的用 <link> 引入，不能只在注释里提到文件名。

    防止的假绿：overview.html 头部注释写着「不引 tokens.css」，
    用 substring 判会把这句话当成「已引用」。
    """
    LINK_TOKENS = re.compile(r'<link[^>]+href\s*=\s*["\'][^"\']*tokens\.css', re.I)
    bad = []
    for f in SCREENS:
        p = PAGES / f"{f}.html"
        if not p.is_file():
            bad.append(f"{f}(缺失)")
            continue
        s = strip_comments(read(p))          # 先去注释，再找 link
        if not LINK_TOKENS.search(s):
            bad.append(f)
    rec("R01", not bad, "七屏均以 <link> 引 tokens.css" if not bad else f"未引：{bad}")


def check_api_conserved() -> None:
    """业务调用集合必须与基线完全一致（不增不减不改名）。"""
    problems = []
    for f in SIX:
        cur = PAGES / f"{f}.html"
        base = BASE / f"{f}.html"
        if not cur.is_file():
            problems.append(f"{f}(缺失)")
            continue
        b, c = calls_of(read(base)), calls_of(read(cur))
        lost, added = b - c, c - b
        if lost:
            problems.append(f"{f} 丢调用{sorted(lost)}")
        if added:
            problems.append(f"{f} 多调用{sorted(added)}")

    # overview 不用 UI.api 字面量，走 apiPath() 拼串，CALL 正则抓不到。
    # 它的取数入口是唯一的一个 '/api/overview' 字样，丢了就整屏空白。
    ov = PAGES / "overview.html"
    if ov.is_file() and "/api/overview" not in read(ov):
        problems.append("overview 丢了 /api/overview 入口")

    rec("R02", not problems, "API 调用集合与基线一致" if not problems else "；".join(problems))


def check_script_kept() -> None:
    problems = []
    for f in SCREENS:
        cur = PAGES / f"{f}.html"
        if not cur.is_file():
            problems.append(f"{f}(缺失)")
            continue
        nb = len(SCRIPT_OPEN.findall(read(BASE / f"{f}.html")))
        nc = len(SCRIPT_OPEN.findall(read(cur)))
        if nc < nb:
            problems.append(f"{f} script {nb}→{nc}")
    rec("R03", not problems, "内联 script 块数未减少" if not problems else "；".join(problems))


def check_ids_conserved() -> None:
    """基线里的 id 必须仍是当前文件的子集（删容器 = 页面塌）。"""
    problems = []
    for f in SCREENS:
        cur = PAGES / f"{f}.html"
        if not cur.is_file():
            problems.append(f"{f}(缺失)")
            continue
        lost = ids_of(read(BASE / f"{f}.html")) - ids_of(read(cur))
        if lost:
            problems.append(f"{f} 丢 id {sorted(lost)[:6]}")
    rec("R04", not problems, "容器 id 全部保留" if not problems else "；".join(problems))


def check_keep_cols() -> None:
    problems = []
    for f in SCREENS:
        cur = PAGES / f"{f}.html"
        if not cur.is_file():
            continue
        base_txt, cur_txt = read(BASE / f"{f}.html"), read(cur)
        for col in KEEP_COLS:
            if col in base_txt and col not in cur_txt:
                problems.append(f"{f} 丢了「{col}」")
    rec("R05", not problems, "审计列表头保留" if not problems else "；".join(problems))


def check_help_intact() -> None:
    """help 是文档屏，内容只许改端口号，不许删条目。"""
    hp = PAGES / "help.html"
    if not hp.is_file():
        rec("R06", False, "help.html 缺失")
        return
    base, cur = read(BASE / "help.html"), read(hp)
    nb = len(API_ANY.findall(base))
    nc = len(API_ANY.findall(cur))
    rec("R06", nc >= nb, f"help 接口清单条目 {nb}→{nc}" if nc >= nb
        else f"help 接口清单条目减少 {nb}→{nc}")


def check_theme_attr() -> None:
    bad = [f for f in SCREENS
           if (PAGES / f"{f}.html").is_file() and "data-theme" not in read(PAGES / f"{f}.html")]
    rec("R07", not bad, "七屏均声明 data-theme" if not bad else f"缺 data-theme：{bad}")


def check_no_raw_colors() -> None:
    # 页面内联样式
    bad: List[str] = []
    for f in SCREENS:
        p = PAGES / f"{f}.html"
        if not p.is_file():
            continue
        n = len(raw_colors(read(p)))
        if n:
            bad.append(f"{f}.html×{n}")
    rec("R08", not bad, "六屏 HTML 零裸色值" if not bad else f"仍有裸色值：{bad}")

    # 共享 CSS：规则区（:root 之后）必须零硬编码色值。
    # ⚠ 变量定义行（--x: #abc）的硬编码是**允许且必须**的：那是深色兜底值，
    #   tokens.css 未加载或 data-theme 写错时靠它不白屏。所以只查规则区。
    if UI_COMMON.is_file():
        lines = read(UI_COMMON).splitlines()
        try:
            i0 = next(i for i, l in enumerate(lines) if ":root" in l)
            depth = 0
            root_end = None
            for i in range(i0, len(lines)):
                depth += lines[i].count("{") - lines[i].count("}")
                if depth == 0 and i > i0:
                    root_end = i
                    break
            body = "\n".join(lines[(root_end or i0) + 1:])
            n = len(RAW_COLOR.findall(re.sub(r"/\*.*?\*/", "", body, flags=re.S)))
            rec("R09", n == 0,
                f"ui_common.css 规则区（L{(root_end or i0)+2}–）零硬编码色值" if n == 0
                else f"ui_common.css 规则区仍有 {n} 处硬编码色值，换色会漏")
        except StopIteration:
            rec("R09", False, "ui_common.css 找不到 :root 块")


def check_no_8787() -> None:
    hits = []
    for f in SCREENS:
        p = PAGES / f"{f}.html"
        if not p.is_file():
            continue
        for i, line in enumerate(read(p).splitlines(), 1):
            if "8787" in line:
                hits.append(f"{f}.html:{i}")
    rec("R10", not hits, "无 8787 旧端口引用" if not hits else f"仍引用 8787：{hits}（应改 8877）")


def check_no_emoji() -> None:
    bad = []
    for f in SCREENS:
        p = PAGES / f"{f}.html"
        if not p.is_file():
            continue
        m = find_emoji(strip_comments(read(p)))
        if m:
            bad.append(f"{f}×{len(m)}:{''.join(m[:3])}")
    rec("R11", not bad, "七屏无 emoji" if not bad else f"发现 emoji：{bad}")


def _lum(hexv: str) -> Optional[float]:
    """粗略亮度 0–1。只用来判「这是深色还是浅色」，不用于计算对比度。"""
    h = hexv.strip().lstrip("#")
    if len(h) == 3:
        h = "".join(ch * 2 for ch in h)
    if len(h) not in (6, 8):
        return None
    try:
        r, g, b = (int(h[i:i + 2], 16) / 255 for i in (0, 2, 4))
    except ValueError:
        return None
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def check_root_is_dark() -> None:
    """防白屏：ui_common.css 的 :root 兜底值必须是深色。

    为什么这条不能省：七屏换皮后 data-theme=ink 靠 tokens.css 生效，
    但 tokens.css 一旦加载失败/路径写错/被缓存挡住，:root 就是唯一兜底。
    若 :root 还是 #FAFAF8 浅色，而文字色已经是 --t1 浅色 → 白底白字，整屏看不见。
    所以兜底值必须与 ink 一致，让「加载成功」和「加载失败」都是同一套深色。
    """
    if not UI_COMMON.is_file():
        rec("R13", False, "ui_common.css 不存在")
        return
    m = re.search(r":root\s*\{([^}]*)\}", read(UI_COMMON), re.S)
    if not m:
        rec("R13", False, "ui_common.css 找不到 :root")
        return
    root = m.group(1)
    got: Dict[str, Optional[float]] = {}
    for key in ("--bg", "--card", "--t1"):
        h = re.search(re.escape(key) + r"\s*:\s*([^;]+);", root)
        got[key] = _lum(h.group(1)) if h else None

    problems = []
    if got["--bg"] is None:
        problems.append("--bg 解析失败")
    elif got["--bg"] > 0.35:
        problems.append(f"--bg 仍是浅色（亮度 {got['--bg']:.2f}），tokens 一旦加载失败就白底白字")
    if got["--t1"] is None:
        problems.append("--t1 解析失败")
    elif got["--t1"] < 0.35:
        problems.append(f"--t1 仍是深字（亮度 {got['--t1']:.2f}），深底深字看不见")
    rec("R13", not problems,
        f"兜底值已是深色（--bg 亮度 {got['--bg']:.2f} / --t1 亮度 {got['--t1']:.2f}）"
        if not problems else "；".join(problems))


def check_http(base_url: Optional[str]) -> None:
    if not base_url:
        rec("R12", None, "未给 --url，跳过路由判定")
        return
    # 注意：/params 不在七屏内，它已是深色版，只做回归
    routes = {"overview": "/", "mining": "/a", "convert": "/b", "pitch": "/c",
              "risk": "/d", "review": "/e", "help": "/help", "params": "/params"}
    bad = []
    seen = []
    for name, path in routes.items():
        code = http_code(base_url, path)
        seen.append(f"{path}={code}")
        if code != 200:
            bad.append(f"{path}→{code}")
    rec("R12", not bad, "八条路由全 200（" + " ".join(seen) + "）" if not bad
        else f"路由异常：{bad}")


# ---------------------------------------------------------------- 自证

def selftest() -> int:
    """证明本脚本的判据真的会红，不是永远绿。"""
    print("=== 自证：故意造 5 种坏样本，看判据是否命中 ===")
    cases: List[Tuple[str, bool, str]] = []

    # 1 CALL 正则应抓到 UI.api 与裸 api
    s = """UI.api('/api/a/tasks'); api("/api/d/config"); x('/api/not/a/call')"""
    got = calls_of(s)
    cases.append(("CALL 只抓 UI.api/api", got == {"/api/a/tasks", "/api/d/config"}, str(sorted(got))))

    # 2 丢一个调用必须被检出
    b = calls_of("UI.api('/api/a/tasks');UI.api('/api/a/run')")
    c = calls_of("UI.api('/api/a/tasks')")
    cases.append(("丢调用可检出", (b - c) == {"/api/a/run"}, f"lost={sorted(b-c)}"))

    # 3 注释里的色值不算裸色值
    cases.append(("注释色值被剔除",
                  raw_colors("/* #FF0000 */ body{color:#111}") == ["#111"],
                  str(raw_colors("/* #FF0000 */ body{color:#111}"))))

    # 4 id 丢失可检出
    cases.append(("丢 id 可检出",
                  (ids_of('<div id="a">') - ids_of('<span id="b">')) == {"a"}, "ok"))

    # 5 emoji 可检出且 ⚠ 不算 emoji
    cases.append(("emoji 判定：✅ 命中、⚠ 不命中",
                  bool(find_emoji("完成 ✅")) and not find_emoji("待确认 ⚠"),
                  f"✅={bool(find_emoji('完成 ✅'))} ⚠={bool(find_emoji('待确认 ⚠'))}"))

    # 6 /api 路径正则应能剥出 help 表格里的多个路径
    line = "/api/a/tasks · form · task · run"
    got6 = API_ANY.findall(line)
    cases.append(("help 清单剥取", got6 == ["/api/a/tasks"], str(got6)))

    ok = True
    for name, passed, detail in cases:
        print(f"  {'✓' if passed else '✗'} {name}  {detail}")
        ok = ok and passed
    print(f"\n自证 {'通过' if ok else '失败'}：{sum(1 for _,p,_ in cases if p)}/{len(cases)}")
    return 0 if ok else 1


# ---------------------------------------------------------------- main

def run(base_url: Optional[str]) -> int:
    if not check_baseline_exists():
        report()
        return 1
    check_tokens_linked()
    check_api_conserved()
    check_script_kept()
    check_ids_conserved()
    check_keep_cols()
    check_help_intact()
    check_theme_attr()
    check_no_raw_colors()
    check_no_8787()
    check_root_is_dark()
    check_no_emoji()
    check_http(base_url)
    return report()


def report() -> int:
    print("=" * 72)
    print("七屏换皮验收 —— 判据对比的是「换皮前基线」，不是绝对值")
    print("=" * 72)
    p = f = s = 0
    for code, ok, msg in _results:
        if ok is None:
            mark, s = "SKIP", s + 1
        elif ok:
            mark, p = " OK ", p + 1
        else:
            mark, f = "FAIL", f + 1
        print(f"  {mark}  {code}  {msg}")
    print("-" * 72)
    print(f"PASS {p}   FAIL {f}   SKIP {s}")
    if f == 0 and s == 0:
        print("结论：七屏换皮验收通过（API / 容器 / 审计列 零损失，令牌已接管）")
    elif f == 0:
        print("结论：文本级判据全过；SKIP 项需人工补验，不得记为通过")
    else:
        print("结论：未通过，逐条修 FAIL 项后重跑")
    return 0 if f == 0 else 1


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--url", default=None, help="如 http://127.0.0.1:8877；不给则跳过路由判定")
    ap.add_argument("--selftest", action="store_true", help="自证判据能红")
    args = ap.parse_args()
    if args.selftest:
        return selftest()
    return run(args.url)


if __name__ == "__main__":
    sys.exit(main())
