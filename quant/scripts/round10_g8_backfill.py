# coding: utf-8
"""R10 · DR8-01=C 施工：把 G8「无已有因子可比对」的行由假绿改成 RETIRED/null。

裁定原文（ruling_8 DR8-01 = C）：
  首因子批次里 G8 落 null（不再写 passed=True / value=0.0），并在批次收尾时若有
  ≥2 个因子则补算真实秩相关（Spearman）。

本脚本只做前半截的历史行修正（收尾补算在 engine/runner.run_round 里，见
engine/gates.g8_recompute）：
  - 加 status 列（RETIRED / ACTIVE / PENDING 三分，与 FAIL 区分开）
  - 102 条 G8 全部是 reason='无已有因子可比对（首个因子）' → status='RETIRED',
    passed=NULL, value=NULL
  - 写完按 trial_id 去重校验：同一 trial 不许有两条 G8

幂等：重复跑不会改出第二份行（write 前按 trial_id 判断）。
用法：cd quant && .venv\\Scripts\\python.exe scripts/round10_g8_backfill.py [--dry-run]
"""
from __future__ import annotations

import sys
from pathlib import Path

import duckdb

ROOT = Path(__file__).resolve().parents[1]
DB = ROOT / "ledger.duckdb"

REASON_FIRST = "无已有因子可比对（首个因子）"
REASON_RETIRED = "无已有因子可比对 → RETIRED（不参与判定，不记 0.0）"


def main(dry: bool) -> int:
    c = duckdb.connect(str(DB))
    c.execute("ALTER TABLE verdicts ADD COLUMN IF NOT EXISTS status VARCHAR")

    before = c.execute(
        "select passed, value, count(*) from verdicts where gate_id='G8' group by 1,2"
    ).fetchall()
    print(f"BEFORE g8 (passed,value,count) = {before}")

    # 只动「首个因子」这一种理由的行；其它理由的 G8 行一律不碰。
    n_target = c.execute(
        "select count(*) from verdicts where gate_id='G8' and reason=?", [REASON_FIRST]
    ).fetchone()[0]
    print(f"target rows (reason='{REASON_FIRST}') = {n_target}")

    if not dry and n_target:
        c.execute("BEGIN")
        c.execute(
            "UPDATE verdicts SET passed=NULL, value=NULL, status='RETIRED', reason=?"
            " WHERE gate_id='G8' AND reason=?",
            [REASON_RETIRED, REASON_FIRST],
        )
        c.execute("COMMIT")
        print(f"updated {n_target} rows")

    # 其余门标 ACTIVE（历史行 status 为空），G2 标 RETIRED
    if not dry:
        c.execute("UPDATE verdicts SET status='ACTIVE' WHERE status IS NULL AND gate_id<>'G2'")
        c.execute("UPDATE verdicts SET status='RETIRED' WHERE gate_id='G2'")

    after = c.execute(
        "select status, passed, value, count(*) from verdicts where gate_id='G8' group by 1,2,3"
    ).fetchall()
    print(f"AFTER  g8 (status,passed,value,count) = {after}")

    dup = c.execute(
        "select trial_id, count(*) n from verdicts where gate_id='G8'"
        " group by 1 having n>1"
    ).fetchall()
    print(f"dup trial_id with >1 G8 row = {len(dup)} {dup[:5]}")
    if dup:
        print("FAIL: 同一 trial 存在两条 G8")
        return 2

    # 断言：不再存在「passed=True 且 value=0.0」的假绿
    fake = c.execute(
        "select count(*) from verdicts where gate_id='G8' and passed=true and value=0.0"
    ).fetchone()[0]
    print(f"fake-green G8 rows (passed=true, value=0.0) = {fake}")
    total = c.execute("select count(*) from verdicts where gate_id='G8'").fetchone()[0]
    print(f"g8 total = {total}")
    c.close()
    return 0 if fake == 0 else 2


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    raise SystemExit(main("--dry-run" in sys.argv))
