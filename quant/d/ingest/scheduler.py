# -*- coding: utf-8 -*-
"""auto-ingest 自动抓取模块（内部编号 / 内部编号 01 的七项硬指标实现）。

背景
----
此前只有 `scripts/fetch_daily_ext.py`（172 行单点抓取）：要人记着跑、没有触发条件、
没有幂等、抓漏了不知道、429 直接把标的静默丢掉、跑完不接后处理、不看台账。
11-30 事故就是这套"手工一次"的直接后果：120 个标的只成功 4 个，其余全 429，
而脚本把它们当"完成"退出 0。

七项与代码位置对应
------------------
| 指标 | 实现 |
|---|---|
| D2-1 触发源固定 | `check_due()`：`trade_cal.is_trade_day(as_of)` 且（当日 ≥15:00 或 --as-of 指定的历史日） |
| D2-2 幂等 | 目标 parquet 已存在且非 --force → `action=skip_idempotent`、exit 0、sha256 前后一致 |
| D2-3 完整性闸门 | `MIN_COVERAGE=0.95`；低于阈值 → 不写盘、删 tmp 残片、exit=3 |
| D2-4 限流退避 | `_fetch_with_backoff()`：基 1s × 2^n、最多 3 次、总上限 60s，逐次打印 attempt/sleep_s/elapsed_s |
| D2-5 断点续抓 | `state/ingest_runs/<date>.progress.json` + `.staging.json`，重跑只抓缺的 |
| D2-6 后处理接完 | `run_postprocess()`：frontier → `python -m d.pipeline` 九步 → 读 state/pipeline 记逐步状态 |
| D2-7 可观测 | 每次运行写 `state/ingest_runs/<date>.json`（字段见 `_empty_ledger`） |

口径纪律
--------
1. **不许"跑通就算"**：覆盖率不达标一律 exit=3，且**目标文件不得生成/不得被覆盖**。
2. **不许 try/except 包围了事**：每个失败标的都进 `failed_codes` 并带原因。
3. **非交易日不产生写盘副作用**：只写一条 `verdict=skipped` 的台账。
4. 抓取内核复用 `scripts/fetch_daily_ext.fetch_symbol`（同一套 7 列口径、同一套 sh/sz 前缀规则），
   不另造第二套。
"""
from __future__ import annotations

import hashlib
import importlib.util
import json
import os
import subprocess
import sys
import tempfile
import time
import zlib
from datetime import date, datetime, time as dtime, timedelta
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Tuple

ROOT = Path(__file__).resolve().parents[2]        # quant/
DAILY_EXT_DIR = ROOT / "d" / "data" / "daily_ext"
RUNS_DIR = ROOT / "state" / "ingest_runs"

# ── 硬常量（写死，不许被参数覆盖：阈值一旦可调，闸门就形同虚设） ──────────────
MIN_COVERAGE = 0.95          # 完整性闸门：成功标的 / 请求标的
CLOSE_HOUR = 15              # 收盘判据：当日 ≥15:00 才允许触发
BACKOFF_BASE_S = 1.0         # 退避基数
BACKOFF_FACTOR = 2.0         # 退避因子
MAX_ATTEMPTS = 3             # 单标的最多尝试次数
BACKOFF_TOTAL_CAP_S = 60.0   # 退避总时长上限

EXIT_OK = 0
EXIT_GATE = 3                # 覆盖率不足：拒绝写盘
EXIT_ALL_FAILED = 4          # 0 成功
EXIT_ERROR = 1


# ────────────────────────────── 基础工具 ──────────────────────────────
def _now_iso() -> str:
    return datetime.now().isoformat(timespec="seconds")


