#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""生成「纳佳看板 · 离线版」。

作用：从正在运行的看板服务（默认 127.0.0.1:8877）抓一份 API 快照，并把
总览页 + 静态资源派生成一个**不依赖任何服务、双击 index.html 就能看**的目录。

用法：
    python tools/build.py                 # 抓最新快照并重建
    python tools/build.py --base http://127.0.0.1:8877
    python tools/build.py --no-fetch      # 只重建页面/资源，沿用已有 snapshot.js

设计约束（改的时候别破坏）：
 1. 快照存的是**服务端原始信封**（{ok, endpoint, data, ...}），不做任何裁剪或
    改键。这样 nav_common.js 的 api() 解包逻辑与在线时逐字节一致。
 2. index.html 只做三件事：改资源路径为相对、注入 snapshot+shim、去掉单屏用不
    上的导航壳。页面自身的业务脚本一行不改 —— 免得以后与线上版本分叉。
 3. 不 import 项目里的任何模块。这个目录要能被单独拷走。
"""
from __future__ import annotations

import argparse
import hashlib
import json
import shutil
import sys
import urllib.request
from pathlib import Path

HERE = Path(__file__).resolve().parent.parent   # offline-board/（build.py 在 tools/ 里，退两层）
ROOT = HERE.parent
ASSETS = HERE / "assets"
MANIFEST = HERE / ".build-manifest.json"        # 记录上次生成的 index.html 指纹，防手改被静默覆盖

PROJ = Path(r"E:\Deepseek Harness Project\纳佳量化工作台")
SRC_STATIC = PROJ / "quant" / "ui" / "static"

# 离线包需要哪些接口快照：路径 → 是否必需
ENDPOINTS = {
    "/api/overview": True,
    "/api/loop/quality": True,
    "/api/probes/latest": True,
    "/api/meta/health": False,
    "/api/meta/not_wired": False,
    "/api/theme/list": False,
    "/api/pref": False,
    "/api/job": False,
    "/api/a/tasks": False,
}

# 静态资源：源文件 → 目标文件名
ASSETS_MAP = {
    "ui_common.css": "ui_common.css",
    "tokens.css": "tokens.css",
    "nav_common.js": "nav_common.js",
    "job_history.js": "job_history.js",
    "probe_banner.js": "probe_banner.js",
}


def fetch_one(base: str, path: str, timeout: float = 8.0):
    url = base.rstrip("/") + path
    req = urllib.request.Request(url, headers={"Accept": "application/json"})
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        raw = resp.read().decode("utf-8")
    return json.loads(raw)


def build_snapshot(base: str) -> dict:
    snap: dict = {}
    for path, required in ENDPOINTS.items():
        try:
            body = fetch_one(base, path)
            snap[path] = body
            ok = body.get("ok") if isinstance(body, dict) else None
            print(f"  [{'OK ' if ok else 'WARN'}] {path}  ({len(json.dumps(body))} B)")
        except Exception as exc:                       # noqa: BLE001
            if required:
                # 宪法一：必需项抓不到必须报错并指名，不许静默留空
                raise SystemExit(f"FAIL: 必需接口取不到 {path} ← {type(exc).__name__}: {exc}")
            print(f"  [SKIP] {path}  ← {type(exc).__name__}: {exc}")
    return snap


def write_snapshot(snap: dict) -> None:
    import datetime
    stamp = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    payload = json.dumps(snap, ensure_ascii=False, indent=0, sort_keys=True)
    # `</` 只在字符串里可能出现，替换成 <\/ 后仍是合法 JSON，且不会提前闭合 <script>
    payload = payload.replace("</", "<\\/")
    body = (
        "/* 自动生成：tools/build.py —— 不要手改。\n"
        f"   快照时间：{stamp}\n"
        f"   接口数：{len(snap)}；键为 path（不含 query）。\n"
        "   值是服务端原始信封 {ok, endpoint, data, ...}，api() 会解包成 .data。 */\n"
        f"window.__NJ_SNAP__ = {payload};\n"
        f"window.__NJ_SNAP_AT__ = {json.dumps(stamp)};\n"
    )
    (ASSETS / "snapshot.js").write_text(body, encoding="utf-8")
    print(f"  snapshot.js  {len(body.encode('utf-8'))} B / {len(snap)} 接口 / {stamp}")


def copy_assets(force: bool = False) -> None:
    """复制静态资源。**默认不覆盖已存在的文件** —— 离线包是设计工作区，
    assets/*.css 正是美术要改的东西；每次 build 都覆盖等于把人家的工作冲掉。
    要拉线上最新版，显式加 --sync-assets。
    """
    for src_name, dst_name in ASSETS_MAP.items():
        src = SRC_STATIC / src_name
        dst = ASSETS / dst_name
        if not src.exists():
            raise SystemExit(f"FAIL: 静态资源缺失 {src}")
        if dst.exists() and not force:
            print(f"  {dst_name} 已存在 → 保留（--sync-assets 可强制同步线上版）")
            continue
        shutil.copyfile(src, dst)
        print(f"  {src_name} → assets/{dst_name}")

    # nav_common.js 需要三处离线改造（只改导航壳，不动 UI 工具集）
    p = ASSETS / "nav_common.js"
    js = p.read_text(encoding="utf-8")

    guard = "function buildNav() {\n"
    if guard not in js:
        raise SystemExit("FAIL: nav_common.js 结构变了，buildNav 首行找不到；请人工核对")
    if "OFFLINE-GUARD" not in js:
        js = js.replace(
            guard,
            guard + "    // OFFLINE-GUARD：没有 [data-nav] 容器就不建侧栏（离线单屏版不需要）\n"
                    "    if (!document.querySelector('[data-nav]')) return;\n",
            1,
        )
    # 离线版不加载「问 dsh」与全站皮肤加载器（前者要后端，后者要 /static 绝对路径）
    for call in ("    loadAsk();", "    loadTheme();"):
        if call in js:
            js = js.replace(call, "    /* " + call.strip() + "  [OFFLINE: 关闭，见 tools/build.py] */", 1)
    p.write_text(js, encoding="utf-8")
    print("  nav_common.js 打补丁：侧栏守卫 + 关掉 loadAsk/loadTheme")


