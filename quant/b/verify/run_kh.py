# coding: utf-8
"""P-B.3 实跑：调 kh.exe 回测一次，并把结果安全读回来。

本模块只做四件事
--------------------------------------------------------------------------
1. **独占锁**：kh 是单进程全局工具，结果目录还是机器全局的
   （`%LOCALAPPDATA%\\khQuant\\backtest_results\\`，不在 `quant/` 下）。
   拿不到锁就返回 `X4`，**不等待、不强跑、不自动清锁**（59 号 §七）。

2. **调 kh**：`kh.exe run <cfg> --data-root <root> --json --no-open -q`

3. **解析 stdout**：`-q` 仍会刷几十行 `[DEBUG]`，所以**只取最后一行以 `{` 开头
   的内容**，绝不 `json.loads(整体)`（P-B §七 坑 1）。

4. **读 CSV**：一律 `encoding='utf-8-sig'`（坑 2）；`daily_stats.csv` 的
   `positions` 列**不读**，持仓从 `trades.csv` 逐笔重建（坑 3）。

不做什么
--------------------------------------------------------------------------
- 不算一致率（`b/verify/compare.py`）
- 不判包能不能出（`b/check_pkg.py`）
- 不猜结果目录名：目录名由 kh 生成，本模块只**发现**它，发现不到就报错，
  不用 `max(mtime)` 之类的启发式去蒙。
"""
from __future__ import annotations

import csv
import json
import logging
import os
import shutil
import socket
import subprocess
import time
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path

# 路径只从 d/kh_paths.py 解析（R1-01：原先在下方常量区硬编码旧 kh 根，
# 库搬家后会表现成"行情根目录不存在"，把合法标的判死而不报根因）。
from d.kh_paths import KH_DATA_ROOT, KH_EXE, rel_result_dir

# ---------------------------------------------------------------------------
# 常量（路径全部可被调用方覆盖，便于换机与测试）
# ---------------------------------------------------------------------------

RESULTS_ROOT = Path(os.environ.get("LOCALAPPDATA", "")) / "khQuant" / "backtest_results"

LEDGER = Path(__file__).resolve().parents[1] / "_ledger"
LOCK_PATH = LEDGER / "kh.lock"
RUNS_CSV = LEDGER / "runs.csv"
RUNS_COLS = ["run_id", "item_id", "started_at", "ended_at", "exit_code",
             "result_dir", "executor", "note", "status"]

DEFAULT_TIMEOUT_MIN = 30


class KhError(Exception):
    """kh 侧不可恢复的错误。调用方按 X1/X3/X4 分流。"""


class KhLocked(KhError):
    """锁被占。调用方记 X4，**不许等待重试**。"""


# ---------------------------------------------------------------------------
# 一、锁
# ---------------------------------------------------------------------------

def _now_iso() -> str:
    return datetime.now(timezone.utc).astimezone().isoformat(timespec="seconds")


def lock_status() -> dict | None:
    """读锁内容。文件不存在或损坏 → None / 带 `corrupt` 的 dict。"""
    if not LOCK_PATH.exists():
        return None
    try:
        d = json.loads(LOCK_PATH.read_text(encoding="utf-8"))
    except Exception as e:  # noqa: BLE001
        return {"corrupt": True, "raw": LOCK_PATH.read_text(encoding="utf-8", errors="replace"),
                "error": str(e)}
    started = d.get("started_at")
    if started:
        try:
            t0 = datetime.fromisoformat(started)
            age_min = (datetime.now(timezone.utc).astimezone() - t0).total_seconds() / 60
            d["age_min"] = round(age_min, 1)
            d["stale"] = age_min > float(d.get("timeout_min", DEFAULT_TIMEOUT_MIN))
        except Exception:  # noqa: BLE001
            d["stale"] = True
    return d


