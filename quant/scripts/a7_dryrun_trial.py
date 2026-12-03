#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""A7 dryrun 置空 · 真跑一条 dryrun trial。

背景（验收清单 §二-6）：账本 `is_dryrun=true` **0 条** → check.py 的 A7 只能记
WARN「规则空过，dryrun 置空路径未实测」。

engine 侧其实**已经实现**（无需补功能，本脚本只补场景）：
  engine/runner.py:85   run_trial(..., dryrun: bool = False)
  engine/runner.py:133  if dryrun: metrics = {k: None for k in metrics}   # 代码层强制置空
  engine/runner.py:146  if not dryrun: 跳过全部闸门（dryrun 不进精英池）
  engine/ledger.py:123  begin_trial(..., dryrun=...) → trials.is_dryrun=true
  engine/ledger.py:138  finish_trial 写 results（值为 None → SQL NULL）

本脚本用的是**真实数据 + 真实代码路径**（load_panel → dsl 编译 → ops.evaluate →
evaluate.rank_ic_series → backtest.run_portfolio），只是最后把指标强制置空，
所以它验证的是「算了不记」这条路径，不是「没算」。

注意：dryrun 也记新 snapshot_id（A3 要求 (expr_hash,start_date,end_date,snapshot_id) 唯一）。

用法：
  .venv/Scripts/python.exe scripts/a7_dryrun_trial.py
  .venv/Scripts/python.exe scripts/a7_dryrun_trial.py --expr "rank(ts_std(close, 30))"

产物：runs/<run-id>/dryrun_check.json
退出码：0 = dryrun 已落库且 8 个指标全 NULL；1 = 不符合。
"""
from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "accept"))

from engine import dsl                                  # noqa: E402
from engine.ledger import Ledger                        # noqa: E402
from engine.panel import load_panel                     # noqa: E402
from engine.runner import Runner, load_pool_mask        # noqa: E402
from rerun import fetch_results, mask_fingerprint, panel_fingerprint  # noqa: E402

METRICS = ("ic_mean", "rank_ic_mean", "icir", "sharpe", "mdd",
           "turnover", "trades", "cost_adj_ret")

DEFAULT_EXPR = "rank(ts_std(close, 30))"


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="A7 dryrun 真跑一条")
    ap.add_argument("--run-id", default="RUN-002")
    ap.add_argument("--expr", default=DEFAULT_EXPR)
    ap.add_argument("--start", default="2019-01-01")
    ap.add_argument("--end", default="2023-12-31")
    ap.add_argument("--pool", default="runs/RUN-001/pool_snapshot.parquet")
    ap.add_argument("--round-no", type=int, default=0, help="dryrun 用 round 0 标记（非正式轮次）")
    a = ap.parse_args(argv)

    expr = a.expr
    h = dsl.expr_hash(expr)
    db = ROOT / "ledger.duckdb"
    pool_path = ROOT / a.pool
    if not pool_path.exists():
        print(f"BLOCKED: 池快照不存在 {pool_path}")
        return 1

    etf = pd.read_parquet(ROOT / "data" / "etf_list.parquet")
    codes = etf.loc[(etf["category"] == "股票")
                    & (~etf["is_cross_border"].fillna(False).astype(bool)), "code"].tolist()
    print(f"加载面板（{a.start} ~ {a.end}）...", flush=True)
    panel = load_panel(codes=codes, start=a.start, end=a.end)
    mask = load_pool_mask(pool_path, panel)
    print(f"  面板 {len(panel.dates)} 交易日 × {len(panel.codes)} 标的；"
          f"池非空 {int(mask.to_numpy().sum()):,} 个 (date,code)", flush=True)

    led = Ledger(db)
    try:
        # 同一 run 内 Runner 按 expr_hash 去重 → 若已存在就换表达式，绝不覆盖历史
        if led.exists_hash(h, a.run_id):
            print(f"BLOCKED: expr_hash {h[:12]}… 在 {a.run_id} 已存在（Runner 会判 duplicate 不算 trial）。"
                  f"换一个 --expr 或换一个 --run-id。")
            return 1

        snap = f"pool_snapshot:v2-2019#dryrun-{datetime.now().strftime('%Y%m%dT%H%M%S')}"
        runner = Runner(panel, mask, led, run_id=a.run_id, top_n=5,
                        start_date=a.start, end_date=a.end, snapshot_id=snap)
        res = runner.run_trial(expr, round_no=a.round_no, dryrun=True,
                               params={"purpose": "A7 dryrun 置空路径实测"})
        if not res.ok or res.trial_id is None:
            print(f"FAIL: dryrun trial 未落库 → {res.reason}")
            return 1

        row = led.conn.execute(
            "SELECT is_dryrun, status FROM trials WHERE trial_id=?", [res.trial_id]).fetchone()
        got = fetch_results(led.conn, res.trial_id)
        non_null = {k: v for k, v in got.items() if v is not None}
        ok = bool(row[0]) and row[1] == "done" and not non_null and set(got) == set(METRICS)

        # 旁证：Runner 在置空之前已经把日频 IC 序列落盘（engine/runner.py:120 在 133 之前）。
        # 这个文件有非空值，说明「真的算了」，results 全 NULL 是**事后强制置空**而不是「压根没算」。
        ic_p = ROOT / "runs" / a.run_id / "ic" / f"{res.trial_id}.parquet"
        ic_ev = {"path": ic_p.relative_to(ROOT).as_posix() if ic_p.exists() else None}
        if ic_p.exists():
            icdf = pd.read_parquet(ic_p)
            ic_ev.update({
                "rows": int(len(icdf)),
                "nonnull_ic_days": int(icdf["ic"].notna().sum()),
                "rank_ic_mean_of_series": float(icdf["rank_ic"].mean()),
            })

        print(f"trial_id={res.trial_id}  is_dryrun={row[0]}  status={row[1]}")
        print(f"results 8 字段：{ {k: got.get(k) for k in METRICS} }")
        print(f"旁证：{ic_ev}")
        print(f"{'PASS' if ok else 'FAIL'}: dryrun results 全 NULL = {not non_null}"
              f"{'' if ok else f'；非 NULL 字段 {sorted(non_null)}'}")

        payload = {
            "generated_at": datetime.now().isoformat(timespec="seconds"),
            "purpose": "A7：dryrun 走完整计算路径但指标代码层强制置空，验证『dryrun 不进正式统计』",
            "run_id": a.run_id,
            "trial_id": res.trial_id,
            "round_no": a.round_no,
            "expr": expr,
            "expr_hash": h,
            "snapshot_id": snap,
            "is_dryrun": bool(row[0]),
            "status": row[1],
            "results": {k: got.get(k) for k in METRICS},
            "results_all_null": not non_null,
            "ic_series_evidence": ic_ev,
            "ic_series_note": (
                "results 全 NULL 是 Runner 在写库前置空（runner.py:133）；"
                "同一 trial 的日频 IC 序列已落盘且有非空值，证明指标真的算过 → "
                "『算而不记』路径成立，不是『没算所以空』"
            ),
            "panel_fingerprint": panel_fingerprint(panel),
            "pool_mask_fingerprint": mask_fingerprint(mask),
            "verdict": "PASS" if ok else "FAIL",
        }
        out = ROOT / "runs" / a.run_id / "dryrun_check.json"
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
        print(f"结果 → {out.relative_to(ROOT).as_posix()}")
        return 0 if ok else 1
    finally:
        led.close()


if __name__ == "__main__":
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass
    sys.exit(main())
