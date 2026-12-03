# -*- coding: utf-8 -*-
"""R1-07 判据：测试集隔离「一句话可复跑」的越界检测。

一句话判据
    谁在什么条件下能读 `quant/data/_test/`？
    → 只有 state/test_isolation_policy.json 里 allowed_scripts 白名单内的脚本，
      且同时给了 NAJIA_TESTSET_ALLOW=1 与非空 purpose；越界即红。

四条检查（任一条红 → exit=1）：
    A 策略文件与守卫模块指向同一个目录（policy.dir == d/test_guard.TEST_DIR）
    B 白名单之外的 .py 不得调用 read_test_parquet / read_test_csv，也不得把
      `data/_test` 写成字面量路径（只允许出现在策略白名单与守卫模块自身）
    C 白名单里每个脚本必须真实存在，且调用时确实传了 purpose
    D 负例：未开开关的读取必须抛 TestSetAccessError；开开关 + 给 purpose 才放行，
      且两次都写进 logs/loop/test_access.jsonl

跑法：.venv\\Scripts\\python.exe scripts/check_test_isolation.py
"""
from __future__ import annotations

import json
import os
import re
import sys
from pathlib import Path

QUANT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(QUANT))

POLICY = QUANT / "state" / "test_isolation_policy.json"
SKIP_DIRS = {"__pycache__", ".venv", "_bak", "archive", "snapshots",
             "_bak_pipeline_20261119", "_bak_team_20261119"}
CALL_RE = re.compile(r"read_test_(?:parquet|csv)\s*\(")
LITERAL_RE = re.compile(r"[\"'][^\"']*data[_/\\]{1,2}_test")
SELF = {"scripts/check_test_isolation.py", "d/test_guard.py", "d/testset_guard.py"}


def _iter_py():
    for p in QUANT.rglob("*.py"):
        rel = p.relative_to(QUANT).as_posix()
        if any(part in SKIP_DIRS for part in p.parts):
            continue
        yield rel, p


def classify_access_log(q: Path | None = None) -> dict:
    """**唯一**的访问日志判定口径（R18-09：C1 与隔离脚本必须同源）。

    读 `logs/loop/test_access.jsonl`，每条记录落到三类之一：
      registered      登记放行：① 同一 ts+script 有 authorized=True 且 purpose 非空
                      （守卫的两段式日志：元数据探测段 + 放行读取段）；或
                      ② script 在 allowed_scripts 白名单内且有 purpose；或
                      ③ op=cli_probe（守卫自身的命令行探测）。
      unattributable  不可归因：script 未采集（'' / '?'）或 rel 根本不是 _test 文件。
                      不判违规，但必须在报告里单列，不许当成「干净」。
      unregistered    未登记读取：其余 authorized=False 的记录 —— 这才是越界。
    """
    q = Path(q or QUANT)
    policy = json.loads(POLICY.read_text(encoding="utf-8")) if POLICY.is_file() else {}
    allow = set((policy.get("allowed_scripts") or {}).keys())
    log = q / "logs" / "loop" / "test_access.jsonl"
    legacy = q / "data" / "_test" / "_access_log.jsonl"
    rows: list[dict] = []
    for src in (log, legacy):
        if not src.exists():
            continue
        for line in src.read_text(encoding="utf-8").splitlines():
            if not line.strip():
                continue
            try:
                rows.append(json.loads(line))
            except Exception:                       # noqa: BLE001
                rows.append({"authorized": None, "raw": line[:80]})
    via = {"allow_purpose": 0, "twin": 0, "guard_probe": 0}
    unregistered: list[dict] = []
    unattributable: list[dict] = []
    for r in rows:
        if r.get("authorized") is not False:
            continue
        ts, script = r.get("ts"), r.get("script") or ""
        purpose = (r.get("purpose") or "").strip()
        rel = str(r.get("rel") or "")
        twin = any(x.get("ts") == ts and (x.get("script") or "") == script
                   and x.get("authorized") is True
                   and (x.get("purpose") or "").strip() for x in rows)
        if twin:
            via["twin"] += 1
        elif script in allow and purpose:
            via["allow_purpose"] += 1
        elif r.get("op") == "cli_probe":
            via["guard_probe"] += 1
        elif script in ("", "?") or ("_test" not in rel.replace("\\", "/")):
            unattributable.append(r)
        else:
            unregistered.append(r)
    return {"rows": rows, "total": len(rows), "unregistered": unregistered,
            "unattributable": unattributable, "via": via,
            "allow": sorted(allow), "log": str(log), "legacy": str(legacy)}


