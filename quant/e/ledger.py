# -*- coding: utf-8 -*-
"""日更落账 + 切片（M5 唯一实现）。

两件事，缺一即抛（调用方 `e.run_daily` 直接让进程 exit≠0）：
  1. 写 `d/out/<date>/`：health_report.json / daily_review.md / interventions.json / manifest.json
  2. 往 `b/_ledger/runs.csv` 追加一行（append-only，写前后数行数，少了即抛）

status 口径：目标日 > 行情前沿（d/frontier.market_frontier）→ `partial`，否则 `ok`。
"""
from __future__ import annotations

import csv
import json
import shutil
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
D_OUT = ROOT / "d" / "out"

ARTIFACTS = ("health_report.json", "daily_review.md", "interventions.json")


def _now() -> str:
    return datetime.now(timezone.utc).astimezone().isoformat(timespec="seconds")


def run_status(date: str) -> tuple[str, dict]:
    """按行情前沿判本次日更状态，返回 (status, frontier_dict)。"""
    try:
        from d.frontier import market_frontier
        f = market_frontier()
    except Exception as e:  # noqa: BLE001  前沿读不到就不敢报 ok
        return "partial", {"frontier": None, "error": f"{type(e).__name__}: {e}"}
    fr = f.get("frontier")
    if not fr or date > fr:
        return "partial", f
    return "ok", f


def write_slice(date: str, account: str, src_dir: Path, status: str,
                frontier: dict, *, backfilled_from: str | None = None,
                item_id: str | None = None) -> Path:
    """把三份产物复制进 `d/out/<date>/` 并写 manifest.json。"""
    dst = D_OUT / date
    dst.mkdir(parents=True, exist_ok=True)
    written = []
    for name in ARTIFACTS:
        src = src_dir / name
        if not src.exists():
            raise FileNotFoundError(f"日更产物缺失：{src}")
        shutil.copy2(src, dst / name)
        written.append(name)
    # D内部编号 02=A_calendar_end：stale_days 改成「目标日与 calendar_end 的交易日差」。
    # 原口径量的是「行情前沿 vs 日历末日」，行情与日历同一天停住时恒为 0，
    # 11-25 那份 manifest 就报了 0（目标日实际落后 4 个交易日，内部编号 35）。
    from d.frontier import trading_day_gap
    _stale = trading_day_gap(date, frontier.get("calendar_end"))
    if _stale is None:                    # 日历读不到才退回旧口径，不静默写 0
        _stale = frontier.get("stale_days")
    manifest = {
        "date": date,
        "item_id": item_id or f"daily-{date}",
        "generated_at": _now(),
        "status": status,
        "account": account,
        "source_frontier": frontier.get("frontier"),
        "calendar_end": frontier.get("calendar_end"),
        "stale_days": _stale,
        "artifacts": written,
        "source_dir": str(src_dir),
        "backfilled_from": backfilled_from,
    }
    (dst / "manifest.json").write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
    return dst


