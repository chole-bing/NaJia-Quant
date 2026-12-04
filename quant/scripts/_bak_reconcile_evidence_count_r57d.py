# -*- coding: utf-8 -*-
"""r57c · 两个证据检查器对账：同一批 applied=true，结论是否一致？

背景：同一批数据，`check_applied_evidence.py` 判「不合格 N 条」，`ruling_evidence_audit.py`
判「bad_total M 条」。N 与 M 若不同，读账的人按哪边都行，等于没有判据（宪法第 1 条）。
r57c 已把 audit 的 `declared` 并入 --check 的 FAIL 条件，这里做**同一时刻的 id 级对账**：
两侧的 id 集合必须逐条相同，否则打印对称差。

用法：.venv/Scripts/python.exe scripts/reconcile_evidence_count.py
"""
from __future__ import annotations

import io
import json
import subprocess
import sys
from pathlib import Path

Q = Path(__file__).resolve().parent.parent
PY = str(Q / ".venv" / "Scripts" / "python.exe")


def strict_ids() -> set[str]:
    """check_applied_evidence.py：narrative/weak/empty 都算不合格（严口径）。"""
    p = subprocess.run([PY, str(Q / "scripts" / "check_applied_evidence.py")],
                       cwd=str(Q), capture_output=True, text=True,
                       encoding="utf-8", errors="replace")
    ids = set()
    for line in (p.stdout or "").splitlines():
        s = line.strip()
        if s.startswith("- ") and "[" in s:
            ids.add(s[2:].split()[0])
    return ids, p.returncode


def audit_ids() -> set[str]:
    """ruling_evidence_audit.py --json：class != runtime 的全部算欠账（r57c 收紧后）。"""
    p = subprocess.run([PY, str(Q / "scripts" / "ruling_evidence_audit.py"), "--json"],
                       cwd=str(Q), capture_output=True, text=True,
                       encoding="utf-8", errors="replace")
    txt = (p.stdout or "").strip()
    i = txt.find("{")
    if i < 0:
        raise SystemExit("[FATAL] 审计脚本没吐 JSON：%s" % txt[-300:])
    doc = json.loads(txt[i:])
    rows = doc.get("rows") or []
    return {r["id"] for r in rows
            if r.get("class") not in ("runtime",) and not str(r.get("id", "")).startswith("--")}, p.returncode


def main() -> int:
    s, rc1 = strict_ids()
    a, rc2 = audit_ids()
    print("严口径 check_applied_evidence.py : %d 条  exit=%d" % (len(s), rc1))
    print("审计   ruling_evidence_audit.py : %d 条  exit=%d" % (len(a), rc2))
    only_s, only_a = sorted(s - a), sorted(a - s)
    if only_s:
        print("  只在严口径里：%s" % only_s)
    if only_a:
        print("  只在审计里  ：%s" % only_a)
    same = not only_s and not only_a
    print("RESULT: %s（%s）" % ("一致" if same else "不一致",
                               "同一批 id" if same else "同一事实两套判据，必须对齐"))
    return 0 if same else 1


if __name__ == "__main__":
    sys.exit(main())
