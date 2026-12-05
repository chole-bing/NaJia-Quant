#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""生成「纳佳工作台 · 离线全站」。

作用：从正在运行的看板服务（默认 127.0.0.1:8877）抓取 GET 接口快照，把十屏
派生成**不依赖任何服务**的静态站点，双击 index.html 即可进入，侧栏十项全可点。

用法：
    python tools/build.py                       # 抓最新快照 + 重建十屏
    python tools/build.py --no-fetch            # 沿用现有 snapshot.js
    python tools/build.py --keep-pages          # 只更新数据，保留手改过的页面
    python tools/build.py --sync-assets         # 强制同步线上 css/js（会冲掉美术改动）

设计约束（改之前读完）：
 1. 快照存的是服务端**原始信封**（{ok, endpoint, data, ...}），不裁剪不改键。
    nav_common.js 的 api() 解 .data，这样离线与在线逐字节同构。
 2. 页面只做四类机械改动：资源路径相对化、页内跳转相对化、注入三件套（快照/
    shim/换肤）、加离线水印。**业务脚本一行不改**，避免与线上分叉。
 3. 导航的 href/key 映射在 assets/nav_common.js 副本里改，不在页面里改。
 4. 不 import 项目里的任何模块 —— 整个目录要能单独拷走。
 5. 护栏：assets/*.css 与已存在的页面默认都不覆盖；改动过就必须显式授权。
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import shutil
import subprocess
import sys
import urllib.request
from datetime import datetime
from pathlib import Path

HERE = Path(__file__).resolve().parent.parent   # offline-board/（build.py 在 tools/ 里，退两层）
ASSETS = HERE / "assets"
MANIFEST = HERE / ".build-manifest.json"

PROJ = Path(r"E:\Deepseek Harness Project\纳佳量化工作台")
SRC_STATIC = PROJ / "quant" / "ui" / "static"

# 十屏：源文件名 → 离线文件名（总览做首页）
PAGES = {
    "overview.html": "index.html",
    "mining.html": "mining.html",
    "convert.html": "convert.html",
    "pitch.html": "pitch.html",
    "risk.html": "risk.html",
    "review.html": "review.html",
    "params.html": "params.html",
    "admin.html": "admin.html",
    "trace.html": "trace.html",
    "help.html": "help.html",
}

# 线上路由 → 离线文件名（nav_common.js 的 NAV.href 与页面内联链接都按这个改）
HREF_MAP = {
    "/": "index.html",
    "/a": "mining.html", "/b": "convert.html", "/c": "pitch.html",
    "/d": "risk.html", "/e": "review.html",
    "/params": "params.html", "/admin": "admin.html",
    "/trace": "trace.html", "/help": "help.html",
}

# 线上 NAV.key → 离线文件名（currentKey() 从 file:// 路径反推 key 用）
KEY_BY_FILE = {
    "index": "", "mining": "a", "convert": "b", "pitch": "c", "risk": "d",
    "review": "e", "params": "params", "admin": "admin",
    "trace": "trace", "help": "help",
}

# 抓全部 GET；核心接口抓不到直接失败，其余 SKIP 不致命（页面会显示「无法判定」）
ENDPOINTS = [
    "/api/job", "/api/meta/enums", "/api/meta/health", "/api/meta/not_wired",
    "/api/theme/list", "/api/pref", "/api/provenance", "/api/overview",
    "/api/overview/analysis", "/api/ask", "/api/a/tasks", "/api/a/form",
    "/api/a/round", "/api/b/report", "/api/c/types", "/api/c/template",
    "/api/c/preview", "/api/d/config", "/api/d/orders", "/api/d/conflicts",
    "/api/e/report", "/api/e/interventions", "/api/admin/inspect",
    "/api/admin/pipeline", "/api/admin/params", "/api/runs",
    "/api/params/tiers", "/api/params/audit", "/api/params/explain",
    "/api/params/cutover", "/api/trace", "/api/trace/runs",
    "/api/probes/latest", "/api/loop/quality", "/api/c/methods",
    "/api/mining/tools", "/api/mining/pipeline", "/api/params/six",
    "/api/params/graph", "/api/factor/analyze", "/api/factor/series",
    "/api/exposure/levels", "/api/exposure/chain", "/api/actions/preflight",
]
CORE = {
    "/api/overview", "/api/loop/quality", "/api/probes/latest",
    "/api/theme/list", "/api/pref", "/api/job", "/api/meta/health",
    "/api/a/tasks", "/api/b/report", "/api/c/types", "/api/d/config",
    "/api/e/report", "/api/admin/inspect", "/api/trace", "/api/params/tiers",
}

# 静态资源：源文件 → 目标文件名。offline-theme.js 是包内自有的，不在复制表。
ASSETS_MAP = {
    "ui_common.css": "ui_common.css",
    "tokens.css": "tokens.css",
    "nav_common.js": "nav_common.js",
    "job_history.js": "job_history.js",
    "probe_banner.js": "probe_banner.js",
    "pkg_gate.js": "pkg_gate.js",
}


# --------------------------------------------------------------------------- 快照
def fetch_one(base: str, path: str, timeout: float = 10.0):
    req = urllib.request.Request(base.rstrip("/") + path,
                                 headers={"Accept": "application/json"})
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return json.loads(resp.read().decode("utf-8"))


def build_snapshot(base: str) -> dict:
    snap: dict = {}
    for path in ENDPOINTS:
        core = path in CORE
        try:
            body = fetch_one(base, path)
            snap[path] = body
            print(f"  [{'OK ' if body.get('ok') else 'WARN'}] {path}")
        except Exception as exc:                       # noqa: BLE001
            if core:
                raise SystemExit(
                    f"FAIL: 必需接口取不到 {path} ← {type(exc).__name__}: {exc}\n"
                    f"  离线全站不允许把核心数据静默留空；请确认 {base} 仍在运行。"
                )
            print(f"  [SKIP] {path} ← {type(exc).__name__}: {exc}")
    return snap


def write_snapshot(snap: dict) -> None:
    import datetime
    stamp = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    payload = json.dumps(snap, ensure_ascii=False, indent=0, sort_keys=True)
    payload = payload.replace("</", "<\\/")            # 防提前闭合 <script>
    body = (
        "/* 自动生成：tools/build.py —— 不要手改。\n"
        f"   快照时间：{stamp}\n"
        f"   接口数：{len(snap)}；键为 path（不含 query）。\n"
        "   值是服务端原始信封 {ok, endpoint, data, ...}，api() 会解包成 .data。 */\n"
        f"window.__NJ_SNAP__ = {payload};\n"
        f"window.__NJ_SNAP_AT__ = {json.dumps(stamp)};\n"
    )
    out = ASSETS / "snapshot.js"
    out.write_text(body, encoding="utf-8", newline="\n")
    print(f"  snapshot.js  {out.stat().st_size} B / {len(snap)} 接口 / {stamp}")


