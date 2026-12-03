#!/usr/bin/env python
"""gate_report.json 契约校验（第二方只读校验器）。

校验对象：`runs/<RUN>/gate_report.json`
真源：
  - `05-提示词/P-A-因子挖掘.md` §四（G1–G8 判据原文）
  - `09-契约-统一Schema.md` §5（gate 记录字段 / G2 RETIRED / G4 detail.T）
  - `05-提示词/P-Z-公共验收.md` B1（8 条记录 = 7 门有效 + G2 一条 RETIRED）

五条规则（编号即输出里的 R1–R5）：
  R1  items 长度 == 顶层 n_trials
  R2  每条 item 的 gates 恰好含 G1..G8 八个门，不缺不多
  R3  G2 必须 status == "RETIRED" 且 passed is None
  R4  其余 7 门（G1/G3/G4/G5/G6/G7/G8）passed 必须是 bool（int 0/1 不算）
  R5  G4 的 detail 必须含 T，且 T >= 120

退出码：0=全合规  1=有不合规  2=文件/结构错误（读不到、非 JSON、缺顶层键）

用法：
  python scripts/audit/check_gate_report.py                    # 校验默认 RUN-001
  python scripts/audit/check_gate_report.py --report <path>
  python scripts/audit/check_gate_report.py --self-test
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import tempfile

GATES_ALL = ("G1", "G2", "G3", "G4", "G5", "G6", "G7", "G8")
GATES_ACTIVE = ("G1", "G3", "G4", "G5", "G6", "G7", "G8")
G2_REQUIRED_STATUS = "RETIRED"
G4_T_MIN = 120

RULE_TITLES = {
    "R1": "items 长度 == n_trials",
    "R2": "每条 item 的 gates 恰好含 G1..G8",
    "R3": "G2 status==RETIRED 且 passed is None",
    "R4": "其余 7 门 passed 必须是 bool",
    "R5": "G4.detail.T 存在且 >= 120",
}

_MISSING = "<字段缺失>"

DEFAULT_REPORT = os.path.join(
    os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))),
    "runs", "RUN-001", "gate_report.json",
)


class StructureError(Exception):
    """文件不可读 / 非 JSON / 顶层结构不是 gate_report。"""


def _show(v):
    """把实际值压成一行短串，None / 缺失要能一眼区分。"""
    if v is _MISSING:
        return _MISSING
    if v is None:
        return "None"
    try:
        s = json.dumps(v, ensure_ascii=False)
    except (TypeError, ValueError):
        s = repr(v)
    if len(s) > 160:
        s = s[:157] + "..."
    return s


def load_report(path):
    if not os.path.isfile(path):
        raise StructureError("文件不存在: %s" % path)
    try:
        with open(path, "r", encoding="utf-8") as f:
            data = json.load(f)
    except json.JSONDecodeError as e:
        raise StructureError("不是合法 JSON: %s（第 %d 行第 %d 列）" % (path, e.lineno, e.colno))
    except OSError as e:
        raise StructureError("读取失败: %s (%s)" % (path, e))
    if not isinstance(data, dict):
        raise StructureError("顶层不是对象（实际 %s）" % type(data).__name__)
    for k in ("n_trials", "items"):
        if k not in data:
            raise StructureError("缺顶层键 %r（现有键：%s）" % (k, sorted(data.keys())))
    if not isinstance(data["items"], list):
        raise StructureError("顶层 items 不是 list（实际 %s）" % type(data["items"]).__name__)
    n = data["n_trials"]
    if isinstance(n, bool) or not isinstance(n, int):
        raise StructureError("顶层 n_trials 不是 int（实际 %s = %s）" % (type(n).__name__, _show(n)))
    return data


def check(report):
    """返回 [(rule, trial_id, field, actual, note)]，空列表 = 全合规。"""
    v = []
    items = report["items"]
    n_trials = report["n_trials"]

    # --- R1 ---
    if len(items) != n_trials:
        v.append(("R1", "<顶层>", "items.length",
                  "%d（n_trials=%d）" % (len(items), n_trials),
                  "少 %d 条" % (n_trials - len(items)) if len(items) < n_trials
                  else "多 %d 条" % (len(items) - n_trials)))

    for idx, item in enumerate(items):
        if not isinstance(item, dict):
            v.append(("R2", "<第 %d 个元素>" % idx, "item", _show(item), "item 不是对象"))
            continue
        tid = item.get("trial_id")
        tid = "<无 trial_id @idx %d>" % idx if tid is None else str(tid)
        gates = item.get("gates")

        if not isinstance(gates, dict):
            v.append(("R2", tid, "gates", _show(gates),
                      "gates 不是 dict（实际 %s）" % type(gates).__name__))
            continue

        # --- R2 ---
        keys = set(gates.keys())
        missing = [g for g in GATES_ALL if g not in keys]
        extra = sorted(keys - set(GATES_ALL))
        if missing or extra:
            note = []
            if missing:
                note.append("缺 %s" % ",".join(missing))
            if extra:
                note.append("多 %s" % ",".join(extra))
            v.append(("R2", tid, "gates.keys", "%d 个: %s" % (len(keys), ",".join(sorted(keys))),
                      "；".join(note)))

        # --- R3 ---
        g2 = gates.get("G2", _MISSING)
        if g2 is _MISSING:
            v.append(("R3", tid, "gates.G2", _MISSING, "G2 记录缺失（契约要求保留 RETIRED 记录）"))
        elif not isinstance(g2, dict):
            v.append(("R3", tid, "gates.G2", _show(g2), "G2 不是对象"))
        else:
            st = g2.get("status", _MISSING)
            if st != G2_REQUIRED_STATUS:
                v.append(("R3", tid, "gates.G2.status", _show(st),
                          "应为 %r" % G2_REQUIRED_STATUS))
            ps = g2.get("passed", _MISSING)
            if ps is not None:
                v.append(("R3", tid, "gates.G2.passed", _show(ps),
                          "已裁撤的门必须是 None（给布尔值=假装门还在）"))

        # --- R4 ---
        for gid in GATES_ACTIVE:
            if gid not in gates:
                continue  # 缺失已由 R2 报，不重复刷屏
            g = gates[gid]
            if not isinstance(g, dict):
                v.append(("R4", tid, "gates.%s" % gid, _show(g), "门记录不是对象"))
                continue
            ps = g.get("passed", _MISSING)
            if not isinstance(ps, bool):
                note = "bool 之外的 %s" % type(ps).__name__
                if isinstance(ps, int) and not isinstance(ps, bool):
                    note = "int 不是 bool（0/1 不算布尔）"
                v.append(("R4", tid, "gates.%s.passed" % gid, _show(ps), note))

        # --- R5 ---
        if "G4" in gates and isinstance(gates["G4"], dict):
            detail = gates["G4"].get("detail", _MISSING)
            if not isinstance(detail, dict):
                v.append(("R5", tid, "gates.G4.detail", _show(detail), "detail 不是对象"))
            elif "T" not in detail:
                v.append(("R5", tid, "gates.G4.detail.T", _MISSING,
                          "detail 现有键: %s" % (",".join(sorted(detail.keys())) or "（空）")))
            else:
                T = detail["T"]
                if isinstance(T, bool) or not isinstance(T, (int, float)):
                    v.append(("R5", tid, "gates.G4.detail.T", _show(T),
                              "T 必须是数值（%s）" % type(T).__name__))
                elif T < G4_T_MIN:
                    v.append(("R5", tid, "gates.G4.detail.T", _show(T),
                              "应 >= %d（差 %s）" % (G4_T_MIN, G4_T_MIN - T)))
    return v


def rule_counts(violations):
    c = {r: 0 for r in RULE_TITLES}
    for rule, *_ in violations:
        c[rule] += 1
    return c


def print_report(violations, path, report):
    print("=" * 78)
    print("gate_report 契约校验")
    print("  文件      : %s" % path)
    print("  run_id    : %s" % report.get("run_id", "<无>"))
    print("  generated : %s" % report.get("generated_at", "<无>"))
    print("  n_trials  : %s   items: %d" % (report.get("n_trials"), len(report["items"])))
    print("=" * 78)

    counts = rule_counts(violations)
    print("\n[规则汇总]")
    for rule in ("R1", "R2", "R3", "R4", "R5"):
        n = counts[rule]
        print("  %s %-4s %-40s %s（%d 条）"
              % ("FAIL" if n else "PASS", rule, RULE_TITLES[rule], "FAIL" if n else "PASS", n))

    total = len(violations)
    trials = sorted({t for _, t, _, _, _ in violations})
    print("\n[合计] 不合规 %d 条，涉及 %d 个 trial" % (total, len(trials)))
    if total:
        print("\n[明细] rule | trial_id | 字段 | 实际值 | 说明")
        for rule, tid, field, actual, note in violations:
            print("  %s | %s | %s | %s | %s" % (rule, tid, field, actual, note))
        print("\n[不合规 trial_id 清单]（共 %d 个）" % len(trials))
        print("  " + ", ".join(trials))

    print("\n结论: %s" % ("全合规（5/5 PASS）" if total == 0 else "不合规（%d 条）" % total))
    return 0 if total == 0 else 1


# --------------------------------------------------------------- self-test ----

def _gate(gid, passed=True, status=None, detail=None, value=1.0, threshold="x"):
    g = {
        "gate_id": gid,
        "passed": passed,
        "value": value,
        "threshold": threshold,
        "reason": "selftest",
        "detail": {} if detail is None else detail,
    }
    if status is not None:
        g["status"] = status
    elif gid != "G2":
        g["status"] = "ACTIVE"
    return g


def _item(tid, gates):
    return {"trial_id": tid, "expr": "ts_delta(close,5)", "round_no": 1,
            "gates": gates, "passed_all": False}


def _good_item(tid):
    gates = {
        "G1": _gate("G1", True, value=1.0, threshold="编译通过 + 回测跑通"),
        "G2": _gate("G2", None, status="RETIRED", value=None, threshold=None,
                    detail={"reason": "与 G4 判同一条 RankIC 序列的 t；G4 ⊆ G2，独家拦下 0 条（D29）"}),
        "G3": _gate("G3", True, value=0.04, threshold="> 0"),
        "G4": _gate("G4", False, value=2.75, threshold="> 3.5 且 T >= 120",
                    detail={"T": 1024, "n_cross_median": 441, "t_naive": 2.75}),
        "G5": _gate("G5", False, value=0.31, threshold="> 0.95"),
        "G6": _gate("G6", True, value=0.288, threshold="< 0.40"),
        "G7": _gate("G7", True, value=0.75, threshold=">= 75% 季度同号"),
        "G8": _gate("G8", True, value=0.0, threshold="|rho| < 0.75"),
    }
    return _item(tid, gates)


def _sample_good(tmp):
    """样本 1：完全合规。"""
    rep = {"run_id": "SELFTEST-GOOD", "generated_at": "2026-11-16T00:00:00+08:00",
           "n_trials": 2, "items": [_good_item("F-001"), _good_item("F-002")]}
    p = os.path.join(tmp, "good.json")
    with open(p, "w", encoding="utf-8") as f:
        json.dump(rep, f, ensure_ascii=False, indent=2)
    return p, 0, []


def _sample_bad_g2_g4(tmp):
    """样本 2：G2 仍是有效门（缺 status、passed 为 False）+ G4 detail 空 → R3 + R5 必挂。"""
    items = []
    for tid in ("F-101", "F-102"):
        it = _good_item(tid)
        g = it["gates"]
        g["G2"] = _gate("G2", False, value=-0.127, threshold="t_IC > 2.0 且 T >= 120",
                        detail={"t_ic": -0.127, "T": 1024, "L": 6})
        g["G4"] = _gate("G4", False, value=-0.127, threshold="> 3.5", detail={})
        items.append(it)
    rep = {"run_id": "SELFTEST-BAD-G2-G4", "generated_at": "2026-11-16T00:00:00+08:00",
           "n_trials": 2, "items": items}
    p = os.path.join(tmp, "bad_g2_g4.json")
    with open(p, "w", encoding="utf-8") as f:
        json.dump(rep, f, ensure_ascii=False, indent=2)
    return p, 1, ["R3", "R5"]


def _sample_bad_struct(tmp):
    """样本 3：items 少一条（R1）+ 缺 G8（R2）+ G5.passed 写成 int 0（R4）。"""
    items = [_good_item("F-201"), _good_item("F-202")]
    g = items[0]["gates"]
    del g["G8"]
    items[1]["gates"]["G5"]["passed"] = 0
    rep = {"run_id": "SELFTEST-BAD-STRUCT", "generated_at": "2026-11-16T00:00:00+08:00",
           "n_trials": 3, "items": items}
    p = os.path.join(tmp, "bad_struct.json")
    with open(p, "w", encoding="utf-8") as f:
        json.dump(rep, f, ensure_ascii=False, indent=2)
    return p, 1, ["R1", "R2", "R4"]


def self_test():
    cases = [
        ("完全合规样本", _sample_good),
        ("G2 未裁撤 + G4 detail 空", _sample_bad_g2_g4),
        ("条数不符 + 缺门 + passed 非 bool", _sample_bad_struct),
    ]
    ok = 0
    with tempfile.TemporaryDirectory() as tmp:
        print("=" * 78)
        print("SELF-TEST：在临时目录构造 3 份样本（1 合规 + 2 缺陷），逐份校验")
        print("  临时目录: %s" % tmp)
        print("=" * 78)
        for i, (name, builder) in enumerate(cases, 1):
            path, want_code, want_rules = builder(tmp)
            try:
                rep = load_report(path)
            except StructureError as e:
                print("  [%d/3] %-32s 构造失败: %s" % (i, name, e))
                continue
            vio = check(rep)
            got_code = 0 if not vio else 1
            got_rules = sorted({r for r, *_ in vio})
            passed = (got_code == want_code and got_rules == sorted(want_rules))
            print("  [%d/3] %-32s 期望 exit=%d 规则=%s | 实际 exit=%d 规则=%s | %s"
                  % (i, name, want_code, ",".join(want_rules) or "-", got_code,
                     ",".join(got_rules) or "-", "PASS" if passed else "FAIL"))
            if passed:
                ok += 1
            else:
                for rule, tid, field, actual, note in vio:
                    print("        · %s | %s | %s | %s | %s" % (rule, tid, field, actual, note))
        print("-" * 78)
        if ok == len(cases):
            print("SELF-TEST %d/%d PASS" % (ok, len(cases)))
            return 0
        print("SELF-TEST %d/%d PASS —— 失败" % (ok, len(cases)))
        return 1


# -------------------------------------------------------------------- main ----

def main(argv=None):
    ap = argparse.ArgumentParser(description="校验 gate_report.json 是否符合 09 契约 / P-A 定义")
    ap.add_argument("--report", default=None, help="gate_report.json 路径（默认 runs/RUN-001/gate_report.json）")
    ap.add_argument("--self-test", action="store_true", help="跑内置 3 份样本自测")
    args = ap.parse_args(argv)

    if args.self_test:
        return self_test()

    path = args.report or DEFAULT_REPORT
    try:
        rep = load_report(path)
    except StructureError as e:
        print("STRUCTURE ERROR: %s" % e, file=sys.stderr)
        return 2
    vio = check(rep)
    return print_report(vio, path, rep)


if __name__ == "__main__":
    sys.exit(main())