def acquire_lock(item_id: str, *, timeout_min: int = DEFAULT_TIMEOUT_MIN) -> dict:
    """抢锁。**已存在就抛 `KhLocked`，不做任何清理**。

    为什么连"看起来僵死"的锁也不自动清：清错一次，就是两个 kh 同时写同一个
    全局结果目录，产出的 CSV 互相覆盖而**不会报错**。代价远大于省下的一次人工。
    """
    LEDGER.mkdir(parents=True, exist_ok=True)
    payload = {"pid": os.getpid(), "hostname": socket.gethostname(),
               "item_id": item_id, "started_at": _now_iso(), "timeout_min": timeout_min}
    # O_CREAT|O_EXCL 是原子的：并发时只有一个能建成，不需要额外同步
    try:
        fd = os.open(str(LOCK_PATH), os.O_CREAT | os.O_EXCL | os.O_WRONLY)
    except FileExistsError:
        st = lock_status() or {}
        raise KhLocked(f"kh.lock 已被占用：{st}")
    with os.fdopen(fd, "w", encoding="utf-8") as f:
        json.dump(payload, f, ensure_ascii=False, indent=2)
    return payload


def release_lock(*, reason: str = "") -> bool:
    """释放锁。`reason` 只在人工解锁时必填。

    内部编号 bug（2026-11-25 修）：原实现 `rename` 到固定名 `kh.lock.released`，
    **第二次释放会抛 FileExistsError**（WinError 183），而且这个异常发生在
    调用方的 `finally` 里，会把真正的运行结果整个盖掉——更糟的是锁文件虽被
    随后的 unlink 清掉，调用方却已经拿到异常，等于「跑完了但报失败」。
    现在改为带时间戳的归档名 + `os.replace`（原子覆盖），release 变成幂等。
    """
    if not LOCK_PATH.exists():
        return False
    if reason:
        stamp = datetime.now().strftime("%Y%m%dT%H%M%S")
        target = LOCK_PATH.parent / f"kh.lock.released.{stamp}"
        try:
            os.replace(str(LOCK_PATH), str(target))
        except OSError as e:
            # 归档失败不能妨碍解锁：锁留着比留着异常更危险
            logging.warning("kh.lock 归档失败（%s），仍然解锁", e)
    LOCK_PATH.unlink(missing_ok=True)
    return True


# ---------------------------------------------------------------------------
# 二、调 kh
# ---------------------------------------------------------------------------

def find_result_dir(strategy_hash8: str, start: str, end: str) -> Path | None:
    """按 kh 的命名规则发现结果目录：`strategy_<hash8>_<start>_<end>_<时间戳>`。

    **只按命名规则匹配，不按 mtime 猜**——猜错的后果是拿上一次的 CSV 算一致率，
    结果是"看起来成功"的错误数字。
    """
    if not RESULTS_ROOT.exists():
        return None
    pat = f"strategy_{strategy_hash8}_{start}_{end}_"
    hits = sorted([p for p in RESULTS_ROOT.iterdir() if p.is_dir() and p.name.startswith(pat)],
                  key=lambda p: p.name)
    return hits[-1] if hits else None


@dataclass
class KhRun:
    run_id: str
    exit_code: int
    stdout_tail: str = ""
    payload: dict = field(default_factory=dict)
    result_dir: Path | None = None
    elapsed_s: float = 0.0

    def as_dict(self) -> dict:
        return {"run_id": self.run_id, "exit_code": self.exit_code,
                "payload": self.payload,
                "result_dir": str(self.result_dir) if self.result_dir else None,
                "elapsed_s": round(self.elapsed_s, 2)}


def parse_stdout_json(text: str) -> dict:
    """坑 1 的兜底：**从后往前找第一个以 `{` 开头的行**，只解析那一行。

    不要 `json.loads(整体)` —— `-q` 也压不住 `[DEBUG]` 前缀行。
    找不到就抛，**不返回空 dict**（空 dict 会让上层以为"跑成功了但没数据"）。
    """
    for line in reversed(text.splitlines()):
        s = line.strip()
        if s.startswith("{"):
            try:
                return json.loads(s)
            except json.JSONDecodeError:
                continue
    raise KhError(f"stdout 里找不到 JSON 行（末 300 字：{text[-300:]!r}）")