# --------------------------------------------------------------------------- 资源
def patch_nav(js: str) -> str:
    """改导航副本：相对 href、file:// 下的 currentKey、关掉需要后端的加载器。"""
    for old, new in HREF_MAP.items():
        needle = "href: '" + old + "'"
        if needle in js:
            js = js.replace(needle, "href: '" + new + "'")
        else:
            print(f"    [warn] NAV 里没找到 {needle}")
    js = js.replace('<a class="snav__brand" href="/"',
                    '<a class="snav__brand" href="index.html"')

    # currentKey()：线上靠 pathname（/a），file:// 下 pathname 是 /E:/.../mining.html
    pat = re.compile(r"  function currentKey\(\) \{.*?\n  \}", re.S)
    mapping = json.dumps(KEY_BY_FILE, ensure_ascii=False)
    repl = (
        "  function currentKey() {\n"
        "    // OFFLINE: file:// 下 pathname 带磁盘路径，改从文件名反推 NAV.key\n"
        "    var m = String((global.location && global.location.pathname) || '')\n"
        "      .split('/').pop().replace(/\\.html?$/, '');\n"
        f"    var M = {mapping};\n"
        "    return Object.prototype.hasOwnProperty.call(M, m) ? M[m] : '';\n"
        "  }"
    )
    if not pat.search(js):
        raise SystemExit("FAIL: nav_common.js 的 currentKey() 找不到，无法打离线补丁")
    js = pat.sub(repl, js, count=1)

    for call in ("    loadAsk();", "    loadTheme();"):
        if call in js:
            js = js.replace(call, "    /* " + call.strip() + "  [OFFLINE: 见 tools/build.py] */", 1)
    return js