def _sha256(path: Path) -> Optional[str]:
    if not path.exists():
        return None
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _atomic_json(path: Path, payload: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    os.replace(tmp, path)


def _today_bj() -> str:
    from datetime import timezone
    return datetime.now(timezone(timedelta(hours=8))).strftime("%Y-%m-%d")


# ────────────────────────────── D2-1 触发源 ──────────────────────────────
def _next_trade_day(cal, d: str) -> Optional[str]:
    nxt = cal.next(d)
    return nxt.strftime("%Y-%m-%d") if nxt else None


def check_due(as_of: Optional[str] = None, now: Optional[datetime] = None) -> Dict[str, Any]:
    """D2-1：输出 today / is_trade / can_trigger / next_window 四字段（供调度器调用）。

    判定依据（写进返回值的 `basis`，也写进台账）：
    - `as_of` 为空 → 用今天；当日必须是交易日，且当前时刻 ≥ 15:00 才触发。
    - `as_of` 指定了一个**早于今天**的日期 → 视为已收盘（历史日补抓），只看是否交易日。
      ⚠ 历史日不检查 15:00：那天早就收盘了，检查当前钟点没有意义。
    - `as_of` 晚于今天 → 不允许（未来日不可能有数据），can_trigger=False。
    """
    from d import trade_cal

    now = now or datetime.now()
    today_real = now.strftime("%Y-%m-%d")
    target = as_of or today_real

    # 先自证日历有效，再判「今天是不是交易日」。
    # 2026-12-04 实测：日历停在 12-03 时 `is_trade_day('2026-12-04')` 返回 False，
    # 于是这里给出 can_trigger=False + 一句「今天不是交易日」——**理由看着完全正常**，
    # 但 12-04 明明是交易日。2026-12-03 的日更整天没触发，就是这条链。
    # 判定失败一律 fail-closed 且写明是「日历无效」而不是「非交易日」，两者不许混。
    try:
        cal, cal_note = trade_cal.ensure_fresh(now.date())
    except Exception as exc:                                    # noqa: BLE001
        return {
            "today": target,
            "is_trade": None,
            "can_trigger": False,
            "next_window": None,
            "basis": (f"交易日历无效（{type(exc).__name__}: {exc}）→ 拒绝判定，"
                      f"不许把「日历过期」当成「今天不是交易日」"),
        }

    is_trade = bool(cal.is_trade_day(target))

    if target > today_real:
        can, basis = False, f"as_of={target} 晚于今天 {today_real}，未来日不可能有数据"
    elif target < today_real:
        can = is_trade
        basis = (f"as_of={target} 早于今天 {today_real}，按历史日处理：已收盘，"
                 f"trade_cal 判 is_trade={is_trade}")
    else:
        after_close = (now.hour, now.minute) >= (CLOSE_HOUR, 0)
        can = is_trade and after_close
        basis = (f"as_of={target}=今天，trade_cal 判 is_trade={is_trade}，"
                 f"当前 {now.strftime('%H:%M')} {'≥' if after_close else '<'} {CLOSE_HOUR:02d}:00")

    # next_window：下一次真正可能触发的时点（今天 15:00 或下一个交易日 15:00）
    next_window: Optional[str] = None
    if not is_trade:
        nd = _next_trade_day(cal, target)
        next_window = f"{nd} {CLOSE_HOUR:02d}:00" if nd else None
    elif target == today_real and not can:
        next_window = f"{target} {CLOSE_HOUR:02d}:00"
    else:
        nd = _next_trade_day(cal, target)
        next_window = f"{nd} {CLOSE_HOUR:02d}:00" if nd else None

    return {
        "today": target,
        "is_trade": is_trade,
        "can_trigger": can,
        "next_window": next_window,
        "basis": f"{basis}；日历 {cal_note}",
        "calendar": cal_note,
    }


# ────────────────────────────── 抓取内核 ──────────────────────────────
_KERNEL: Optional[Any] = None


def _kernel() -> Any:
    """复用 scripts/fetch_daily_ext.py 的 fetch_symbol / load_symbols（单一口径）。"""
    global _KERNEL
    if _KERNEL is not None:
        return _KERNEL
    path = ROOT / "scripts" / "fetch_daily_ext.py"
    spec = importlib.util.spec_from_file_location("_fetch_daily_ext_kernel", path)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"抓取内核不可加载：{path}")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    _KERNEL = mod
    return mod


def load_symbols(limit: int) -> List[str]:
    return list(_kernel().load_symbols(limit))


def make_akshare_fetcher() -> Callable[[str, str], List[Dict[str, Any]]]:
    """真实抓取：akshare fund_etf_hist_em 单日。失败原样抛出，由退避层分类。"""
    def _fetch(code: str, as_of: str) -> List[Dict[str, Any]]:
        import akshare as ak
        return _kernel().fetch_symbol(ak, code, as_of, as_of)
    return _fetch


