# -*- coding: utf-8 -*-
"""TU 调优前置体检（HR-44 的 TU 分支）。

为什么先体检而不是直接调参
--------------------------
v2.8.14 的教训写得很直白：12 个包如果 `config_sha256` 全同，那「12 条供给」其实是
1 份配置复制 12 份；在这种队列上做参数调优，调的是同一份配置的 12 个马甲，无论
A/B 出什么结果都没有统计意义。所以 TU 只允许在「包池真的有 N 份不同配置」时开跑，
否则标记 TU_BLOCKED，**不许出任何调优结论**。

本脚本只做体检，不做调优。四件事各自给实数：
  1. 包目录数 vs `config_sha256` 去重数（供给真实性）
  2. `strategy_type` 分布（同质化的另一半：配置不同但策略同一个）
  3. 注册表覆盖（包上的 strategy_type 必须在 c/strategy_registry 里登记）
  4. 源码里策略名字面量残留（硬编码回潮检测，注释行不计）

退出码
  0 = TU_READY（可以开调优）
  2 = TU_BLOCKED（供给或多样性不足，缺什么照实写）
  1 = 体检自身的判据被破坏（例如包目录一个都读不到）
"""
from __future__ import annotations

import argparse
import json
import os
import re
import sys
from collections import Counter
from datetime import datetime
from pathlib import Path

# 允许控制组指向临时目录（只为验红/验 BLOCKED，生产永远用真实根）
QUANT = Path(os.environ.get("NAJIA_QUANT_ROOT") or Path(__file__).resolve().parent.parent)
PKG_GLOB = "c/packages/P*/package.json"
HARDCODE_FILES = ("c/build.py", "c/kh_plan.py")
STRATEGY_NAMES = ("ma_cross", "breakout", "pool_rotation", "trend_structure",
                  "volume_price")


def _pkg_rows() -> list[dict]:
    rows = []
    for p in sorted(QUANT.glob(PKG_GLOB)):
        try:
            d = json.loads(p.read_text(encoding="utf-8-sig"))
        except (OSError, ValueError) as exc:  # noqa: BLE001
            rows.append({"path": str(p.relative_to(QUANT)), "error": str(exc)})
            continue
        rows.append({
            "path": str(p.relative_to(QUANT)),
            "package_id": d.get("package_id"),
            "strategy_type": d.get("strategy_type"),
            "config_sha256": d.get("config_sha256"),
        })
    return rows


def _registry_types() -> tuple[set[str], str]:
    """从 c/strategy_registry 的 LOGIC_CLASS 里取已登记策略名（唯一真源）。"""
    try:
        sys.path.insert(0, str(QUANT))
        from c import strategy_registry as SR  # noqa: PLC0415
        return set(SR.LOGIC_CLASS.keys()), "c/strategy_registry.LOGIC_CLASS"
    except Exception as exc:  # noqa: BLE001
        return set(), f"读不到 c/strategy_registry（{type(exc).__name__}: {exc}）"


def _literal_hits() -> dict[str, list[str]]:
    """源码里策略名字面量：只看代码 token，字符串以外的注释不算。"""
    hits: dict[str, list[str]] = {}
    for rel in HARDCODE_FILES:
        p = QUANT / rel
        if not p.is_file():
            hits[rel] = ["<文件不存在>"]
            continue
        found = []
        for i, line in enumerate(p.read_text(encoding="utf-8").splitlines(), 1):
            code = line.split("#", 1)[0]
            if any(re.search(r'"%s"' % re.escape(s), code) or
                   re.search(r"'%s'" % re.escape(s), code) for s in STRATEGY_NAMES):
                found.append(f"{rel}:{i}")
        hits[rel] = found
    return hits


