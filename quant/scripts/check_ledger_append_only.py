# -*- coding: utf-8 -*-
"""账本只增断言（M5-3）。

四条，任一不成立 exit=1：
  1. runs.csv 数据行数 >= state/loop/ledger_snapshot.json 的 rows（首次跑写快照）
  2. 每行 status ∈ {ok, partial, voided}
  3. item_id 以 daily- 开头且 status ∈ {ok, partial} 的行，d/out/<date>/ 必须存在
     （R25-38：原来只查 ok，partial 行不受保护，移走 d/out 仍能过）
  4. runs_voided.csv 的 run_id 必须在 runs.csv 里且该行 status=voided

用法（quant/ 下）：.venv\\Scripts\\python.exe scripts\\check_ledger_append_only.py
"""
from __future__ import annotations

import csv
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RUNS = ROOT / "b" / "_ledger" / "runs.csv"
VOIDED = ROOT / "b" / "_ledger" / "runs_voided.csv"
D_OUT = ROOT / "d" / "out"
SNAP = ROOT / "state" / "loop" / "ledger_snapshot.json"
ALLOWED = {"ok", "partial", "voided"}


def _rows(p: Path) -> list[dict]:
    if not p.exists():
        return []
    with p.open("r", encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def main() -> int:
    fails: list[str] = []
    rows = _rows(RUNS)
    n = len(rows)
    print(f"[1] runs.csv 数据行数 = {n}")

    snap = {}
    if SNAP.exists():
        snap = json.loads(SNAP.read_text(encoding="utf-8"))
    prev = int(snap.get("rows") or 0)
    if n < prev:
        fails.append(f"行数减少：快照 {prev} → 现在 {n}（append-only 被破坏）")
    else:
        if n > prev or not snap:
            SNAP.parent.mkdir(parents=True, exist_ok=True)
            SNAP.write_text(json.dumps({
                "rows": n, "updated_at": datetime.now(timezone.utc).astimezone()
                .isoformat(timespec="seconds"), "source": "scripts/check_ledger_append_only.py",
            }, ensure_ascii=False, indent=2), encoding="utf-8")
            print(f"      快照已更新：{prev} → {n}")
        print(f"      快照 {prev} / 现在 {n}：只增成立")

    print("[2] status 枚举")
    bad = [(r.get("run_id"), r.get("status")) for r in rows if (r.get("status") or "") not in ALLOWED]
    if bad:
        fails.append(f"非法 status：{bad[:5]}")
    else:
        print(f"      全部 ∈ {sorted(ALLOWED)}")

    print("[3] status ∈ {ok, partial} 的 daily-* 必须在 d/out/<date>/ 有目录")
    missing = []
    for r in rows:
        iid = (r.get("item_id") or "").strip()
        if iid.startswith("daily-") and (r.get("status") or "") in {"ok", "partial"}:
            date = iid[len("daily-"):]
            if not (D_OUT / date).is_dir():
                missing.append(f"{iid}(run_id={r.get('run_id')})")
    if missing:
        fails.append(f"账本说 ok/partial 但 d/out 无目录：{missing}")
    else:
        print("      无假 ok")

    print("[4] runs_voided 必须指向 runs.csv 里 status=voided 的 run_id")
    vrows = _rows(VOIDED)
    idx = {r.get("run_id"): (r.get("status") or "") for r in rows}
    vbad = []
    for v in vrows:
        rid = v.get("run_id")
        if rid not in idx:
            vbad.append(f"{rid} 不在 runs.csv")
        elif idx[rid] != "voided":
            vbad.append(f"{rid} 在 runs.csv 里 status={idx[rid]}，不是 voided")
    if vbad:
        fails.append(f"凭空作废：{vbad}")
    else:
        print(f"      {len(vrows)} 条作废全部对得上")

    if fails:
        for f in fails:
            print(f"FAIL {f}", file=sys.stderr)
        print("LEDGER_CHECK=FAIL")
        return 1
    print("LEDGER_CHECK=OK")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
