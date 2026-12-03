# -*- coding: utf-8 -*-
"""HR-44 / PT run_trace 机械验收器。

校验每一项 state/run_trace/<run_id>.json：
  1. JSON 可解析、顶层结构齐全（schema/run_id/steps/effective_params/verdict/invalid/counterfactual）
  2. 每条 effective_param 四字段齐全：path / value / source / callsite
  3. source ∈ {yaml_default, override, hardcoded}
  4. callsite 指向真实存在的文件（相对 quant/ 解析）
  5. verdict 与 invalid 自洽；counterfactual 步骤必须带 assumption（元规则 37）

退出码：
  0 = 结构合格（默认不做业务红判定；--strict 下还要求无 red）
  1 = 有问题（结构问题 / --strict 下有 red run）
  2 = 缺数据（目录下没有 json，或 --run-id 指定文件不存在）

用法（cwd=quant）：
    .venv/Scripts/python.exe scripts/check_run_trace.py
    .venv/Scripts/python.exe scripts/check_run_trace.py --run-id PT-R34-001-normal
    .venv/Scripts/python.exe scripts/check_run_trace.py --run-id PT-R34-002-illegal --strict
    .venv/Scripts/python.exe scripts/check_run_trace.py --trace-dir E:/_NAJIA_TMP/trace_badfield
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

QUANT = Path(__file__).resolve().parents[1]
DEFAULT_DIR = QUANT / "state" / "run_trace"

REQUIRED_TOP = ("schema", "run_id", "steps", "effective_params",
                "verdict", "invalid", "counterfactual")
REQUIRED_EFF = ("path", "value", "source", "callsite")
REQUIRED_STEP = ("seq", "name", "callsite")
SOURCES = {"yaml_default", "override", "hardcoded"}
VERDICTS = {"green", "red"}


def _callsite_file(cs: object) -> Path | None:
    if not isinstance(cs, str) or ":" not in cs:
        return None
    file_part = cs.rsplit(":", 1)[0]
    if not file_part:
        return None
    p = Path(file_part)
    return p if p.is_absolute() else QUANT / p


def check_file(path: Path) -> dict:
    errors: list[str] = []
    verdict = None
    run_id = None
    try:
        doc = json.loads(path.read_text(encoding="utf-8"))
    except Exception as e:                            # noqa: BLE001
        return {"ok": False, "errors": [f"JSON 解析失败：{type(e).__name__}: {e}"],
                "verdict": None, "run_id": path.stem}

    if not isinstance(doc, dict):
        return {"ok": False, "errors": ["顶层不是 JSON 对象"],
                "verdict": None, "run_id": path.stem}

    run_id = doc.get("run_id")
    verdict = doc.get("verdict")

    for key in REQUIRED_TOP:
        if key not in doc:
            errors.append(f"缺顶层字段 {key}")

    schema = doc.get("schema")
    if not isinstance(schema, str) or not schema.startswith("njquant.run_trace/"):
        errors.append(f"schema 非法：{schema!r}（应为 njquant.run_trace/*）")
    if not isinstance(run_id, str) or not run_id:
        errors.append(f"run_id 非法：{run_id!r}")

    steps = doc.get("steps")
    if not isinstance(steps, list) or not steps:
        errors.append("steps 必须是非空数组")
        steps = []
    for i, st in enumerate(steps):
        if not isinstance(st, dict):
            errors.append(f"steps[{i}] 不是对象")
            continue
        for key in REQUIRED_STEP:
            if key not in st:
                errors.append(f"steps[{i}] 缺字段 {key}")
        fp = _callsite_file(st.get("callsite"))
        if fp is None or not fp.is_file():
            errors.append(f"steps[{i}].callsite 指向不存在的文件：{st.get('callsite')!r}")
        if st.get("counterfactual") and not st.get("assumption"):
            errors.append(f"steps[{i}] counterfactual=true 但缺 assumption（元规则 37）")

    effs = doc.get("effective_params")
    if not isinstance(effs, list) or not effs:
        errors.append("effective_params 必须是非空数组")
        effs = []
    for i, eff in enumerate(effs):
        if not isinstance(eff, dict):
            errors.append(f"effective_params[{i}] 不是对象")
            continue
        for key in REQUIRED_EFF:
            if key not in eff:
                errors.append(f"effective_params[{i}] 缺字段 {key}")
        src = eff.get("source")
        if src not in SOURCES:
            errors.append(f"effective_params[{i}].source 非法：{src!r}（合法={sorted(SOURCES)}）")
        fp = _callsite_file(eff.get("callsite"))
        if fp is None or not fp.is_file():
            errors.append(
                f"effective_params[{i}].callsite 指向不存在的文件：{eff.get('callsite')!r}")

    if verdict not in VERDICTS:
        errors.append(f"verdict 非法：{verdict!r}（合法={sorted(VERDICTS)}）")
    invalid = doc.get("invalid")
    if not isinstance(invalid, bool):
        errors.append(f"invalid 必须是布尔：{invalid!r}")
    elif verdict in VERDICTS:
        if invalid and verdict != "red":
            errors.append(f"invalid=true 但 verdict={verdict!r}（不自洽）")
        if not invalid and verdict != "green":
            errors.append(f"invalid=false 但 verdict={verdict!r}（不自洽）")

    return {"ok": not errors, "errors": errors, "verdict": verdict,
            "run_id": run_id or path.stem,
            "n_steps": len(steps), "n_eff": len(effs)}


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="PT run_trace 机械验收")
    ap.add_argument("--trace-dir", default=str(DEFAULT_DIR))
    ap.add_argument("--run-id", default=None, help="只校验指定 run_id")
    ap.add_argument("--strict", action="store_true",
                    help="额外要求无 red run（有 red 即 exit 1）")
    a = ap.parse_args(argv)

    d = Path(a.trace_dir)
    if not d.is_absolute():
        d = Path.cwd() / d
    if not d.is_dir():
        print(f"[DATA] 目录不存在：{d}")
        return 2

    if a.run_id:
        files = [d / f"{a.run_id}.json"]
        files = [f for f in files if f.is_file()]
    else:
        files = sorted(d.glob("*.json"))
    if not files:
        print(f"[DATA] 没有可校验的 run_trace（目录 {d}），缺数据")
        return 2

    bad = 0
    for f in files:
        r = check_file(f)
        mark = "PASS" if r["ok"] else "FAIL"
        extra = ""
        if r["ok"]:
            extra = f" verdict={r['verdict']} steps={r['n_steps']} eff={r['n_eff']}"
        print(f"{mark:>4} {f.name}{extra}")
        for e in r["errors"]:
            print(f"       - {e}")
        if not r["ok"]:
            bad += 1
        elif a.strict and r["verdict"] == "red":
            print(f"       - [STRICT] verdict=red → 判红")
            bad += 1

    print(f"\n共 {len(files)} 个 trace，问题 {bad} 个"
          + ("（--strict：red 计为问题）" if a.strict else ""))
    return 1 if bad else 0


if __name__ == "__main__":
    raise SystemExit(main())
