# -*- coding: utf-8 -*-
"""R16-03 验收：四项成本参数进参数台 + 硬锁 + 成对断言（不是只测默认值）。

四条断言：
  A. 参数台接口（admin.adapt_params / _param_view）能列出 4 项，locked=true、editable=false
  B. 参数台写路径改不动：config_bridge.save_d_config 提交新值 → rejected、changes 为空、文件 sha 不变
  C. 成对断言：同一笔单，参数设 X 与设 Y 的产出不同（X≠Y），证明它真的接在钱的计算上
  D. d/config.yaml（权威源）与 e/config.yaml（执行侧）+ e.config 运行时值逐项同值，不一致处 = 0

跑法：.venv\\Scripts\\python.exe scripts/verify_cost_params.py   # rc=0 才算过
"""
from __future__ import annotations

import hashlib
import sys
from pathlib import Path

QUANT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(QUANT))
sys.path.insert(0, str(QUANT / "ui"))

import yaml  # noqa: E402

COST = ("COMMISSION_RATE", "SLIPPAGE_TICKS", "MIN_COMMISSION", "INIT_CAPITAL")


def _sha(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()[:16]


def main() -> int:
    bad = []
    cfg = yaml.safe_load((QUANT / "d" / "config.yaml").read_text(encoding="utf-8"))
    dcost = {k: cfg["cost"][k]["default"] for k in COST}

    # ---------- A 参数台列表 ----------
    from api import admin as adm  # noqa: E402
    params, _warns, err = adm._load_params()
    if err:
        bad.append(f"参数台读真源失败：{err}")
    views = {v["path"]: v for v in (adm._param_view(p) for p in params)}
    listed = []
    for k in COST:
        v = views.get(f"cost.{k}")
        if v is None:
            bad.append(f"参数台没有列出 cost.{k}")
            continue
        listed.append((f"cost.{k}", v["value"], v["locked"], v["editable"], v["tier"]))
        if not v["locked"]:
            bad.append(f"cost.{k} locked={v['locked']}（应为 True）")
        if v["editable"]:
            bad.append(f"cost.{k} editable=True（应为 False，界面改不动）")
    print("[A] 参数台列出的成本项：")
    for row in listed:
        print(f"    {row[0]:24s} value={row[1]!r:10s} locked={row[2]} editable={row[3]} tier={row[4]}")

    # ---------- B 写路径拒改 ----------
    from api import config_bridge as cb  # noqa: E402
    yml = QUANT / "d" / "config.yaml"
    before = _sha(yml)
    for k, newv in (("COMMISSION_RATE", 0.001), ("INIT_CAPITAL", 50000)):
        r = cb.save_d_config(payload={f"cost__{k}": newv})
        print(f"[B] 写 cost__{k}={newv} → ok={r.get('ok')} saved={r.get('saved')} "
              f"rejected={len(r.get('rejected') or [])} changes={len(r.get('changes') or [])}")
        if r.get("changes"):
            bad.append(f"cost__{k} 竟然产生了写入变更")
        if not (r.get("rejected")):
            bad.append(f"cost__{k} 未被拒绝（应返回 rejected 原因）")
    after = _sha(yml)
    print(f"[B] d/config.yaml sha {before} → {after}（必须相同）")
    if before != after:
        bad.append("锁定参数被写盘了（文件指纹变了）")

    # ---------- C 成对断言 ----------
    import tempfile

    from e.config import Cfg
    from e.ingest import paper

    tmp = Path(tempfile.mkdtemp(prefix="r16_03_"))
    csv = tmp / "orders_20260105.csv"
    csv.write_text("date,strategy_id,symbol,side,qty,next_open,decision\n"
                   "2026-01-05,S1,sh510300,buy,20000,1.000,place\n", encoding="utf-8")
    book = paper.PriceBook(use_tdx=False, use_parquet=False)
    book.book_for = lambda s: ({}, "none")
    orders = paper.load_orders(csv, "sim")

    def run(overrides: dict):
        st = {"cash": 1e9, "positions": {}, "last_prices": {}}
        # e/config.yaml 已把三个成本键显式写死（覆盖层优先于模块常量），
        # 所以成对断言必须在「无 yaml 覆盖层」的 Cfg 上做：Cfg(overrides={})
        # 回落到 e.config 模块常量，改常量即改生效值。
        import e.config as ec
        fresh = ec.Cfg(overrides={})
        old_cfg = paper.CFG
        paper.CFG = fresh
        old = {k: getattr(ec, k) for k in overrides}
        for k, v in overrides.items():
            setattr(ec, k, v)
        try:
            fl, sk, tr = paper.simulate(orders, "sim", book, state=st)
        finally:
            for k, v in old.items():
                setattr(ec, k, v)
            paper.CFG = old_cfg
        return fl[0] if fl else None

    pair = [
        ("COMMISSION_RATE", {"COMMISSION_RATE": 0.0}, {"COMMISSION_RATE": 0.005}, "fee"),
        ("SLIPPAGE_TICKS", {"SLIPPAGE_TICKS": 0}, {"SLIPPAGE_TICKS": 3}, "price"),
        ("MIN_COMMISSION", {"MIN_COMMISSION": 0.0}, {"MIN_COMMISSION": 20.0}, "fee"),
    ]
    for name, a, b, field in pair:
        fa, fb = run(a), run(b)
        if fa is None or fb is None:
            bad.append(f"{name} 成对断言跑不出成交")
            continue
        x, y = fa[field], fb[field]
        print(f"[C] {name:18s} 设 {list(a.values())[0]!s:8s} → {field}={x:<10.4f} | "
              f"设 {list(b.values())[0]!s:8s} → {field}={y:<10.4f} | X≠Y: {abs(x - y) > 1e-9}")
        if abs(x - y) < 1e-9:
            bad.append(f"{name} 改值后 {field} 不变 → 参数没接进计算")

    # INIT_CAPITAL：进参数台 + 硬锁（B 已验），但执行侧无计算点 → 如实标 not_wired
    print("[C] INIT_CAPITAL       仅进参数台（locked）；e 侧无计算点（记账本金走 "
          "accept/params.yaml::chain.total_asset），本脚本不断言其数值生效")
    if abs(float(dcost["INIT_CAPITAL"]) - float(cfg["chain"]["total_asset"]["default"])) > 1e-9:
        bad.append("cost.INIT_CAPITAL 与 chain.total_asset 不同值（两个本金）")

    # ---------- D 双源一致 ----------
    import e.config as ec  # noqa: E402
    mism = []
    for k in COST:
        if abs(float(getattr(ec, k)) - float(dcost[k])) > 1e-12:
            mism.append(f"e.config.{k}={getattr(ec, k)} vs d cost.{k}={dcost[k]}")
    ey = QUANT / "e" / "config.yaml"
    eyaml = yaml.safe_load(ey.read_text(encoding="utf-8")) or {}
    for k in COST:
        if k in eyaml and abs(float(eyaml[k]) - float(dcost[k])) > 1e-12:
            mism.append(f"e/config.yaml {k}={eyaml[k]} vs d cost.{k}={dcost[k]}")
    print(f"[D] d/config.yaml ↔ e/config.yaml + e.config 运行时：不一致 {len(mism)} 处")
    for m in mism:
        print("    -", m)
    bad.extend(mism)

    if bad:
        print("[FAIL]", *bad, sep="\n  ")
        return 1
    print("[PASS] 四项成本参数：参数台可见 4/4、locked 4/4、写盘 0 次、成对断言 3/3 不同、双源不一致 0 处")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