def make_sim_fetcher(seed: int = 0) -> Callable[[str, str], List[Dict[str, Any]]]:
    """本地确定性假数据（drill 专用）：不联网，用来验闸门/幂等/续抓。"""
    def _fetch(code: str, as_of: str) -> List[Dict[str, Any]]:
        h = zlib.crc32(f"{seed}:{code}".encode())
        close = round(1.0 + (h % 5000) / 1000.0, 4)
        prefixed = ("sh" if code.startswith(("5", "6")) else "sz") + code
        return [{
            "date": as_of, "code": prefixed, "close": close,
            "preclose": round(close - 0.001, 4),
            "amount": float(1_000_000 + h % 9_000_000),
            "pct_chg": round(((h % 400) - 200) / 100.0, 2),
            "adj_factor": 1.0,
        }]
    return _fetch


class RateLimitError(Exception):
    """显式限流异常（akshare 抛的 RateLimitError / 429 会被归一到这个类型）。"""


def _as_rate_limit(exc: BaseException) -> Optional[RateLimitError]:
    """把 akshare.exceptions.RateLimitError 与含 429 / rate limit 的异常归一。"""
    try:
        import akshare.exceptions as ae  # type: ignore
        cls = getattr(ae, "RateLimitError", None)
        if cls is not None and isinstance(exc, cls):
            return RateLimitError(f"{type(exc).__name__}: {exc}")
    except Exception:
        pass
    if type(exc).__name__ == "RateLimitError":
        return RateLimitError(str(exc))
    msg = str(exc).lower()
    if "429" in msg or "rate limit" in msg or "too many requests" in msg:
        return RateLimitError(str(exc))
    return None


def make_replay_fetcher(ok: int = 4) -> Callable[[str, str], List[Dict[str, Any]]]:
    """11-30 事故回放：前 `ok` 个标的成功，其余全部抛 429。"""
    sim = make_sim_fetcher(seed=42)
    state = {"n": 0}

    def _fetch(code: str, as_of: str) -> List[Dict[str, Any]]:
        state["n"] += 1
        if state["n"] <= ok:
            return sim(code, as_of)
        raise RateLimitError("HTTP 429 Too Many Requests（replay of 2026-11-30）")
    return _fetch


# ────────────────────────────── D2-4 退避 ──────────────────────────────
def _fetch_with_backoff(
    fetch_one: Callable[[str, str], List[Dict[str, Any]]],
    code: str,
    as_of: str,
    *,
    log: Callable[[str], None],
    sleep_fn: Callable[[float], None] = time.sleep,
    simulated_clock: bool = False,
    on_backoff: Optional[Callable[[], None]] = None,
) -> Tuple[List[Dict[str, Any]], int]:
    """指数退避。返回 (rows, 本标的消耗的退避次数)。限流用尽后抛出。"""
    elapsed = 0.0
    backoffs = 0
    for attempt in range(1, MAX_ATTEMPTS + 1):
        try:
            rows = fetch_one(code, as_of)
            return rows, backoffs
        except BaseException as exc:  # noqa: BLE001 — 分类后再决定是否吞
            rl = _as_rate_limit(exc)
            if rl is None:
                raise
            if attempt >= MAX_ATTEMPTS:
                raise RateLimitError(
                    f"{rl}（attempt={attempt}/{MAX_ATTEMPTS} 用尽）") from exc
            sleep_s = BACKOFF_BASE_S * (BACKOFF_FACTOR ** (attempt - 1))
            if elapsed + sleep_s > BACKOFF_TOTAL_CAP_S:
                raise RateLimitError(
                    f"{rl}（退避总时长将超 {BACKOFF_TOTAL_CAP_S:.0f}s："
                    f"elapsed={elapsed:.1f}+{sleep_s:.1f}）") from exc
            log(f"    [backoff] {code} attempt={attempt}/{MAX_ATTEMPTS} "
                f"sleep_s={sleep_s:.1f} elapsed_s={elapsed:.1f}")
            t0 = time.monotonic()
            sleep_fn(sleep_s)
            backoffs += 1
            if on_backoff is not None:
                on_backoff()
            elapsed += sleep_s if simulated_clock else (time.monotonic() - t0)
    raise RateLimitError(f"{code} 退避后仍未成功")  # pragma: no cover


# ────────────────────────────── 台账 ──────────────────────────────
def _empty_ledger(as_of: str) -> Dict[str, Any]:
    return {
        "date": as_of,
        "started_at": _now_iso(),
        "finished_at": None,
        "elapsed_s": None,
        "verdict": None,             # ok / partial / failed / skipped
        "action": None,              # ingest / skip_idempotent / skip_not_trade_day
        "requested": 0,
        "succeeded": 0,
        "failed": 0,
        "failed_codes": [],
        "coverage": None,
        "min_coverage": MIN_COVERAGE,
        "backoff_attempts": 0,
        "idempotent": False,
        "target": None,
        "target_sha256": None,
        "exit_code": None,
        "trigger": {},
        "resume": {},
        "postprocess": {},
        "postprocess_verdict": "not_run",
        "simulated": False,
        "notes": [],
    }


