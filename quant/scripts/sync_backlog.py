# -*- coding: utf-8 -*-
"""把机器账本（human_rulings / issues）同步成 Backlog.md 的人机共用任务视图。

为什么需要它（前因 -> 问题 -> 后果）
----------------------------------
前因：51 轮自动化的真源是 state/loop/*.json，闸门全认它们，直接搬走会让 20+ 条闸门失明。
问题：老板只看看板和任务卡，看不到「这条排第几、什么时候轮到」，于是反复问「是不是没落实」。
后果：两套账本各说各话 = 第二次「账本自洽 ≠ 产品可用」。本脚本让 backlog 成为**视图**，
      机器真源不动；每次同步都用 CLI 创建（不手写 markdown），保住 frontmatter 与历史一致性。

用法
----
  python scripts/sync_backlog.py            # 老板亲提未完成 + 当前轮 issues（默认，约 34 条）
  python scripts/sync_backlog.py --all      # 全部未 applied 裁定 + 当前 issues
  python scripts/sync_backlog.py --check    # 只检查是否齐，不写；不齐 exit=1

幂等：按 title 判重，重复跑不会创建第二份；已存在的任务不被覆盖（状态由 backlog 侧管）。
"""
from __future__ import annotations

import argparse
import io
import json
import re
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
LOOP = ROOT / "quant" / "state" / "loop"
TASKS = ROOT / "backlog" / "tasks"


def load(path: Path, default=None):
    try:
        return json.loads(path.read_text(encoding="utf-8-sig"))
    except Exception as exc:
        print("[FATAL] 读失败 {0}: {1}".format(path, exc))
        sys.exit(2)


def existing_titles() -> set:
    out = set()
    if not TASKS.is_dir():
        return out
    for p in TASKS.glob("*.md"):
        try:
            txt = p.read_text(encoding="utf-8-sig")
        except Exception:
            continue
        m = re.search(r"(?m)^title:\s*(.+?)\s*$", txt)
        if m:
            out.add(m.group(1).strip().strip("'\""))
    return out


def collect(all_mode: bool, check_mode: bool = False):
    """check_mode 只收老板亲提那批。

    为什么：issues_N.json 每轮都在长（实测 25 -> 51 条），拿它做硬检查等于让
    「视图落后」永远为真，闸门会变假红。老板真正要看见的是自己提的事做到哪，
    所以硬检查只认 boss_push_list 点名的那批；issues 只作为尽力同步的视图。
    """
    rows = []
    rulings_doc = load(LOOP / "human_rulings.json", {})
    rulings = rulings_doc.get("rulings", []) if isinstance(rulings_doc, dict) else rulings_doc

    if all_mode:
        picked = [r for r in rulings if not r.get("applied")]
    else:
        push_doc = load(LOOP / "boss_push_list.json", {})
        wanted = set(push_doc.get("ids") or [])
        picked = [r for r in rulings if not r.get("applied") and str(r.get("id")) in wanted]
    for r in picked:
        rid = str(r.get("id") or "")
        q = str(r.get("question") or r.get("title") or "")[:78]
        decision = str(r.get("boss_answer") or r.get("decision") or "")[:260]
        rows.append({
            "title": "[{0}] {1}".format(rid, q),
            "desc": "裁定 {0}。老板结论：{1}\n来源：quant/state/loop/human_rulings.json (id={0})".format(rid, decision),
            "labels": "boss,hr",
            "ac": "applied=true 且有 evidence（命令+输出），不许改判据消红",
            "ref": "quant/state/loop/human_rulings.json",
        })

    if check_mode:
        return rows

    # R50-08 修（2026-12-03 第 53 轮实测）：这里原先把 issues 文件名写死成
    # `issues_50.json`，于是第 51 轮以后这条分支**永远在读第 50 轮的旧账**，
    # 却每天返回 0、每天打印「两账一致」——它不是同步，是在用一份过期快照自证清白。
    # 现改成自动发现最新一轮的 issues_*.json；一个都找不到就明说，不静默空跑。
    issue_files = sorted(
        (p for p in LOOP.glob("issues_*.json")
         if p.stem.split("_")[-1].isdigit()),
        key=lambda p: int(p.stem.split("_")[-1]))
    issues_doc = load(issue_files[-1], {}) if issue_files else {}
    _rn = (issue_files[-1].stem.split("_")[-1] if issue_files else "?")
    if issue_files:
        print("[INFO] issues 视图片源：{0}（r{1}）".format(issue_files[-1].name, _rn))
    for it in (issues_doc.get("issues") or []):
        if not isinstance(it, dict):
            continue
        iid = str(it.get("id") or "")
        rows.append({
            "title": "[ISSUE r{0}] {1}".format(_rn, iid),
            "desc": "claim：{0}\n判据：{1}\n实测：{2}\n复现：{3}".format(
                str(it.get("claim") or "")[:180], str(it.get("criterion") or "")[:160],
                str(it.get("observed") or "")[:160], str(it.get("repro") or "")[:160]),
            "labels": "issue,round{0}".format(_rn),
            "ac": str(it.get("expected") or "证据满足判据")[:200],
            "ref": "quant/state/loop/" + issue_files[-1].name,
        })
    return rows


