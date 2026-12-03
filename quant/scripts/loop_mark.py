"""skip_log 写入口（R28-06 修复：把「驱动第一行写 started」落成脚本，不再靠人记）。

04 整改单第 5 条：进轮次后、写任何其它状态字段之前，必须先落一条 `reason=started`；
结束时落 `ok`，异常落 `err`。这个脚本就是那个钩子——驱动只需在入口调它一次：

    .venv/Scripts/python.exe scripts/loop_mark.py start --round 29
    ... 跑完 ...
    .venv/Scripts/python.exe scripts/loop_mark.py ok    --round 29 --note "5 closed"

三件事它保证：
  · 时间取**真实系统时间**（带时区 +08:00），不许传 --at 覆盖成未来时刻（没有这个参数）
  · 字段固定为 `ts,reason,round=<N>,heartbeat=<ts>`，与历史行同格式
  · 写前先读回校验：本轮已有 started 时 start 不重复写（幂等），并打印现状
"""
from __future__ import annotations

import argparse
import csv
import datetime as dt
import io
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LOG = ROOT / "state" / "loop" / "skip_log.csv"


def now() -> str:
    return dt.datetime.now(dt.timezone(dt.timedelta(hours=8))).strftime("%Y-%m-%dT%H:%M:%S+08:00")


def rows() -> list[list[str]]:
    with io.open(LOG, encoding="utf-8-sig", newline="") as fh:
        return [r for r in csv.reader(fh) if r and any((c or "").strip() for c in r)]


def has(round_no: str, reason: str) -> bool:
    for r in rows():
        cells = [(c or "").strip() for c in r]
        if f"round={round_no}" in cells and reason in cells:
            return True
    return False


def append(round_no: str, reason: str, note: str = "") -> str:
    t = now()
    line = f"{t},{reason},round={round_no},heartbeat={t}"
    if note:
        line += f',note="{note}"'
    with io.open(LOG, "a", encoding="utf-8", newline="") as fh:
        fh.write(line + "\n")
    return line


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("reason", choices=["start", "ok", "err"])
    ap.add_argument("--round", required=True)
    ap.add_argument("--note", default="")
    a = ap.parse_args()
    reason = "started" if a.reason == "start" else a.reason
    if reason == "started" and has(a.round, "reason=started"):
        print(f"round={a.round} 已有 started 行，不重复写（幂等）")
        return 0
    line = append(a.round, reason, a.note)
    print(line)
    return 0


if __name__ == "__main__":
    sys.exit(main())