def _ledger_path(as_of: str, ledger_dir: Optional[Path]) -> Path:
    return Path(ledger_dir or RUNS_DIR) / f"{as_of}.json"


# ────────────────────────────── 进度/断点 ──────────────────────────────
def _progress_paths(as_of: str, run_dir: Path) -> Tuple[Path, Path]:
    return run_dir / f"{as_of}.progress.json", run_dir / f"{as_of}.staging.json"


def _load_resume(as_of: str, run_dir: Path) -> Tuple[List[str], Dict[str, List[dict]]]:
    prog_p, stage_p = _progress_paths(as_of, run_dir)
    codes: List[str] = []
    rows: Dict[str, List[dict]] = {}
    if prog_p.exists():
        try:
            codes = list(json.loads(prog_p.read_text(encoding="utf-8")).get("succeeded_codes") or [])
        except Exception:
            codes = []
    if stage_p.exists():
        try:
            rows = dict(json.loads(stage_p.read_text(encoding="utf-8")).get("rows") or {})
        except Exception:
            rows = {}
    # 只认「既在 progress 又有 staging 行」的标的，避免 progress 脏了导致漏抓
    return [c for c in codes if rows.get(c)], rows


def _save_resume(as_of: str, run_dir: Path, codes: List[str], rows: Dict[str, List[dict]]) -> None:
    prog_p, stage_p = _progress_paths(as_of, run_dir)
    _atomic_json(stage_p, {"date": as_of, "rows": {c: rows[c] for c in codes if c in rows}})
    _atomic_json(prog_p, {
        "date": as_of, "succeeded_codes": list(codes),
        "updated_at": _now_iso(), "n": len(codes),
    })


def _clear_resume(as_of: str, run_dir: Path, keep_progress: bool = True) -> None:
    _, stage_p = _progress_paths(as_of, run_dir)
    if stage_p.exists():
        stage_p.unlink()
    if not keep_progress:
        prog_p, _ = _progress_paths(as_of, run_dir)
        if prog_p.exists():
            prog_p.unlink()


# ────────────────────────────── D2-6 后处理 ──────────────────────────────
PIPELINE_TIMEOUT = int(os.environ.get("AUTO_INGEST_PIPELINE_TIMEOUT", "900"))


def _run_module(mod: str, extra: List[str], timeout: int) -> Tuple[int, str]:
    env = dict(os.environ)
    env["PYTHONIOENCODING"] = "utf-8"
    env["PYTHONUTF8"] = "1"
    try:
        p = subprocess.run([sys.executable, "-m", mod, *extra], cwd=str(ROOT),
                           capture_output=True, text=True, encoding="utf-8",
                           errors="replace", timeout=timeout, env=env)
        return p.returncode, (p.stdout or "") + (p.stderr or "")
    except subprocess.TimeoutExpired as exc:
        return 124, f"TIMEOUT after {timeout}s: {exc}"


