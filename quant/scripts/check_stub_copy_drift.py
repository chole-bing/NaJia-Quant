# -*- coding: utf-8 -*-
"""check_stub_copy_drift.py · 兜底副本与真源的一致性机检

为什么需要它
------------
r49 实测：`ui/api/stubs.py` 的 D_CONFIG 里 `f_dry_run: True`，而 accept/params.yaml 的
`dry.f_dry_run` 已是 false（v2.8.29 解除 dry）。参数台的漂移报表因此长期挂着
「mismatch 1」，且**兜底副本恰恰是最没人复核的那条路** —— 真源读不到时，页面会告诉
用户「还在干跑」，而系统其实已在下单。

判据
----
对每一条「兜底副本」声明（STUB_PATHS）：
  副本值（stubs 里）  ==  真源值（accept/params.yaml 的该 path）
不等 → FAIL，并打印两侧的值与来源行。

控制组（--selftest）：
  C1 副本 True / 真源 False  → 必须 FAIL（r49 修复前的真实形态）
  C2 副本 False / 真源 False → 必须 PASS
  C3 副本缺失该键            → 必须 FAIL（缺副本=无法判断，不许当通过）

用法：
  .venv/Scripts/python.exe scripts/check_stub_copy_drift.py            # 检
  .venv/Scripts/python.exe scripts/check_stub_copy_drift.py --selftest # 控制组
"""
from __future__ import annotations

import argparse
import io
import re
import sys
from pathlib import Path

QUANT = Path(__file__).resolve().parent.parent
STUBS = QUANT / "ui" / "api" / "stubs.py"
YAML = QUANT / "accept" / "params.yaml"

# 副本键 → 真源 path
STUB_PATHS = {"f_dry_run": "dry.f_dry_run"}


def read_yaml_value(text: str, path: str):
    """从 params.yaml 文本里取 `- path: <path>` 块的 value: 值。取不到返回 None。"""
    lines = text.splitlines()
    cur = None
    for ln in lines:
        m = re.match(r"^-\s*path:\s*(\S+)\s*$", ln)
        if m:
            cur = m.group(1)
            continue
        if cur == path:
            mv = re.match(r"^\s+value:\s*(\S+)\s*$", ln)
            if mv:
                raw = mv.group(1).strip().strip('"').strip("'")
                if raw.lower() in ("true", "false"):
                    return raw.lower() == "true"
                try:
                    return float(raw) if "." in raw else int(raw)
                except ValueError:
                    return raw
    return None


def read_stub_value(text: str, key: str):
    m = re.search(r'^\s*"%s":\s*([^,\n]+),' % re.escape(key), text, re.M)
    if not m:
        return None, False
    raw = m.group(1).strip()
    if raw.lower() in ("true", "false"):
        return raw.lower() == "true", True
    try:
        return (float(raw) if "." in raw else int(raw)), True
    except ValueError:
        return raw.strip('"\''), True


def compare(stub_text: str, yaml_text: str):
    bad = []
    detail = []
    for key, path in STUB_PATHS.items():
        sv, found = read_stub_value(stub_text, key)
        yv = read_yaml_value(yaml_text, path)
        if not found:
            bad.append("%s：stubs.py 里找不到该副本键（缺副本=无法判断，不许当通过）" % key)
            continue
        if yv is None:
            bad.append("%s：params.yaml 里找不到 %s 的 value" % (key, path))
            continue
        ok = (sv == yv)
        detail.append("%s: 副本=%r 真源(%s)=%r %s" % (key, sv, path, yv, "一致" if ok else "**不一致**"))
        if not ok:
            bad.append("%s：副本 %r ≠ 真源 %r（%s）" % (key, sv, yv, path))
    return bad, detail


def selftest() -> int:
    yaml_true = "- path: dry.f_dry_run\n  source: d/config.yaml\n  value: false\n"
    cases = [
        ("C1 副本 True / 真源 False（r49 修复前形态）", '"f_dry_run": True,', yaml_true, True),
        ("C2 副本 False / 真源 False", '"f_dry_run": False,', yaml_true, False),
        ("C3 副本键缺失", '"something_else": 1,', yaml_true, True),
    ]
    badn = 0
    for name, stub, yml, want_bad in cases:
        bad, _d = compare(stub, yml)
        ok = bool(bad) == want_bad
        print("[%s] %s → bad=%d（期望%s）" % ("OK  " if ok else "FAIL", name, len(bad),
                                              "非空" if want_bad else "空"))
        if not ok:
            badn += 1
    print("-" * 66)
    print("控制组 %d 个，失败 %d 个" % (len(cases), badn))
    return 0 if badn == 0 else 1


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--selftest", action="store_true")
    a = ap.parse_args()
    if a.selftest:
        return selftest()

    stub_text = io.open(STUBS, encoding="utf-8").read()
    yaml_text = io.open(YAML, encoding="utf-8-sig").read()
    bad, detail = compare(stub_text, yaml_text)
    for d in detail:
        print("·", d)
    if bad:
        print("[FAIL] 兜底副本与真源分歧：")
        for b in bad:
            print("  -", b)
        return 1
    print("[OK] 兜底副本与真源一致（%d 项）" % len(detail))
    return 0


if __name__ == "__main__":
    sys.exit(main())