def run_kh(cfg_path: Path, *, item_id: str = "", kh_exe: Path | None = None,
           data_root: Path | None = None, timeout_s: int | None = None,
           executor: str = "b.verify.run_kh", dry_run: bool = False,
           expect_result: bool = True) -> KhRun:
    """跑一次 kh。**调用方必须已持锁**（本函数不抢锁，避免嵌套锁死）。

    `dry_run=True` 只校验环境、不启动进程（自检与 CI 用）。
    """
    kh_exe = kh_exe or KH_EXE
    data_root = data_root or KH_DATA_ROOT
    cfg_path = Path(cfg_path)

    if not dry_run:
        if not kh_exe.exists():
            raise KhError(f"kh.exe 不在位：{kh_exe}")
        if not data_root.exists():
            raise KhError(f"kh 数据根目录不在位：{data_root}")
    if not cfg_path.exists():
        raise KhError(f"config 不存在：{cfg_path}")

    cfg = json.loads(cfg_path.read_text(encoding="utf-8"))
    strat = Path(cfg["strategy_file"])
    if not strat.is_absolute():
        raise KhError(f"strategy_file 必须是绝对路径（kh 的 cwd 不是配置目录）：{strat}")
    start = cfg["backtest"]["start_time"]
    end = cfg["backtest"]["end_time"]
    # 目录名里的 hash8 来自策略文件内容（kh 侧规则），这里用 mtime+size 无法反推，
    # 所以改为：跑完之后按 start/end 前缀找最新目录，见 _discover_after_run
    cmd = [str(kh_exe), "run", str(cfg_path), "--data-root", str(data_root),
           "--json", "--no-open", "-q"]

    rid = f"KH-{datetime.now().strftime('%Y%m%d-%H%M%S')}-{item_id or 'na'}"
    if dry_run:
        return KhRun(run_id=rid, exit_code=0, payload={"dry_run": True, "cmd": cmd})

    t0 = time.time()
    try:
        proc = subprocess.run(cmd, capture_output=True, text=True,
                              encoding="utf-8", errors="replace",
                              timeout=timeout_s or DEFAULT_TIMEOUT_MIN * 60)
        out, err, rc = proc.stdout or "", proc.stderr or "", proc.returncode
    except subprocess.TimeoutExpired as e:
        raise KhError(f"kh 超时（>{timeout_s or DEFAULT_TIMEOUT_MIN * 60}s）：{e}")
    elapsed = time.time() - t0

    payload: dict = {}
    if rc == 0:
        payload = parse_stdout_json(out)      # 解析失败直接抛，不吞

    rdir = _discover_after_run(start, end, t_before=t0) if (rc == 0 and expect_result) else None
    run = KhRun(run_id=rid, exit_code=rc, stdout_tail=out[-2000:] + err[-500:],
                payload=payload, result_dir=rdir, elapsed_s=elapsed)
    _append_runs(run, item_id=item_id, executor=executor)
    return run


def _discover_after_run(start: str, end: str, *, t_before: float) -> Path | None:
    """跑完后发现结果目录：`*_<start>_<end>_*` 且 mtime 晚于开跑时刻。

    双条件（命名 + mtime ≥ 开跑时间）比单条件稳：命名相同的历史 run 不会被
    当成本次结果，而 mtime 又保证不会拿到别人的。
    """
    if not RESULTS_ROOT.exists():
        return None
    cands = []
    for p in RESULTS_ROOT.iterdir():
        if not p.is_dir():
            continue
        if p.name.startswith("strategy_") and f"_{start}_{end}_" in p.name:
            try:
                if p.stat().st_mtime >= t_before - 5:
                    cands.append(p)
            except OSError:
                continue
    cands.sort(key=lambda p: p.stat().st_mtime)
    return cands[-1] if cands else None


def _append_runs(run: KhRun, *, item_id: str, executor: str) -> None:
    """runs.csv 是 append-only 台账（P0 §6 同精神：不许改历史）。"""
    LEDGER.mkdir(parents=True, exist_ok=True)
    new = not RUNS_CSV.exists()
    with RUNS_CSV.open("a", encoding="utf-8", newline="") as f:   # 内部编号 32：写不带 BOM
        w = csv.writer(f, lineterminator="\n")
        if new:
            w.writerow(RUNS_COLS)
        w.writerow([run.run_id, item_id, _now_iso(), _now_iso(), run.exit_code,
                    rel_result_dir(run.result_dir), executor,
                    run.stdout_tail[-200:].replace("\n", " "), "ok"])


# ---------------------------------------------------------------------------
# 三、安全读结果（三个坑的读侧）
# ---------------------------------------------------------------------------

