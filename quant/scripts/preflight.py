#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""preflight.py —— 每轮开跑前的开机自检（v2.8.15 · 第 8c 类缺陷补丁）

为什么要有这个文件
------------------
2026-11-30 20:29 实证：自动化被平台重建，`cwds` 指向一个**完全空的目录**
`E:\\workbuddy—project\\automation-2026-11-30-20-29-41`，而 prompt 里全是相对路径
（`python scripts/run_probes.py`、`state/loop/...`、`c/packages/...`）。

后果：前面所有协议、闸门、探针**全部归零**——因为「你在对的地方」这个前提从未被验证过。
这是第 8 类缺陷（「文件改了 ≠ 进程用了」）的同族：
**「调度还活着 ≠ 它在对的地方跑」。** 闸门/探针一个都查不出来，因为它们在文件系统里跑，
错了目录根本不报错，只是找不到东西然后各自"降级通过"。

所以本脚本只干一件事：**用 3 秒证明「我现在站在正确的地面上，且读的是正确版本的协议」**。
不对就必须 exit=1 并指名缺什么，禁止降级放行。

三态（与探针制一致）
--------------------
0 = 全绿，可以开跑
1 = 红，**不许开跑**（站错地方 / 缺关键件 / 协议版本过旧）
2 = 无法判定（`--write` 关闭且无指纹可比，或版本行读不出）

用法
----
    cd <项目根>            # 或 <项目根>/quant，两者都认
    .venv/Scripts/python.exe scripts/preflight.py            # 只检查
    .venv/Scripts/python.exe scripts/preflight.py --write    # 检查 + 写身份指纹
    .venv/Scripts/python.exe scripts/preflight.py --expect-version 2.8.18