def main() -> int:
    ap = argparse.ArgumentParser(description="机器账本 -> Backlog.md 视图同步")
    ap.add_argument("--all", action="store_true", help="导入全部未 applied 裁定（默认只导老板点名那批）")
    ap.add_argument("--check", action="store_true", help="只检查齐不齐，不写")
    ap.add_argument("--repair", action="store_true",
                    help="R50-08：自动补齐硬检查集（老板亲提名下那批）再复查，"
                         "修了几条打印出来；只修硬检查集，不把 issues 灌进看板")
    args = ap.parse_args()

    if args.repair:
        # R50-08：两账不一致时不再只报错让人去跑，而是自己补齐再复查。
        # 刻意只修「硬检查集」（check_mode 那一批）：
        #   issues 是每轮都在长的视图，自动灌进去会让看板变成账本镜像，
        #   老板反而找不到自己提的事。所以修复范围与校验范围必须同一个集合。
        hard = collect(False, check_mode=True)
        have0 = existing_titles()
        miss0 = [r for r in hard if r["title"] not in have0]
        print("修复前：应有 {0} 条 / 缺 {1} 条".format(len(hard), len(miss0)))
        if not miss0:
            print("[PASS] 无需修复，两账已一致")
            return 0
        exe0 = shutil.which("backlog") or shutil.which("backlog.cmd")
        if not exe0:
            print("[FATAL] 找不到 backlog CLI：请先 npm i -g backlog.md")
            return 2
        fixed = 0
        for r in miss0:
            cmd = [exe0, "task", "create", r["title"], "-d", r["desc"]]
            for label in [x for x in r["labels"].split(",") if x]:
                cmd += ["-l", label]
            cmd += ["--ac", r["ac"], "--ref", r["ref"], "--plain"]
            q = subprocess.run(cmd, cwd=str(ROOT), capture_output=True, text=True)
            if q.returncode != 0:
                print("[ERROR] 补建失败：{0} | {1}".format(r["title"], q.stderr[-200:]))
                continue
            fixed += 1
        have1 = existing_titles()
        miss1 = [r for r in hard if r["title"] not in have1]
        print("修复后：补建 {0} 条 / 仍缺 {1} 条".format(fixed, len(miss1)))
        for r in miss1[:10]:
            print("  [STILL-MISS] " + r["title"])
        print("[PASS] 两账一致（修复后复查通过）" if not miss1
              else "[FAIL] 仍有缺失，需人工看 CLI 输出")
        return 0 if not miss1 else 1

    rows = collect(args.all, check_mode=args.check)
    have = existing_titles()
    missing = [r for r in rows if r["title"] not in have]

    print("账本同步：应有 {0} 条 / 已存在 {1} 条 / 缺 {2} 条".format(
        len(rows), len(rows) - len(missing), len(missing)))
    if args.check:
        if missing:
            for r in missing[:10]:
                print("  [MISS] " + r["title"])
            print("[FAIL] backlog 视图落后于机器账本，跑不带 --check 的同步")
            return 1
        print("[PASS] 两账一致")
        return 0

    # Windows 上 npm 全局安装的是 backlog.cmd，subprocess(list) 不会自动补扩展名
    exe = shutil.which("backlog") or shutil.which("backlog.cmd")
    if not exe:
        print("[FATAL] 找不到 backlog CLI：请先 npm i -g backlog.md")
        return 2

    created = 0
    for r in missing:
        # 实测（v1.57.4）：`-l boss,hr` 逗号分隔会静默失效，落盘 labels: []；
        # 必须每个标签重复一次 -l。这正是「命令返回 0 ≠ 真生效」，故末尾还要回读校验。
        cmd = [exe, "task", "create", r["title"], "-d", r["desc"]]
        for label in [x for x in r["labels"].split(",") if x]:
            cmd += ["-l", label]
        cmd += ["--ac", r["ac"], "--ref", r["ref"], "--plain"]
        p = subprocess.run(cmd, cwd=str(ROOT), capture_output=True, text=True)
        if p.returncode != 0:
            print("[FATAL] 创建失败：{0}\n{1}{2}".format(r["title"], p.stdout[-300:], p.stderr[-300:]))
            return 1
        created += 1

    # 回读校验：创建了 N 条就必须真的多 N 条，不许「命令返回 0」就算成功（元规则 47）
    after = existing_titles()
    still = [r for r in rows if r["title"] not in after]
    print("回读校验：新建 {0} 条 / 仍缺 {1} 条".format(created, len(still)))
    if still:
        for r in still[:10]:
            print("  [MISS] " + r["title"])
        return 1
    print("[PASS] 机器账本与 backlog 视图一致")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