def main() -> int:
    bad = []
    if not POLICY.is_file():
        print("[FAIL] 缺 state/test_isolation_policy.json")
        return 1
    pol = json.loads(POLICY.read_text(encoding="utf-8-sig"))
    allow = set(pol.get("allowed_scripts") or {})

    # ---- A 目录一致 ----
    from d import test_guard  # noqa: E402
    want = (QUANT / pol["dir"]).resolve()
    print(f"[A] policy.dir={pol['dir']}  guard.TEST_DIR={test_guard.TEST_DIR}")
    if test_guard.TEST_DIR != want:
        bad.append(f"守卫目录 {test_guard.TEST_DIR} != 策略目录 {want}")

    # ---- B 越界调用 / 字面量 ----
    # 字面量只在_说明_语境里出现（注释/docstring/错误提示、或只读 _LOCK.json 元数据）
    # 时不算越界，但必须在 allowed_mentions 里逐条登记理由 —— 未登记即红。
    mentions = pol.get("allowed_mentions") or {}
    offenders, declared = [], []
    for rel, p in _iter_py():
        if rel in allow or rel in SELF:
            continue
        txt = p.read_text(encoding="utf-8", errors="ignore")
        if CALL_RE.search(txt):
            offenders.append((rel, "调用了 read_test_*（读数据本体）"))
            continue
        if not LITERAL_RE.search(txt):
            continue
        hit_lines = [ln for ln in txt.splitlines() if LITERAL_RE.search(ln)]
        only_lock = all("_LOCK.json" in ln or "_access_log" in ln for ln in hit_lines)
        if only_lock or rel in mentions:
            declared.append(rel)
        else:
            offenders.append((rel, "含 data/_test 字面量路径且未登记理由"))
    print(f"[B] 白名单外越界 {len(offenders)} 个文件；已登记说明语境 {len(declared)} 个"
          f"（白名单 {len(allow)} 个）")
    for rel, why in offenders:
        bad.append(f"{rel}：{why}")
    for rel in declared:
        if rel not in mentions:
            bad.append(f"{rel}：只读 _LOCK.json 元数据，但没写进 allowed_mentions")

    # ---- C 白名单存在性 + purpose ----
    for rel, why in (pol.get("allowed_scripts") or {}).items():
        p = QUANT / rel
        if not p.is_file():
            bad.append(f"白名单脚本不存在：{rel}")
            continue
        if "purpose=" not in p.read_text(encoding="utf-8", errors="ignore"):
            bad.append(f"白名单脚本 {rel} 调用 read_test_* 时没传 purpose（等于无理由放行）")
    print(f"[C] 白名单脚本核对 {len(allow)} 个")

    # ---- D 负例 / 正例 ----
    target = QUANT / pol["dir"] / "_LOCK.json"
    os.environ.pop(pol["allow_env"], None)
    denied = False
    try:
        test_guard.guard_path(target, op="read", script="scripts/check_test_isolation.py",
                              purpose="")
    except test_guard.TestSetAccessError:
        denied = True
    print(f"[D1] 未开开关读取 → 抛错：{denied}")
    if not denied:
        bad.append("未开开关竟然放行了（硬拦失效）")

    os.environ[pol["allow_env"]] = "1"
    allowed = True
    try:
        test_guard.guard_path(target, op="read", script="scripts/check_test_isolation.py",
                              purpose="R1-07 判据自检（只读路径判定，不读内容）")
    except test_guard.TestSetAccessError as e:
        allowed = False
        bad.append(f"开开关+给 purpose 仍被拒：{e}")
    finally:
        os.environ.pop(pol["allow_env"], None)
    print(f"[D2] 开开关+给 purpose → 放行：{allowed}")

    log = QUANT / "logs" / "loop" / "test_access.jsonl"
    n = sum(1 for _ in log.open(encoding="utf-8")) if log.is_file() else 0
    print(f"[D3] 访问日志 {log.name} 现有 {n} 行（被拒与放行都要留痕）")
    if n == 0:
        bad.append("访问日志是空的：硬拦没有留痕")

    # ---- E 访问日志判定（R18-09 唯一口径，accept C1 直接复用本函数）----
    cls = classify_access_log(QUANT)
    print(f"[E] 访问日志 {cls['total']} 条：登记放行 {cls['total'] - len(cls['unregistered']) - len(cls['unattributable'])}"
          f" / 不可归因 {len(cls['unattributable'])} / 未登记 {len(cls['unregistered'])}"
          f"（放行依据 twin={cls['via']['twin']} allow+purpose={cls['via']['allow_purpose']}"
          f" guard_probe={cls['via']['guard_probe']}）")
    if cls["unregistered"]:
        bad.append(f"未登记读取 {len(cls['unregistered'])} 条")

    print("== 结果 ==")
    if bad:
        for b in bad:
            print("  ✗ " + b)
        print(f"[FAIL] {len(bad)} 处越界")
        return 1
    print("[PASS] 白名单外越界 0 处；未授权读取被硬拦；授权读取留痕")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
