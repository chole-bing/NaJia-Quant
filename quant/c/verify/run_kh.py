# coding: utf-8
"""C 侧 kh 调用入口（P-C §零 的 `c/verify/run_kh.py`）。

它是什么
--------------------------------------------------------------------------
**薄封装**，不是实现。真正的调用/锁/台账/指标全在 `c/w4/run_kh_c.py`
（P-C §零 状态表把它列为"完成"，本模块的存在只是把它的能力收成一个
**稳定接口**，让 `c/build.py` 不必知道 `w4/` 目录里有什么）。

为什么要有这一层（而不是让 build.py 直接 import w4.run_kh_c）
--------------------------------------------------------------------------
P-C §零 契约规定 C 侧 kh 调用入口是 `c/verify/run_kh.py`；`w4/run_kh_c.py`
是 W4 会话层的临时替代（卡上写着"暂由 w4/run_kh_c.py 承担"）。契约点与替代实现
之间必须有一个**名字稳定**的接缝：将来 `w4/` 目录整体下线，只换本模块的实现，
`build.py` 一行不用改。

与 `b/verify/run_kh.py` 的口径对齐（P-C §零 规则 1 允许复用的**只有**这两条）
--------------------------------------------------------------------------
1. **stdout 解析**：取**最后一行以 `{` 开头**的内容，不许 `json.loads(整体)`
   （`-q` 压不住 `[DEBUG]`，P0 §4.3 第 13 条）。实现直接委派给
   `run_kh_c.parse_stdout_json`，保证两个模块是同一份代码而不是同一段注释。
2. **CSV 读取**：一律 `encoding='utf-8-sig'`（P0 §4.3 第 14 条）。

**不含** b 的台账与锁：那会写 `b/_ledger/runs.csv` 与 `b/_ledger/kh.lock`，
而 C 写 `b/` 一次即整批作废（P-C §零 规则 1）。本模块的锁与台账一律在
`c/w4/_ledger/`，`ledger_root()` 把这个落点暴露出来供自检断言。

接口形状照 b 的来（`KhRun` / `parse_stdout_json` / `read_csv_safe` /
`acquire_lock` / `release_lock` / `run_kh(dry_run=)`），这样两边换着看不用重新学。
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path

from c.w4 import run_kh_c as CORE

# ---------------------------------------------------------------------------
# 常量：**全部从 CORE 取**，不在这里写第二份路径（写第二份 = 两套真源）
# ---------------------------------------------------------------------------

KH_EXE = CORE.KH_EXE
DATA_ROOT = CORE.DATA_ROOT
RESULTS_ROOT = CORE.RESULTS_ROOT
RUNS_COLS = CORE.RUNS_COLS

DEFAULT_TIMEOUT_S = 900

#: 异常类型直接复用 CORE 的类对象（不是新定义同名类）—— 否则
#: `except run_kh_c.KhLocked` 抓不住本模块抛的东西，锁就形同虚设。
KhError = CORE.KhError
KhLocked = CORE.KhLocked


# ---------------------------------------------------------------------------
# 一、落点（锁 / 台账）
# ---------------------------------------------------------------------------

def ledger_root() -> Path:
    """锁与台账的落点。**必须是 `c/w4/_ledger`**（动态读，便于自检重定向）。"""
    return CORE.LEDGER


def lock_status() -> dict | None:
    return CORE.lock_status()


def acquire_lock(label: str) -> None:
    """抢 kh 锁。**抢不到就抛，不等待、不强跑、不自动清锁**（59 号 §七）。"""
    CORE.acquire_lock(label)


def release_lock() -> None:
    CORE.release_lock()


# ---------------------------------------------------------------------------
# 二、两条口径（与 b 侧同源）
# ---------------------------------------------------------------------------

def parse_stdout_json(text: str) -> dict:
    """取最后一行以 `{` 开头的 JSON。找不到就抛，**不返回空 dict**。"""
    return CORE.parse_stdout_json(text)


def read_csv_safe(path: Path, *, drop_cols: tuple[str, ...] = ()) -> list[dict]:
    """读 kh 的 CSV：`utf-8-sig` 兜 BOM + 白名单式丢列。

    `drop_cols` 的存在理由与 b 侧一致：`daily_stats.csv` 的 `positions` 列是
    `np.float64(...)` 字面量（P0 §4.3 第 15 条 —— 整列不许读），而丢弃必须
    **由调用方逐个写明**，不做"猜哪列不安全"的启发式。
    """
    p = Path(path)
    if not p.exists():
        raise KhError(f"结果文件不存在：{p}")
    rows = CORE.read_csv_safe(p)             # utf-8-sig 在 CORE 里
    if drop_cols:
        rows = [{k: v for k, v in r.items() if k not in drop_cols} for r in rows]
    return rows


def metrics(result_dir: Path) -> dict:
    """年化 / MDD / 交易次数。口径在 CORE 里写死一份（不许调用方各算一套）。"""
    return CORE.metrics(Path(result_dir))


# ---------------------------------------------------------------------------
# 三、调 kh
# ---------------------------------------------------------------------------

@dataclass
class KhRun:
    """与 `b.verify.run_kh.KhRun` 字段对齐（多一个 metrics / stdout_tail）。"""
    run_id: str
    exit_code: int
    payload: dict = field(default_factory=dict)
    result_dir: Path | None = None
    elapsed_s: float = 0.0
    stdout_tail: str = ""
    metrics: dict | None = None
    metrics_error: str = ""

    def as_dict(self) -> dict:
        return {"run_id": self.run_id, "exit_code": self.exit_code,
                "payload": self.payload,
                "result_dir": str(self.result_dir) if self.result_dir else None,
                "elapsed_s": round(self.elapsed_s, 2),
                "metrics": self.metrics,
                "metrics_error": self.metrics_error}


def inspect_cfg(cfg_path: Path, *, kh_exe: Path | None = None,
                data_root: Path | None = None) -> dict:
    """不启动进程的前提校验。**任何一条不满足就抛**，不许"跑起来再说"。

    三条都不是形式主义：
      · `kh.exe` 不在位 → 现在抛，比 subprocess 抛异常少一次误判"策略有问题"
      · `strategy_file` 相对路径 → kh 的 cwd 不是配置目录，会去别处找策略
      · 缺 `start_time/end_time` → 结果目录名对不上，事后无从发现拿到了哪次结果
    """
    kh_exe = kh_exe or CORE.KH_EXE
    data_root = data_root or CORE.DATA_ROOT
    p = Path(cfg_path)
    if not kh_exe.exists():
        raise KhError(f"kh.exe 不在位：{kh_exe}")
    if not data_root.exists():
        raise KhError(f"kh 数据根目录不在位：{data_root}")
    if not p.exists():
        raise KhError(f"config 不存在：{p}")
    cfg = json.loads(p.read_text(encoding="utf-8"))
    raw = cfg.get("strategy_file") or ""
    if not str(raw).strip():
        raise KhError(f"{p} 里没有 strategy_file")
    strat = Path(str(raw))
    if not strat.is_absolute():
        raise KhError(f"strategy_file 必须是绝对路径（kh 的 cwd 不是配置目录）：{strat}")
    bt = cfg.get("backtest") or {}
    for k in ("start_time", "end_time"):
        if not bt.get(k):
            raise KhError(f"{p} 的 backtest 缺 {k}，无法确认跑的是哪一段")
    return cfg


def _under_override(kh_exe: Path | None, data_root: Path | None):
    """临时替换 CORE 的全局路径（仅当调用方显式给了）。用完必须还原。"""
    class _Ctx:
        def __enter__(self):
            self.old = (CORE.KH_EXE, CORE.DATA_ROOT)
            if kh_exe is not None:
                CORE.KH_EXE = Path(kh_exe)
            if data_root is not None:
                CORE.DATA_ROOT = Path(data_root)
            return self

        def __exit__(self, *exc):
            CORE.KH_EXE, CORE.DATA_ROOT = self.old
            return False
    return _Ctx()


def run_kh(cfg_path: Path, *, item_id: str = "", label: str = "",
           kh_exe: Path | None = None, data_root: Path | None = None,
           timeout_s: int = DEFAULT_TIMEOUT_S, dry_run: bool = False,
           expect_result: bool = True, with_metrics: bool = True) -> KhRun:
    """跑一次 kh 并读回结果。

    · **本函数不抢锁**（与 b 侧同约定，避免嵌套锁死）：调用方先 `acquire_lock()`。
    · `dry_run=True` 只做前提校验，不启动进程、**不写台账**（自检与 CI 用）。
    · `expect_result=False` 表示不期望有结果目录（只关心退出码）。
    """
    cfg = inspect_cfg(cfg_path, kh_exe=kh_exe, data_root=data_root)

    if dry_run:
        return KhRun(run_id=f"KHC-DRY-{Path(cfg_path).stem}", exit_code=0,
                     payload={"dry_run": True, "strategy_file": cfg["strategy_file"],
                              "backtest": cfg.get("backtest")})

    with _under_override(kh_exe, data_root):
        row = CORE.run(Path(cfg_path), label=label or item_id, timeout_s=timeout_s)

    rdir = Path(row["result_dir"]) if row.get("result_dir") else None
    if not expect_result:
        rdir = None
    run = KhRun(run_id=row["run_id"], exit_code=row["exit_code"],
                payload=row.get("payload") or {},
                result_dir=rdir, elapsed_s=float(row.get("elapsed_s") or 0.0),
                stdout_tail=row.get("tail") or "")
    if with_metrics and rdir is not None:
        try:
            run.metrics = metrics(rdir)
        except KhError as e:
            # 指标算不出来**不许**把 exit_code 记成失败：Q1 看的是退出码，
            # 指标缺失是 Q2–Q4 的事，混在一起会让人以为策略没跑通。
            run.metrics_error = str(e)
    return run


def run_package(pkg_dir: Path, *, label: str = "", timeout_s: int = DEFAULT_TIMEOUT_S,
                dry_run: bool = False, with_metrics: bool = True) -> KhRun:
    """拿包里的 `kh_plan.json` 起跑（成本/标的/周期全取包内声明，不用默认值凑）。"""
    pkg = Path(pkg_dir)
    if not (pkg / "kh_plan.json").exists():
        raise KhError(f"{pkg} 里没有 kh_plan.json —— 缺成本/标的/周期，不许用默认值凑"
                      f"（那正是成本口径差 12 个百分点的来源）")
    if not (pkg / "strategy.py").exists():
        raise KhError(f"{pkg} 里没有 strategy.py")
    if dry_run:
        inspect_cfg_ok = (CORE.KH_EXE.exists(), CORE.DATA_ROOT.exists())
        if not all(inspect_cfg_ok):
            raise KhError(f"kh 环境不在位：exe={CORE.KH_EXE.exists()} "
                          f"data={CORE.DATA_ROOT.exists()}")
        plan = json.loads((pkg / "kh_plan.json").read_text(encoding="utf-8"))
        return KhRun(run_id=f"KHC-DRY-{pkg.name}", exit_code=0,
                     payload={"dry_run": True, "stock_list": plan.get("stock_list"),
                              "kline_period": plan.get("kline_period"),
                              "backtest": plan.get("backtest")})

    row = CORE.run_package(pkg, label=label or pkg.name, timeout_s=timeout_s)
    rdir = Path(row["result_dir"]) if row.get("result_dir") else None
    run = KhRun(run_id=row["run_id"], exit_code=row["exit_code"],
                payload=row.get("payload") or {}, result_dir=rdir,
                elapsed_s=float(row.get("elapsed_s") or 0.0),
                stdout_tail=row.get("tail") or "")
    if with_metrics:
        run.metrics = row.get("metrics")
    return run


# ---------------------------------------------------------------------------
# 自检
# ---------------------------------------------------------------------------

def _selftest() -> list[tuple[str, bool, str]]:
    import csv
    import tempfile

    res: list[tuple[str, bool, str]] = []

    def check(name: str, cond: bool, detail: str = "") -> None:
        res.append((name, bool(cond), str(detail)))

    def raises(fn) -> str:
        try:
            fn()
            return ""
        except Exception as e:                       # noqa: BLE001
            # **不截断**：断言常要匹配消息中段（如 "kh_plan"），截断会把
            # 一条真失败伪装成"没抛"。
            return type(e).__name__ + ": " + str(e)

    tmp = Path(tempfile.mkdtemp())
    old = (CORE.LEDGER, CORE.LOCK_PATH, CORE.RUNS_CSV)
    # P0 §4.3 第 21 条：自检不许碰真实台账 —— 全部重定向到隔离根
    CORE.LEDGER, CORE.LOCK_PATH, CORE.RUNS_CSV = tmp, tmp / "kh.lock", tmp / "runs.csv"
    try:
        # ---- K1 stdout 解析：-q 压不住 DEBUG，只认最后一行 { ----
        noisy = ('[DEBUG] 加载策略\n[INFO] {"phase": "old"}\n'
                 'running...\n{"run_id": "R9", "trades": 3}\n[DEBUG] done\n')
        p = parse_stdout_json(noisy)
        check("K1 取最后一行以 { 开头的 JSON（前面的 { 行不同）",
              p == {"run_id": "R9", "trades": 3}, str(p))

        # ---- K2 口径与 b/verify/run_kh 同源：同一输入两边结果必须相同 ----
        try:
            from b.verify import run_kh as BKH
            same = BKH.parse_stdout_json(noisy) == parse_stdout_json(noisy)
            check("K2 与 b.verify.run_kh.parse_stdout_json 结果一致（口径同源）", same)
        except ImportError as e:                     # b 侧被删了也不该让 C 的自检挂
            check("K2 与 b.verify.run_kh.parse_stdout_json 结果一致（口径同源）", False,
                  f"无法导入 b 侧：{e}")

        # ---- K3 找不到 JSON 必须抛（不许返回空 dict） ----
        e = raises(lambda: parse_stdout_json("[DEBUG] 什么也没有\n"))
        check("K3 无 JSON 行必须抛 KhError（不返回空 dict）", e.startswith("KhError"), e)

        # ---- K4 CSV：带 BOM 也能认出列名（utf-8-sig） ----
        bom = tmp / "daily.csv"
        bom.write_bytes("date,equity\n20240102,250000\n20240103,1010000\n".encode("utf-8-sig"))
        rows = read_csv_safe(bom)
        check("K4 带 BOM 的 CSV 列名不被污染（utf-8-sig）",
              list(rows[0]) == ["date", "equity"], str(list(rows[0])))

        # ---- K5 drop_cols 白名单式丢列（positions 列不许读） ----
        pos = tmp / "daily_stats.csv"
        with pos.open("w", encoding="utf-8-sig", newline="") as f:
            w = csv.writer(f)
            w.writerow(["date", "equity", "positions"])
            w.writerow(["20240102", "250000", "np.float64(1.0)"])
        r2 = read_csv_safe(pos, drop_cols=("positions",))
        check("K5 positions 列被显式丢弃", "positions" not in r2[0] and "equity" in r2[0],
              str(list(r2[0])))

        # ---- K6 锁/台账落点在 c/w4/_ledger（写 b/ 即整批作废） ----
        real_ledger = old[0]                       # 重定向前的真实落点
        try:
            from b.verify import run_kh as _B
            b_ledger = Path(_B.__file__).resolve().parents[1] / "_ledger"
        except ImportError:
            b_ledger = None
        check("K6 台账落点 = c/w4/_ledger，不是 b/_ledger",
              real_ledger.name == "_ledger" and real_ledger.parent.name == "w4"
              and real_ledger.parent.parent.name == "c"
              and real_ledger != b_ledger, str(real_ledger))

        # ---- K7 锁被占必须抛 KhLocked（不等待、不清锁） ----
        acquire_lock("k7-1")
        check("K7a 首次抢锁成功", CORE.LOCK_PATH.exists())
        e = raises(lambda: acquire_lock("k7-2"))
        check("K7b 锁被占抛 KhLocked（不等待）", e.startswith("KhLocked"), e)
        release_lock()
        check("K7c 释放后锁文件消失", not CORE.LOCK_PATH.exists())

        # ---- K8 dry_run 不启动进程、不写台账 ----
        cfgd = tmp / "dry"
        cfgd.mkdir()
        strat = tmp / "strategy.py"
        strat.write_text("# fake\n", encoding="utf-8")
        khcfg = cfgd / "run.kh"
        khcfg.write_text(json.dumps({"strategy_file": str(strat),
                                     "backtest": {"start_time": "20200101",
                                                  "end_time": "20241231"}}), encoding="utf-8")
        n_before = len(read_csv_safe(CORE.RUNS_CSV)) if CORE.RUNS_CSV.exists() else 0
        run = run_kh(khcfg, dry_run=True)
        n_after = len(read_csv_safe(CORE.RUNS_CSV)) if CORE.RUNS_CSV.exists() else 0
        check("K8 dry_run 返回 exit 0 且不写台账",
              run.exit_code == 0 and run.payload.get("dry_run") is True and n_before == n_after,
              f"{run.exit_code}/{n_before}->{n_after}")

        # ---- K9 前提校验：相对路径 strategy_file 必须抛（与 b 侧同判据） ----
        rel = cfgd / "rel.kh"
        rel.write_text(json.dumps({"strategy_file": "rel.py",
                                   "backtest": {"start_time": "20240101",
                                                "end_time": "20241231"}}), encoding="utf-8")
        e = raises(lambda: run_kh(rel, dry_run=True))
        check("K9 相对路径 strategy_file 被拒", e.startswith("KhError") and "绝对路径" in e, e)

        # 缺 end_time：结果目录名对不上 → 必须拒
        nobt = cfgd / "nobt.kh"
        nobt.write_text(json.dumps({"strategy_file": str(strat),
                                    "backtest": {"start_time": "20240101"}}), encoding="utf-8")
        check("K9b 缺 end_time 被拒（否则事后找不到结果目录）",
              raises(lambda: run_kh(nobt, dry_run=True)).startswith("KhError"))

        # 缺 strategy_file：报"没有"而不是报"必须是绝对路径"（错因要说对）
        nost = cfgd / "nost.kh"
        nost.write_text(json.dumps({"backtest": {"start_time": "20240101",
                                                 "end_time": "20241231"}}), encoding="utf-8")
        e = raises(lambda: run_kh(nost, dry_run=True))
        check("K9c 缺 strategy_file 报「没有」而不是「不是绝对路径」",
              "没有 strategy_file" in e, e)

        # ---- K10 真实输入：真实包的 run.kh 能被解析 ----
        real_kh = (Path(__file__).resolve().parents[1] / "packages" /
                   "P20261117-C-0003" / "run.kh")
        if real_kh.exists():
            got = inspect_cfg(real_kh)
            check("K10 真实 run.kh 解析通过（绝对 strategy_file + 区间）",
                  Path(got["strategy_file"]).is_absolute()
                  and got["backtest"]["start_time"] == "20200101",
                  got["backtest"]["start_time"])
        else:
            check("K10 真实 run.kh 解析通过（绝对 strategy_file + 区间）", False,
                  f"真实输入不在位：{real_kh}")

        # ---- K11 缺 kh_plan.json 的包不许跑（不许用默认成本凑） ----
        pkg_noplan = (Path(__file__).resolve().parents[1] / "packages" /
                      "P20261117-C-0001")
        if pkg_noplan.exists():
            e = raises(lambda: run_package(pkg_noplan, dry_run=True))
            check("K11 缺 kh_plan.json 的包被拒（真实包 P20261117-C-0001）",
                  e.startswith("KhError") and "kh_plan" in e, e)
        else:
            check("K11 缺 kh_plan.json 的包被拒（真实包 P20261117-C-0001）", False,
                  "真实包不在位")

        # ---- K12 返回值字段与 b 侧 KhRun 对齐 ----
        keys = set(run.as_dict())
        need = {"run_id", "exit_code", "payload", "result_dir", "elapsed_s"}
        check("K12 KhRun 字段与 b 侧对齐（run_id/exit_code/payload/result_dir/elapsed_s）",
              need <= keys, str(sorted(need - keys)))
    finally:
        CORE.LEDGER, CORE.LOCK_PATH, CORE.RUNS_CSV = old
        import shutil
        shutil.rmtree(tmp, ignore_errors=True)

    return res


def _main() -> int:
    import argparse
    ap = argparse.ArgumentParser(prog="python -m c.verify.run_kh",
                                description="C 侧 kh 调用入口（薄封装 c/w4/run_kh_c）")
    ap.add_argument("--cfg", help=".kh 配置路径")
    ap.add_argument("--pkg", help="包目录（用包内 kh_plan.json 起跑）")
    ap.add_argument("--dry-run", action="store_true", help="只校验环境，不启动 kh")
    ap.add_argument("--timeout-s", type=int, default=DEFAULT_TIMEOUT_S)
    ap.add_argument("--selftest", action="store_true")
    a = ap.parse_args()

    if a.selftest:
        rows = _selftest()
        for name, ok, det in rows:
            print(f"{'PASS' if ok else 'FAIL'} {name}" + (f"  | {det}" if not ok else ""))
        n = sum(1 for _, ok, _ in rows if ok)
        print(f"\n{n}/{len(rows)} PASS")
        return 0 if n == len(rows) else 1

    if not (a.cfg or a.pkg):
        ap.print_help()
        return 2
    label = f"cli-{Path(a.pkg or a.cfg).name}"
    try:
        acquire_lock(label)
        try:
            if a.pkg:
                run = run_package(Path(a.pkg), label=label,
                                  timeout_s=a.timeout_s, dry_run=a.dry_run)
            else:
                run = run_kh(Path(a.cfg), label=label,
                             timeout_s=a.timeout_s, dry_run=a.dry_run)
        finally:
            release_lock()
    except KhLocked as e:
        print(f"!! {e}")
        return 4                                   # 与 b 侧 X4 同义：锁被占，不等待
    except KhError as e:
        print(f"!! {e}")
        return 1
    print(json.dumps(run.as_dict(), ensure_ascii=False, indent=2))
    return 0 if run.exit_code == 0 else 1


if __name__ == "__main__":
    raise SystemExit(_main())
