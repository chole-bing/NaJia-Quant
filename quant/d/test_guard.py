# -*- coding: utf-8 -*-
"""测试集读取硬拦（HR-01 · 老板 2026-11-25 裁定 B+C）。

规则
----
任何代码路径落到 `quant/data/_test/` 下：
  · 先追加一行 JSON 到 `quant/logs/loop/test_access.jsonl`
    （时间 / 进程 / 调用栈 / 路径 / 操作 / 是否放行）；
  · 默认**抛 `TestSetAccessError`**，读取不发生；
  · 只有显式设置 `NAJIA_TESTSET_ALLOW=1` 且传入 `purpose` 时才放行，
    日志里 `authorized=true`，留痕不消失。

为什么是硬拦而不是只记账
------------------------
第 8 轮接的是「登记制」守卫（`d/testset_guard.py`）：读到只记账、照样放行。
老板第 12 轮选 B+C，明确要求「任何代码读到 quant/data/_test/ 直接抛错并写访问日志」，
所以本模块是默认拒绝，`testset_guard.read_test_parquet/read_test_csv` 已改为先过这里。

边界
----
· 本模块只读路径、算哈希、写日志，**不修改 `_test/` 内任何文件内容**。
· 日志只写仓库内 `quant/logs/loop/`，不写 C 盘。
"""
from __future__ import annotations

import json
import os
import traceback
from datetime import datetime, timedelta, timezone
from pathlib import Path

CST = timezone(timedelta(hours=8))
REPO = Path(__file__).resolve().parents[1]
TEST_DIR = (REPO / "data" / "_test").resolve()
LOG_PATH = REPO / "logs" / "loop" / "test_access.jsonl"

#: 唯一的放行开关；必须显式设为 "1"，且调用方要给 purpose
ALLOW_ENV = "NAJIA_TESTSET_ALLOW"


class TestSetAccessError(PermissionError):
    """命中测试集目录且未获放行。"""


def _now() -> str:
    return datetime.now(CST).isoformat(timespec="seconds")


def is_test_path(path) -> bool:
    """路径是否位于 `quant/data/_test/` 之内（解析软链后比较）。"""
    try:
        Path(path).resolve().relative_to(TEST_DIR)
        return True
    except (ValueError, OSError):
        return False


def _stack(skip: int = 2, depth: int = 8) -> list[str]:
    """调用栈摘要（文件:行 函数），去掉本模块自身的两帧。"""
    out = []
    for fr in traceback.extract_stack()[:-skip][-depth:]:
        out.append(f"{Path(fr.filename).name}:{fr.lineno} {fr.name}")
    return out


def _log(rec: dict) -> None:
    """追加一行；写日志失败不能掩盖拦截，故只在 stderr 报错后继续抛原异常。"""
    try:
        LOG_PATH.parent.mkdir(parents=True, exist_ok=True)
        with open(LOG_PATH, "a", encoding="utf-8") as f:
            f.write(json.dumps(rec, ensure_ascii=False) + "\n")
    except Exception as exc:  # noqa: BLE001
        print(f"[test_guard] log_write_failed {type(exc).__name__}: {exc}", flush=True)


def guard_path(path, *, op: str = "read", script: str | None = None,
               purpose: str | None = None) -> Path:
    """读取前调用。命中 `_test/` → 写日志并抛错（除非显式放行）。

    返回解析后的 Path，便于调用方直接使用。
    """
    p = Path(path)
    if not is_test_path(p):
        return p

    allow = (os.environ.get(ALLOW_ENV) or "").strip() == "1"
    authorized = allow and bool(purpose)
    rec = {
        "ts": _now(),
        "pid": os.getpid(),
        "op": op,
        "path": str(p.resolve()),
        "rel": str(p.resolve().relative_to(TEST_DIR)).replace("\\", "/"),
        "authorized": authorized,
        "script": script or os.environ.get("NAJIA_SCRIPT", "?"),
        "purpose": purpose or "",
        "stack": _stack(),
    }
    _log(rec)
    if authorized:
        return p.resolve()
    raise TestSetAccessError(
        f"禁止读取测试集：{rec['rel']}（完整路径 {rec['path']}）。"
        f"如需人工复核，显式设置 {ALLOW_ENV}=1 并传 purpose；本次访问已记入 {LOG_PATH}"
    )


if __name__ == "__main__":
    import sys

    target = sys.argv[1] if len(sys.argv) > 1 else str(TEST_DIR / "etf_daily_test.parquet")
    print(f"TEST_DIR = {TEST_DIR}")
    print(f"LOG      = {LOG_PATH}")
    try:
        guard_path(target, op="cli_probe", script="d/test_guard.py")
    except TestSetAccessError as exc:
        print(f"BLOCKED: {exc}")
        raise SystemExit(2)
    print("ALLOWED")