def _rows() -> list[dict]:
    from b.verify.run_kh import RUNS_CSV
    if not RUNS_CSV.exists():
        return []
    with RUNS_CSV.open("r", encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def new_run_id(account: str, *, now: datetime | None = None) -> str:
    """内部编号 33：同一秒内多次落账不许重号，冲突时追加 -2/-3…"""
    ts = (now or datetime.now()).strftime("%Y%m%d-%H%M%S")
    base = f"DJ-{ts}-{account}"
    existing = {(r.get("run_id") or "") for r in _rows()}
    if base not in existing:
        return base
    n = 2
    while f"{base}-{n}" in existing:
        n += 1
    return f"{base}-{n}"


def has_active_daily(date: str, account: str) -> str | None:
    """内部编号 34 幂等：同 date+account 已有 ok/partial 行则返回该 run_id，不重复追加。"""
    for r in _rows():
        if (r.get("item_id") or "").strip() != f"daily-{date}":
            continue
        if (r.get("status") or "") not in {"ok", "partial"}:
            continue
        try:
            acc = json.loads(r.get("note") or "{}").get("account")
        except (ValueError, TypeError):
            acc = None
        if acc == account:
            return r.get("run_id")
    return None


def append_run_row(run_id: str, item_id: str, started_at: str, ended_at: str,
                   exit_code: int, result_dir: str, executor: str, note: str,
                   status: str = "ok") -> None:
    """按 runs.csv 既有列 append 一行；行数不增反减即抛。"""
    from b.verify.run_kh import RUNS_COLS, RUNS_CSV
    RUNS_CSV.parent.mkdir(parents=True, exist_ok=True)
    new = not RUNS_CSV.exists()
    before = 0
    if not new:
        with RUNS_CSV.open("r", encoding="utf-8-sig", newline="") as rf:
            header = next(csv.reader(rf), [])
            before = sum(1 for _ in rf)
        if header != RUNS_COLS:
            raise RuntimeError(
                f"runs.csv 表头与 RUNS_COLS 不一致（{header} != {RUNS_COLS}）")
    # 内部编号 32：写用 utf-8（不带 BOM），读统一 utf-8-sig（有 BOM 也能读）
    with RUNS_CSV.open("a", encoding="utf-8", newline="") as f:
        w = csv.writer(f, lineterminator="\n")
        if new:
            w.writerow(RUNS_COLS)
        w.writerow([run_id, item_id, started_at, ended_at, exit_code,
                    result_dir, executor, note, status])
    with RUNS_CSV.open("r", encoding="utf-8-sig", newline="") as rf:
        next(rf, None)
        after = sum(1 for _ in rf)
    if after != before + 1:
        raise RuntimeError(f"runs.csv 行数异常：写前 {before} → 写后 {after}")


def record_pipeline_run(as_of: str, steps: list[dict], *, state_path: str = "") -> dict:
    """内部编号 RUNS-LEDGER-STALE：D 九步日更跑完必须进 `b/_ledger/runs.csv`。

    病根：runs.csv 只有 `b.verify.run_kh` 与 `e.run_daily` 会写，日更九步走的是
    `d.pipeline`（账落在 state/pipeline/<date>.json），于是账本停 2026-11-30，
    产物却到了 12-07 —— 日更跑了、账上查不到（内部编号/内部编号 的直接证据缺口）。

    口径：
      · item_id = pipeline-<as_of>，一条交易日一行，幂等（已有 ok/partial 就跳过）；
      · 数据只从 state/pipeline/<as_of>.json 的真实 steps 派生，不编时间；
      · 9/9 ok → status=ok；未满 → status=partial（失败也要有账）。
    """
    item_id = "pipeline-%s" % as_of
    total = len(steps or [])
    ok_n = sum(1 for s in (steps or []) if s.get("status") == "ok")
    for r in _rows():
        if (r.get("item_id") or "").strip() == item_id and \
                (r.get("status") or "") in {"ok", "partial"}:
            return {"written": False, "run_id": r.get("run_id"), "item_id": item_id,
                    "ok_n": ok_n, "total": total, "why": "已入账（幂等跳过）"}

    st = [s.get("started_at") for s in (steps or []) if s.get("started_at")]
    started = min(st) if st else _now()
    ended = max(st) if st else _now()
    rc = 0 if (total and ok_n == total) else 1
    note = json.dumps({
        "steps_ok": ok_n, "steps_total": total,
        "failed": [s.get("key") for s in (steps or []) if s.get("status") == "failed"],
        "skipped": [s.get("key") for s in (steps or []) if s.get("status") == "skipped"],
        "source": state_path or ("state/pipeline/%s.json" % as_of),
        "recorded_by": "e.ledger.record_pipeline_run",
    }, ensure_ascii=False)[:600]
    rid = "PL-%s-%s" % (as_of.replace("-", ""), datetime.now().strftime("%H%M%S"))
    existing = {(r.get("run_id") or "") for r in _rows()}
    n = 2
    while rid in existing:
        rid = "PL-%s-%s-%d" % (as_of.replace("-", ""), datetime.now().strftime("%H%M%S"), n)
        n += 1
    append_run_row(rid, item_id, started, ended, rc,
                   state_path or ("state/pipeline/%s.json" % as_of),
                   "d.pipeline", note, "ok" if rc == 0 else "partial")
    return {"written": True, "run_id": rid, "item_id": item_id,
            "ok_n": ok_n, "total": total, "status": "ok" if rc == 0 else "partial"}