def run_postprocess(as_of: str, log: Callable[[str], None],
                    dry: bool = False) -> Dict[str, Any]:
    """daily_ext → frontier → pipeline 九步 → d/out。

    **逐步状态如实记录**：pipeline 里 skipped 的步（如 flow/ingest 只服务当日）
    一律记 `skipped`，整体 postprocess_verdict 记 `partial`，不许写成 ok。
    `dry=True` 只走 `d.pipeline --dry-run`（不落 scores/orders），用于验证编排接线。
    """
    out: Dict[str, Any] = {"frontier": "not_run"}
    try:
        from d.frontier import market_frontier
        fr = market_frontier()
        out["frontier"] = "ok" if fr.get("frontier") else "failed"
        out["frontier_value"] = fr.get("frontier")
        out["frontier_stale_days"] = fr.get("stale_days")
        log(f"  [post] frontier={fr.get('frontier')} stale_days={fr.get('stale_days')}")
    except Exception as exc:  # noqa: BLE001
        out["frontier"] = "failed"
        out["frontier_error"] = f"{type(exc).__name__}: {exc}"

    if dry:
        rc, stdout = _run_module("d.pipeline", ["--as-of", as_of, "--dry-run"], 120)
        out["pipeline_rc"] = rc
        out["pipeline_mode"] = "dry_run"
        out["plan"] = [ln for ln in stdout.strip().splitlines() if ln.strip()][:12]
        out["verdict"] = "dry_run" if rc == 0 else "failed"
        log(f"  [post] pipeline --dry-run rc={rc}（只验接线，不落 scores/orders）")
        return out

    rc, stdout = _run_module("d.pipeline", ["--as-of", as_of], PIPELINE_TIMEOUT)
    out["pipeline_rc"] = rc
    out["pipeline_mode"] = "run"
    state_p = ROOT / "state" / "pipeline" / f"{as_of}.json"
    steps: Dict[str, str] = {}
    if state_p.exists():
        try:
            doc = json.loads(state_p.read_text(encoding="utf-8"))
            for st in doc.get("steps") or []:
                steps[str(st.get("key"))] = str(st.get("status"))
        except Exception as exc:  # noqa: BLE001
            out["pipeline_state_error"] = f"{type(exc).__name__}: {exc}"
    out["steps"] = steps
    out["pipeline_tail"] = " | ".join(
        [ln for ln in stdout.strip().splitlines() if ln.strip()][-4:])[:600]

    n_ok = sum(1 for v in steps.values() if v == "ok")
    n_skip = sum(1 for v in steps.values() if v == "skipped")
    n_bad = sum(1 for v in steps.values() if v not in ("ok", "skipped"))
    if rc != 0 or n_bad:
        out["verdict"] = "failed"
    elif n_skip or len(steps) < 9:
        out["verdict"] = "partial"
    else:
        out["verdict"] = "ok"
    out["counts"] = {"ok": n_ok, "skipped": n_skip, "bad": n_bad, "total": len(steps)}
    log(f"  [post] pipeline rc={rc} steps ok={n_ok} skipped={n_skip} bad={n_bad} "
        f"→ {out['verdict']}")
    return out


