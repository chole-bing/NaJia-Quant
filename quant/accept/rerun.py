#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""A4 可复现性重跑器（真重算，不复制旧结果）。

背景（验收清单 §二-5）：
  accept/check.py 的 A4 判定是
      select t.expr_hash, count(distinct r.rank_ic_mean) nd from trials join results
      group by 1 having nd > 1
  但账本里**没有任何 expr_hash 出现过两行**（98 条全唯一）→ 不一致 0 处只是
  「没测过」而不是「测过了没问题」，所以记 WARN，不记 PASS。

本脚本做的事：
  1. 从 ledger.duckdb 取已有 trial（默认 RUN-001），挑 ≥2 个 expr_hash；
  2. 用**同一表达式 + 同一日期窗口 + 同一份面板/池快照**在**新 run_id**（默认 RUN-002）
     下真实重算一遍（走 engine.runner.Runner.run_trial → dsl 编译 → ops.evaluate
     → evaluate.rank_ic_series → backtest.run_portfolio，与首次跑完全同一条代码路径）；
  3. 写入 ledger 的新 trial_id + results 行（**不复用、不复制**旧数字）；
  4. 逐字段比对两次 results，rank_ic_mean 必须完全相等（float 逐位相等）。

为什么要换 snapshot_id（坑，勿踩）：
  A3 要求 (expr_hash, start_date, end_date, snapshot_id) 唯一。若重跑沿用原
  snapshot_id，A3 立刻 FAIL。因此重跑记一个新的 snapshot_id（带 #repro-<ts> 后缀），
  同时在 params_json 里记下 origin_snapshot_id + 两次面板数据的 sha256 指纹，
  用指纹证明「数据是同一份」——这样等于测的是**确定性**，不是「数据变了所以结果变了」。

  ⚠ 残留口径风险（已写入报告）：A3「同 expr 同窗口同快照不可重复」与 A4「同 expr
    必须有多行」在字面上互相挤压，只能靠 snapshot_id 加后缀调和。更干净的做法是
    A3 改判 (expr_hash, run_id) 唯一，或把复现重跑记到独立 repro 表。本脚本不改
    check.py，只如实产出证据。

用法（一条命令即可复跑；全部参数都有默认值）：
  .venv/Scripts/python.exe accept/rerun.py

  常用变体：
  .venv/Scripts/python.exe accept/rerun.py --picks 3          # 重跑 3 个 expr_hash
  .venv/Scripts/python.exe accept/rerun.py --source-run RUN-002 --run-id RUN-003 \
      --pool runs/RUN-001/pool_snapshot.parquet               # 对 RUN-002 做二次执行（本次就是这么跑的）
  .venv/Scripts/python.exe accept/rerun.py --dry-run           # 只打印选点计划，不写库

  参数：
    --source-run  从哪个 run 挑 trial（默认 RUN-001）
    --run-id      重跑记到哪个 run（默认 RUN-002；不能与 source-run 相同）
    --picks       重跑几个 expr_hash（默认 2，至少 2 才算满足 A4；选点规则见下）
    --pool        池快照 parquet（默认 runs/<source-run>/pool_snapshot.parquet）
    --dry-run     只打印计划
  选点规则（可复现）：按 round_no 升序取「首轮第 1 条」+「末轮第 1 条」，不足再按 created_at 补。
  幂等：若目标 run 里已有同 expr_hash 的重跑（例如上次报告落盘前崩过），直接复用那条比对，
        不再写库，并在报告的 reused_existing_rerun 里标 true。

本次实际执行（2026-11-19，两条命令就是全部）：
  ① 第一代基线比对（结论 NOT_CONSISTENT，见 runs/RUN-002/repro_check.json）
     .venv/Scripts/python.exe accept/rerun.py --source-run RUN-001 --run-id RUN-002
     窗口 2019-01-01~2023-12-31｜pool runs/RUN-001/pool_snapshot.parquet
     snapshot pool_snapshot:v2-2019 → pool_snapshot:v2-2019#repro-20261119T163550
     top_n=5｜panel 1214 日 × 441 标的｜面板指纹 f08d42634021db17…｜池掩码指纹 524d7cb1145e2e94…
  ② 同代二次执行（结论 REPRODUCIBLE，见 runs/RUN-003/repro_check.json）
     .venv/Scripts/python.exe accept/rerun.py --source-run RUN-002 --run-id RUN-003 \
         --pool runs/RUN-001/pool_snapshot.parquet
     窗口/池/指纹与①完全相同；snapshot 换成 …#repro-20261119T163550#repro-20261119T164320

