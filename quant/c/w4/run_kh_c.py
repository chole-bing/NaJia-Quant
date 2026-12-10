# coding: utf-8
"""C 侧 kh 实跑：把 `c.build` 渲染出的 strategy.py 真正丢进 kh 回测一次。

为什么不直接用 `b.verify.run_kh`
--------------------------------------------------------------------------
`run_kh()` 会把台账写进 `b/_ledger/runs.csv`、锁写进 `b/_ledger/kh.lock`。
W4 的写区边界是 `quant/c/`，**写 b/ 即整批作废**。所以这里只**复用**它的两个
纯函数口径（stdout 取末行 JSON / CSV 用 utf-8-sig），锁与台账另建在 `c/w4/_ledger/`。

锁为什么必须自己实现一遍
--------------------------------------------------------------------------
kh 是单进程全局工具，结果目录还是机器全局的（`%LOCALAPPDATA%\\khQuant\\backtest_results\\`）。
两个进程同时跑会互相覆盖 CSV 而**不报错**。`O_CREAT|O_EXCL` 是原子的，
抢不到就抛，不等待、不强跑、不自动清锁（59 号 §七）。

指标口径（写死在这里，不许每个调用方各算一套）
--------------------------------------------------------------------------
- 年化：(期末/期初)^(252/交易日数) - 1，按日频折算
- 最大回撤：max(1 - equity/cummax(equity))，权益曲线取 daily_stats.csv
- 交易次数：trades.csv 的行数（一笔成交一行，买、卖各算一次）
"""
from __future__ import annotations

import csv
import json
import os
import socket
import subprocess
import sys
import time
from datetime import datetime
from pathlib import Path

# 路径只从 d/kh_paths.py 解析（R1-01：原先在下方常量区硬编码旧 kh 根，
# 库搬家后会表现成"行情根目录不存在"，把合法标的判死而不报根因）。
from c.param_ref import COMMISSION_RATE, INIT_CAPITAL
from d.kh_paths import KH_DATA_ROOT, KH_EXE, KH_DATA_TOKEN, materialize_run_kh

C_ROOT = Path(__file__).resolve().parents[1]
LEDGER = C_ROOT / "w4" / "_ledger"
LOCK_PATH = LEDGER / "kh.lock"
RUNS_CSV = LEDGER / "runs.csv"

DATA_ROOT = KH_DATA_ROOT
RESULTS_ROOT = Path(os.environ.get("LOCALAPPDATA", "")) / "khQuant" / "backtest_results"

RUNS_COLS = ["run_id", "label", "started_at", "exit_code", "result_dir", "note"]


class KhLocked(RuntimeError):
    pass


class KhError(RuntimeError):
    pass


# ---------------------------------------------------------------------------
# 锁
# ---------------------------------------------------------------------------

def lock_status() -> dict | None:
    if not LOCK_PATH.exists():
        return None
    try:
        return json.loads(LOCK_PATH.read_text(encoding="utf-8"))
    except Exception:  # noqa: BLE001
        return {"corrupt": True}


def acquire_lock(label: str) -> None:
    LEDGER.mkdir(parents=True, exist_ok=True)
    try:
        fd = os.open(str(LOCK_PATH), os.O_CREAT | os.O_EXCL | os.O_WRONLY)
    except FileExistsError:
        raise KhLocked(f"kh.lock 被占用：{lock_status()}；不等待、不清锁，请人工确认")
    with os.fdopen(fd, "w", encoding="utf-8") as f:
        json.dump({"pid": os.getpid(), "hostname": socket.gethostname(),
                   "label": label,
                   "started_at": datetime.now().isoformat(timespec="seconds")},
                  f, ensure_ascii=False, indent=2)


def release_lock() -> None:
    LOCK_PATH.unlink(missing_ok=True)


# ---------------------------------------------------------------------------
# 调 kh
# ---------------------------------------------------------------------------

def parse_stdout_json(text: str) -> dict:
    """`-q` 也压不住 [DEBUG] 行，所以只取**最后一行以 `{` 开头**的。

    找不到就抛，不返回空 dict —— 空 dict 会被上层当成"跑成功了但没数据"。
    """
    for line in reversed(text.splitlines()):
        s = line.strip()
        if s.startswith("{"):
            try:
                return json.loads(s)
            except json.JSONDecodeError:
                continue
    raise KhError(f"stdout 里找不到 JSON 行：{text[-300:]!r}")


def discover_result_dir(start: str, end: str, t_before: float) -> Path | None:
    """命名 + mtime 双条件。单靠命名会拿到上一次同名 run 的 CSV。"""
    if not RESULTS_ROOT.exists():
        return None
    cands = []
    for p in RESULTS_ROOT.iterdir():
        if not p.is_dir() or not p.name.startswith("strategy_"):
            continue
        if f"_{start}_{end}_" not in p.name:
            continue
        try:
            if p.stat().st_mtime >= t_before - 5:
                cands.append(p)
        except OSError:
            continue
    cands.sort(key=lambda p: p.stat().st_mtime)
    return cands[-1] if cands else None


