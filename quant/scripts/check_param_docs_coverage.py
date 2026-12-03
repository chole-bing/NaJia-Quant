# coding: utf-8
"""覆盖自检：d/config.yaml 里每个可调参数，是否都在 d/param_docs.json 有白话说明。

R15-12 / ruling_15 DR15-05=A 要求：**逐个比对**，任一缺失即 FAIL，不许只统计总数。

判据（2026-11-25 实测口径）
--------------------------------------------------------------------------
1. 参数清单来源 = `d/config.yaml` 的**参数节点**：任意一层里，值是个 dict 且含
   `default` 键的，就是一个可调参数，路径用点号拼（如 `chain.t_low`）。这正是
   参数台/血缘表用的同一套键（`state/params_lineage.json` 也是这套键）。
2. 说明来源 = `d/param_docs.json`，去掉 `_meta` 后的键集合。
3. 逐项判：`path in docs` 且 `docs[path].meaning` 非空 → 覆盖；否则缺失。
4. 任一缺失 → EXIT=1 并逐条打印路径；全绿 → EXIT=0。

用法
    python scripts/check_param_docs_coverage.py
    python scripts/check_param_docs_coverage.py --json out.json
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

QUANT = Path(__file__).resolve().parents[1]
CFG = QUANT / "d" / "config.yaml"
DOCS = QUANT / "d" / "param_docs.json"


def walk_params(node, prefix: str = "") -> list[str]:
    """收集所有含 `default` 的节点路径（= 可调参数）。"""
    out: list[str] = []
    if not isinstance(node, dict):
        return out
    if "default" in node:
        return [prefix] if prefix else out
    for k, v in node.items():
        if isinstance(v, dict):
            out += walk_params(v, f"{prefix}.{k}" if prefix else str(k))
    return out


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--json", default=None, help="把明细写到该路径")
    args = ap.parse_args()

    if not CFG.exists():
        print(f"FAIL：参数真源不存在 {CFG}", file=sys.stderr)
        return 2
    if not DOCS.exists():
        print(f"FAIL：说明文件不存在 {DOCS}（悬停会全部落到 missing 分支）", file=sys.stderr)
        return 2

    import yaml  # 项目 venv 已装

    cfg = yaml.safe_load(CFG.read_text(encoding="utf-8"))
    params = sorted(set(walk_params(cfg)))
    docs = json.loads(DOCS.read_text(encoding="utf-8"))
    docs.pop("_meta", None)

    missing, empty_meaning, covered = [], [], []
    for p in params:
        d = docs.get(p)
        if not isinstance(d, dict):
            missing.append(p)
        elif not (d.get("meaning") or "").strip():
            empty_meaning.append(p)
        else:
            covered.append(p)

    n_ok = len(covered)
    print(f"config 可调参数 {len(params)} 个；param_docs.json 收录 {len(docs)} 条")
    print(f"覆盖 {n_ok}/{len(params)}；缺失 {len(missing)}；meaning 为空 {len(empty_meaning)}")
    if missing:
        print("缺失清单（悬停会显示「此项暂无说明」）：")
        for p in missing:
            print(f"  - {p}")
    if empty_meaning:
        print("meaning 为空清单：")
        for p in empty_meaning:
            print(f"  - {p}")

    ok = not missing and not empty_meaning
    print("结论：" + ("PASS（逐个比对，无一缺失）" if ok else "FAIL（有参数没有任何说明）"))

    if args.json:
        Path(args.json).write_text(json.dumps({
            "config_params": len(params),
            "doc_entries": len(docs),
            "covered": covered,
            "missing": missing,
            "empty_meaning": empty_meaning,
            "verdict": "PASS" if ok else "FAIL",
        }, ensure_ascii=False, indent=2), encoding="utf-8")
        print(f"明细 → {args.json}")

    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