"""
from __future__ import annotations

import argparse
import json
import os
import re
import sys
from pathlib import Path

# 项目根 marker：同时存在这两个才算「站对了」
ROOT_MARKERS = ("quant/accept/params.yaml", "_AGENT-LOOP")

# 开跑必需的关键件（相对项目根）。缺任何一个都不许开跑。
REQUIRED = {
    "quant/_AGENT-LOOP 协议": "_AGENT-LOOP/03-自动化任务提示词.md",
    "探针总入口": "quant/scripts/run_probes.py",
    "探针库": "quant/scripts/probes/_common.py",
    "出题脚本": "quant/scripts/build_task_card.py",
    "结构闸门": "quant/accept/_loop_gate.py",
    "参数台账": "quant/accept/params.yaml",
    "真源库": "quant/e/e.db",
    "循环状态": "quant/state/loop/loop_state.json",
    "Python 解释器": "quant/.venv/Scripts/python.exe",
}

PROTO_REL = "_AGENT-LOOP/03-自动化任务提示词.md"
FP_REL = "quant/state/loop/automation_fingerprint.json"
DRIFT_LOG_REL = "quant/state/loop/preflight_drift_log.jsonl"

C_OK, C_RED, C_BLOCKED = "OK", "RED", "BLOCKED"


def find_root(start: Path) -> Path | None:
    """向上找项目根：必须同时命中 ROOT_MARKERS。"""
    cur = start.resolve()
    for _ in range(6):
        if all((cur / m).exists() for m in ROOT_MARKERS):
            return cur
        if cur.parent == cur:
            break
        cur = cur.parent
    return None


def read_protocol_version(root: Path) -> str | None:
    """读协议开头 8 行里的 `> 版本：**vX.Y.Z**`。读不出返回 None（= 无法判定，不是绿）。"""
    p = root / PROTO_REL
    if not p.is_file():
        return None
    head = p.read_text(encoding="utf-8-sig", errors="replace").splitlines()[:8]
    for line in head:
        m = re.search(r"v(\d+)\.(\d+)\.(\d+)", line)
        if m:
            return "%s.%s.%s" % m.groups()
    return None


def vtuple(v: str) -> tuple:
    return tuple(int(x) for x in v.split("."))


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--write", action="store_true", help="写 state/loop/automation_fingerprint.json")
    ap.add_argument("--expect-version", default="2.8.29", help="协议最低版本（默认 2.8.29）")
    args = ap.parse_args()

    checks: list[dict] = []

    def add(cid: str, desc: str, status: str, detail: str) -> None:
        checks.append({"id": cid, "desc": desc, "status": status, "detail": detail})

    # C1 站在对的地面上
    cwd = Path.cwd()
    root = find_root(cwd)
    if root is None:
        add("C1", "工作目录必须是项目根或其子目录", C_RED,
            f"cwd={cwd}；向上 6 层未找到 {' + '.join(ROOT_MARKERS)}。"
            f"⚠ 说明调度器 cwds 填错（2026-11-30 20:29 就发生过：指向空目录）。"
            f"必须先在 automation 里把 cwds 改回项目根，否则本轮所有相对路径全失效。")
        # 站错地方时后面全都无意义，直接汇总退出
        return report(checks, root=None, ver=None)
    add("C1", "工作目录必须是项目根或其子目录", C_OK, f"cwd={cwd} → root={root}")

    # C2 关键件齐全
    missing = []
    for label, rel in REQUIRED.items():
        if not (root / rel).is_file():
            missing.append(f"{label}({rel})")
    if missing:
        add("C2", "关键件必须齐全", C_RED, "缺： " + "；".join(missing))
    else:
        add("C2", "关键件必须齐全", C_OK, f"{len(REQUIRED)}/{len(REQUIRED)} 全在")

    # C3 协议版本不许过旧
    ver = read_protocol_version(root)
    if ver is None:
        add("C3", "协议版本行必须可读", C_BLOCKED,
            f"{PROTO_REL} 开头 8 行读不出 `vX.Y.Z`——无法判定版本，**不许当绿**")
    elif vtuple(ver) < vtuple(args.expect_version):
        add("C3", "协议版本不许过旧", C_RED,
            f"读到 v{ver} < 期望 v{args.expect_version}：读到的是旧副本，停下来报人")
    else:
        add("C3", "协议版本不许过旧", C_OK, f"v{ver} ≥ v{args.expect_version}")

    # C4 真源库可读（能连上才算数，不看文件大小）
    try:
        import sqlite3
        con = sqlite3.connect(f"file:{root / 'quant/e/e.db'}?mode=ro", uri=True)
        n = con.execute("select count(*) from trades").fetchone()[0]
        con.close()
        add("C4", "真源库 e.db 必须可读", C_OK if n > 0 else C_BLOCKED,
            f"trades={n} 行" + ("" if n > 0 else "（空表 → 无法判定，不许当绿）"))
    except Exception as e:  # noqa: BLE001
        add("C4", "真源库 e.db 必须可读", C_RED, f"{type(e).__name__}: {e}")

    # C5 身份指纹：cwd / 协议版本 / automation_id 与上一轮比对
    fp_path = root / FP_REL
    prev = None
    drift_log_entries: list[dict] = []
    if fp_path.is_file():
        try:
            prev = json.loads(fp_path.read_text(encoding="utf-8-sig"))
        except Exception:  # noqa: BLE001
            prev = None
    cur_fp = {
        "cwd": str(root),
        "protocol_version": ver,
        "automation_id": os.environ.get("NJ_AUTOMATION_ID") or (prev or {}).get("automation_id"),
        "python": sys.version.split()[0],
    }
    if prev is None:
        if args.write:
            # --write 的语义就是「登记」。首次登记不能算漂移，否则第一轮永远起不来。
            # 但 detail 必须写明「本轮不构成漂移证据」——防止「删指纹 + --write」洗白真实漂移。
            add("C5", "身份指纹（cwd/协议版本）不许静默漂移", C_OK,
                f"首次登记指纹（cwd={cur_fp['cwd']} v{ver}）；本轮不构成漂移证据")
        else:
            add("C5", "身份指纹（cwd/协议版本）不许静默漂移", C_BLOCKED,
                "无上一轮指纹可比（首次运行、或指纹被删）——记 BLOCKED，不许当绿；"
                "确认 cwd 与协议版本无误后加 --write 登记")
    else:
        drift = []
        if prev.get("cwd") and prev["cwd"] != cur_fp["cwd"]:
            drift.append(f"cwd: {prev['cwd']} → {cur_fp['cwd']}")
        if prev.get("protocol_version") and prev["protocol_version"] != ver:
            drift.append(f"协议: v{prev['protocol_version']} → v{ver}")
        if drift:
            drift_log_entries = [{
                "detected_at": __import__("datetime").datetime.now().strftime("%Y-%m-%dT%H:%M:%S%z"),
                "cwd": (str(root), prev.get("cwd")),
                "protocol_version": (ver, prev.get("protocol_version")),
                "drift": drift,
                "acknowledged_by_write": bool(args.write),
            }]
            if args.write:
                # 关键：--write 认账后必须能继续跑，否则「检测到漂移」会变成永久红灯。
                # 但不许静默——漂移原文追加进 preflight_drift_log.jsonl（append-only），
                # 谁都可以回查「什么时候、从什么变成什么」。
                add("C5", "身份指纹（cwd/协议版本）不许静默漂移", "WARN",
                    "漂移已记账并登记新值：" + "；".join(drift)
                    + f"（原文追加 `{DRIFT_LOG_REL}`，本条不算静默）")
            else:
                add("C5", "身份指纹（cwd/协议版本）不许静默漂移", C_RED,
                    "漂移：" + "；".join(drift)
                    + "。⚠ 可能被平台重建/回退，核对 automation 的 cwds 与 prompt；"
                      "确认无误后加 --write 认账")
        else:
            add("C5", "身份指纹（cwd/协议版本）不许静默漂移", C_OK,
                f"cwd/协议与上一轮一致（v{ver}）")

    # C6 临时目录三变量（软判据，只 WARN 不 FAIL）
    tmp_bad = [k for k in ("TEMP", "TMP", "TMPDIR")
               if os.environ.get(k) and "_NAJIA_TMP" not in os.environ.get(k, "")]
    if tmp_bad:
        add("C6", "TEMP/TMP/TMPDIR 指向 E:\\_NAJIA_TMP", "WARN",
            f"{tmp_bad} 未指向 _NAJIA_TMP（只影响大文件临时写，不阻塞开跑）")
    else:
        add("C6", "TEMP/TMP/TMPDIR 指向 E:\\_NAJIA_TMP", C_OK, "三变量就绪或未设")

    if args.write:
        cur_fp["written_at"] = __import__("datetime").datetime.now().strftime("%Y-%m-%dT%H:%M:%S%z")
        fp_path.parent.mkdir(parents=True, exist_ok=True)
        fp_path.write_text(json.dumps(cur_fp, ensure_ascii=False, indent=1), encoding="utf-8")
        if drift_log_entries:
            # append-only：漂移原文永久留痕，禁止覆盖（这与指纹文件的"最新值"语义不同）
            lg = root / DRIFT_LOG_REL
            lg.parent.mkdir(parents=True, exist_ok=True)
            with lg.open("a", encoding="utf-8") as f:
                for e in drift_log_entries:
                    f.write(json.dumps(e, ensure_ascii=False) + "\n")

    return report(checks, root=root, ver=ver, wrote=args.write)


def report(checks: list[dict], root: Path | None, ver: str | None, wrote: bool = False) -> int:
    reds = [c for c in checks if c["status"] == C_RED]
    blocks = [c for c in checks if c["status"] == C_BLOCKED]
    warns = [c for c in checks if c["status"] == "WARN"]

    print("=" * 72)
    print("preflight · 开机自检（三态：0全绿 / 1红 / 2无法判定）")
    print("=" * 72)
    for c in checks:
        mark = {"OK": "✅", "RED": "❌", "BLOCKED": "⚠️ ", "WARN": "·"}[c["status"]]
        print(f"{mark} {c['id']} [{c['status']:<7}] {c['desc']}")
        print(f"        {c['detail']}")
    print("-" * 72)
    print(f"root={root}  protocol={('v' + ver) if ver else '无法判定'}  fingerprint_written={wrote}")
    if reds:
        print(f"结论：RED {len(reds)} 条 —— **本轮不许开跑**，先修上面点名的项")
        code = 1
    elif blocks:
        print(f"结论：BLOCKED {len(blocks)} 条（{len(warns)} WARN）—— 无法判定，"
              f"**不许当绿**；补数据后重跑，或由人显式裁定放行")
        code = 2
    else:
        print(f"结论：全绿（{len(warns)} WARN）—— 可以开跑")
        code = 0
    print(f"exit_code={code}")
    return code


if __name__ == "__main__":
    sys.exit(main())
