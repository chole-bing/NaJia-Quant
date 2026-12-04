# -*- coding: utf-8 -*-
"""r57d · 两个证据检查器对账：同一批 applied=true，判出的 id 集合是否一致？

背景（为什么存在）
------------------
同一批台账数据，`check_applied_evidence.py`（严口径）与 `ruling_evidence_audit.py`
必须对同一事实给出同一结论，否则读账的人按哪边都行 = 没有判据（宪法第 1 条）。

r57c 首版对账脚本的三个 bug（本版修掉，留档防止重犯）：
  1. 读 audit 的 `doc["rows"]` —— 该脚本的 --json 从不输出 rows，永远拿到空集，
     于是「审计 0 条」是**假的 0 条**，不是真的 0 条；
  2. 严口径侧解析人类可读输出，而它默认 `--limit 20`，28 条只抓到 20 条，
     得出「20 条差异」的假数字（真实是 28）；
  3. audit 的 `--check` 已把 declared 并入 FAIL，但本脚本调的是不带 --check 的
     --json，比对的不是同一个判据。

判据对齐（r57d 现状）
----------------------
  严口径：narrative/weak/empty 全算不合格（per 证据位 → per 条目）
  审计  ：declared/no_evidence/no_cmd/contradicted 算欠账（per 条目）
  两边都以 runtime 为唯一合格档。若 id 集合不等，本脚本退出 1 并打印对称差。

用法：.venv/Scripts/python.exe scripts/reconcile_evidence_count.py
"""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

Q = Path(__file__).resolve().parent.parent
PY = str(Q / ".venv" / "Scripts" / "python.exe")


def _json_of(script: str, *extra: str) -> tuple[dict, int]:
    p = subprocess.run([PY, str(Q / "scripts" / script), *extra],
                       cwd=str(Q), capture_output=True, text=True,
                       encoding="utf-8", errors="replace")
    txt = (p.stdout or "").strip()
    i = txt.find("{")
    if i < 0:
        raise SystemExit("[FATAL] %s 没吐 JSON：%s" % (script, txt[-300:]))
    # --check 会在 JSON 后面追加一行人类可读结论，json.loads 会报 Extra data；
    # 用 raw_decode 只吃第一个完整 JSON 对象，尾巴留给人看。
    doc, _end = json.JSONDecoder().raw_decode(txt[i:])
    return doc, p.returncode


def main() -> int:
    # 严口径：--json 直接给 bad_ids（narrative/weak/empty 的并集），绕开 --limit 截断。
    s, rc1 = _json_of("check_applied_evidence.py", "--json")
    # 审计：--json + --check，declared 并进欠账后 --check 的退出码才是真判据；
    # id 级集合取 bad_ids ∪ declared_ids。
    a, rc2 = _json_of("ruling_evidence_audit.py", "--json", "--check")
    s_ids = set(s.get("bad_ids") or [])
    a_ids = set(a.get("bad_ids") or []) | set(a.get("declared_ids") or [])
    print("严口径 check_applied_evidence.py : %d 条  exit=%d" % (len(s_ids), rc1))
    print("审计   ruling_evidence_audit.py : %d 条  exit=%d" % (len(a_ids), rc2))
    only_s, only_a = sorted(s_ids - a_ids), sorted(a_ids - s_ids)
    if only_s:
        print("  只在严口径里：%s" % only_s)
    if only_a:
        print("  只在审计里  ：%s" % only_a)
    same = not only_s and not only_a
    print("RESULT: %s" % ("一致（同一批 id，判据已对齐）" if same
                          else "不一致（同一事实两套判据，必须对齐）"))
    return 0 if same else 1


if __name__ == "__main__":
    sys.exit(main())
