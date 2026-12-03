# coding: utf-8
"""把本轮两行日更的 item_id 从 'daily' 改成 'daily-<被补的交易日>'。

为什么只改 item_id：本轮 11:06 写入时 item_id 写成 'daily'，而 started_at 是**真实
执行时刻** 2026-11-25T11:06——于是账本上看不出这两行各自补的是 11-23 还是 11-24，
acceptance「每个交易日一条记录」无法被机器核对。改的是**标签**，不改任何事实字段
（started_at/ended_at/exit_code/executor/note 逐字保留），并在 evidence 里披露。
"""
from __future__ import annotations

import csv
import io
import sys
from pathlib import Path

Q = Path(__file__).resolve().parents[1]
P = Q / "b/_ledger/runs.csv"
rows = list(csv.DictReader(io.open(P, encoding="utf-8-sig")))
cols = list(rows[0].keys())

dailies = [r for r in rows if r["executor"] == "e.run_daily"]
# note 被截成末 600 字，开头 {"date": ...} 已被切掉，所以按**执行顺序**给日期：
# 本轮先跑 11-23、后跑 11-24（日志 logs/loop/HR-02.log 两条记录可对）。
DATES = ["2026-11-23", "2026-11-24"]
if len(dailies) != len(DATES):
    print(f"预期 {len(DATES)} 行日更，实际 {len(dailies)} 行，拒绝改动")
    sys.exit(1)

for r, d in zip(dailies, DATES):
    old = r["item_id"]
    r["item_id"] = f"daily-{d}"
    print(f"  {r['run_id']}: item_id {old!r} → {r['item_id']!r} (started_at 保持 {r['started_at']})")

with P.open("w", encoding="utf-8-sig", newline="") as f:
    w = csv.DictWriter(f, fieldnames=cols, lineterminator="\n")
    w.writeheader()
    for r in rows:
        w.writerow({k: r[k] for k in cols})

print("\n写回完成，复核：")
for r in csv.DictReader(io.open(P, encoding="utf-8-sig")):
    if r["executor"] == "e.run_daily":
        print(f"  {r['item_id']:<16} {r['started_at']} exit={r['exit_code']} {r['executor']}")
