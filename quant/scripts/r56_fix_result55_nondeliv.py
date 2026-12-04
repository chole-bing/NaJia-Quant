# -*- coding: utf-8 -*-
"""r56 · 修 result_55 的「非交付条目混进闭环数」（P04 红灯的根因）。

现象（第 56 轮探针 P04，RED）
-----------------------------
    recheck_55 判 closed 14 条 → 其中 `RULING-EVIDENCE-AUDIT` 按 G27 同一判据
    （`-AUDIT` = 审计镜像条）**不是可交付闭环** → 可交付 13 条；
    而 result_55.closed_count = 14、closed 数组 14 条。
    → 两本账各说各话，min_per_close 也随之被算低（19.1/14=1.36 vs 19.1/13=1.47）。

为什么不是改探针
----------------
P04 已经 import 了闸门的 `_NONDELIV_PREFIX`（r49 的假红就是这么修的）。
这次红的是**账**，不是判据：结果账里确实多记了一条不该进闭环的审计镜像。

改法（留痕，不改历史 issues）
------------------------
  · `closed` 里移出 `RULING-EVIDENCE-AUDIT` → 放进 `audit_mirrors`（保留，不删）；
  · `closed_count` / `distinct_close_count` 14 → 13；
  · `min_per_close` 由 `active_minutes / closed_count` 重算（不手填数字）；
  · 写 `corrections[]` 记录改了什么、为什么、什么时候、依据哪条探针；
  · 先备份到 E:\\_NAJIA_ARCHIVE，走 ledger_io 锁 + 原子写，写完回读。

用法：python scripts/r56_fix_result55_nondeliv.py
"""
from __future__ import annotations

import json
import shutil
import sys
from datetime import datetime
from pathlib import Path

QUANT = Path(__file__).resolve().parents[1]
SD = QUANT / "state" / "loop"
ARCHIVE = Path("E:/_NAJIA_ARCHIVE")
TARGET = "RULING-EVIDENCE-AUDIT"

sys.path.insert(0, str(QUANT))
from scripts.ledger_io import update_json  # noqa: E402


def main() -> int:
    p = SD / "result_55.json"
    if not p.is_file():
        print("[FATAL] 缺 %s" % p)
        return 1
    before = json.loads(p.read_text(encoding="utf-8-sig"))
    closed = list(before.get("closed") or [])
    if TARGET not in closed:
        print("[SKIP] %s 已不在 closed 里（closed=%d）——本轮无改动" % (TARGET, len(closed)))
        return 0

    ARCHIVE.mkdir(parents=True, exist_ok=True)
    bak = ARCHIVE / ("result_55_before_r56_%s.json" % datetime.now().strftime("%Y%m%dT%H%M%S"))
    shutil.copy2(p, bak)
    print("[backup] %s" % bak)

    now = datetime.now().astimezone().isoformat(timespec="seconds")

    def mutate(d):
        cl = list(d.get("closed") or [])
        if TARGET not in cl:
            return
        cl.remove(TARGET)
        d["closed"] = cl
        d["closed_count"] = len(cl)
        d["distinct_close_count"] = len(cl)
        d.setdefault("audit_mirrors", []).append({
            "id": TARGET,
            "why_not_deliverable": "按 G27 判据（id 含 -AUDIT）属审计镜像条，不是可交付闭环；P04 与闸门共用同一判据",
            "moved_at": now,
        })
        am = d.get("active_minutes")
        if isinstance(am, (int, float)) and cl:
            d["min_per_close"] = round(float(am) / len(cl), 2)
        d.setdefault("corrections", []).append({
            "at": now,
            "by": "自动化 r56 · scripts/r56_fix_result55_nondeliv.py",
            "what": "closed 里的 %s 移入 audit_mirrors；closed_count 14→%d；min_per_close 按 active_minutes/closed_count 重算" % (TARGET, len(cl)),
            "why": "探针 P04 RED：recheck 可交付 13 条 vs result.closed_count 14 条",
            "evidence": "python scripts/probes/p04_ledger_reconcile.py",
        })

    update_json(p, mutate, round_no=56, actor="r56_fix_result55_nondeliv")

    back = json.loads(p.read_text(encoding="utf-8-sig"))
    ok = (TARGET not in (back.get("closed") or [])
          and back.get("closed_count") == 13
          and back.get("audit_mirrors"))
    print("[readback] closed_count=%r 数组=%d audit_mirrors=%d min_per_close=%r → %s"
          % (back.get("closed_count"), len(back.get("closed") or []),
             len(back.get("audit_mirrors") or []), back.get("min_per_close"),
             "PASS" if ok else "FAIL"))
    print("RESULT: %s" % ("PASS" if ok else "FAIL"))
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
