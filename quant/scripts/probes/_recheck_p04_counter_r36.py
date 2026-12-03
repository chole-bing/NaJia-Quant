# -*- coding: utf-8 -*-
"""HR-59 反例复验（R36，复验 r35 closed 的 P04 集合比对是否真能拦）。

只读测试：不改 p04_ledger_reconcile.py 本体。流程：
  1) 备份 result_35.json / probe_report_35.json 到 *.tmp_r36bak
  2) 原样跑 p04                     → 期望 GREEN exit=0
  3) 构造反例：probe_report 把 P06/P07 置 RED（red 集合 = {P06,P07}），
     result.probe.red 删掉 P07 只剩 {P06}（模拟 R34 实际发生的「3 红只报 2 红」）
     再跑 p04                        → 期望 RED exit=1，且指名少的 id
  4) 还原两文件，跑 p04             → 期望 GREEN exit=0
  5) 删除备份，不留脏文件
"""
from __future__ import annotations

import json
import shutil
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _common import QUANT  # noqa: E402

SD = QUANT / "state" / "loop"
RS = SD / "result_35.json"
PR = SD / "probe_report_35.json"
RS_BAK = SD / "result_35.json.tmp_r36bak"
PR_BAK = SD / "probe_report_35.json.tmp_r36bak"
P04 = [str(QUANT / ".venv" / "Scripts" / "python.exe"), str(QUANT / "scripts" / "probes" / "p04_ledger_reconcile.py")]


def run_p04(tag: str) -> tuple[int, str]:
    p = subprocess.run(P04, capture_output=True, text=True, encoding="utf-8")
    out = (p.stdout + p.stderr).strip()
    verdict = "?"
    try:
        payload = json.loads(out)
        verdict = payload.get("verdict")
        title = payload.get("title")
        actual = str(payload.get("actual"))[:200]
    except Exception:
        title, actual = out[:300], ""
    print(f"[{tag}] exit={p.returncode} verdict={verdict}\n  title: {title}\n  actual: {actual}")
    return p.returncode, out


def main() -> int:
    fails = []
    shutil.copy2(RS, RS_BAK)
    shutil.copy2(PR, PR_BAK)
    try:
        # 1) 原样
        e1, _ = run_p04("case1 原样")
        (fails if e1 != 0 else []).append(f"case1 期望 GREEN(0) 实得 {e1}") if e1 != 0 else None

        # 2) 反例：probe_report 两红，result.probe.red 删一个 id
        pr = json.loads(PR.read_text(encoding="utf-8-sig"))
        n_changed = 0
        for r in pr.get("results") or []:
            if r.get("probe") in ("P06", "P07"):
                r["verdict"] = "RED"
                r["title"] = "[反例注入] 临时改红以验证 P04 集合比对"
                n_changed += 1
        PR.write_text(json.dumps(pr, ensure_ascii=False, indent=2), encoding="utf-8")

        rs = json.loads(RS.read_text(encoding="utf-8-sig"))
        rs["probe"]["red"] = ["P06"]  # 删掉 P07
        rs["probe"]["green"] = [g for g in rs["probe"].get("green", []) if g not in ("P06", "P07")]
        RS.write_text(json.dumps(rs, ensure_ascii=False, indent=2), encoding="utf-8")
        print(f"[case2 注入] probe_report 置 RED {n_changed} 条；result.probe.red = {rs['probe']['red']}（删掉 P07）")

        e2, out2 = run_p04("case2 删 id")
        if e2 != 1:
            fails.append(f"case2 期望 RED(1) 实得 {e2}")
        if "P07" not in out2:
            fails.append("case2 输出未指名缺失的 P07")

        # 3) 还原
        shutil.copy2(RS_BAK, RS)
        shutil.copy2(PR_BAK, PR)
        e3, _ = run_p04("case3 还原")
        if e3 != 0:
            fails.append(f"case3 期望 GREEN(0) 实得 {e3}")
    finally:
        shutil.copy2(RS_BAK, RS)
        shutil.copy2(PR_BAK, PR)
        RS_BAK.unlink(missing_ok=True)
        PR_BAK.unlink(missing_ok=True)

    print()
    if fails:
        print("[FAIL] " + "; ".join(fails))
        return 1
    print("[PASS] HR-59 反例复验：删 id → RED(exit=1) 且指名 P07；原样/还原 → GREEN(exit=0)。P04 集合比对真能拦。")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