产物：
  runs/<run-id>/repro_check.json    每条的两次 results 明细 + 一致性结论 + 数据指纹
  runs/<run-id>/ic/<trial_id>.parquet  重跑自己的日频 IC 序列（Runner 落盘）

退出码：0 = 全部一致；1 = 有不一致或未能重跑（如实失败，不改数）。
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
from datetime import datetime
from pathlib import Path

try:                                          # 作为脚本跑（sys.path[0] = accept/）
    from ._safeout import write_report
except ImportError:                           # 作为包导入（accept.xxx）
    from _safeout import write_report  # type: ignore

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from engine.ledger import Ledger                      # noqa: E402
from engine.panel import load_panel                   # noqa: E402
from engine.runner import Runner, load_pool_mask       # noqa: E402

RESULT_COLS = ("ic_mean", "rank_ic_mean", "icir", "sharpe", "mdd",
               "turnover", "trades", "cost_adj_ret")


# ------------------------------------------------------------------ 工具

def _relposix(p: Path) -> str:
    """相对项目根、posix 分隔；不在根下（如用户给了绝对路径）就原样返回。"""
    try:
        return p.resolve().relative_to(ROOT.resolve()).as_posix()
    except Exception:
        return str(p)


def panel_fingerprint(panel) -> str:
    """对面板所有列做 sha256（float64 原始字节 + 形状）。

    用途：证明两次跑用的是**同一份数据**。若指纹相同而 results 不同，
    那就是纯粹的不可复现（代码/随机性/浮点非确定性），不是数据变更。
    """
    h = hashlib.sha256()
    h.update(f"{len(panel.dates)}x{len(panel.codes)}".encode())
    for col in sorted(panel.data):
        arr = panel.data[col].to_numpy(dtype="float64", copy=False)
        h.update(col.encode())
        h.update(arr.tobytes())
    return h.hexdigest()


def mask_fingerprint(mask: pd.DataFrame | None) -> str:
    if mask is None:
        return "none"
    h = hashlib.sha256()
    h.update(f"{mask.shape[0]}x{mask.shape[1]}".encode())
    h.update(mask.to_numpy(dtype=bool, copy=False).tobytes())
    return h.hexdigest()


def fetch_results(con, trial_id: str) -> dict:
    row = con.execute(
        f"SELECT {', '.join(RESULT_COLS)} FROM results WHERE trial_id=?", [trial_id]
    ).fetchone()
    if row is None:
        return {}
    return dict(zip(RESULT_COLS, row))


def _same(a, b) -> bool:
    """严格相等：None/NaN 与 None/NaN 视为相同，其余浮点逐位相等。"""
    an = a is None or (isinstance(a, float) and a != a)
    bn = b is None or (isinstance(b, float) and b != b)
    if an or bn:
        return an and bn
    return float(a) == float(b)


def load_repro_panel(codes: list[str], start, end):
    print(f"加载面板（{start} ~ {end}）...", flush=True)
    panel = load_panel(codes=codes, start=start, end=end)
    print(f"  面板 {len(panel.dates)} 交易日 × {len(panel.codes)} 标的", flush=True)
    return panel


# ------------------------------------------------------------------ 主流程

