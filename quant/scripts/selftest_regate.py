# -*- coding: utf-8 -*-
"""selftest · regate 不被闸门覆盖 + G28 双向控制组（r57 · R56-G28-SELFREF）

为什么必须有这个自测
--------------------
r56 的结论是「G28 工具自指：regate 由 close_round_postwrite 在闸门跑完之后追加，
判 G28 时它还不存在 → 必红」，处置是「不为了变绿重跑去抹掉 regate」。
方向对，但只回避了现场，没修病根：**闸门自己整份覆盖 gate_<NN>.json，而它不知道
regate 这回事**。于是任何一次再跑闸门（收口、复核、老板点一下）都会把 regate 抹掉，
「G28 红不红」取决于最后一次是谁写的文件 —— 这不是账本，是掷硬币。

r57 修法：`accept/_loop_gate.py::_write_gate_json()` 覆盖前把旧 regate 读出来带过去。
不放松判据：G28 仍比 regate 时刻与最后一次 post_gate_write 的先后。

三个控制组（缺一个都不算验过）
------------------------------
  A  保住历史：插一条 regate → 再跑一次闸门 → regate 必须还在。
     **反例证明**：把 `_write_gate_json` 里的 regate 继承注释掉，A 必红（regate 1→0）。
     （本脚本自带 --break-preserve 开关现场演示，不需要手改源码。）
  B  真红的还得红：regate 早于最后一次写入 → G28 必须 FAIL。
  C  真绿的才绿：regate 晚于最后一次写入 → G28 必须 PASS。

用法（cwd=quant）
----------------
    .venv/Scripts/python.exe scripts/selftest_regate.py
    .venv/Scripts/python.exe scripts/selftest_regate.py --break-preserve   # 反例：应红
"""
from __future__ import annotations

import argparse
import io
import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

QUANT = Path(__file__).resolve().parent.parent
SD = QUANT / "state" / "loop"
PY = str(QUANT / ".venv" / "Scripts" / "python.exe")
GATE = QUANT / "accept" / "_loop_gate.py"
NN = 57


def load(p: Path) -> dict:
    return json.load(io.open(p, encoding="utf-8-sig")) if p.is_file() else {}


def dump(p: Path, doc: dict) -> None:
    p.write_text(json.dumps(doc, ensure_ascii=False, indent=1), encoding="utf-8")


def run_gate(sd: Path) -> dict:
    gj = sd / f"gate_{NN}.json"
    p = subprocess.run([PY, str(GATE), "--round", str(NN), "--state-dir", str(sd),
                        "--json", str(gj)],
                       cwd=str(QUANT), capture_output=True, text=True,
                       encoding="utf-8", errors="replace")
    doc = load(gj)
    if not isinstance(doc, dict) or "checks" not in doc:
        raise SystemExit("[FATAL] 闸门没产出可解析的 gate_%d.json（exit=%d）\n%s\n%s"
                         % (NN, p.returncode, p.stdout[-800:], p.stderr[-800:]))
    return doc