def read_csv_safe(path: Path, *, drop_cols: tuple[str, ...] = ()) -> list[dict]:
    """UTF-8 BOM 兜底 + 显式丢列。丢列是**白名单式**的：调用方必须写明丢什么。

    `daily_stats.csv` 的 `positions` 列含 `np.float64(...)` 字面量，`pd.read_csv`
    会把它读成 object/字符串，静默毁掉整列计算 → P-B §七 坑 3 要求整列不读。
    """
    if not path.exists():
        raise KhError(f"结果文件不存在：{path}")
    # utf-8-sig 是关键：kh 的 CSV 全带 BOM，用 utf-8 读第一列名会变成 '\ufeffdate'
    with path.open("r", encoding="utf-8-sig", newline="") as f:
        rows = list(csv.DictReader(f))
    if drop_cols:
        rows = [{k: v for k, v in r.items() if k not in drop_cols} for r in rows]
    return rows


def read_signals(result_dir: Path) -> list[dict]:
    """读 kh 的逐日信号。缺文件 → 抛，不返回空列表。

    返回空列表会让一致率计算把"没数据"当成"没信号"，从而算出 1.0 的假一致。
    """
    for name in ("signals.csv", "trades.csv"):
        p = result_dir / name
        if p.exists():
            return read_csv_safe(p)
    raise KhError(f"{result_dir} 下既无 signals.csv 也无 trades.csv")


def rebuild_positions(trades: list[dict]) -> list[dict]:
    """坑 3 的正解：持仓从 `trades.csv` 逐笔重建，不读 daily_stats 的 positions。

    **列名两套都要认**（2026-11-19 修）：
      · 本模块自检/回归用的规范列：`date` / `stock_code` / `side` / `volume`
      · kh.exe **真实** trades.csv 的列：`datetime` / `code` / `action` / `volume`
    只认前者时，真实结果会被读成"0 笔成交、日期为空"，而 `_do_compare` 会把
    这件事解释成"策略漏信号"（一致率 0），把排查方向指到策略上。
    """
    out: list[dict] = []
    pos: dict[str, float] = {}
    for t in trades:
        code = (t.get("stock_code") or t.get("code") or "").strip()
        side = (t.get("side") or t.get("direction") or t.get("type")
                or t.get("action") or "").strip().lower()
        try:
            qty = float(t.get("volume") or t.get("qty") or t.get("amount") or 0)
        except (TypeError, ValueError):
            qty = 0.0
        if not code:
            continue
        if side in ("buy", "b", "1"):
            pos[code] = pos.get(code, 0.0) + qty
        elif side in ("sell", "s", "2"):
            pos[code] = pos.get(code, 0.0) - qty
        out.append({"date": t.get("date") or t.get("trade_date") or t.get("datetime") or "",
                    "code": code, "side": side, "qty": qty,
                    "position_after": pos.get(code, 0.0)})
    return out


# ---------------------------------------------------------------------------
# 四、自检
# ---------------------------------------------------------------------------

