# -*- coding: utf-8 -*-
"""测试集读取的唯一入口包装 + 自动记账（DR7-01 方案 A，ruling_7 已裁）。

问题（R7-01）：C1 把「没有日志文件」当成「从未被读取」，而全仓没有任何读取方会写
这份日志 → C1 结构上不可能变红。本模块补的是「谁读了」这一步，**不改 C1/C4 的判据**。

行为：
  · 路径不在 `data/_test/` 下 → 原样转 `pd.read_parquet/pd.read_csv`，不记账（不是测试段）
  · 路径在 `data/_test/` 下：
      - **默认直接抛 `TestSetAccessError`**（HR-01，2026-11-25 老板裁定 B+C），
        并先由 `d/test_guard.py` 写一行访问日志到 `logs/loop/test_access.jsonl`
      - 仅当显式 `NAJIA_TESTSET_ALLOW=1` 且传了 `purpose` 才放行；
        放行后仍按下面的解锁状态记入台账
  · 记账失败一律 fail-open（不许因为写日志失败把读取打断），但会在 stderr 留
    `[testset_guard] log_write_failed` 一行，避免守卫自己变成静默失败点。

用法：
    from d.testset_guard import read_test_parquet
    te = read_test_parquet(TEST, script="scripts/t6_verify.py", purpose="T6 守恒复核")
    # unlock_id 也可由环境变量 NAJIA_UNLOCK_ID 提供

    python -m d.testset_guard --list-readers    # 读取方清单（复现用）
    python -m d.testset_guard --status          # 锁状态 + 两份日志条数
"""
from __future__ import annotations

import json
import os
import re
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pandas as pd

from d.test_guard import guard_path, TestSetAccessError, LOG_PATH as _GUARD_LOG  # HR-01

CST = timezone(timedelta(hours=8))
REPO = Path(__file__).resolve().parents[1]
TEST_DIR = REPO / "data" / "_test"
LOCK = TEST_DIR / "_LOCK.json"
# 单一真源（R15-10）：未登记读取写进 d/test_guard.py 的同一份日志，
# 不再另开 data/_test/_access_log.jsonl —— 两处日志导致 C1 只读到空的那份。
VIOLATION_LOG = _GUARD_LOG
REGISTRY = REPO / "logs" / "testset_access.jsonl"   # 已登记读取台账（只增不删）


def _now() -> str:
    return datetime.now(CST).isoformat(timespec="seconds")


def _append(path: Path, rec: dict) -> bool:
    """fail-open 追加一行；失败只在 stderr 留标记，不抛。"""
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        with open(path, "a", encoding="utf-8") as f:
            f.write(json.dumps(rec, ensure_ascii=False) + "\n")
        return True
    except Exception as exc:                                    # noqa: BLE001
        print(f"[testset_guard] log_write_failed path={path} err={type(exc).__name__}: {exc}",
              file=sys.stderr)
        return False


def _active_unlock() -> str | None:
    """锁开着且历史里有 unlock 记录 → 返回该 unlock_id；否则 None。"""
    try:
        d = json.loads(LOCK.read_text(encoding="utf-8"))
    except Exception:                                           # noqa: BLE001
        return None
    if d.get("locked") is not False:
        return None
    for h in reversed(d.get("history", [])):
        if h.get("action") == "unlock" and h.get("unlock_id"):
            return str(h["unlock_id"])
    return None


def _is_test_path(p: Path) -> bool:
    try:
        p.resolve().relative_to(TEST_DIR.resolve())
        return True
    except ValueError:
        return False


def _audit(path: Path, *, authorized: bool, unlock_id: str | None,
           script: str | None, purpose: str | None, kind: str) -> None:
    rec = {
        "ts": _now(), "kind": kind, "authorized": authorized,
        "file": path.name, "rel": str(path),
        "unlock_id": unlock_id, "script": script or os.environ.get("NAJIA_SCRIPT", "?"),
        "purpose": purpose or os.environ.get("NAJIA_PURPOSE", "?"),
        "pid": os.getpid(),
    }
    if authorized:
        _append(REGISTRY, rec)
    else:
        _append(VIOLATION_LOG, rec)
        print(f"[testset_guard] 未登记读取测试集：{path}（已记入 {VIOLATION_LOG.name}，C1 将判 FAIL）",
              file=sys.stderr)