def copy_assets(force: bool = False) -> None:
    """默认不覆盖已存在文件 —— assets/*.css 正是美术要改的东西。"""
    for src_name, dst_name in ASSETS_MAP.items():
        src = SRC_STATIC / src_name
        dst = ASSETS / dst_name
        if not src.exists():
            print(f"  [SKIP] 源资源缺失 {src}")
            continue
        if dst.exists() and not force:
            print(f"  {dst_name} 已存在 → 保留")
            continue
        shutil.copyfile(src, dst)
        print(f"  {src_name} → assets/{dst_name}")

    p = ASSETS / "nav_common.js"
    js = p.read_text(encoding="utf-8")
    if "OFFLINE: file://" not in js:                 # 补丁幂等
        js = patch_nav(js)
        p.write_text(js, encoding="utf-8", newline="\n")
        print("  nav_common.js 打补丁：相对 href / currentKey / 关 loadAsk+loadTheme")

    # 包内自有的换肤脚本永远随包更新（它不是美术的工作文件）
    print("  offline-theme.js 随包保留")


# --------------------------------------------------------------------------- 页面
def rel_hrefs(html: str) -> str:
    """页内跳转相对化：href="/d" → href="risk.html"，保留 #hash 与引号形式。"""
    def sub_q(m):
        path, tail = m.group(1), (m.group(2) or "")
        return 'href="' + HREF_MAP.get(path, path) + tail + '"'

    def sub_sq(m):
        path, tail = m.group(1), (m.group(2) or "")
        return "href='" + HREF_MAP.get(path, path) + tail + "'"

    html = re.sub(r'href="(/[a-z]*)(\#[^"]*)?"', sub_q, html)
    html = re.sub(r"href='(/[a-z]*)(\#[^']*)?'", sub_sq, html)
    return html


def watermark() -> str:
    return (
        '<div id="nj-offline-stamp" role="note"></div>\n'
        "<style>\n"
        "/* 离线版水印：可整段删除，不影响任何业务逻辑 */\n"
        "#nj-offline-stamp{position:fixed;right:14px;bottom:12px;z-index:60;"
        "font:500 11px/1.4 var(--mono,monospace);color:var(--t3,#7c8781);"
        "background:color-mix(in srgb,var(--card,#fff) 82%,transparent);"
        "border:1px solid var(--line2,rgba(0,0,0,.12));border-radius:999px;"
        "padding:4px 10px;backdrop-filter:blur(6px);pointer-events:none;opacity:.72}\n"
        "</style>\n"
        "<script>(function(){var el=document.getElementById('nj-offline-stamp');"
        "if(el)el.textContent='离线快照 · '+(window.__NJ_SNAP_AT__||'未知时间');})();</script>\n"
    )


def make_page(src_name: str, dst_name: str) -> str:
    src = SRC_STATIC / "pages" / src_name
    html = src.read_text(encoding="utf-8")

    html = html.replace('href="/static/', 'href="assets/')
    html = html.replace('src="/static/', 'src="assets/')
    html = rel_hrefs(html)

    # 标题标注
    m = re.search(r"<title>(.*?)</title>", html, re.S)
    if m and "离线版" not in m.group(1):
        html = html[:m.start(1)] + m.group(1) + " · 离线版" + html[m.end(1):]

    # 注入三件套：必须在本页任何业务脚本之前
    inject = (
        "<!-- 离线三件套：数据快照 + fetch 拦截 + 统一换肤（见 assets/ 下同名文件） -->\n"
        '<script src="assets/snapshot.js"></script>\n'
        '<script src="assets/offline-shim.js"></script>\n'
        '<script src="assets/offline-theme.js" defer></script>\n'
    )
    idx = html.find("<script ")
    if idx < 0:
        idx = html.rfind("</head>")
    if idx < 0:
        raise SystemExit(f"FAIL: {src_name} 找不到注入点")
    html = html[:idx] + inject + html[idx:]

    html = html.replace("</body>", watermark() + "</body>", 1)
    return html


