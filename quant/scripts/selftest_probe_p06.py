# -*- coding: utf-8 -*-
"""反例测试 · P06「运行中 vs 结构坏了」（R46）

背景：2026-12-01 17:2x 同一轮里 P06 先后判 GREEN → RED → BLOCKED。
根因不是数据变了，是**判据把「管线正在跑」当成「结构坏了」**：
管线逐步骤落盘，跑到第 1 步时 state 里只有 1 条 status=running，
旧判据看到 ok=0<9 直接判 RED。于是每轮只要「先跑管线、再跑探针」，
P06 必然假红；反过来探针先跑、管线后跑，它就绿——同一个事实两个结论。

四个控制组（用 NAJIA_PIPELINE_DIR 指向临时目录，绝不碰真 state）：
  A 今日 running 且 updated_at 刚写过   → BLOCKED(2)，不是 RED 也不是 GREEN
  B 今日 running 但卡了 2 小时          → RED(1)（真挂死要报红）
  C 今日 9 步全 ok                      → GREEN(0)
  D 今日 9 条记录但 2 步 skipped        → RED(1)（「条数凑齐」不许变绿）

用法：.venv/Scripts/python.exe scripts/selftest_probe_p06.py
"""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import tempfile
from datetime import datetime, timedelta
from pathlib import Path

QUANT = Path(__file__).resolve().parents[1]
PY = str(QUANT / ".venv" / "Scripts" / "python.exe")
PROBE = QUANT / "scripts" / "probes" / "p06_pipeline_state_integrity.py"
KEYS = ["probe", "flow", "ingest", "events", "breadth", "factors", "config", "chain", "accept"]
RESULTS: list[tuple[str, bool, str]] = []


def _steps(statuses: list[str]) -> list[dict]:
    return [{"key": k, "name": k, "status": st, "started_at": "2026-12-01T17:00:00",
             "duration_ms": 1, "rows": 1, "error": None}
            for k, st in zip(KEYS, statuses)]


def _write(dir_: Path, date: str, steps: list[dict], updated_at: str) -> None:
    (dir_ / f"{date}.json").write_text(json.dumps(
        {"as_of": date, "updated_at": updated_at, "steps": steps}, ensure_ascii=False),
        encoding="utf-8")


def _run_probe(dir_: Path) -> tuple[int, dict]:
    env = dict(os.environ, NAJIA_PIPELINE_DIR=str(dir_))
    r = subprocess.run([PY, str(PROBE)], cwd=str(QUANT), capture_output=True, text=True,
                       encoding="utf-8", errors="replace", timeout=120, env=env)
    try:
        return r.returncode, json.loads((r.stdout or "").strip())
    except ValueError:
        return r.returncode, {"verdict": "PARSE_FAIL", "actual": (r.stdout + r.stderr)[-200:]}


def case(name: str, build, expect_exit: int, must_in_actual: str = "") -> None:
    tmp = Path(tempfile.mkdtemp())
    try:
        build(tmp)
        rc, doc = _run_probe(tmp)
        ok = rc == expect_exit
        if must_in_actual:
            ok = ok and must_in_actual in str(doc.get("actual", "")) + str(doc.get("fact", ""))
        RESULTS.append((name, ok, f"exit={rc}(期望{expect_exit}) verdict={doc.get('verdict')}"))
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def main() -> int:
    now = datetime.now().astimezone()

    def a(tmp: Path) -> None:                       # 运行中（刚写过）
        _write(tmp, "2026-11-28", _steps(["ok"] * 9), "2026-11-28T17:30:00")
        _write(tmp, "2026-12-01", _steps(["running"] + ["idle"] * 8),
               now.isoformat(timespec="seconds"))

    def b(tmp: Path) -> None:                       # running 卡 2 小时
        _write(tmp, "2026-12-01", _steps(["running"] + ["idle"] * 8),
               (now - timedelta(hours=2)).isoformat(timespec="seconds"))

    def c(tmp: Path) -> None:                       # 全 ok
        _write(tmp, "2026-12-01", _steps(["ok"] * 9), now.isoformat(timespec="seconds"))

    def d(tmp: Path) -> None:                       # 9 条但 2 步 skipped
        _write(tmp, "2026-12-01",
               _steps(["ok"] * 7 + ["skipped", "skipped"]), now.isoformat(timespec="seconds"))

    case("A 运行中→BLOCKED(2)", a, 2, "正在执行")
    case("B 卡2小时→RED(1)", b, 1, "按挂死处理")
    case("C 九步全ok→GREEN(0)", c, 0)
    case("D 9条但2步skipped→RED(1)", d, 1, "skipped")

    print("=" * 72)
    bad = sum(1 for _, ok, _ in RESULTS if not ok)
    for name, ok, note in RESULTS:
        print(f"{'PASS' if ok else 'FAIL'}  {name:<26} {note}")
    print("=" * 72)
    print(f"合计 {len(RESULTS)} 条：PASS {len(RESULTS) - bad} / FAIL {bad}")
    out = QUANT / "state" / "loop" / "selftest_probe_p06_46.json"
    out.write_text(json.dumps({"results": [{"case": n, "pass": o, "note": t}
                                           for n, o, t in RESULTS],
                               "pass": len(RESULTS) - bad, "fail": bad},
                              ensure_ascii=False, indent=1), encoding="utf-8")
    return 0 if bad == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
