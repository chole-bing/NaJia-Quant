#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""环境分离工具：开发环境(DEV) → 使用环境(RUNTIME) 的唯一合法通道。

设计（2026-12-05 老板裁定：开发环境与 DSH 看板使用环境必须区分）：

  DEV     = 本 git 仓库（唯一真源）。TRAE / 任何 IDE 只改这里。
  RUNTIME = DSH 运行时副本（~/.dsh/**、%LOCALAPPDATA%/Deepseek Harness EAC/**）
            + offline-board 离线单文件版（老板日常使用入口）。

规则：
 1. RUNTIME 只准由本脚本写入（--deploy），禁止手工直接改运行时副本。
 2. --deploy 前置条件：git 工作区干净（全部已提交）。没提交的代码不许上运行时——
    这保证「运行时上的每一个字节都能用 git sha 溯源」。
 3. 每个副本落一份 _BUILD_MANIFEST.json（git sha / 时间 / 文件清单+哈希），
    「文件改了 ≠ 进程用了」这类事故从此可以用 manifest 对账。
 4. --check 只读不写：漂移报告（源码 vs 各副本 vs manifest）。

用法：
    python scripts/deploy_board.py --check            # 只体检
    python scripts/deploy_board.py --deploy           # 干净状态才允许
    python scripts/deploy_board.py --deploy --force   # 带脏工作区强推（需写明原因）

退出码：0=就绪/成功  1=有漂移或失败  2=无法判定
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import shutil
import subprocess
import sys
from datetime import datetime
from pathlib import Path

PROJ = Path(r"E:\Deepseek Harness Project\纳佳量化工作台")
SRC = PROJ / "quant" / "dsh-plugin" / "njquant-board"
OFFLINE = PROJ / "offline-board"
BACKUP = PROJ / "_BACKUP" / "deploy_board"
MANIFEST_NAME = "_BUILD_MANIFEST.json"

# 动态发现的候选根（存在才扫，不硬编码版本号——版本目录昨天存在今天就消失）
COPY_ROOTS = [
    Path.home() / ".dsh" / "local-plugins",
    Path.home() / ".dsh" / "profiles" / "web-desktop" / "node_modules" / "@local",
    Path(os.environ.get("LOCALAPPDATA", "")) / "Deepseek Harness EAC",
]


def git(*args: str) -> str:
    r = subprocess.run(["git", "-C", str(PROJ), *args], capture_output=True, text=True,
                       encoding="utf-8", errors="replace")
    return (r.stdout or "").strip() if r.returncode == 0 else ""


def discover_targets() -> list[Path]:
    """在候选根下动态发现所有名为 njquant-board 的副本目录。"""
    targets = []
    for root in COPY_ROOTS:
        if not root.is_dir():
            continue
        if root.name == "njquant-board":
            targets.append(root)
            continue
        # 限深扫描，避免全盘递归
        for dp, dn, fn in os.walk(root):
            depth = Path(dp).relative_to(root).parts.__len__()
            if depth > 7:
                dn[:] = []
                continue
            if Path(dp).name == "@local" and "njquant-board" in dn:
                targets.append(Path(dp) / "njquant-board")
                dn[:] = []
            elif Path(dp).name in ("plugin-artifact-cache", "local-plugins"):
                if "njquant-board" in dn:
                    targets.append(Path(dp) / "njquant-board")
                    dn[:] = []
    return sorted(set(targets))


def tree_hash(root: Path) -> dict[str, str]:
    out: dict[str, str] = {}
    for dp, dn, fn in os.walk(root):
        rel = Path(dp).relative_to(root)
        if rel != Path(".") and ("node_modules" in rel.parts or ".git" in rel.parts):
            dn[:] = []
            continue
        for f in fn:
            if f == MANIFEST_NAME:
                continue
            p = Path(dp) / f
            try:
                out[Path(rel, f).as_posix()] = hashlib.md5(p.read_bytes()).hexdigest()
            except OSError:
                out[Path(rel, f).as_posix()] = "UNREADABLE"
    return out


def build_manifest() -> dict:
    sha = git("rev-parse", "HEAD")
    return {
        "git_sha": sha,
        "git_subject": git("log", "-1", "--format=%s"),
        "deployed_at": datetime.now().strftime("%Y-%m-%dT%H:%M:%S"),
        "source": str(SRC),
        "files": tree_hash(SRC),
    }


def check_dirty() -> tuple[bool, str]:
    r = subprocess.run(["git", "-C", str(PROJ), "status", "--porcelain"],
                       capture_output=True, text=True, encoding="utf-8", errors="replace")
    lines = [l for l in (r.stdout or "").splitlines() if l.strip()]
    return (len(lines) > 0, "\n".join(lines[:10]))


def cmd_check() -> int:
    dirty, detail = check_dirty()
    sha = git("rev-parse", "HEAD") or "(git不可用)"
    src_hash = tree_hash(SRC)
    print(f"[DEV]  源码 {SRC.name}：{len(src_hash)} 文件 | git HEAD {sha[:9]}")
    print(f"[DEV]  git 工作区：{'脏（有未提交改动）' if dirty else '干净'}")
    if dirty:
        for l in detail.splitlines():
            print("        ", l)

    targets = discover_targets()
    print(f"[RT]   发现运行时副本 {len(targets)} 处：")
    exit_code = 0
    for t in targets:
        h = tree_hash(t)
        diff = [f for f in src_hash if h.get(f) != src_hash[f]]
        extra = [f for f in h if f not in src_hash]
        mf = t / MANIFEST_NAME
        mf_sha = "?"
        if mf.exists():
            try:
                mf_sha = json.loads(mf.read_text(encoding="utf-8-sig")).get("git_sha", "?")[:9]
            except Exception:
                mf_sha = "MANIFEST损坏"
        verdict = "SYNC" if not diff and not extra else "DRIFT"
        if verdict == "DRIFT":
            exit_code = 1
        print(f"   {verdict:5s} | manifest@{mf_sha} | {t}")
        for f in diff[:5]:
            print(f"          差异: {f}")
        for f in extra[:5]:
            print(f"          多余: {f}")

    # 离线版 manifest 对账
    omf = OFFLINE / ".build-manifest.json"
    if omf.exists():
        try:
            osha = json.loads(omf.read_text(encoding="utf-8-sig")).get("git_sha", "?")
            tag = "SYNC" if osha == sha else "DRIFT"
            if tag == "DRIFT":
                exit_code = 1
            print(f"[RT]   {tag:5s} | offline-board 构建于 {str(osha)[:9]}，当前 HEAD {sha[:9]}")
        except Exception:
            print("[RT]   DRIFT | offline-board manifest 不可解析")
            exit_code = 1
    else:
        print("[RT]   DRIFT | offline-board 从未记录构建版本（无 .build-manifest.json）")
        exit_code = 1

    if dirty:
        print("[结论] DEV 有未提交改动——按规矩先 commit 再 --deploy。")
        exit_code = max(exit_code, 1)
    elif exit_code == 0:
        print("[结论] 全部同步，无需部署。")
    else:
        print("[结论] 存在漂移，需要 --deploy。")
    return exit_code


def cmd_deploy(force: bool, reason: str) -> int:
    dirty, detail = check_dirty()
    if dirty and not force:
        print("[拒绝] git 工作区脏，禁止部署。先提交：")
        for l in detail.splitlines():
            print("        ", l)
        print("       （确要带脏部署用 --force --reason \"...\"，会被记账）")
        return 1
    targets = discover_targets()
    if not targets:
        print("[失败] 没发现任何运行时副本，COPY_ROOTS 配置可能过期。")
        return 2
    mf = build_manifest()
    stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    print(f"[部署] HEAD {mf['git_sha'][:9]} → {len(targets)} 个副本")
    if dirty:
        print(f"[警告] --force 带脏工作区部署，原因：{reason}")

    fails = 0
    for t in targets:
        bak = BACKUP / stamp / t.parent.parent.name / t.name if t.parent.parent != t.parent else BACKUP / stamp / t.name
        if t.exists():
            shutil.copytree(t, bak, dirs_exist_ok=True)
        try:
            t.mkdir(parents=True, exist_ok=True)
            # 清掉旧内容再拷（保留 manifest 以便追加）
            for old in t.iterdir():
                if old.is_dir():
                    shutil.rmtree(old)
                elif old.name != MANIFEST_NAME:
                    old.unlink()
            for f in SRC.rglob("*"):
                rel = f.relative_to(SRC)
                dst = t / rel
                if f.is_dir():
                    dst.mkdir(parents=True, exist_ok=True)
                else:
                    shutil.copy2(f, dst)
            (t / MANIFEST_NAME).write_text(
                json.dumps(mf, ensure_ascii=False, indent=2), encoding="utf-8")
            # 部署后对账
            bad = [f for f in mf["files"] if hashlib.md5((t / f).read_bytes()).hexdigest() != mf["files"][f]]
            if bad:
                print(f"   FAIL | {t} | 部署后 {len(bad)} 文件哈希不符")
                fails += 1
            else:
                print(f"   OK   | {t} | 备份 {bak}")
        except Exception as e:
            print(f"   FAIL | {t} | {type(e).__name__}: {e}")
            fails += 1

    # 离线版不在这里构建（由 offline-board/tools/build.py 负责），只记提示
    print(f"[提示] offline-board 请另行构建：offline-board/tools/build.py（部署 sha 应为 {mf['git_sha'][:9]}）")
    return 0 if fails == 0 else 1


def main() -> int:
    ap = argparse.ArgumentParser(description="DEV→RUNTIME 唯一部署通道")
    g = ap.add_mutually_exclusive_group(required=True)
    g.add_argument("--check", action="store_true", help="只体检不写")
    g.add_argument("--deploy", action="store_true", help="从干净 git 状态部署")
    ap.add_argument("--force", action="store_true", help="带脏工作区强推")
    ap.add_argument("--reason", default="", help="force 原因")
    a = ap.parse_args()
    if a.check:
        return cmd_check()
    return cmd_deploy(a.force, a.reason)


if __name__ == "__main__":
    sys.exit(main())
