# coding: utf-8
"""W3 产线端到端自测（不依赖真实 kh）。

做法：把 `RK.run_kh` 换成一个"照公式输出成交"的假实现，其余全部走真代码路径：
ingest → S2 → apply-map → S3 → emit(S4) → S5 → compare(S6) → package(S7) → check_pkg。

为什么值得单独写：真 kh 跑一次要几十秒且依赖本机行情库，不适合每次改代码都跑；
但"生成 → 回测 → 对拍 → 组包 → 校验"这条链的接缝（字段名、列名、路径）恰恰是
最容易错的地方，必须能被反复验证。
"""
from __future__ import annotations

import csv
import contextlib
import io
import json
import re
import shutil
import sys
import tempfile
from pathlib import Path

import numpy as np
import pandas as pd

from b import batch as B
from b.parser import funcs as F
from b.parser import tokenize as T
from b.verify import run_kh as RK

FORMULA = (
    "RSV:=(CLOSE-LLV(LOW,9))/(HHV(HIGH,9)-LLV(LOW,9))*100;\n"
    "K:SMA(RSV,3,1);\n"
    "D:SMA(K,3,1);\n"
    "STRICT:=CROSS(K,D) AND D<20;\n"   # 苛刻条件：触发天数 <30，必须被判 FAIL
    "BC:=CROSS(K,D);\n"
    "SC:=CROSS(D,K);\n"
    "BSIG:FILTER(BC,1);\n"
    "SSIG:FILTER(SC,1);\n"
    "STICKLINE(BSIG,L,L*0.99,3,0),COLORRED;\n"
)


def _isolate() -> Path:
    """把本次自测的 work/_ledger/packages 全部搬到临时目录（2026-11-17 修复）。

    原实现 `_clean()` 直接 `shutil.rmtree(B.WORK / B.LEDGER / B_ROOT/packages)`，
    删的是**真实产线账本**。后果：61 号 §1 规定"开工必须先跑 _selftest_all"，
    而这条命令本身会把入库记录、人工闸表、已出的包一起清空 —— 先跑自检就等于先毁账本。
    实测踩了两次（账本目录整个消失、status 显示「条目 0」）。

    现在把所有路径重定向到 tempfile 建的隔离根，真实账本一个字节都不碰。
    """
    iso = Path(tempfile.mkdtemp(prefix="w3_e2e_")).resolve()
    real = B.B_ROOT.resolve()
    if iso == real:                                  # 双保险，绝不允许指向真实根
        raise RuntimeError("隔离目录解析成了真实 B_ROOT，拒绝继续")
    B.B_ROOT = iso
    B.WORK = iso / "work"
    B.LEDGER = iso / "_ledger"
    B.INBOX_CSV = B.LEDGER / "INBOX.csv"
    B.AWAIT_CSV = B.LEDGER / "AWAITING_MAP.csv"
    # runs.csv 与 kh 锁在 run_kh 里另有一套模块级路径，不跟着 batch 走，必须一起改
    RK.LEDGER = B.LEDGER
    RK.LOCK_PATH = B.LEDGER / "kh.lock"
    RK.RUNS_CSV = B.LEDGER / "runs.csv"
    return iso


def _clean() -> None:
    """只允许清隔离根。真实 B_ROOT 下任一目录出现即抛错。"""
    real = Path(__file__).resolve().parent
    for d in (B.WORK, B.B_ROOT / "packages", B.LEDGER):
        if d.resolve() == real or real in d.resolve().parents:
            raise RuntimeError(f"拒绝清理真实产线目录：{d}")
    for d in (B.WORK, B.B_ROOT / "packages", B.LEDGER):
        if d.exists():
            shutil.rmtree(d)


