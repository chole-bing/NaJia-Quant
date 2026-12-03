#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""dsh 插件自检 —— 纳佳看板（njquant-board）。

背景：这个插件曾连续两次"看起来装好了但 dsh 里没动静"，每次排查都要重新推理
「目录对不对 / exports 全不全 / patch 生效没 / 到底该测哪个端口」。本脚本把这四件事
固化成可执行检查，输出 PASS/FAIL 而不需要人工再猜。

关键坑（已踩过，勿再踩）：
  * dsh 的插件 webServer **不是** 19873 —— 19873 是 Tauri 壳（dsh-eac-shell.exe）的端口。
    插件 webServer 端口每次启动会变，必须动态发现：找返回 200 的
    /api/quant-workbench/status（QuantDeck 插件），那个端口才是插件 webServer。
  * 该 webServer 对**未注册路径统一回 401**（不是 404）。所以 401 == 路由未注册，
    别把 401 当成"鉴权问题"而误判成插件已加载。

用法：
    python dsh-plugin/verify.py
    python dsh-plugin/verify.py --json
退出码：0 全通 / 1 有 FAIL
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
import urllib.error
import urllib.request
from pathlib import Path

PKG = "njquant-board"
SCOPE_DIR = Path.home() / ".dsh" / "profiles" / "web-desktop" / "node_modules" / "@local"
PLUGIN_DIR = SCOPE_DIR / PKG
PROFILE_DIR = Path.home() / ".dsh" / "profiles" / "web-desktop"
BOARD_PORT = 8877
# 已知生效的同机制插件，用来反查插件 webServer 端口
PROBE_PATH = "/api/quant-workbench/status"
TARGET_PATH = "/api/njquant/status"

results: list[dict] = []


def add(name: str, ok: bool, detail: str) -> None:
    results.append({"check": name, "ok": ok, "detail": detail})


def http_code(port: int, path: str, timeout: float = 1.5) -> int:
    url = f"http://127.0.0.1:{port}{path}"
    try:
        with urllib.request.urlopen(url, timeout=timeout) as r:
            return r.status
    except urllib.error.HTTPError as e:
        return e.code
    except Exception:
        return 0


def listening_ports() -> list[int]:
    """枚举本机 127.0.0.1 上的 LISTENING 端口（不依赖 psutil）。"""
    ports: set[int] = set()
    try:
        # 中文 Windows 的 netstat 输出是 GBK，直接 text=True 会 UnicodeDecodeError
        raw = subprocess.run(
            ["netstat", "-ano", "-p", "TCP"],
            capture_output=True, timeout=15,
        ).stdout
    except Exception:
        return []
    if not raw:
        return []
    out = None
    for enc in ("utf-8", "gbk", "cp936"):
        try:
            out = raw.decode(enc)
            break
        except UnicodeDecodeError:
            continue
    if out is None:
        out = raw.decode("utf-8", errors="replace")
    for line in out.splitlines():
        parts = line.split()
        if len(parts) < 4 or parts[3] != "LISTENING":
            continue
        local = parts[1]
        if ":" not in local:
            continue
        host, _, port = local.rpartition(":")
        if host not in ("127.0.0.1", "0.0.0.0", "[::]", "[::1]"):
            continue
        if port.isdigit():
            ports.add(int(port))
    return sorted(ports)


def main() -> int:
    # 1) 插件是否装在 dsh 实际解析的位置
    if PLUGIN_DIR.is_dir():
        add("插件目录位置", True, str(PLUGIN_DIR))
    else:
        add("插件目录位置", False, f"缺失：{PLUGIN_DIR}（dsh 从 profile 的 node_modules 解析）")

    # 2) package.json 的 exports 是否暴露 cordis.patch.yml
    #    缺这条会让 dsh 读 bundle patch 时抛 ERR_PACKAGE_PATH_NOT_EXPORTED，
    #    表现为插件被静默跳过 —— 这是最隐蔽的一类失败。
    pkg_json = PLUGIN_DIR / "package.json"
    if pkg_json.is_file():
        try:
            meta = json.loads(pkg_json.read_text(encoding="utf-8"))
        except Exception as e:
            meta = {}
            add("package.json 可解析", False, f"{type(e).__name__}: {e}")
        if meta:
            add("package.json 可解析", True, str(pkg_json))
            exports = meta.get("exports") or {}
            has_patch_export = "./cordis.patch.yml" in exports
            add(
                "exports 暴露 ./cordis.patch.yml",
                has_patch_export,
                "已暴露" if has_patch_export else "缺失 → dsh 读 patch 会失败并静默跳过插件",
            )
            declared = ((meta.get("dsh") or {}).get("bundle") or {}).get("patch")
            add(
                "声明 dsh.bundle.patch",
                bool(declared),
                f"patch = {declared}" if declared else "未声明 dsh.bundle.patch",
            )
    else:
        add("package.json 可解析", False, f"缺失：{pkg_json}")

    # 3) profile 的 cordis.patch.yml 是否登记了本插件
    patch_file = PROFILE_DIR / "cordis.patch.yml"
    if patch_file.is_file():
        text = patch_file.read_text(encoding="utf-8", errors="replace")
        hit = f"id: {PKG}" in text
        add("profile patch 已登记插件", hit, f"{patch_file}（{'命中' if hit else '未命中 id'}）")
    else:
        add("profile patch 已登记插件", False, f"缺失：{patch_file}")

    # 4) 看板服务本身（8877）
    board = http_code(BOARD_PORT, "/api/meta/health", timeout=3)
    add("看板服务 8877", board == 200, f"GET /api/meta/health -> {board}")

    # 5) dsh 插件 webServer 上路由是否已注册
    ports = listening_ports()
    host_port = None
    for p in ports:
        if p == BOARD_PORT:
            continue
        if http_code(p, PROBE_PATH) == 200:
            host_port = p
            break

    if host_port is None:
        add(
            "定位插件 webServer",
            False,
            "未找到（dsh 未运行？或没有任何已生效插件可作探针）。"
            "注意：19873 是 Tauri 壳端口，不是插件 webServer。",
        )
        add("路由 /api/njquant/status", False, "无法判定：插件 webServer 未定位")
    else:
        add("定位插件 webServer", True, f"127.0.0.1:{host_port}")
        code = http_code(host_port, TARGET_PATH)
        # 该 webServer 对未注册路径统一回 401
        add(
            "路由 /api/njquant/status",
            code == 200,
            f"HTTP {code}" + ("（401 = 未注册，插件未被加载）" if code == 401 else ""),
        )

    # 输出
    if "--json" in sys.argv:
        print(json.dumps(results, ensure_ascii=False, indent=2))
    else:
        width = max(len(r["check"]) for r in results)
        for r in results:
            flag = "PASS" if r["ok"] else "FAIL"
            print(f"[{flag}] {r['check'].ljust(width)}  {r['detail']}")
        bad = [r for r in results if not r["ok"]]
        print()
        if bad:
            print(f"{len(bad)} 项未通过。")
            if any(r["check"] == "路由 /api/njquant/status" for r in bad):
                print("→ 文件层面已就绪但 dsh 未加载：完全退出 dsh（含托盘）后重开再跑一次本脚本。")
        else:
            print("全部通过：插件已加载，dsh 右下角应能看到「纳佳看板」按钮。")

    return 0 if all(r["ok"] for r in results) else 1


if __name__ == "__main__":
    sys.exit(main())