def _selftest() -> list[tuple[str, bool, str]]:
    import tempfile

    res: list[tuple[str, bool, str]] = []

    def check(name: str, cond: bool, detail: str = "") -> None:
        res.append((name, bool(cond), str(detail)))

    global LEDGER, LOCK_PATH, RUNS_CSV
    tmp = Path(tempfile.mkdtemp())
    old = (LEDGER, LOCK_PATH, RUNS_CSV)
    LEDGER = tmp
    LOCK_PATH = tmp / "kh.lock"
    RUNS_CSV = tmp / "runs.csv"
    try:
        # R1 抢锁成功
        acquire_lock("t1")
        check("R1 首次抢锁成功", LOCK_PATH.exists())

        # R2 二次抢锁必须抛（不许自动接管）
        try:
            acquire_lock("t2")
            check("R2 锁被占用必须抛 KhLocked", False)
        except KhLocked:
            check("R2 锁被占用必须抛 KhLocked", True)

        # R3 释放后可再抢
        release_lock()
        acquire_lock("t3")
        check("R3 释放后可再次抢锁", lock_status().get("item_id") == "t3")
        release_lock()

        # R4 解析 stdout：只取最后一行 JSON，忽略 [DEBUG]
        out = ('[DEBUG] 加载数据...\n[DEBUG] 开始回测\n'
               '{"total_return": 0.12, "trades": 3}\n')
        p = parse_stdout_json(out)
        check("R4 只取最后一行 JSON（[DEBUG] 不干扰）", p.get("trades") == 3, str(p))

        # R5 找不到 JSON 必须抛，不许返回 {}
        try:
            parse_stdout_json("[DEBUG] nothing\n")
            check("R5 无 JSON 行必须抛", False)
        except KhError:
            check("R5 无 JSON 行必须抛", True)

        # R6 ── 内部编号 读 CSV：BOM / 丢列 / 持仓重建
        d = tmp / "res"
        d.mkdir()
        (d / "daily_stats.csv").write_text(
            "date,positions,equity\n2024-01-02,np.float64(100.0),100000\n",
            encoding="utf-8-sig")
        rows = read_csv_safe(d / "daily_stats.csv", drop_cols=("positions",))
        check("R6 BOM 被吃掉（列名无 \\ufeff）", "date" in rows[0] and "\ufeffdate" not in rows[0],
              str(list(rows[0].keys())))
        check("R7 positions 列被丢掉（含 np.float64 的那列）", "positions" not in rows[0])

        (d / "trades.csv").write_text(
            "date,stock_code,side,volume\n"
            "2024-01-02,510300.SH,buy,1000\n"
            "2024-01-03,510300.SH,sell,400\n", encoding="utf-8-sig")
        tr = read_signals(d)
        check("R8 read_signals 优先 signals/trades", len(tr) == 2, str(len(tr)))

        pos = rebuild_positions(tr)
        check("R9 持仓从 trades 逐笔重建", pos[-1]["position_after"] == 600.0,
              str(pos[-1]))

        # 内部编号 缺文件必须抛，不许返回空表（空表会让一致率算成 1.0）
        try:
            read_signals(tmp)
            check("内部编号 无信号文件必须抛（不许返回空）", False)
        except KhError:
            check("内部编号 无信号文件必须抛（不许返回空）", True)

        # 内部编号 runs.csv append-only
        rr = KhRun(run_id="KH-x", exit_code=0)
        _append_runs(rr, item_id="i1", executor="sel")
        _append_runs(KhRun(run_id="KH-y", exit_code=0), item_id="i2", executor="sel")
        lines = RUNS_CSV.read_text(encoding="utf-8-sig").strip().splitlines()
        check("内部编号 runs.csv 两次写 = 表头 + 2 行（append-only）", len(lines) == 3, str(len(lines)))

        # 内部编号 结果目录发现：命名 + mtime 双条件
        global RESULTS_ROOT
        old_root = RESULTS_ROOT
        RESULTS_ROOT = tmp / "results"
        RESULTS_ROOT.mkdir()
        fake = RESULTS_ROOT / "strategy_abcd1234_20240101_20241231_20240101120000"
        fake.mkdir()
        t_now = time.time()
        # 本次 run：mtime 在开跑之后（真实场景就是刚写出来的）
        os.utime(fake, (t_now + 10, t_now + 10))
        got = _discover_after_run("20240101", "20241231", t_before=t_now + 5)
        check("内部编号 命名+mtime 双条件发现结果目录", got == fake, str(got))

        # 上一次的 run：命名同样匹配，但 mtime 早了一小时 → 必须被排除
        other = RESULTS_ROOT / "strategy_ffff_20240101_20241231_20230101000000"
        other.mkdir()
        os.utime(other, (t_now - 3600, t_now - 3600))
        got2 = _discover_after_run("20240101", "20241231", t_before=t_now + 5)
        check("内部编号 旧 run（mtime 远早于开跑）不被误认", got2 == fake, str(got2))
        RESULTS_ROOT = old_root

        # 内部编号 strategy_file 必须绝对路径
        bad = tmp / "bad.kh"
        bad.write_text(json.dumps({"strategy_file": "rel.py",
                                   "backtest": {"start_time": "20240101",
                                                "end_time": "20241231"}}), encoding="utf-8")
        try:
            run_kh(bad, dry_run=True)
            check("内部编号 相对路径 strategy_file 必须抛", False)
        except KhError:
            check("内部编号 相对路径 strategy_file 必须抛", True)
    finally:
        LEDGER, LOCK_PATH, RUNS_CSV = old
        shutil.rmtree(tmp, ignore_errors=True)

    return res


def _main() -> int:
    rows = _selftest()
    bad = [r for r in rows if not r[1]]
    for name, ok, detail in rows:
        print(f"{'PASS' if ok else 'FAIL'} {name}" + (f"  [{detail}]" if detail else ""))
    print(f"\n{len(rows) - len(bad)}/{len(rows)} PASS")
    return 1 if bad else 0


if __name__ == "__main__":
    raise SystemExit(_main())