def build_index() -> None:
    src = SRC_STATIC / "pages" / "overview.html"
    html = src.read_text(encoding="utf-8")

    # ① 资源绝对路径 → 相对
    html = html.replace('href="/static/', 'href="assets/')
    html = html.replace('src="/static/', 'src="assets/')

    # ② 标题
    html = html.replace("<title>总览</title>", "<title>纳佳看板 · 离线版</title>", 1)

    # ③ 注入 snapshot + shim（必须在任何业务脚本之前，且 shim 要在 snapshot 之后）
    anchor = '<link rel="stylesheet" href="assets/tokens.css">'
    if anchor not in html:
        raise SystemExit("FAIL: index.html 注入锚点（tokens.css）找不到")
    inject = (
        anchor + "\n"
        "<!-- 离线版注入：原始数据快照 + fetch 拦截层（见 assets/offline-shim.js 头注） -->\n"
        '<script src="assets/snapshot.js"></script>\n'
        '<script src="assets/offline-shim.js"></script>'
    )
    html = html.replace(anchor, inject, 1)

    # ④ 去掉侧栏容器（单屏不需要；加回这行即可恢复，nav_common.js 有守卫）
    html = html.replace("<div data-nav></div>\n", "")

    # ⑤ 右下角快照水印（诚实标注这是快照，不是实时）
    stamp = (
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
    html = html.replace("</body>", stamp + "</body>", 1)

    out = HERE / "index.html"
    out.write_text(html, encoding="utf-8", newline="\n")   # 固定 LF：指纹必须与磁盘字节一致
    MANIFEST.write_text(json.dumps({
        "index_sha": hashlib.sha256(out.read_bytes()).hexdigest(),
        "index_bytes": out.stat().st_size,
    }, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"  index.html  {out.stat().st_size} B")


def index_hand_edited() -> str | None:
    """index.html 与上次生成的文件不同 → 返回说明；相同或没有记录 → None。

    离线包是给人改样式的，重跑 build 会整份覆盖 index.html。宪法一（不许静默
    覆盖用户的东西）在这里的落地方式：先比对指纹，改过就停下来要 --force。
    """
    idx = HERE / "index.html"
    if not idx.exists() or not MANIFEST.exists():
        return None
    try:
        prev = json.loads(MANIFEST.read_text(encoding="utf-8")).get("index_sha")
    except Exception:                              # noqa: BLE001
        return None
    if not prev:
        return None
    now = hashlib.sha256(idx.read_bytes()).hexdigest()
    if now == prev:
        return None
    return ("index.html 已被手工改过（指纹与上次生成不一致）。\n"
            "  → 只想更新数据：加 --keep-index（保留你的 index.html，只重抓 snapshot）\n"
            "  → 确认丢弃页面改动：加 --force")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--base", default="http://127.0.0.1:8877")
    ap.add_argument("--no-fetch", action="store_true", help="沿用已有 snapshot.js")
    ap.add_argument("--keep-index", action="store_true", help="只更新 snapshot，不动 index.html")
    ap.add_argument("--force", action="store_true", help="丢弃 index.html 的手工改动，强制重生成")
    ap.add_argument("--sync-assets", action="store_true",
                    help="强制用线上最新版覆盖 assets/*.css|js（会丢掉美术在离线包里的样式改动）")
    args = ap.parse_args()

    (HERE / "assets").mkdir(parents=True, exist_ok=True)

    guarded = index_hand_edited()
    if guarded and not args.force and not args.keep_index:
        raise SystemExit("FAIL: " + guarded)

    print("[1/3] 静态资源")
    copy_assets(force=args.sync_assets)

    print("[2/3] 数据快照")
    if args.no_fetch:
        if not (ASSETS / "snapshot.js").exists():
            raise SystemExit("FAIL: --no-fetch 但 assets/snapshot.js 不存在")
        print("  跳过抓取，沿用现有 snapshot.js")
    else:
        write_snapshot(build_snapshot(args.base))

    print("[3/3] 页面")
    if args.keep_index:
        print("  --keep-index：保留现有 index.html（注意：新增接口的 shim 无需重建页面）")
    else:
        build_index()

    print("\n完成。直接双击 index.html 即可（file:// 可用，无需服务）。")
    return 0


if __name__ == "__main__":
    sys.exit(main())