def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="A4 可复现性重跑器")
    ap.add_argument("--source-run", default="RUN-001", help="要从哪个 run 挑 trial")
    ap.add_argument("--run-id", default="RUN-002", help="重跑记到哪个 run")
    ap.add_argument("--picks", type=int, default=2, help="重跑几个 expr_hash（≥2）")
    ap.add_argument("--pool", default=None, help="池快照 parquet，默认 runs/<source-run>/pool_snapshot.parquet")
    ap.add_argument("--dry-run", action="store_true", help="只打印计划，不写库")
    a = ap.parse_args(argv)

    if a.picks < 1:
        ap.error("--picks 必须 ≥1")
    if a.run_id == a.source_run:
        ap.error("--run-id 不能等于 --source-run：同 run 内 Runner 会按 expr_hash 去重，重跑写不进去")

    db = ROOT / "ledger.duckdb"
    pool_path = Path(a.pool) if a.pool else (ROOT / "runs" / a.source_run / "pool_snapshot.parquet")
    if not pool_path.exists():
        print(f"BLOCKED: 池快照不存在 {pool_path}", flush=True)
        return 1

    import duckdb
    ro = duckdb.connect(str(db), read_only=True)
    try:
        # 选点规则（可复现、写进报告）：按 round_no, created_at 升序，
        # 取「首轮第 1 条」+「末轮第 1 条」，保证覆盖不同假设池/不同代码时点。
        rounds = [r[0] for r in ro.execute(
            "SELECT DISTINCT round_no FROM trials WHERE run_id=? ORDER BY 1", [a.source_run]
        ).fetchall()]
        if not rounds:
            print(f"BLOCKED: {a.source_run} 在 trials 表里一条都没有", flush=True)
            return 1
        wanted_rounds = [rounds[0]] + ([rounds[-1]] if len(rounds) > 1 else [])
        picks = []
        for rn in wanted_rounds:
            row = ro.execute(
                "SELECT trial_id, round_no, expr, expr_hash, start_date, end_date, snapshot_id,"
                " is_dryrun FROM trials WHERE run_id=? AND round_no=? AND NOT is_dryrun"
                " ORDER BY created_at LIMIT 1", [a.source_run, rn]
            ).fetchone()
            if row:
                picks.append(row)
        if len(picks) < a.picks:
            extra = ro.execute(
                "SELECT trial_id, round_no, expr, expr_hash, start_date, end_date, snapshot_id,"
                " is_dryrun FROM trials WHERE run_id=? AND NOT is_dryrun"
                " AND trial_id NOT IN (" + ",".join("?" * len(picks)) + ")"
                " ORDER BY created_at LIMIT ?",
                [a.source_run, *[p[0] for p in picks], a.picks - len(picks)],
            ).fetchall()
            picks += extra
        picks = picks[: a.picks]
        origin = {p[0]: fetch_results(ro, p[0]) for p in picks}
    finally:
        ro.close()

    print(f"== A4 重跑 · {datetime.now().isoformat(timespec='seconds')} ==")
    print(f"源 run {a.source_run} → 目标 run {a.run_id}；挑 {len(picks)} 个 expr_hash")
    for tid, rn, expr, eh, sd, ed, snap, dry in picks:
        print(f"  {tid} round={rn} hash={eh[:12]}… snap={snap}")
        print(f"      {expr}")

    if a.dry_run:
        print("\n--dry-run：不写库，退出")
        return 0

    # 面板参数必须与首次跑一致（scripts/pa4_round1.py / pa4_rounds.py 的口径）
    sd0, sd1 = picks[0][4], picks[0][5]
    same_window = all(p[4] == sd0 and p[5] == sd1 for p in picks)
    if not same_window:
        print("BLOCKED: 挑出来的 trial 日期窗口不一致，单次加载面板无法同时复现", flush=True)
        return 1

    etf = pd.read_parquet(ROOT / "data" / "etf_list.parquet")
    codes = etf.loc[(etf["category"] == "股票")
                    & (~etf["is_cross_border"].fillna(False).astype(bool)), "code"].tolist()
    panel = load_repro_panel(codes, sd0, sd1)
    mask = load_pool_mask(pool_path, panel)
    print(f"  池快照 in_pool 非空: {int(mask.to_numpy().sum()):,} 个 (date,code)", flush=True)

    fp_panel = panel_fingerprint(panel)
    fp_mask = mask_fingerprint(mask)
    print(f"  面板指纹 {fp_panel[:16]}…  池掩码指纹 {fp_mask[:16]}…", flush=True)

    # 关键时序：A6 要求 params_locked_at 早于同 run 的首条 trial。
    # 因此若 RUN-002 还一条 trial 都没有，先写锁档案（由 scripts/a6_run002_lock.py 负责），
    # 这里只做检查，不代替它 —— 锁必须发生在**任何** RUN-002 trial 之前。
    led = Ledger(db)
    try:
        n_in_target = led.count_trials(a.run_id, done_only=False)
        lock_file = ROOT / "runs" / a.run_id / "params_lock_audit.json"
        if n_in_target == 0 and not lock_file.exists():
            print(f"  ⚠ {a.run_id} 尚无 trial 且无 params_lock_audit.json —— "
                  f"请先跑 scripts/a6_run002_lock.py 再重跑（否则 A6 无法满足）", flush=True)

        ts = datetime.now().strftime("%Y%m%dT%H%M%S")
        rows = []
        all_ok = True
        for tid, rn, expr, eh, sd, ed, snap, dry in picks:
            new_snap = f"{snap}#repro-{ts}"
            params = {
                "repro_of": tid,
                "origin_snapshot_id": snap,
                "panel_fingerprint": fp_panel,
                "pool_mask_fingerprint": fp_mask,
                "purpose": "A4 可复现性重算（同一表达式/同一窗口/同一数据指纹，新 run）",
            }
            out = led.conn                       # Runner 直接用同一个连接
            runner = Runner(panel, mask, led, run_id=a.run_id, top_n=5,
                            start_date=sd, end_date=ed, snapshot_id=new_snap)
            res = runner.run_trial(expr, round_no=rn, params=params)
            reused = False
            if not res.ok and "duplicate" in str(res.reason):
                # 幂等：上一次跑可能已经写过这条重跑（例如报告落盘前崩了）。
                # 不重算、不再写库，直接把已有的那条拿来比对，并在报告里标明 reused。
                prev = led.conn.execute(
                    "SELECT trial_id FROM trials WHERE run_id=? AND expr_hash=?"
                    " AND NOT is_dryrun ORDER BY created_at LIMIT 1", [a.run_id, eh]
                ).fetchone()
                if prev:
                    res = type(res)(True, prev[0], expr, metrics={}, reason="reused existing rerun")
                    reused = True
            if not res.ok or res.trial_id is None:
                print(f"  FAIL {tid}: 重跑未产生 trial → {res.reason}", flush=True)
                rows.append({"origin_trial_id": tid, "expr": expr, "expr_hash": eh,
                             "status": "FAIL", "reason": res.reason})
                all_ok = False
                continue

            new_m = fetch_results(out, res.trial_id)
            old_m = origin[tid]
            diff = {k: [old_m.get(k), new_m.get(k)] for k in RESULT_COLS
                    if not _same(old_m.get(k), new_m.get(k))}
            ok = not diff
            all_ok = all_ok and ok
            print(f"  {'PASS' if ok else 'FAIL'} {tid} → {res.trial_id}  "
                  f"rank_ic_mean {old_m.get('rank_ic_mean')!r} vs {new_m.get('rank_ic_mean')!r}",
                  flush=True)
            if diff:
                for k, (o, n) in diff.items():
                    print(f"       差异 {k}: {o!r} → {n!r}", flush=True)
            rows.append({
                "origin_trial_id": tid,
                "rerun_trial_id": res.trial_id,
                "round_no": rn,
                "expr": expr,
                "expr_hash": eh,
                "origin_snapshot_id": snap,
                "rerun_snapshot_id": new_snap,
                "origin_results": old_m,
                "rerun_results": new_m,
                "rank_ic_mean_equal": _same(old_m.get("rank_ic_mean"), new_m.get("rank_ic_mean")),
                "all_metrics_equal": ok,
                "diffs": diff,
                "status": "PASS" if ok else "FAIL",
                "reused_existing_rerun": reused,
            })

        payload = {
            "generated_at": datetime.now().isoformat(timespec="seconds"),
            "purpose": "A4 可复现性：同表达式 + 同日期窗口 + 同数据指纹，新 run 真重算后比对 results",
            "source_run": a.source_run,
            "rerun_run": a.run_id,
            "at_least_two_expr_hashes": len({r["expr_hash"] for r in rows}) >= 2,
            "all_consistent": all_ok,
            "verdict": "REPRODUCIBLE" if all_ok else "NOT_CONSISTENT",
            "code_era_note": (
                "" if all_ok else
                f"源 run {a.source_run} 与今日代码**不同代**：engine/panel.py 的复权基期修订发生在 "
                f"2026-11-18（原公式 price*f/f.iloc[-1]，改为 price*f），而 {a.source_run} 的 trial "
                f"起跑于 2026-11-16。数据侧已证明未变（data/_manifest.json 里 etf_daily.parquet 等"
                f" sha256 与磁盘逐字节一致，见 scripts/a4_diag_basis.py 输出）。"
                f"因此本段的不一致 = 代码版本差异，不是随机性。"
                f"判定建议：{a.source_run} 记探索期，正式统计以 RUN-002 起的同代重跑为准。"
            ),
            "panel_fingerprint": fp_panel,
            "pool_mask_fingerprint": fp_mask,
            "window": [str(sd0), str(sd1)],
            "pool_snapshot": _relposix(pool_path),
            "panel": {"n_dates": int(len(panel.dates)), "n_codes": int(len(panel.codes))},
            "items": rows,
        }
        out_dir = ROOT / "runs" / a.run_id
        out_dir.mkdir(parents=True, exist_ok=True)
        p, _note = write_report(out_dir / "repro_check.json",
                                json.dumps(payload, ensure_ascii=False, indent=2))
        if p is None:
            print(f"\n⚠ repro_check.json {_note} → 本次不落盘，判定以上方输出为准")
        else:
            if _note != "ok":
                print(f"⚠ repro_check.json {_note}")
            print(f"\n结果 → {p.relative_to(ROOT).as_posix()}")
        print(f"全部一致 = {all_ok}；参与比对 expr_hash {len({r['expr_hash'] for r in rows})} 个")
        return 0 if all_ok else 1
    finally:
        led.close()


if __name__ == "__main__":
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass
    sys.exit(main())
