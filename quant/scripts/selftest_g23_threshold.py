# -*- coding: utf-8 -*-
"""selftest · G23 等效交付门槛的控制组（r57 · 给 HR-96 一条可重跑的证据）

为什么现在补
------------
HR-96 的 evidence 里写着「gate_ctl: 7 场景全通过：`_stage_g23_ctl_1202.py` exit=0」，
但那个脚本**已经不在仓库里**（2026-12-04 实测 `ls scripts/_stage_g23_ctl_1202.py` → 无）。
于是这条 applied=true 的裁定，证据是一句指向不存在文件的自述 ——
审计口径判它 `no_cmd`（有 out 无 cmd），这是对的：**指不回来的证据不算证据**。

本脚本把 G23 的控制组重建为可重跑的一份，判据一个字没改（`accept/_loop_gate.py`
里的 `_EQ_MIN=12` / `_SPLIT_WARN=6` 原样）。六个场景覆盖三种结论：

  ① 缺 equivalent_closed      → FAIL（HR-82 定它是唯一门槛，缺字段不许当绿）
  ② equivalent_closed=11      → FAIL（差一件也不行）
  ③ equivalent_closed=12      → PASS（刚好达标）
  ④ eq=12 但 closed=20（差 8）→ WARN（差额定 >6 条＝半步过多）
  ⑤ r47 真实数据 eq=6         → FAIL（回归回放：门槛生效前那轮确实过不了）
  ⑥ 只给 closed 数组不给 closed_count → 计数回落 len(closed)，仍判 PASS（不许因此炸）

用法（cwd=quant）
----------------
    .venv/Scripts/python.exe scripts/selftest_g23_threshold.py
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


def g23(sd: Path) -> tuple[str, str]:
    gj = sd / f"gate_{NN}.json"
    subprocess.run([PY, str(GATE), "--round", str(NN), "--state-dir", str(sd),
                    "--json", str(gj)],
                   cwd=str(QUANT), capture_output=True, text=True,
                   encoding="utf-8", errors="replace")
    doc = load(gj)
    for c in (doc.get("checks") or []):
        if c.get("id") == "G23":
            return c.get("verdict"), str(c.get("detail"))
    return "MISSING", "闸门里没有 G23"


def main() -> int:
    base = Path(tempfile.gettempdir()) / "njq_selftest_g23"
    if base.exists():
        shutil.rmtree(base, ignore_errors=True)
    base.mkdir(parents=True, exist_ok=True)
    sd = base / "loop"
    sd.mkdir()
    for p in SD.glob("*.json"):
        if p.is_file():
            shutil.copy2(p, sd / p.name)
    rp = sd / f"result_{NN}.json"
    orig = load(rp)

    cases = [
        # (标签, 对 result 的改动, 期望 verdict, 关键字)
        ("① 缺 equivalent_closed", lambda d: d.pop("equivalent_closed", None),
         "FAIL", "equivalent_closed"),
        ("② eq=11（差一件）", lambda d: d.update(equivalent_closed=11),
         "FAIL", "< 12"),
        # r58（R58-EVIDENCE-MISMATCH-5 · HR-96）：原夹具只改 equivalent_closed 不动
        # closed_count，而闸门对「eq 达标但 closed_count 明显偏大」的正确行为是 WARN
        # （半步单独计数，HR-91/元规则 42）。要单测「门槛边界」，必须把 closed_count
        # 一起设平，否则期望 PASS 永远撞上正确的 WARN —— 是夹具过时，不是判据错了。
        ("③ eq=12 且 closed_count=12（刚好达标）",
         lambda d: d.update(equivalent_closed=12, closed_count=12,
                            closed=["z%d" % i for i in range(12)]),
         "PASS", "达标"),
        ("④ eq=12 但 closed=20（差 8 条）",
         lambda d: d.update(equivalent_closed=12, closed_count=20, closed=["x%d" % i for i in range(20)]),
         "WARN", "多 8 条"),
        ("⑤ r47 真实数据 eq=6（回归回放）",
         lambda d: d.update(equivalent_closed=6),
         "FAIL", "< 12"),
        ("⑥ 只给 closed 数组不给 closed_count",
         lambda d: (d.pop("closed_count", None), d.update(equivalent_closed=12,
                                                          closed=["y%d" % i for i in range(13)])),
         "PASS", "达标"),
    ]

    fail = 0
    try:
        for label, mut, want, kw in cases:
            d = json.loads(json.dumps(orig))
            mut(d)
            dump(rp, d)
            got, det = g23(sd)
            ok = (got == want) and (kw in det)
            print("[%s] %-34s 期望 %-4s 实际 %-4s 明细命中=%s"
                  % ("  ok  " if ok else " FAIL ", label, want, got, kw in det))
            if not ok:
                print("        detail: %s" % det[:220])
                fail += 1
    finally:
        shutil.rmtree(base, ignore_errors=True)

    print("SELFTEST G23 RESULT: %s  (fail=%d / total=%d)"
          % ("PASS" if fail == 0 else "FAIL", fail, len(cases)))
    return 0 if fail == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