def _make_bars(n: int = 260) -> tuple[list[str], dict]:
    """造**训练段内**的基准 K 线，两个文件都写（HR-01 / HR-09 A_STRICT）。

    为什么必须写 bars_train.csv（R24-01，2026-11-26）
    ------------------------------------------------
    2026-11-25 HR-09 裁定之后，`b.batch._load_bars` 只读 `bars_train.csv`，
    缺失即抛 BarsConfigError 停机（禁止静默退回含测试段的 bars.csv）。
    本函数原来只造 bars.csv，于是整组 W3 端到端在**第 123 行就抛异常**，
    `_selftest_all` 把它记成 `ERROR 0/0` —— 一条用例都没跑，却顶着一个组名。
    修法不是让自检放过它，而是把夹具补齐：日期一律收在切分点（2023-12-29）以内，
    两个文件内容一致（隔离目录里没有历史泄漏行，因此不会被过滤掉）。
    """
    t = np.arange(n)
    rng = np.random.default_rng(11)
    close = 30 + 3 * np.sin(t / 1.2) + np.cumsum(rng.normal(0, 0.04, n))
    high, low = close + 0.4, close - 0.4
    op = close + 0.05
    vol = np.full(n, 1e6)
    # 终点固定在切分点 2023-12-29 以内：夹具不许造测试段样本（否则 _load_bars 会丢行并告警，
    # 断言数随数据日期漂移）。
    dates = pd.bdate_range(end="2023-12-29", periods=n).strftime("%Y%m%d").tolist()
    B.LEDGER.mkdir(parents=True, exist_ok=True)
    for name in ("bars.csv", "bars_train.csv"):
        with (B.LEDGER / name).open("w", encoding="utf-8-sig", newline="") as f:
            w = csv.writer(f)
            w.writerow(["date", "open", "high", "low", "close", "volume"])
            for i in range(n):
                w.writerow([dates[i], op[i], high[i], low[i], close[i], vol[i]])
    env, ds = B._load_bars()
    return ds, env


