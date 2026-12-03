# -*- coding: utf-8 -*-
"""HR-11 · 产物里 PBO 只许有一层：逐轮值。

PBO（Probability of Backtest Overfitting，回测过拟合概率）回答一件事：
**「在这么多候选里挑出最漂亮的那个，它其实靠运气赢的概率有多大」**。
它是「每轮候选集」的属性——一个 run 跑 6 轮就有 6 个 PBO。
过去 gate_report.json 顶层还存了一个 `pbo`，等于把 6 轮压成一个数，看板会把它
当成「整条策略的过拟合概率」；而当它与各轮 G6 值不同时，没人知道该信哪个。

规则（缺一即红）：
  1. 顶层出现 `pbo` 且与各轮值**相同** → WARN（多余的一层，应删）
  2. 顶层出现 `pbo` 且与某轮**不同** → FAIL（两层并存且不同 = 报错）
  3. 同一 round_no 内部 G6 值不一致 → FAIL（同一轮的候选集只该有一个 PBO）

用法：
  python scripts/audit/check_pbo_single_layer.py                       # 查 runs/*/gate_report.json
  python scripts/audit/check_pbo_single_layer.py --report <path>
  python scripts/audit/check_pbo_single_layer.py --self-test           # 断言自己能红
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

Q = Path(__file__).resolve().parents[2]
EPS = 1e-9


def per_round(report: dict) -> tuple[dict[int, float], list[str]]:
    """{round_no: G6 value}；返回 (值, 错误列表)。同一轮内不一致 → 记错误。"""
    buckets: dict[int, set[float]] = {}
    for it in report.get("items", []):
        g6 = (it.get("gates") or {}).get("G6") or {}
        v = g6.get("value")
        if v is None:
            continue
        buckets.setdefault(int(it.get("round_no", -1)), set()).add(round(float(v), 9))
    out, errs = {}, []
    for rn, vs in buckets.items():
        if len(vs) > 1:
            errs.append(f"round {rn} 内 G6 有 {len(vs)} 个不同值：{sorted(vs)}")
        out[rn] = sorted(vs)[0]
    return out, errs


def check(report: dict) -> tuple[str, str]:
    """返回 (PASS/WARN/FAIL, 说明)。"""
    vals, errs = per_round(report)
    if errs:
        return "FAIL", "；".join(errs)
    top = report.get("pbo", "ABSENT")
    if top == "ABSENT":
        return "PASS", f"只有逐轮值：{len(vals)} 轮 {sorted(vals.items())}"
    diffs = {rn: v for rn, v in vals.items()
             if abs(float(top) - v) > EPS}
    if diffs:
        return "FAIL", (f"两层并存且不同：顶层 pbo={top}，但 "
                        + "；".join(f"round {k} G6={v}" for k, v in diffs.items()))
    return "WARN", f"顶层 pbo={top} 与各轮相同——多余的一层，按 HR-11 应删"


def self_test() -> int:
    base = {"items": [
        {"round_no": 1, "gates": {"G6": {"value": 0.20}}},
        {"round_no": 1, "gates": {"G6": {"value": 0.20}}},
        {"round_no": 2, "gates": {"G6": {"value": 0.45}}},
    ]}
    same = {"items": [
        {"round_no": 1, "gates": {"G6": {"value": 0.20}}},
        {"round_no": 2, "gates": {"G6": {"value": 0.20}}},
        {"round_no": 2, "gates": {"G6": {"value": 0.20}}},
    ], "pbo": 0.20}
    cases = [
        ("只有逐轮（合规）", dict(base), "PASS"),
        ("顶层与各轮都相同（多余）", same, "WARN"),
        ("顶层与某轮不同（必须报错）", {**base, "pbo": 0.288}, "FAIL"),
        ("同一轮内两个值（必须报错）", {"items": [
            {"round_no": 1, "gates": {"G6": {"value": 0.2}}},
            {"round_no": 1, "gates": {"G6": {"value": 0.3}}}]}, "FAIL"),
    ]
    ok = True
    for name, rep, want in cases:
        got, msg = check(rep)
        good = got == want
        ok &= good
        print(f"[{'PASS' if good else 'FAIL'}] {name} → {got}（期望 {want}） {msg[:80]}")
    return 0 if ok else 1


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--report", default=None)
    ap.add_argument("--self-test", action="store_true")
    a = ap.parse_args()
    if a.self_test:
        return self_test()

    paths = [Path(a.report)] if a.report else sorted(Q.glob("runs/*/gate_report.json"))
    if not paths:
        print("RED 没找到任何 gate_report.json")
        return 1
    worst = 0
    for p in paths:
        rep = json.loads(p.read_text(encoding="utf-8"))
        st, msg = check(rep)
        print(f"{st:4} | {p.relative_to(Q)} | {msg}")
        if st == "FAIL":
            worst = 1
    return worst


if __name__ == "__main__":
    raise SystemExit(main())
