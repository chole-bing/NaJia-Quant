"""skip_log 配对自检（R28-06 / 04 整改单第 5 条守卫）。

规则：每一轮在 `state/loop/skip_log.csv` 里必须成对出现
`reason=started` 与终态行（`ok` / `err`）。
缺 started 的轮次，只允许用一条**当轮真实时间**的 `reason=gap_detected` 行
显式登记缺口（不许回填历史时间戳——伪造时间戳违反 02 §4 铁律 9）。

用法：
  .venv/Scripts/python.exe scripts/check_skip_log.py            # 最近 5 轮
  .venv/Scripts/python.exe scripts/check_skip_log.py --rounds 25,26,27,28
退出码：0 = 全部成对或缺口已登记；1 = 存在未登记缺口。
"""
from __future__ import annotations

import argparse
import csv
import io
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LOG = ROOT / "state" / "loop" / "skip_log.csv"


def _rows() -> list[list[str]]:
    with io.open(LOG, encoding="utf-8-sig", newline="") as fh:
        return [r for r in csv.reader(fh) if r and any((c or "").strip() for c in r)]


def _round_of(row: list[str]) -> str:
    for c in row:
        c = (c or "").strip()
        if c.startswith("round="):
            return c.split("=", 1)[1]
    return ""


def audit(rounds: list[str] | None = None) -> tuple[list[dict], int]:
    rows = _rows()
    table: dict[str, dict] = {}
    for r in rows:
        rid = _round_of(r)
        if not rid:
            continue
        rec = table.setdefault(rid, {"round": rid, "started": 0, "final": 0,
                                     "gap": 0, "ok": 0, "err": 0})
        cells = [(c or "").strip() for c in r]
        # 只认整字段相等：note 里出现 "reason=started" 字样不算一次 started
        if "reason=started" in cells:
            rec["started"] += 1
        elif "reason=gap_detected" in cells:
            rec["gap"] += 1
        if "ok" in cells:
            rec["ok"] += 1
        if "err" in cells:
            rec["err"] += 1
    recs = list(table.values())
    recs.sort(key=lambda x: int(x["round"]) if x["round"].isdigit() else 0)
    if rounds:
        want = set(rounds)
        recs = [x for x in recs if x["round"] in want]
    else:
        recs = recs[-5:]
    bad = 0
    for rec in recs:
        final = rec["ok"] + rec["err"]
        rec["verdict"] = "PASS"
        if final and not rec["started"]:
            if rec["gap"]:
                rec["verdict"] = "GAP_REGISTERED"
            else:
                rec["verdict"] = "FAIL_NO_STARTED"
                bad += 1
        elif not final:
            rec["verdict"] = "OPEN_NO_FINAL"     # 正在跑，不算失败
    return recs, bad


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--rounds", default="", help="逗号分隔的轮号，空=最近 5 轮")
    a = ap.parse_args()
    want = [x.strip() for x in a.rounds.split(",") if x.strip()] or None
    recs, bad = audit(want)
    print(f"{'round':>5}  {'started':>7} {'ok':>3} {'err':>3} {'gap':>3}  verdict")
    for r in recs:
        print(f"{r['round']:>5}  {r['started']:>7} {r['ok']:>3} {r['err']:>3} "
              f"{r['gap']:>3}  {r['verdict']}")
    print(f"不通过 {bad} 轮 / 共 {len(recs)} 轮")
    return 1 if bad else 0


if __name__ == "__main__":
    raise SystemExit(main())
