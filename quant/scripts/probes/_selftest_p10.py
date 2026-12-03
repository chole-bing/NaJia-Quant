#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""P10 反例自测（HR-74）：证明「待老板 + applied=true」真的会被判红，且反转后回绿。

为什么必须有
------------
P10 现在 GREEN（117 条、违规 0），但「0 违规」可能有两种原因：
  ① 台账真的诚实；
  ② 探针根本没在查（判据写反、字段名改了就恒绿）。
两者在结果上长得一模一样，只能靠**造一个真违规**来区分。
HR-74 的验收原文就要求「两条反例 cmd+out」，而此前一直没有对应的自测文件。

做法：把 human_rulings.json 复制到临时目录，用 NAJIA_RULINGS 指向副本（探针本就
支持这个环境变量，见其文件头），不碰生产台账。
  C1 副本里造一条 boss_answer 含「待老板」且 applied=true → 必须 exit=1 且点名该 id
  C2 把同一条 applied 改 false → 必须 exit=0（证明红不是恒红）
  C3 生产台账这一跑必须仍是 exit=0（副本实验没有污染真源）

用法：.venv/Scripts/python.exe scripts/probes/_selftest_p10.py
"""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

QUANT = Path(__file__).resolve().parents[2]
PY = QUANT / ".venv" / "Scripts" / "python.exe"
PROBE = QUANT / "scripts" / "probes" / "p10_ruling_honesty.py"
RULINGS = QUANT / "state" / "loop" / "human_rulings.json"
FAKE_ID = "HR-P10-SELFTEST"


def _run(path: Path | None) -> tuple[int, str]:
    env = dict(os.environ)
    if path is None:
        env.pop("NAJIA_RULINGS", None)
    else:
        env["NAJIA_RULINGS"] = str(path)
    r = subprocess.run([str(PY), str(PROBE)], cwd=str(QUANT), capture_output=True,
                       text=True, env=env)
    return r.returncode, r.stdout + r.stderr


def main() -> int:
    fails = []
    rc0, out0 = _run(None)
    ok0 = rc0 == 0
    print(f"基线（生产台账）：exit={rc0}（期望 0）→ {'OK' if ok0 else 'FAIL'}")
    if not ok0:
        fails.append("生产台账基线不绿，反例无从判定")

    tmpd = Path(tempfile.mkdtemp(prefix="p10_selftest_"))
    try:
        doc = json.loads(RULINGS.read_text(encoding="utf-8-sig"))
        rs = doc.get("rulings") or []
        rs.append({
            "id": FAKE_ID,
            "title": "自测注入：待老板拍板却被销账",
            "boss_answer": "待老板拍板（尚未回复）",
            "applied": True,
            "applied_by": "selftest",
        })
        doc["rulings"] = rs
        copy = tmpd / "human_rulings.json"
        copy.write_text(json.dumps(doc, ensure_ascii=False, indent=1), encoding="utf-8")

        rc1, out1 = _run(copy)
        named = FAKE_ID in out1
        print(f"C1 待老板 + applied=true：exit={rc1}（期望 1）；点名 {FAKE_ID}={named}")
        if rc1 != 1:
            fails.append(f"C1 未判红（exit={rc1}）——P10 的「0 违规」不可信")
        if not named:
            fails.append(f"C1 红条未点名 {FAKE_ID}")

        for r in rs:
            if r.get("id") == FAKE_ID:
                r["applied"] = False
        copy.write_text(json.dumps(doc, ensure_ascii=False, indent=1), encoding="utf-8")
        rc2, _ = _run(copy)
        print(f"C2 同一条 applied=false：exit={rc2}（期望 0）→ 证明红不是恒红")
        if rc2 != 0:
            fails.append(f"C2 反转后仍红（exit={rc2}）——判据可能在查别的东西")

        rc3, _ = _run(None)
        print(f"C3 生产台账复跑：exit={rc3}（期望 0）→ 副本实验未污染真源")
        if rc3 != 0:
            fails.append(f"C3 复跑生产台账不绿（exit={rc3}）")
    finally:
        shutil.rmtree(tmpd, ignore_errors=True)

    print()
    if fails:
        print("RESULT=FAIL")
        for f in fails:
            print("  -", f)
        return 1
    print("RESULT=PASS：P10 能抓住「待老板却销账」，反转即回绿，且不碰生产台账")
    return 0


if __name__ == "__main__":
    sys.exit(main())