def run(kh_cfg: Path, *, label: str = "", timeout_s: int = 900) -> dict:
    if not KH_EXE.exists():
        raise KhError(f"kh.exe 不在位：{KH_EXE}")
    # 包里那份 run.kh 只存相对标识（D内部编号 01=A）：这里现场拼成绝对配置再交给 kh。
    # 探测不到根会在 materialize_run_kh() 里抛 KhHomeNotFound，不静默兜底。
    resolved = materialize_run_kh(kh_cfg)
    cfg = json.loads(Path(resolved).read_text(encoding="utf-8"))
    start, end = cfg["backtest"]["start_time"], cfg["backtest"]["end_time"]

    cmd = [str(KH_EXE), "run", str(Path(resolved).resolve()),
           "--data-root", str(DATA_ROOT), "--json", "--no-open", "-q"]
    t0 = time.time()
    proc = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8",
                          errors="replace", timeout=timeout_s)
    out = (proc.stdout or "") + (proc.stderr or "")
    payload = parse_stdout_json(proc.stdout or "") if proc.returncode == 0 else {}
    rdir = discover_result_dir(start, end, t_before=t0) if proc.returncode == 0 else None
    row = {"run_id": datetime.now().strftime("KHC-%Y%m%d-%H%M%S-%f")[:-3],
           "label": label or Path(kh_cfg).parent.name, "exit_code": proc.returncode,
           "payload": payload, "result_dir": str(rdir) if rdir else None,
           "elapsed_s": round(time.time() - t0, 1), "tail": out[-600:]}
    _append_run(row)
    return row


def _append_run(row: dict) -> None:
    LEDGER.mkdir(parents=True, exist_ok=True)
    new = not RUNS_CSV.exists()
    with RUNS_CSV.open("a", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f)
        if new:
            w.writerow(RUNS_COLS)
        w.writerow([datetime.now().strftime("KH-%Y%m%d-%H%M%S"), row["label"],
                    datetime.now().isoformat(timespec="seconds"), row["exit_code"],
                    row["result_dir"] or "", row["tail"][-160:].replace("\n", " ")])


# ---------------------------------------------------------------------------
# 结果与指标
# ---------------------------------------------------------------------------

