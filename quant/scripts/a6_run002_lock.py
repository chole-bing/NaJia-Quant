#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""A6 参数锁时序 · RUN-002 锁档生成器（口径：重锁 + 开 RUN-002，N 从 0 起算）。

口径（2026-11-19 拍板，来自待办总账 §五-14）：
  · RUN-001 的 98 条 trial 是**探索期**产物，不入正式统计；
    其 params_lock_audit.json 已如实记 a6_satisfied=false（锁晚于首条 trial），
    这条 FAIL 指向真实发生过的事（round 6 换过假设池），不修改、不删除。
  · 正式统计从 RUN-002 起，N_base = 0，参数池在**第一条 RUN-002 trial 之前**锁定。

本脚本做两件事，必须分两次调用（顺序即证据）：

  第 1 步（跑任何 RUN-002 trial 之前）：
      .venv/Scripts/python.exe scripts/a6_run002_lock.py lock
    → 写 runs/RUN-002/params_lock_audit.json，params_locked_at = 当前时刻，
      并记录参数池三类文件的 sha256 + mtime（锁的是哪一份参数，可核）。

  第 2 步（RUN-002 已有 trial 之后）：
      .venv/Scripts/python.exe scripts/a6_run002_lock.py sync-ledger
    → 把锁档里的时间戳投影到 trials.params_locked_at（该列语义是「本 run 参数锁定时刻」，
      但表必须先有一行才能写；所以只能在首条 trial 之后投影，时间戳本身来自第 1 步的
      文件，不是事后现取的时间）。

注意：不写 check.py、不改 RUN-001 任何记录。
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

RUN_ID = "RUN-002"
SUPERSEDES = "RUN-001"


def lock_path(run_id: str = RUN_ID) -> Path:
    return ROOT / "runs" / run_id / "params_lock_audit.json"

# 参数池：改这些文件 = 改参数空间。锁档里落 sha256 + mtime，事后可核「锁的是哪一版」。
PARAM_FILES = (
    "engine/hypotheses.py",
    "engine/hypotheses_r6.py",
    "engine/mutate.py",
    "engine/gates.py",
    "engine/dsl.py",
    "d/config.yaml",
)


def _sha(p: Path) -> str:
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def param_pool() -> list[dict]:
    out = []
    for rel in PARAM_FILES:
        p = ROOT / rel
        if not p.exists():
            out.append({"file": rel, "exists": False})
            continue
        st = p.stat()
        out.append({
            "file": rel,
            "exists": True,
            "sha256": _sha(p),
            "mtime": datetime.fromtimestamp(st.st_mtime).isoformat(timespec="seconds"),
            "bytes": st.st_size,
        })
    return out


def n_trials_in(run_id: str) -> int:
    import duckdb
    con = duckdb.connect(str(ROOT / "ledger.duckdb"), read_only=True)
    try:
        return int(con.execute("SELECT count(*) FROM trials WHERE run_id=?", [run_id]).fetchone()[0])
    finally:
        con.close()


def cmd_lock(run_id: str = RUN_ID) -> int:
    LOCK_PATH = lock_path(run_id)
    LOCK_PATH.parent.mkdir(parents=True, exist_ok=True)
    if LOCK_PATH.exists():
        print(f"BLOCKED: {LOCK_PATH.relative_to(ROOT)} 已存在。锁档不可覆盖（覆盖=改历史）。")
        return 1
    n = n_trials_in(run_id)
    if n > 0:
        print(f"BLOCKED: {run_id} 已有 {n} 条 trial，此刻加锁必然晚于首条 trial → A6 不可能满足。"
              f"请开新的 run（RUN-00x）再锁。")
        return 1

    ts = datetime.now().isoformat(timespec="seconds")
    payload = {
        "run_id": run_id,
        "params_locked_at": ts,
        "n_base": 0,
        "n_base_note": f"{run_id} 正式统计的 N 从 0 起算（首条 trial 尚未产生，故此值为真 0，不是占位）",
        "supersedes": SUPERSEDES,
        "supersedes_reason": (
            "RUN-001 记为**探索期**，不入正式统计：其 98 条 trial 起跑于 2026-11-16T18:05:51，"
            "而参数池 hypotheses_r6.py 的 mtime 为 2026-11-16T21:51:13（晚于首条 trial）→ "
            "该 run 期间参数池确实被替换过，A6 在其上判 FAIL 是事实陈述。"
            "正式统计自 RUN-002 重新起算，参数池在本文件时间戳处冻结。"
        ),
        "locked_by": "scripts/a6_run002_lock.py",
        "param_pool": param_pool(),
        "param_pool_sha256_all": hashlib.sha256(
            "".join(x.get("sha256", "") for x in param_pool()).encode()
        ).hexdigest(),
        "first_trial_created_at": None,
        "a6_satisfied": None,
        "a6_satisfied_note": f"首条 {run_id} trial 落地后，由同一脚本 sync-ledger 子命令回填并与本时间戳比对",
    }
    LOCK_PATH.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"锁定 → {LOCK_PATH.relative_to(ROOT)}")
    print(f"  run_id={run_id}  params_locked_at={ts}  n_base=0  supersedes={SUPERSEDES}")
    print(f"  参数池 {len([x for x in payload['param_pool'] if x.get('exists')])}/{len(PARAM_FILES)} 个文件已记 sha256")
    return 0


def cmd_sync(run_id: str = RUN_ID) -> int:
    """首条 trial 之后：回填 first_trial_created_at / a6_satisfied，并投影到 trials 列。"""
    LOCK_PATH = lock_path(run_id)
    if not LOCK_PATH.exists():
        print(f"BLOCKED: {LOCK_PATH.relative_to(ROOT)} 不存在，先跑 lock")
        return 1
    d = json.loads(LOCK_PATH.read_text(encoding="utf-8"))
    locked_at = datetime.fromisoformat(d["params_locked_at"])

    from engine.ledger import Ledger
    led = Ledger(ROOT / "ledger.duckdb")
    try:
        row = led.conn.execute(
            "SELECT min(created_at), count(*) FROM trials WHERE run_id=?", [run_id]
        ).fetchone()
        first, cnt = row[0], int(row[1])
        if first is None or cnt == 0:
            print(f"BLOCKED: {run_id} 尚无 trial，无从比对（先跑 accept/rerun.py）")
            return 1
        ok = locked_at < first
        led.conn.execute(
            "UPDATE trials SET params_locked_at=? WHERE run_id=? AND params_locked_at IS NULL",
            [d["params_locked_at"], run_id],
        )
        d["first_trial_created_at"] = str(first)
        d["n_trials_at_sync"] = cnt
        d["a6_satisfied"] = bool(ok)
        d["a6_check"] = (
            f"params_locked_at={d['params_locked_at']} "
            f"{'<' if ok else '>='} 同 run 首条 trial {first}"
        )
        LOCK_PATH.write_text(json.dumps(d, ensure_ascii=False, indent=2), encoding="utf-8")
        print(f"{'PASS' if ok else 'FAIL'}: {d['a6_check']}")
        print(f"  {run_id} 共 {cnt} 条 trial，params_locked_at 已投影入库")
    finally:
        led.close()
    return 0 if d["a6_satisfied"] else 1


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="A6 RUN-002 参数锁档")
    ap.add_argument("action", choices=["lock", "sync-ledger"])
    ap.add_argument("--run-id", default=RUN_ID)
    a = ap.parse_args(argv)
    return cmd_lock(a.run_id) if a.action == "lock" else cmd_sync(a.run_id)


if __name__ == "__main__":
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass
    sys.exit(main())