# ────────────────────────────── 主流程 ──────────────────────────────
def run(
    as_of: Optional[str] = None,
    limit: int = 120,
    *,
    dry_run: bool = False,
    force: bool = False,
    replay_limit_error: bool = False,
    skip_postprocess: bool = False,
    postprocess_dry: bool = False,
    out_dir: Optional[Path] = None,
    ledger_dir: Optional[Path] = None,
    fetcher: Optional[Callable[[str, str], List[Dict[str, Any]]]] = None,
    now: Optional[datetime] = None,
    sleep_fn: Callable[[float], None] = time.sleep,
    simulated_clock: bool = False,
    log: Optional[Callable[[str], None]] = None,
) -> Dict[str, Any]:
    """一次自动抓取。返回台账 dict（含 exit_code）。"""
    say = log or (lambda s: print(s, flush=True))
    t0 = time.monotonic()
    due = check_due(as_of, now=now)
    target_date = due["today"]
    out_dir = Path(out_dir or DAILY_EXT_DIR)
    run_dir = Path(ledger_dir or RUNS_DIR)
    target = out_dir / f"{target_date}.parquet"

    led = _empty_ledger(target_date)
    led["target"] = str(target.relative_to(ROOT)) if str(target).startswith(str(ROOT)) else str(target)
    led["target_sha256_before"] = _sha256(target)
    led["trigger"] = due
    led["simulated"] = replay_limit_error or (fetcher is not None)
    say(f"[due] today={due['today']} is_trade={due['is_trade']} "
        f"can_trigger={due['can_trigger']} next_window={due['next_window']}")
    say(f"[due] 判定依据：{due['basis']}")

    # ── D2-1 非交易日 / 未到收盘 → exit 0，只写 skipped 台账
    if not due["can_trigger"]:
        reason = "not_trade_day" if not due["is_trade"] else "before_close"
        led.update({"verdict": "skipped", "action": f"skip_{reason}",
                    "skipped_reason": reason, "exit_code": EXIT_OK,
                    "finished_at": _now_iso(),
                    "elapsed_s": round(time.monotonic() - t0, 3)})
        say(f"[skip] {reason}：本次不抓取、不写盘，只落台账")
        _atomic_json(_ledger_path(target_date, ledger_dir), led)
        return led

    # ── D2-2 幂等：目标已存在且非 --force
    if target.exists() and not force:
        sha = _sha256(target)
        led.update({
            "verdict": "ok", "action": "skip_idempotent", "idempotent": True,
            "exit_code": EXIT_OK, "target_sha256": sha,
            "target_sha256_after": sha, "coverage": None,
            "finished_at": _now_iso(), "elapsed_s": round(time.monotonic() - t0, 3),
        })
        say(f"[idempotent] {target.name} 已存在（sha256={sha}），跳过抓取，不重写")
        _atomic_json(_ledger_path(target_date, ledger_dir), led)
        return led

    symbols = load_symbols(limit)
    requested = len(symbols)
    led["requested"] = requested
    say(f"[plan] 标的 {requested} 个，目标 {target}，MIN_COVERAGE={MIN_COVERAGE:.2f}")

    if dry_run:
        led.update({"verdict": "dry_run", "action": "dry_run", "exit_code": EXIT_OK,
                    "finished_at": _now_iso(),
                    "elapsed_s": round(time.monotonic() - t0, 3)})
        say("[dry-run] 只预览，不抓不写盘")
        _atomic_json(_ledger_path(target_date, ledger_dir), led)
        return led

    if fetcher is None:
        fetcher = make_replay_fetcher(4) if replay_limit_error else make_akshare_fetcher()

    # ── D2-5 断点续抓
    done_codes, staged = ([], {}) if force else _load_resume(target_date, run_dir)
    pending = [c for c in symbols if c not in set(done_codes)]
    led["resume"] = {"already_saved": len(done_codes), "to_fetch": len(pending)}
    say(f"[resume] 已存 {len(done_codes)} / 待抓 {len(pending)}")

    failed: List[Dict[str, str]] = []
    backoffs = 0
    bo = [0]   # 跨标的累计退避次数（成功/失败都算：失败标的的退避也要进台账）
    for i, code in enumerate(pending, 1):
        try:
            rows, nb = _fetch_with_backoff(
                fetcher, code, target_date, log=say,
                sleep_fn=sleep_fn, simulated_clock=simulated_clock,
                on_backoff=lambda: bo.__setitem__(0, bo[0] + 1))
            backoffs += nb
            if not rows or not any(r.get("date") == target_date for r in rows):
                failed.append({"code": code, "reason": "empty_rows"})
                continue
            staged[code] = [r for r in rows if r.get("date") == target_date]
            done_codes.append(code)
            _save_resume(target_date, run_dir, done_codes, staged)
        except RateLimitError as exc:
            failed.append({"code": code, "reason": f"rate_limited: {exc}"})
        except Exception as exc:  # noqa: BLE001 — 失败要逐条记账，不许静默吞
            failed.append({"code": code, "reason": f"{type(exc).__name__}: {exc}"})
        if i % 20 == 0:
            say(f"  已抓 {i}/{len(pending)}，失败 {len(failed)}，用时 {round(time.monotonic()-t0,1)}s")

    succeeded = len([c for c in symbols if c in set(done_codes)])
    coverage = (succeeded / requested) if requested else 0.0
    led.update({"succeeded": succeeded, "failed": len(failed), "failed_codes": failed,
                "coverage": round(coverage, 4), "backoff_attempts": max(backoffs, bo[0])})
    say(f"[gate] 成功 {succeeded}/{requested} 覆盖率={coverage:.2%} "
        f"阈值={MIN_COVERAGE:.0%} 退避次数={backoffs} 失败={len(failed)}")

    # ── D2-3 完整性闸门
    if requested == 0 or succeeded == 0 or coverage < MIN_COVERAGE:
        tmp = target.with_suffix(".parquet.tmp")
        if tmp.exists():
            tmp.unlink()
        _clear_resume(target_date, run_dir, keep_progress=False)
        led.update({
            "verdict": "failed",
            "action": "rejected_by_coverage_gate",
            "exit_code": EXIT_ALL_FAILED if succeeded == 0 else EXIT_GATE,
            "target_sha256_after": _sha256(target),
            "gate": {"threshold": MIN_COVERAGE, "coverage": round(coverage, 4),
                     "reason": "覆盖率低于阈值或零成功，拒绝写盘"},
            "finished_at": _now_iso(),
            "elapsed_s": round(time.monotonic() - t0, 3),
        })
        say(f"[gate] REJECT：不写盘、不覆盖 {target.name}（tmp 已清理）")
        _atomic_json(_ledger_path(target_date, ledger_dir), led)
        return led

    # ── 落盘（原子）
    import pandas as pd
    rows_all: List[dict] = []
    for c in symbols:
        rows_all.extend(staged.get(c) or [])
    df = pd.DataFrame(rows_all, columns=[
        "date", "code", "close", "preclose", "amount", "pct_chg", "adj_factor"])
    out_dir.mkdir(parents=True, exist_ok=True)
    tmp = target.with_suffix(".parquet.tmp")
    df.to_parquet(tmp, index=False)
    sha_tmp = _sha256(tmp)
    os.replace(tmp, target)
    led["target_sha256"] = sha_tmp
    led["target_sha256_after"] = _sha256(target)
    say(f"[write] {target.name} {len(df)} 行 sha256={sha_tmp}")
    _save_resume(target_date, run_dir, [c for c in symbols if c in set(done_codes)], staged)
    _atomic_json(_progress_paths(target_date, run_dir)[0], {
        "date": target_date, "succeeded_codes": [c for c in symbols if c in set(done_codes)],
        "updated_at": _now_iso(), "n": succeeded, "done": True, "target_sha256": sha_tmp})

    # ── D2-6 后处理
    if skip_postprocess:
        led["postprocess"] = {"skipped": "--skip-postprocess"}
        led["postprocess_verdict"] = "skipped"
        say("[post] 已按 --skip-postprocess 跳过")
    else:
        led["postprocess"] = run_postprocess(target_date, say, dry=postprocess_dry)
        led["postprocess_verdict"] = led["postprocess"].get("verdict", "failed")

    pp = led["postprocess_verdict"]
    led["verdict"] = "ok" if pp in ("ok", "skipped") else "partial"
    led["action"] = "ingest"
    led["exit_code"] = EXIT_OK
    led["finished_at"] = _now_iso()
    led["elapsed_s"] = round(time.monotonic() - t0, 3)
    _atomic_json(_ledger_path(target_date, ledger_dir), led)
    return led