def read_test_parquet(path, *, script: str | None = None, purpose: str | None = None,
                      unlock_id: str | None = None, **kwargs):
    """读 parquet。落在 data/_test/ 下 → 先过硬拦（HR-01），未放行直接抛错。"""
    p = Path(path)
    if not _is_test_path(p):
        return pd.read_parquet(p, **kwargs)
    # HR-01（老板 2026-11-25 裁定 B+C）：读取层硬拦 + 逐次访问日志。
    # 放行需显式 NAJIA_TESTSET_ALLOW=1 且给出 purpose，日志仍记 authorized=true。
    guard_path(p, op="read_parquet", script=script, purpose=purpose)
    uid = unlock_id or os.environ.get("NAJIA_UNLOCK_ID")
    active = _active_unlock()
    ok = active is not None and (uid is None or uid == active)
    _audit(p, authorized=ok, unlock_id=(uid or active), script=script, purpose=purpose,
           kind="read_parquet")
    # R15-11（fail-open 修）：原来 ok=False 只记一行日志就照样 read_parquet ——
    # 等于「放行开关一开，登记校验形同虚设」。日志先行（留痕不能因为抛错而丢），
    # 再抛错让读取不发生。
    if not ok:
        raise TestSetAccessError(
            f"未登记读取测试集：{p.name}（{p}）。"
            f"NAJIA_TESTSET_ALLOW=1 只解除第一道守卫，仍需锁内 unlock_id 与传入的 "
            f"unlock_id 一致；本次已记入 {VIOLATION_LOG}")
    return pd.read_parquet(p, **kwargs)


def read_test_csv(path, *, script: str | None = None, purpose: str | None = None,
                  unlock_id: str | None = None, **kwargs):
    p = Path(path)
    if not _is_test_path(p):
        return pd.read_csv(p, **kwargs)
    guard_path(p, op="read_csv", script=script, purpose=purpose)
    uid = unlock_id or os.environ.get("NAJIA_UNLOCK_ID")
    active = _active_unlock()
    ok = active is not None and (uid is None or uid == active)
    _audit(p, authorized=ok, unlock_id=(uid or active), script=script, purpose=purpose,
           kind="read_csv")
    if not ok:                                  # R15-11：与 read_test_parquet 同一道硬拦
        raise TestSetAccessError(
            f"未登记读取测试集：{p.name}（{p}）。本次已记入 {VIOLATION_LOG}")
    return pd.read_csv(p, **kwargs)


# ---------------------------------------------------------------- CLI
READ_RE = re.compile(r"\bread_(parquet|csv|table)\s*\(|\bParquetFile\s*\(")
SKIP_DIRS = {".venv", "_bak", "_backup", "__pycache__", "_archive", "node_modules"}


def list_readers(root: Path = REPO) -> list[tuple[str, int, str]]:
    """读取方清单：同时出现「测试段路径」与「读取调用」的 .py 文件。

    只看 `_test` 字面量与 read_* 调用同文件出现 —— 这是「可能读测试段」的上界，
    真读到哪一行仍以运行期台账（logs/testset_access.jsonl）为准。
    """
    out = []
    for dp, dn, fn in os.walk(root):
        dn[:] = [d for d in dn if d not in SKIP_DIRS]
        for f in fn:
            if not f.endswith(".py"):
                continue
            p = Path(dp) / f
            try:
                txt = p.read_text(encoding="utf-8", errors="ignore")
            except Exception:                                   # noqa: BLE001
                continue
            if "_test" not in txt:
                continue
            n = len(READ_RE.findall(txt))
            if n:
                out.append((str(p.relative_to(root)).replace("\\", "/"), n, "read calls"))
    return sorted(out)


def status() -> int:
    print(f"TEST_DIR = {TEST_DIR}")
    print(f"锁文件   = {'存在' if LOCK.exists() else '不存在'}")
    print(f"当前 unlock_id = {_active_unlock()}")
    for name, p in (("未登记日志(C1)", VIOLATION_LOG), ("已登记台账", REGISTRY)):
        n = len([x for x in p.read_text(encoding="utf-8").splitlines() if x.strip()]) if p.exists() else 0
        print(f"{name}: {n} 条  {p}")
    return 0


def main(argv: list[str] | None = None) -> int:
    import argparse

    ap = argparse.ArgumentParser()
    ap.add_argument("--list-readers", action="store_true", help="打印读取方清单")
    ap.add_argument("--status", action="store_true", help="打印锁状态与两份日志条数")
    a = ap.parse_args(argv)
    if a.list_readers:
        rows = list_readers()
        for rel, n, note in rows:
            print(f"{rel}\t{n}\t{note}")
        print(f"# 共 {len(rows)} 个候选读取方")
        return 0
    return status()


if __name__ == "__main__":
    raise SystemExit(main())