def load_manifest() -> dict:
    if not MANIFEST.exists():
        return {}
    try:
        return json.loads(MANIFEST.read_text(encoding="utf-8"))
    except Exception:                                  # noqa: BLE001
        return {}


def hand_edited(names: list[str]) -> list[str]:
    mf = load_manifest()
    pages = mf.get("pages", {})
    out = []
    for name in names:
        p = HERE / name
        if pages.get(name) and p.exists():
            if hashlib.sha256(p.read_bytes()).hexdigest() != pages[name]:
                out.append(name)
    return out


def write_pages(pages: dict[str, str], skip: bool = False) -> None:
    mf = load_manifest()
    recorded = dict(mf.get("pages", {}))
    for dst, html in pages.items():
        out = HERE / dst
        if skip:
            print(f"  {dst} 保留")
            continue
        out.write_text(html, encoding="utf-8", newline="\n")
        recorded[dst] = hashlib.sha256(out.read_bytes()).hexdigest()
        print(f"  {dst}  {out.stat().st_size} B")
    # 记录构建时的 git 版本，供 scripts/deploy_board.py --check 对账（无 git 时留空）
    git_sha = ""
    try:
        r = subprocess.run(["git", "-C", str(PROJ), "rev-parse", "HEAD"],
                           capture_output=True, text=True, timeout=10)
        if r.returncode == 0:
            git_sha = (r.stdout or "").strip()
        else:
            print(f"  [警告] git rev-parse 失败 rc={r.returncode}: {(r.stderr or '').strip()[:120]}")
    except Exception as e:
        print(f"  [警告] 无法读取 git 版本: {type(e).__name__}: {e}")
    MANIFEST.write_text(json.dumps({"git_sha": git_sha, "built_at": datetime.now().strftime("%Y-%m-%dT%H:%M:%S"),
                                    "pages": recorded}, ensure_ascii=False,
                                   indent=2), encoding="utf-8")


# --------------------------------------------------------------------------- main
def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--base", default="http://127.0.0.1:8877")
    ap.add_argument("--no-fetch", action="store_true", help="沿用已有 snapshot.js")
    ap.add_argument("--keep-pages", action="store_true", help="只更新数据，保留手改过的十屏")
    ap.add_argument("--force", action="store_true", help="丢弃页面手工改动，强制重建")
    ap.add_argument("--sync-assets", action="store_true",
                    help="强制用线上版覆盖 assets css/js（会冲掉美术改动）")
    args = ap.parse_args()

    print("[1/4] 静态资源")
    copy_assets(force=args.sync_assets)

    print("[2/4] 数据快照")
    if args.no_fetch:
        if not (ASSETS / "snapshot.js").exists():
            raise SystemExit("FAIL: --no-fetch 但 assets/snapshot.js 不存在")
        print("  跳过抓取，沿用现有 snapshot.js")
    else:
        write_snapshot(build_snapshot(args.base))

    edited = hand_edited(list(PAGES.values()))
    if args.keep_pages:
        skip = True
    elif edited and not args.force:
        raise SystemExit(
            "FAIL: 以下页面已被手工改过，拒绝覆盖：\n  " + "\n  ".join(edited) +
            "\n  → 只更新数据：加 --keep-pages\n  → 确认丢弃改动：加 --force"
        )
    else:
        skip = False

    print("[3/4] 十屏派生")
    built = {}
    for src, dst in PAGES.items():
        if skip and (HERE / dst).exists():
            continue
        built[dst] = make_page(src, dst)
    write_pages(built, skip=skip)

    print("[4/4] 完成")
    print(f"  十屏 {len(PAGES)} 个 / 快照 {len((ASSETS/'snapshot.js').read_text(encoding='utf-8'))} 字符")
    print("  双击 index.html 进入（file:// 可用，无需服务）")
    return 0


if __name__ == "__main__":
    sys.exit(main())
