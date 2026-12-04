# -*- coding: utf-8 -*-
"""selftest · G30 看板闭环三端的控制组（r57c · 让「结构上不可测」变成可测）

背景
----
`scripts/gate_selftest.py` 的 M4 元性质要求「每条闸门至少被一个用例证伪过」。
G30 是唯一一条挂着 `UNCOVERABLE` 的：理由是它需要 **NN ≥ 51** 才会从 WARN 进 FAIL
（`accept/_loop_gate.py` 里 `if NN < 51:` 的祖父条款），而 gate_selftest 的夹具基线是第 33 轮，
造不出来。r57 第一段曾用真账本副本手工证伪过一次，但**手工不算可重跑**。

这个脚本把 G30 的证伪做成可重跑：直接把夹具轮次设成 57（NN ≥ 51），
用真实 `state/loop` 的副本造四种账，验红红绿。

四个控制组
----------
  A  缺 backlog_sync 声明                 → FAIL（「认领→执行→回执」三端里少一端的声明）
  B  check_exit=1                          → FAIL（r57 手工证伪时踩到的那条，原文回来）
  C  删掉 backlog_claim_57.json（认领端）  → FAIL（只写不改就是假闭环）
  D  A/B/C 全补齐                          → PASS（真交付不许被误判）

用法（cwd=quant）
    .venv/Scripts/python.exe scripts/selftest_g30_backlog.py
"""
from __future__ import annotations

import io
import json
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


def g30(sd: Path) -> tuple[str, str]:
    gj = sd / f"gate_{NN}.json"
    subprocess.run([PY, str(GATE), "--round", str(NN), "--state-dir", str(sd),
                    "--json", str(gj)],
                   cwd=str(QUANT), capture_output=True, text=True,
                   encoding="utf-8", errors="replace")
    doc = load(gj)
    for c in (doc.get("checks") or []):
        if c.get("id") == "G30":
            return c.get("verdict"), str(c.get("detail"))
    return "MISSING", "闸门里没有 G30"


def main() -> int:
    base = Path(tempfile.gettempdir()) / "njq_selftest_g30"
    if base.exists():
        shutil.rmtree(base, ignore_errors=True)
    base.mkdir(parents=True, exist_ok=True)
    sd = base / "loop"
    sd.mkdir()
    for p in SD.glob("*.json"):
        if p.is_file():
            shutil.copy2(p, sd / p.name)
    rp = sd / f"result_{NN}.json"
    claim = sd / f"backlog_claim_{NN}.json"
    orig = load(rp)
    claim_bak = claim.read_text(encoding="utf-8") if claim.is_file() else None

    cases = []
    # A 缺 backlog_sync
    d = json.loads(json.dumps(orig)); d.pop("backlog_sync", None)
    cases.append(("A 缺 backlog_sync 声明", d, None, "FAIL", "缺 backlog_sync 声明"))
    # B check_exit=1
    d = json.loads(json.dumps(orig))
    d["backlog_sync"] = dict(d.get("backlog_sync") or {}, check_exit=1,
                             check_out="（夹具）两账不一致：缺 1 条")
    cases.append(("B backlog_sync.check_exit=1", d, claim_bak, "FAIL", "check_exit"))
    # C 删认领文件
    d = json.loads(json.dumps(orig))
    cases.append(("C 删 backlog_claim_57.json", d, None, "FAIL", "backlog_claim"))
    # D 全补齐
    d = json.loads(json.dumps(orig))
    d["backlog_sync"] = dict(d.get("backlog_sync") or {}, check_exit=0,
                             check_out="账本同步：应有 3 条 / 已存在 3 条 / 缺 0 条；[PASS] 两账一致")
    cases.append(("D 三端齐全（真交付）", d, claim_bak, "PASS", ""))

    fail = 0
    try:
        for label, doc, cl, want, kw in cases:
            dump(rp, doc)
            if cl is None:
                if claim.is_file():
                    claim.unlink()
            else:
                claim.write_text(cl, encoding="utf-8")
            got, det = g30(sd)
            ok = (got == want) and (kw in det if kw else True)
            print("[%s] %-30s 期望 %-4s 实际 %-4s %s"
                  % ("  ok  " if ok else " FAIL ", label, want, got,
                     ("明细命中「%s」" % kw) if kw else ""))
            if not ok:
                print("        detail: %s" % det[:200])
                fail += 1
    finally:
        shutil.rmtree(base, ignore_errors=True)

    print("SELFTEST G30 RESULT: %s  (fail=%d / total=%d)"
          % ("PASS" if fail == 0 else "FAIL", fail, len(cases)))
    return 0 if fail == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
