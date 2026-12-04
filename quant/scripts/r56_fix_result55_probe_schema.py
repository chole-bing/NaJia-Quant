# -*- coding: utf-8 -*-
"""r56 · 修 result_55.probe 的形态错误：`red` 写成了计数（0），判据要的是**编号数组**（[]）。

现象（P04 第二次红，就在上一条修完之后）
--------------------------------------
    result_55.probe = {"exit":0,"total":27,"green":27,"red":0,"blocked":0,...}
    P04 判据：`result.probe.red` 必须是数组，且集合 == probe_report_55 的 red 集合（[]）
    → 实际拿到 `0`（int），判「不可判」RED。

根因（这才是要记住的）
--------------------
result_55 不是用 `scripts/make_result_mechanical.py` 生成的，而是 `scripts/_r55_write_result.py`
这个一次性脚本手写的，里面写的是 `"red": probe.get("red")`——取的是 probe_report 顶层的
**计数**，不是 results[] 里 verdict==RED 的 **编号列表**。
而协议明写「closed/closed_count/active_minutes/probe.red 必须机械汇总，禁止手填」。
**一次性脚本 = 手填的变体**：它绕过了唯一机械入口，还长得像自动化。

改法
----
  · 从 probe_report_55.json 重新机械汇总 red/blocked/green/total/exit；
  · 写 corrections[] 点名根因（ad-hoc writer 绕过 make_result_mechanical.py）；
  · 备份 + 锁 + 原子写 + 回读。

用法：python scripts/r56_fix_result55_probe_schema.py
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

sys.path.insert(0, str(QUANT))
from scripts.ledger_io import update_json  # noqa: E402


def main() -> int:
    rp, pp = SD / "result_55.json", SD / "probe_report_55.json"
    if not (rp.is_file() and pp.is_file()):
        print("[FATAL] 缺 result_55.json 或 probe_report_55.json")
        return 1
    pdoc = json.loads(pp.read_text(encoding="utf-8-sig"))
    res = pdoc.get("results") or []

    def ids(v):
        return [r.get("probe") for r in res if r.get("verdict") == v]

    red, blocked, green = ids("RED"), ids("BLOCKED"), ids("GREEN")
    exit_code = 1 if red else (2 if blocked else 0)
    want = {"exit": exit_code, "total": len(res), "green": len(green),
            "red": red, "blocked": blocked, "src": "state/loop/probe_report_55.json"}

    cur = json.loads(rp.read_text(encoding="utf-8-sig")).get("probe")
    if cur == want:
        print("[SKIP] result_55.probe 已合规：%s" % json.dumps(cur, ensure_ascii=False)[:200])
        return 0
    print("[before] %s" % json.dumps(cur, ensure_ascii=False)[:300])
    print("[after ] %s" % json.dumps(want, ensure_ascii=False)[:300])

    ARCHIVE.mkdir(parents=True, exist_ok=True)
    bak = ARCHIVE / ("result_55_before_probe_fix_%s.json" % datetime.now().strftime("%Y%m%dT%H%M%S"))
    shutil.copy2(rp, bak)
    print("[backup] %s" % bak)

    now = datetime.now().astimezone().isoformat(timespec="seconds")

    def mutate(d):
        d["probe"] = want
        d.setdefault("corrections", []).append({
            "at": now,
            "by": "自动化 r56 · scripts/r56_fix_result55_probe_schema.py",
            "what": "result_55.probe.red/blocked 由计数(int)改为编号数组，按 probe_report_55 机械重算",
            "why": "P04 RED：判据要求数组，实测拿到 0（int）",
            "root_cause": "result_55 由一次性脚本 scripts/_r55_write_result.py 手写，"
                          "取的是 probe_report 顶层计数而非 results[].probe 编号列表，"
                          "绕过了唯一机械入口 scripts/make_result_mechanical.py",
            "evidence": "python scripts/probes/p04_ledger_reconcile.py",
        })

    update_json(rp, mutate, round_no=56, actor="r56_fix_result55_probe_schema")
    back = json.loads(rp.read_text(encoding="utf-8-sig")).get("probe")
    ok = isinstance(back.get("red"), list) and back.get("total") == want["total"]
    print("[readback] %s → %s" % (json.dumps(back, ensure_ascii=False)[:200],
                                  "PASS" if ok else "FAIL"))
    print("RESULT: %s" % ("PASS" if ok else "FAIL"))
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
