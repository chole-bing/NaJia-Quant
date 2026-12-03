# -*- coding: utf-8 -*-
"""auto-ingest 命令行入口（HR-42 / R33-01）。

给调度器用的两条路：
  1. 到点先问：`python scripts/auto_ingest.py --check-due` → 四字段 JSON（today/is_trade/can_trigger/next_window）
  2. 该抓就抓：`python scripts/auto_ingest.py --as-of 2026-11-30` → 全流程（退出码见下）

退出码
------
  0  ok / skip_idempotent / skipped（非交易日、未到收盘）/ dry_run
  3  覆盖率低于 MIN_COVERAGE（0.95）→ 已拒绝写盘，目标 parquet 未被覆盖
  4  零成功
  1  异常（台账照写，verdict=failed）

用法
----
  python scripts/auto_ingest.py --check-due
  python scripts/auto_ingest.py --as-of 2026-11-28 --limit 30
  python scripts/auto_ingest.py --as-of 2026-11-30 --dry-run
  python scripts/auto_ingest.py --as-of 2026-11-30 --replay-limit-error   # 11-30 事故回放
  python scripts/auto_ingest.py --selftest
"""
from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from d.ingest import scheduler  # noqa: E402


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(
        description=f"auto-ingest 自动抓取（完整性闸门 MIN_COVERAGE={scheduler.MIN_COVERAGE:.2f}，"
                    f"收盘判据 {scheduler.CLOSE_HOUR:02d}:00，"
                    f"退避 基{scheduler.BACKOFF_BASE_S:.0f}s×{scheduler.BACKOFF_FACTOR:.0f} "
                    f"最多{scheduler.MAX_ATTEMPTS}次/上限{scheduler.BACKOFF_TOTAL_CAP_S:.0f}s）",
        formatter_class=argparse.ArgumentDefaultsHelpFormatter)
    ap.add_argument("--as-of", dest="as_of", default=None, help="数据日 YYYY-MM-DD（默认今天）")
    ap.add_argument("--limit", type=int, default=120, help="最多请求多少标的")
    ap.add_argument("--dry-run", action="store_true", help="只判触发与清单，不抓不写盘")
    ap.add_argument("--force", action="store_true", help="目标已存在时覆盖（跨过幂等）")
    ap.add_argument("--replay-limit-error", action="store_true",
                    help="回放 11-30 事故：前 4 个标的成功，其余全部 429（不联网）")
    ap.add_argument("--skip-postprocess", action="store_true", help="抓完不跑 frontier/九步")
    ap.add_argument("--postprocess-dry-run", action="store_true",
                    help="后处理只走 d.pipeline --dry-run（验接线，不落 scores/orders）")
    ap.add_argument("--check-due", action="store_true", help="只输出 today/is_trade/can_trigger/next_window")
    ap.add_argument("--selftest", action="store_true", help="控制组自检（坏输入必须红）")
    ap.add_argument("--out-dir", default=None, help="落盘目录（drill 用；默认 d/data/daily_ext）")
    ap.add_argument("--ledger-dir", default=None, help="台账目录（drill 用；默认 state/ingest_runs）")
    ap.add_argument("--sim", action="store_true", help="用本地确定性假数据（drill，不联网）")
    ap.add_argument("--json", action="store_true", help="最后打印台账 JSON")
    args = ap.parse_args(argv)

    if args.selftest:
        p, f = scheduler.selftest()
        return 0 if f == 0 else 1

    if args.check_due:
        due = scheduler.check_due(args.as_of)
        out = {k: due[k] for k in ("today", "is_trade", "can_trigger", "next_window")}
        out["basis"] = due["basis"]
        print(json.dumps(out, ensure_ascii=False))
        return 0

    out_dir = Path(args.out_dir) if args.out_dir else None
    ledger_dir = Path(args.ledger_dir) if args.ledger_dir else None
    fetcher = scheduler.make_sim_fetcher() if args.sim else None

    try:
        led = scheduler.run(
            as_of=args.as_of, limit=args.limit, dry_run=args.dry_run, force=args.force,
            replay_limit_error=args.replay_limit_error,
            skip_postprocess=args.skip_postprocess,
            postprocess_dry=args.postprocess_dry_run,
            out_dir=out_dir, ledger_dir=ledger_dir, fetcher=fetcher,
            simulated_clock=bool(fetcher),
            sleep_fn=(lambda s: None) if fetcher else time.sleep,
        )
    except Exception as exc:  # noqa: BLE001 — 入口兜底：异常也要留痕，退出码非 0
        print(f"[FATAL] {type(exc).__name__}: {exc}", file=sys.stderr)
        return 1

    if args.json:
        print(json.dumps(led, ensure_ascii=False, indent=2))
    led_path = (Path(ledger_dir) if ledger_dir else scheduler.RUNS_DIR) / f"{led.get('date')}.json"
    print(f"[done] verdict={led.get('verdict')} action={led.get('action')} "
          f"coverage={led.get('coverage')} exit={led.get('exit_code')} "
          f"ledger={led_path}")
    return int(led.get("exit_code") or 0)


if __name__ == "__main__":
    raise SystemExit(main())