def main() -> int:
    fails: list[str] = []
    iso = _isolate()          # 必须在任何读写之前：真实账本全程零接触

    def check(name: str, cond: bool, detail: str = "") -> None:
        print(f"{'PASS' if cond else 'FAIL'} {name}" + (f"  [{detail}]" if detail else ""))
        if not cond:
            fails.append(name)

    _clean()

    # ---- 1. 入库 ----
    tin = Path(tempfile.mkdtemp())
    (tin / "KDJ策略.txt").write_text(FORMULA, encoding="utf-8")
    rc = B.main(["ingest", "--from", str(tin)])
    items = B.all_items()
    check("1 入库建 S0", rc == 0 and len(items) == 1 and items[0].state == "S0",
          f"rc={rc} n={len(items)}")

    # ---- 2. 幂等 ----
    B.main(["ingest", "--from", str(tin)])
    check("2 同内容重复入库不新增", len(B.all_items()) == 1)

    # ---- 3. S0 → S2 ----
    dates, env = _make_bars()
    check("3a 夹具同时给出 bars_train.csv（HR-09 A_STRICT，不许只有 bars.csv）",
          (B.LEDGER / "bars_train.csv").is_file() and len(dates) >= 250,
          f"bars_train={(B.LEDGER / 'bars_train.csv').is_file()} n={len(dates)}")
    # A1 之后 apply-map 需要一次性口令，而口令**只出现在终端输出里**（不落盘）。
    # 这里刻意从 stdout 里抓，模拟"人看了一眼屏幕"；不给测试留任何内部后门。
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        rc = B.main(["run", "--to", "S2"])
    _out = buf.getvalue()
    _m = re.search(r"GATE TOKEN:\s*([0-9A-F]{8})", _out)
    gate = _m.group(1) if _m else ""
    it = B.all_items()[0]
    check("3 跑到 S2（画图行被剥掉）", rc == 0 and it.state == "S2", f"rc={rc} state={it.state}")
    _gate_rec = (B.LEDGER / "gate_challenge.json").read_text(encoding="utf-8")
    check("3b 发放一次性 GATE TOKEN，且磁盘上只存哈希不存明文",
          bool(gate) and gate not in _gate_rec, f"gate={gate}")

    # ---- 4. 人工闸 ----
    rows = list(csv.DictReader(B.AWAIT_CSV.open(encoding="utf-8-sig")))
    check("4 AWAITING_MAP 候选行数正确（STRICT 被 step7 按契约删）", len(rows) == 4,
          str([r["candidate_var"] for r in rows]))
    doc = json.loads((it.dir / "02_candidates.json").read_text(encoding="utf-8"))
    check("4d 被 step7 删掉的变量必须显式列出（不许静默消失）",
          doc["dropped_unreferenced"] == ["STRICT"], str(doc.get("dropped_unreferenced")))
    check("4b decision 列全空（不许 AI 代填）", all(r["decision"] == "" for r in rows))
    check("4c triggers_250d 有真数（有 bars.csv 时不许 NA）",
          all(r["triggers_250d"] != "NA" for r in rows),
          str([r["triggers_250d"] for r in rows]))

    # 4e/4f：没有口令的人不许推进（A1 的核心断言）
    rc_notok = B.main(["apply-map", "--file", str(B.AWAIT_CSV)])
    check("4e 无口令 apply-map 被拒（退出码 3）", rc_notok == 3, f"rc={rc_notok}")
    check("4f 被拒后状态仍 S2，没被偷偷推进", B.all_items()[0].state == "S2",
          B.all_items()[0].state)

    # 只勾 BUY 必须卡住
    for r in rows:
        r["decision"] = "BUY" if r["candidate_var"] == "BSIG" else ""
    with B.AWAIT_CSV.open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        w.writeheader()
        [w.writerow(r) for r in rows]
    B.main(["apply-map", "--file", str(B.AWAIT_CSV), "--token", gate])
    check("5 只有 BUY 没有 SELL → 不进 S3", B.all_items()[0].state == "S2",
          B.all_items()[0].state)

    # 正式勾选
    for r in rows:
        r["decision"] = {"BSIG": "BUY", "SSIG": "SELL"}.get(r["candidate_var"], "SKIP")
    with B.AWAIT_CSV.open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        w.writeheader()
        [w.writerow(r) for r in rows]
    rc = B.main(["apply-map", "--file", str(B.AWAIT_CSV), "--token", gate])
    it = B.all_items()[0]
    check("6 一买一卖 → S3", rc == 0 and it.state == "S3", f"{it.state}")
    check("6b 进 S3 后口令被作废（一次性，防重放）",
          not (B.LEDGER / "gate_challenge.json").exists())
    sm_doc = json.loads((it.dir / "03_signal_map.json").read_text(encoding="utf-8"))
    check("6c signal_map 带可核对的确认证据（channel + token 指纹）",
          sm_doc.get("confirmation", {}).get("channel") == "gate-token"
          and len(str(sm_doc.get("confirmation", {}).get("token_fingerprint", ""))) >= 8,
          str(sm_doc.get("confirmation"))[:120])

    # ---- 7. 假 kh：照公式原样产出成交 ----
    prog = T.parse(json.loads((it.dir / "01_strip.json").read_text(encoding="utf-8"))["clean_text"])
    vals = F.evaluate(prog, env)
    bs = (vals["BSIG"].fillna(0) != 0).to_numpy()
    ss = (vals["SSIG"].fillna(0) != 0).to_numpy()
    n_buy, n_sell = int(bs.sum()), int(ss.sum())
    check("7 合成数据能产出足够信号（≥30 买）", n_buy >= 30, f"buy={n_buy} sell={n_sell}")

    kroot = Path(tempfile.mkdtemp())
    rid = "strategy_deadbeef_20230101_20231231_20240101000000"
    rdir = kroot / rid
    rdir.mkdir(parents=True)
    with (rdir / "trades.csv").open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f)
        w.writerow(["date", "stock_code", "side", "volume"])
        pos = 0
        for i in range(len(dates)):
            if bs[i] and pos == 0:
                w.writerow([dates[i], "510300.SH", "buy", 1000])
                pos = 1
            elif ss[i] and pos == 1:
                w.writerow([dates[i], "510300.SH", "sell", 1000])
                pos = 0

    real_run_kh = RK.run_kh

    def fake_run_kh(cfg_path, **kw):
        return RK.KhRun(run_id="KH-FAKE", exit_code=0, payload={"fake": True},
                        result_dir=rdir, elapsed_s=0.1)

    RK.run_kh = fake_run_kh
    try:
        rc, stats = B.cmd_run_s3_s7(dry_run=False, kh_root=kroot)
    finally:
        RK.run_kh = real_run_kh

    it = B.all_items()[0]
    check("8 跑完到 S7", rc == 0 and it.state == "S7", f"rc={rc} state={it.state} stats={stats}")

    cmp_ = json.loads((it.dir / "06_compare.json").read_text(encoding="utf-8"))
    # 买入侧必然 1.0；卖出侧会少一次（首次卖出发生时无持仓，假 kh 不记这笔），
    # 这属于真实的对拍惩罚，不是 bug，所以断言用 ≥0.99。
    check("9 买入侧一致率 = 1.0", abs(cmp_["by_direction"]["buy"]["consistency"] - 1.0) < 1e-12,
          str(cmp_["by_direction"]["buy"]["consistency"]))
    check("9a 卖出侧 ≥0.99 且无假阳性",
          cmp_["by_direction"]["sell"]["consistency"] >= 0.99
          and cmp_["by_direction"]["sell"]["false_pos"] <= 1e-12,
          str(cmp_["by_direction"]["sell"]))
    check("9b 买卖两侧都报了", cmp_["by_direction"]["sell"] is not None,
          str(cmp_["by_direction"]))
    check("9c 判定方向在报告里（不许含糊）", cmp_["direction"] in ("buy", "sell"),
          cmp_["direction"])

    # ---- 10. 组包与校验 ----
    pkg_dir = Path(it.load()["package_dir"])
    check("10 包目录按契约命名 P<date>-B-NNNN",
          pkg_dir.name.startswith("P") and "-B-" in pkg_dir.name, pkg_dir.name)
    check("10b 包内带 src.txt（C9 依赖）", (pkg_dir / "src.txt").exists())
    check("10c 包内带 06_signals.csv（C5 依赖）", (pkg_dir / "06_signals.csv").exists())
    check("10d 包内带 06_diff_report.md（C6 依赖）", (pkg_dir / "06_diff_report.md").exists())

    ck = B._run_check_pkg(pkg_dir, kh_root=kroot)
    check("11 check_pkg 全过", ck["verdict"] == "PASS",
          f"verdict={ck['verdict']} fail={ck['failed']} skip={ck['skipped']}")
    for r in ck["detail"]:
        if r["ok"] is not True:
            print(f"     {r['id']} ok={r['ok']} {str(r['detail'])[:90]}")

    # ---- 12. 篡改检测：改一个信号日，C5 必须抓出来 ----
    sig = pkg_dir / "06_signals.csv"
    df = pd.read_csv(sig, encoding="utf-8-sig")
    # 必须挑一个"原公式与策略都记为触发"的日子再翻成 0，否则改了等于没改
    cand = df.index[(df["orig_signal"] == 1) & (df["strat_signal"] == 1)]
    check("12a 找得到可篡改的行（两边都为 1）", len(cand) > 0, str(len(cand)))
    df.loc[cand[0], "strat_signal"] = 0
    df.to_csv(sig, index=False, encoding="utf-8-sig")
    ck2 = B._run_check_pkg(pkg_dir, kh_root=kroot)
    check("12 篡改一个信号日 → C5 判 FAIL（独立复算生效）",
          ck2["verdict"] == "FAIL" and "C5" in ck2["failed"],
          f"verdict={ck2['verdict']} failed={ck2['failed']}")

    _clean()
    shutil.rmtree(tin, ignore_errors=True)
    shutil.rmtree(kroot, ignore_errors=True)
    shutil.rmtree(iso, ignore_errors=True)   # 收掉隔离根，恢复现场（真实账本从未被碰）

    print(f"\n{'全部通过' if not fails else '失败 ' + str(len(fails)) + ' 项：' + str(fails)}")
    return 0 if not fails else 1


if __name__ == "__main__":
    sys.exit(main())