def read_csv_safe(p: Path) -> list[dict]:
    with p.open("r", encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def _col(rows: list[dict], *names: str) -> str | None:
    if not rows:
        return None
    keys = list(rows[0].keys())
    for n in names:
        for k in keys:
            if k.strip().lower() == n.lower():
                return k
    return None


def metrics(result_dir: Path) -> dict:
    """年化 / 最大回撤 / 交易次数。缺文件 → 抛，不返回 0（0 会被当成"没交易"）。"""
    result_dir = Path(result_dir)
    daily_p = next((result_dir / n for n in ("daily_stats.csv", "daily.csv")
                    if (result_dir / n).exists()), None)
    trades_p = next((result_dir / n for n in ("trades.csv", "signals.csv")
                     if (result_dir / n).exists()), None)
    if daily_p is None:
        raise KhError(f"{result_dir} 下没有日线统计，无法算年化/回撤："
                      f"{[p.name for p in result_dir.iterdir()]}")

    daily = read_csv_safe(daily_p)
    # positions 列含 np.float64(...) 字面量，读进来会污染整列 —— 整列不碰
    ek = _col(daily, "equity", "total_asset", "net_value", "balance", "asset")
    if ek is None:
        raise KhError(f"{daily_p.name} 里找不到权益列，实际列：{list(daily[0].keys())}")
    eq = [float(r[ek]) for r in daily if r.get(ek) not in (None, "")]
    if len(eq) < 2:
        raise KhError(f"权益序列太短（{len(eq)} 点），无法计算")

    years = len(eq) / 252.0
    cagr = (eq[-1] / eq[0]) ** (1 / years) - 1 if years > 0 and eq[0] > 0 else 0.0
    peak, mdd = eq[0], 0.0
    for v in eq:
        peak = max(peak, v)
        mdd = max(mdd, 1 - v / peak if peak else 0.0)

    n_trades = 0
    if trades_p is not None:
        n_trades = len(read_csv_safe(trades_p))
    return {"n_days": len(eq), "equity_start": eq[0], "equity_end": eq[-1],
            "cagr": round(cagr, 4), "mdd": round(mdd, 4),
            "n_trades": n_trades, "daily_csv": daily_p.name,
            "trades_csv": trades_p.name if trades_p else None}


def make_kh_cfg(strategy_py: Path, out: Path, *, stock_list: list[str],
                start: str = "20200101", end: str = "20241231",
                kline_period: str = "1d", init_capital: float = INIT_CAPITAL,
                benchmark: str = "sh.000300",
                trade_cost: dict | None = None) -> Path:
    """复用 B 侧 `emit_config`（只读 import），保证 `.kh` 字段名不与 W3 分叉。

    `trade_cost` **必须由调用方从 config 的 `costs` 槽位推出来**。
    理由：`emit_config` 的成本是 kh 官方样例值（佣金 0.0001、印花税 0.0005、
    滑点比例 0.01 = 单边 1%），照抄会得出一个和用户 `costs` 无关的数字。
    实测过一次：照抄样例跑 5/20 双均线、2020–2024，结果是 -41.9%；
    同一份策略换成"佣金万 2.5 + 1 跳滑点 + ETF 免印花税"后见
    `c/w4/_ledger/runs.csv` 的对照 —— 两次的差额就是成本口径差出来的，
    不是策略好坏。所以这个参数没有默认值可用，必须显式传。
    """
    from b.translate.emit_kh import emit_config
    txt = emit_config(strategy_path=str(Path(strategy_py).name), data_root=KH_DATA_TOKEN,
                      stock_list=stock_list,
                      start=start, end=end, kline_period=kline_period,
                      init_capital=init_capital, benchmark=benchmark)
    cfg = json.loads(txt)
    if trade_cost is not None:
        cfg["backtest"]["trade_cost"] = trade_cost
    out.parent.mkdir(parents=True, exist_ok=True)
    with out.open("w", encoding="utf-8", newline="\n") as f:
        f.write(json.dumps(cfg, ensure_ascii=False, indent=4) + "\n")
    return out


def cost_from_slot(costs: dict, *, is_etf: bool = True) -> dict:
    """保留旧名，实现已迁到 `c.kh_plan.cost_from_slot`（唯一口径）。

    两个地方各写一份成本映射，早晚会漂——而且漂的是"滑点按比例还是按跳"
    这种差 12 个百分点的东西。
    """
    from c.kh_plan import cost_from_slot as _f
    return _f(costs, is_etf=is_etf)


def run_package(pkg_dir: Path, *, label: str = "", timeout_s: int = 900) -> dict:
    """拿包里的 `kh_plan.json` 直接起跑，并把结果**回填进 package.json**。

    D55 之前：包里 `kh_run_id` / `kh_result_dir` 永远是 None —— 跑没跑过、
    跑的是哪一份，从包上完全看不出来。审查方拿到包无法追到回测。
    这里把两件事一起补上：包能自己跑，跑完自己记账。
    """
    pkg = Path(pkg_dir)
    plan_p = pkg / "kh_plan.json"
    if not plan_p.exists():
        raise KhError(f"{pkg} 里没有 kh_plan.json —— 这个包无法确定该用什么成本/标的/周期，"
                      f"不许用默认值凑（那正是 cost 口径差 12 个百分点的来源）")
    plan = json.loads(plan_p.read_text(encoding="utf-8"))
    # 内部编号 10：起跑前硬校验窗口（越界即抛，不许拿测试段跑成绩）
    from c.kh_plan import validate_window
    validate_window(plan)
    strat = (pkg / "strategy.py").resolve()
    bt = plan.get("backtest") or {}
    kh_cfg = make_kh_cfg(strat, pkg / "run.kh",
                         stock_list=plan["stock_list"],
                         start=bt.get("start_time", "20200101"),
                         end=bt["end_time"],
                         kline_period=plan["kline_period"],
                         init_capital=bt.get("init_capital", INIT_CAPITAL),
                         benchmark=bt.get("benchmark", "sh.000300"),
                         trade_cost=plan["trade_cost"])
    row = run(kh_cfg, label=label or pkg.name, timeout_s=timeout_s)
    row["metrics"] = metrics(Path(row["result_dir"])) if row["result_dir"] else None

    # 回填：只改 kh_* 字段，不碰 review_status / rank / 任何 sha 声明
    pj_p = pkg / "package.json"
    pj = json.loads(pj_p.read_text(encoding="utf-8"))
    pj["kh_run_id"] = row.get("run_id") or None
    pj["kh_result_dir"] = row["result_dir"]
    pj.setdefault("kh_runs", []).append({
        "run_id": row.get("run_id"), "exit_code": row["exit_code"],
        "result_dir": row["result_dir"], "elapsed_s": row["elapsed_s"],
        "metrics": row["metrics"],
    })
    with pj_p.open("w", encoding="utf-8", newline="\n") as f:
        f.write(json.dumps(pj, ensure_ascii=False, indent=2) + "\n")
    return row


def _selftest() -> list[tuple[str, bool, str]]:
    import tempfile
    res: list[tuple[str, bool, str]] = []

    def check(name: str, cond: bool, detail: str = "") -> None:
        res.append((name, bool(cond), str(detail)))

    global LEDGER, LOCK_PATH, RUNS_CSV
    tmp = Path(tempfile.mkdtemp())
    old = (LEDGER, LOCK_PATH, RUNS_CSV)
    LEDGER, LOCK_PATH, RUNS_CSV = tmp, tmp / "kh.lock", tmp / "runs.csv"
    try:
        acquire_lock("t1")
        check("K1 首次抢锁成功", LOCK_PATH.exists())
        try:
            acquire_lock("t2")
            check("K2 锁被占必须抛（不等待）", False)
        except KhLocked:
            check("K2 锁被占必须抛（不等待）", True)
        release_lock()
        check("K3 释放后锁文件消失", not LOCK_PATH.exists())

        out = '[DEBUG] a\n{"total_return": 0.1}\n'
        check("K4 只取最后一行 JSON（[DEBUG] 不干扰）",
              parse_stdout_json(out)["total_return"] == 0.1)
        try:
            parse_stdout_json("[DEBUG] nothing\n")
            check("K5 无 JSON 行必须抛（不许返回 {}）", False)
        except KhError:
            check("K5 无 JSON 行必须抛（不许返回 {}）", True)

        d = tmp / "res"
        d.mkdir()
        (d / "daily_stats.csv").write_text(
            "date,positions,equity\n" + "\n".join(
                f"2024-01-{i+1:02d},np.float64(1.0),{100*(1.001**i):.2f}" for i in range(252))
            + "\n", encoding="utf-8-sig")
        (d / "trades.csv").write_text(
            "date,stock_code,side,volume\n2024-01-02,510300.SH,buy,1000\n",
            encoding="utf-8-sig")
        m = metrics(d)
        check("K6 年化按 252 交易日折算", abs(m["cagr"] - 0.286) < 0.02, str(m["cagr"]))
        check("K7 交易次数按行数", m["n_trades"] == 1, str(m["n_trades"]))
        check("K8 positions 列没被当成权益列", m["equity_end"] > 100, str(m["equity_end"]))

        # 回撤：先涨到 120 再跌到 60 → 50%
        (d / "daily_stats.csv").write_text(
            "date,equity\n2024-01-01,100\n2024-01-02,120\n2024-01-03,60\n",
            encoding="utf-8-sig")
        check("K9 最大回撤算对（120→60 = 50%）", abs(metrics(d)["mdd"] - 0.5) < 1e-9,
              str(metrics(d)["mdd"]))

        # 缺 daily_stats 必须抛，不许把"没数据"算成"没交易"
        empty = tmp / "empty"
        empty.mkdir()
        try:
            metrics(empty)
            check("K10 缺日线统计必须抛", False)
        except KhError:
            check("K10 缺日线统计必须抛", True)

        # K11 包里没有 kh_plan.json → 不许用默认成本凑着跑（会重演 12 个点的偏差）
        pkg = tmp / "pkg"
        pkg.mkdir()
        try:
            run_package(pkg)
            check("K11 缺 kh_plan.json 时拒绝起跑", False)
        except KhError as e:
            check("K11 缺 kh_plan.json 时拒绝起跑", "kh_plan" in str(e), str(e)[:50])

        # K12 成本映射只有一份（就地在 c.kh_plan），本模块只转发
        from c.kh_plan import cost_from_slot as _kp
        a1 = cost_from_slot({"commission_rate": COMMISSION_RATE, "slippage_ticks": 1})
        a2 = _kp({"commission_rate": COMMISSION_RATE, "slippage_ticks": 1})
        check("K12 成本映射与 c.kh_plan 同源（不各写一份）", a1 == a2, str(a1))
    finally:
        LEDGER, LOCK_PATH, RUNS_CSV = old
        import shutil
        shutil.rmtree(tmp, ignore_errors=True)
    return res


def _main() -> int:
    if "--selftest" in sys.argv:
        rows = _selftest()
        for name, ok, det in rows:
            print(f"{'PASS' if ok else 'FAIL'} {name}" + (f"  | {det}" if not ok else ""))
        n = sum(1 for _, ok, _ in rows if ok)
        print(f"\n{n}/{len(rows)} PASS")
        return 0 if n == len(rows) else 1
    if "--pkg" in sys.argv:
        pkg = Path(sys.argv[sys.argv.index("--pkg") + 1])
        acquire_lock(f"pkg-{pkg.name}")
        try:
            row = run_package(pkg)
        finally:
            release_lock()
        print(json.dumps({k: v for k, v in row.items() if k != "tail"},
                         ensure_ascii=False, indent=2))
        return 0 if row["exit_code"] == 0 else 1
    print(__doc__)
    return 2


if __name__ == "__main__":
    sys.exit(_main())