def g28(doc: dict) -> tuple[str, str]:
    for c in doc.get("checks") or []:
        if c.get("id") == "G28":
            return c.get("verdict"), str(c.get("detail"))[:200]
    return "MISSING", "闸门里没有 G28"


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--break-preserve", action="store_true",
                    help="反例：临时把 _write_gate_json 的 regate 继承关掉，A 必须变红")
    a = ap.parse_args()

    base = Path(tempfile.gettempdir()) / "njq_selftest_regate"
    if base.exists():
        shutil.rmtree(base, ignore_errors=True)
    base.mkdir(parents=True, exist_ok=True)
    sd = base / "loop"
    sd.mkdir()
    # 只拷顶层 json（_bak 目录里的东西与判据无关，拷了只是变慢）
    for p in SD.glob("*.json"):
        if p.is_file():
            shutil.copy2(p, sd / p.name)

    gate_src = GATE.read_text(encoding="utf-8")
    if a.break_preserve:
        broken = gate_src.replace(
            "    if isinstance(_reg, list) and _reg:\n        out[\"regate\"] = _reg\n",
            "    if False:  # --break-preserve：故意不继承 regate\n        pass\n")
        if broken == gate_src:
            print("[FATAL] --break-preserve 没能改到源码（锚点变了）——自测本身失效")
            return 2
        GATE.write_text(broken, encoding="utf-8")
        print("[反例模式] 已临时关闭 _write_gate_json 的 regate 继承")

    rc = 0
    try:
        # ---- 控制组 A：再跑一次闸门不许抹掉 regate ----
        doc = run_gate(sd)
        gj = sd / f"gate_{NN}.json"
        d = load(gj) or {}
        d["regate"] = [{"at": "2026-12-04T12:00:00+08:00", "exit_code": 0,
                        "summary": "GATE RESULT: PASS  (selftest 植入)"}]
        dump(gj, d)
        doc = run_gate(sd)          # ← 第二次跑，旧代码会把 regate 冲掉
        reg = (load(gj) or {}).get("regate") or []
        if len(reg) == 1:
            print("[  ok  ] A  再跑一次闸门后 regate 仍在（1 条）——历史没被覆盖")
        else:
            print("[ FAIL ] A  再跑一次闸门后 regate 变成 %d 条（期望 1）→ "
                  "闸门仍在覆盖历史，G28 会随「谁最后写文件」随机变红" % len(reg))
            rc = 1

        # ---- 控制组 B：regate 早于最后一次写入 → G28 必须 FAIL ----
        st = load(sd / "loop_state.json") or {}
        st["gate_passed_at"] = "2026-12-04T10:00:00+08:00"
        st["post_gate_writes"] = [{"at": "2026-12-04T13:00:00+08:00",
                                   "round": NN, "file": "selftest_after.json"}]
        dump(sd / "loop_state.json", st)
        d = load(gj) or {}
        d["regate"] = [{"at": "2026-12-04T12:30:00+08:00", "exit_code": 0,
                        "summary": "GATE RESULT: PASS  (早于最后一次写入)"}]
        dump(gj, d)
        v, det = g28(run_gate(sd))
        if v == "FAIL":
            print("[  ok  ] B  写入(13:00) 晚于 regate(12:30) → G28 FAIL 正确：%s" % det[:90])
        else:
            print("[ FAIL ] B  写入晚于 regate，G28 却是 %s（期望 FAIL）→ "
                  "G28 变成了永远绿的空话" % v)
            rc = 1

        # ---- 控制组 C：regate 晚于最后一次写入 → G28 必须 PASS ----
        st["post_gate_writes"] = [{"at": "2026-12-04T08:00:00+08:00",
                                   "round": NN, "file": "selftest_before.json"}]
        dump(sd / "loop_state.json", st)
        d = load(gj) or {}
        d["regate"] = [{"at": "2026-12-04T12:45:00+08:00", "exit_code": 0,
                        "summary": "GATE RESULT: PASS  (晚于最后一次写入)"}]
        dump(gj, d)
        v, det = g28(run_gate(sd))
        if v == "PASS":
            print("[  ok  ] C  regate(12:45) 晚于最后写入(08:00) → G28 PASS 正确：%s" % det[:90])
        else:
            print("[ FAIL ] C  已复跑闸门，G28 却是 %s（期望 PASS）→ 真交付也会被误判" % v)
            rc = 1
    finally:
        if a.break_preserve:
            GATE.write_text(gate_src, encoding="utf-8")
            print("[反例模式] 源码已还原")
        shutil.rmtree(base, ignore_errors=True)

    print("SELFTEST REGATE RESULT: %s" % ("PASS" if rc == 0 else "FAIL"))
    return rc


if __name__ == "__main__":
    sys.exit(main())