def _usage_levels() -> dict:
    """HR-77 三分口径的结构化数字：已开发 / 用途分级 / 可交付生产。

    为什么不自己写剥参哈希：P03 探针是「已开发几套策略」的唯一判据实现，
    这里 import 它的 _logic_sha，口径漂移时只有一处要改（不许抄一份造成两套真源）。
    读不到探针模块就如实记 error，绝不回落到写死的旧数。
    """
    import importlib.util

    probe_path = QUANT / "scripts" / "probes" / "p03_strategy_diversity.py"
    if not probe_path.is_file():
        return {"error": f"探针模块不存在：{probe_path.relative_to(QUANT)}"}
    spec = importlib.util.spec_from_file_location("p03_probe_r59", probe_path)
    p03 = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(p03)

    logics: dict[str, str] = {}
    classes: dict[str, str] = {}
    for p in sorted(QUANT.glob(PKG_GLOB)):
        try:
            d = json.loads(p.read_text(encoding="utf-8-sig"))
        except (OSError, ValueError):
            continue
        pkg = p.parent
        classes[pkg.name] = str(d.get("logic_class") or "unspecified")
        sp = pkg / "strategy.py"
        logics[pkg.name] = p03._logic_sha(sp) if sp.is_file() else f"__missing__{pkg.name}"

    # 与 P03 同一套三分口径：同一逻辑只要有一个包没标 production 就不算可交付
    class_of_logic: dict[str, set] = {}
    for name, h in logics.items():
        class_of_logic.setdefault(h, set()).add(classes[name])
    prod = sum(1 for cs in class_of_logic.values() if cs == {"production"})
    scaffold = sum(1 for cs in class_of_logic.values()
                   if "test_scaffold" in cs and "production" not in cs)
    unreg = sum(1 for cs in class_of_logic.values()
                if "production" not in cs and "test_scaffold" not in cs)
    class_cnt: dict[str, int] = {}
    for c in classes.values():
        class_cnt[c] = class_cnt.get(c, 0) + 1
    return {
        "developed": len(set(logics.values())),
        "production": prod,
        "test_scaffold": scaffold,
        "unregistered": unreg,
        "logic_class_pkg_counts": class_cnt,
        "missing_strategy_py": sorted(n for n, h in logics.items() if h.startswith("__missing__")),
    }


def build() -> dict:
    rows = _pkg_rows()
    read_err = [r for r in rows if r.get("error")]
    shas = {r["config_sha256"] for r in rows if r.get("config_sha256")}
    stypes = Counter(r.get("strategy_type") for r in rows if r.get("package_id"))
    registered, reg_src = _registry_types()
    unregistered = sorted({s for s in stypes if s not in registered})
    hits = _literal_hits()
    hard_lines = sum(len(v) for v in hits.values() if v and v[0] != "<文件不存在>")
    usage = _usage_levels()

    reasons = []
    if read_err:
        reasons.append(f"{len(read_err)} 个 package.json 读不了")
    if len(shas) < 4:
        reasons.append(f"distinct_config_sha={len(shas)} < 4（供给是同份配置的复制件）")
    if len(stypes) < 2:
        reasons.append(f"distinct_strategy_type={len(stypes)} < 2（策略同质化）")
    if unregistered:
        reasons.append(f"未登记策略 {unregistered}（注册表 {reg_src}）")

    return {
        "generated_at": datetime.now().astimezone().isoformat(timespec="seconds"),
        "pkg_dirs": len(rows),
        "distinct_config_sha": len(shas),
        "distinct_strategy_type": len(stypes),
        "strategy_counts": dict(stypes),
        "registered_types": sorted(registered),
        "unregistered_types": unregistered,
        "registry_source": reg_src,
        "hardcoded_literals": hits,
        "hardcoded_lines": hard_lines,
        "usage_levels": usage,
        "verdict": "TU_BLOCKED" if reasons else "TU_READY",
        "blocked_reasons": reasons,
    }


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--round", type=int, default=None)
    ap.add_argument("--write", action="store_true")
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args()

    rep = build()
    if args.json:
        print(json.dumps(rep, ensure_ascii=False, indent=1))
    else:
        print(f"包目录 {rep['pkg_dirs']} / distinct_config_sha {rep['distinct_config_sha']} "
              f"/ distinct_strategy_type {rep['distinct_strategy_type']} "
              f"{rep['strategy_counts']}")
        print(f"注册表 {rep['registry_source']} 覆盖 {len(rep['registered_types'])} 类，"
              f"未登记 {rep['unregistered_types']}")
        print(f"源码策略名字面量 {rep['hardcoded_lines']} 行 "
              f"{ {k: len(v) for k, v in rep['hardcoded_literals'].items()} }")
        print("结论：" + rep["verdict"] + ("（" + "；".join(rep["blocked_reasons"]) + "）"
                                         if rep["blocked_reasons"] else ""))

    if args.write:
        nn = args.round if args.round is not None else "latest"
        out = QUANT / "state" / "loop" / f"tu_preflight_{nn}.json"
        out.write_text(json.dumps(rep, ensure_ascii=False, indent=1), encoding="utf-8")
        print(f"已写 {out.relative_to(QUANT)}")

    if rep["verdict"] == "TU_READY":
        return 0
    if rep["pkg_dirs"] == 0:
        return 1
    return 2


if __name__ == "__main__":
    sys.exit(main())