# ────────────────────────────── 控制组自检 ──────────────────────────────
def selftest(verbose: bool = True) -> Tuple[int, int]:
    """控制组：证明「坏输入真会红」。全部在临时目录跑，不碰真实 daily_ext。"""
    passed = failed = 0

    def chk(name: str, cond: bool, detail: str = "") -> None:
        nonlocal passed, failed
        if cond:
            passed += 1
            print(f"  PASS {name}" + (f"  [{detail}]" if detail else ""))
        else:
            failed += 1
            print(f"  FAIL {name}" + (f"  [{detail}]" if detail else ""))

    tmp_root = Path(tempfile.mkdtemp(prefix="auto_ingest_selftest_"))
    out_dir = tmp_root / "daily_ext"
    led_dir = tmp_root / "runs"
    quiet = (lambda s: None)
    day = "2026-11-26"          # 交易日（周四）
    non_trade = "2026-11-29"    # 周六（非交易日）

    # T1 非交易日 → exit 0 + skipped_reason，且不产生 parquet
    led = run(as_of=non_trade, limit=10, out_dir=out_dir, ledger_dir=led_dir,
              fetcher=make_sim_fetcher(), log=quiet)
    chk("T1 非交易日 exit=0", led["exit_code"] == 0, f"exit={led['exit_code']}")
    chk("T1 skipped_reason=not_trade_day", led.get("skipped_reason") == "not_trade_day")
    chk("T1 非交易日无 parquet", not (out_dir / f"{non_trade}.parquet").exists())

    # T2 覆盖率闸门：30 请求 / 4 成功 → exit≠0 且不写盘
    led = run(as_of=day, limit=30, out_dir=out_dir, ledger_dir=led_dir,
              replay_limit_error=True, sleep_fn=lambda s: None, simulated_clock=True,
              log=quiet)
    chk("T2 覆盖率不足 exit≠0", led["exit_code"] != 0, f"exit={led['exit_code']}")
    chk("T2 verdict=failed", led["verdict"] == "failed", led["verdict"])
    chk("T2 failed_codes 非空", bool(led["failed_codes"]), f"{len(led['failed_codes'])} 条")
    chk("T2 未写 parquet", not (out_dir / f"{day}.parquet").exists())
    chk("T2 无 .tmp 残片", not (out_dir / f"{day}.parquet.tmp").exists())
    chk("T2 退避被触发", led["backoff_attempts"] > 0, f"{led['backoff_attempts']} 次")

    # T3 幂等：跑一次成功 → 再跑一次 skip_idempotent 且 sha 不变
    led1 = run(as_of=day, limit=30, out_dir=out_dir, ledger_dir=led_dir,
               fetcher=make_sim_fetcher(), skip_postprocess=True, log=quiet)
    sha1 = _sha256(out_dir / f"{day}.parquet")
    led2 = run(as_of=day, limit=30, out_dir=out_dir, ledger_dir=led_dir,
               fetcher=make_sim_fetcher(), skip_postprocess=True, log=quiet)
    sha2 = _sha256(out_dir / f"{day}.parquet")
    chk("T3 首次抓取 exit=0", led1["exit_code"] == 0, f"exit={led1['exit_code']}")
    chk("T3 二次 action=skip_idempotent", led2["action"] == "skip_idempotent", str(led2["action"]))
    chk("T3 二次 exit=0", led2["exit_code"] == 0)
    chk("T3 sha256 不变", sha1 is not None and sha1 == sha2, f"{str(sha1)[:12]}=={str(sha2)[:12]}")

    # T4 断点续抓：删掉 3 个标的的进度 → 只抓这 3 个
    day2 = "2026-11-27"
    run_led_dir = led_dir
    led_a = run(as_of=day2, limit=30, out_dir=out_dir, ledger_dir=run_led_dir,
                fetcher=make_sim_fetcher(), skip_postprocess=True, log=quiet)
    chk("T4 首次全抓 exit=0", led_a["exit_code"] == 0)
    prog_p = run_led_dir / f"{day2}.progress.json"
    before = 0
    if prog_p.exists():
        codes = json.loads(prog_p.read_text(encoding="utf-8")).get("succeeded_codes") or []
        before = len(codes)
        # 人为删掉 3 个（同时删 staging 行，模拟"这三个没抓成"）
        remove = codes[-3:]
        stage_p = run_led_dir / f"{day2}.staging.json"
        stage = json.loads(stage_p.read_text(encoding="utf-8"))
        for c in remove:
            stage["rows"].pop(c, None)
        _atomic_json(stage_p, stage)
        _atomic_json(prog_p, {"date": day2, "succeeded_codes": codes[:-3],
                              "updated_at": _now_iso(), "n": len(codes) - 3})
        (out_dir / f"{day2}.parquet").unlink()   # 逼它重走落盘
        led_b = run(as_of=day2, limit=30, out_dir=out_dir, ledger_dir=run_led_dir,
                    fetcher=make_sim_fetcher(), skip_postprocess=True, log=quiet)
        chk("T4 续抓只抓 3 个", led_b["resume"].get("to_fetch") == 3,
            f"to_fetch={led_b['resume'].get('to_fetch')} 原存={before}")
        chk("T4 续抓后仍 exit=0", led_b["exit_code"] == 0)
    else:
        chk("T4 progress 落盘", False, "progress.json 不存在")

    # T5 退避曲线：单标的连续 429 → 3 次尝试、sleep 1/2
    sleeps: List[float] = []
    def _always_429(code, as_of):
        raise RateLimitError("429 simulated")
    try:
        _fetch_with_backoff(_always_429, "510300", day, log=quiet,
                            sleep_fn=lambda s: sleeps.append(s), simulated_clock=True)
        chk("T5 用尽后应抛错", False, "未抛错")
    except RateLimitError as exc:
        chk("T5 用尽后抛 RateLimitError", True, str(exc)[:40])
        chk("T5 退避 2 次（1s/2s）", sleeps == [1.0, 2.0], str(sleeps))

    # T6 台账字段齐全
    led_path = led_dir / f"{day}.json"
    if led_path.exists():
        doc = json.loads(led_path.read_text(encoding="utf-8"))
        need = ["date", "started_at", "finished_at", "elapsed_s", "verdict", "requested",
                "succeeded", "failed", "failed_codes", "coverage", "backoff_attempts",
                "idempotent", "exit_code", "postprocess"]
        missing = [k for k in need if k not in doc]
        chk("T6 台账字段齐全", not missing, f"缺 {missing}" if missing else "14 字段齐")
        chk("T6 台账 date 正确", doc.get("date") == day)
    else:
        chk("T6 台账落盘", False, str(led_path))

    print(f"\n  临时目录：{tmp_root}（自检产物，不碰真实 daily_ext）")
    print(f"== auto_ingest 自检 {passed} PASS / {failed} FAIL ==")
    return passed, failed


if __name__ == "__main__":  # pragma: no cover
    p, f = selftest()
    raise SystemExit(0 if f == 0 else 1)
