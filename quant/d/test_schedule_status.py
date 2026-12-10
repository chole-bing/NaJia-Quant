# -*- coding: utf-8 -*-
"""d.schedule 状态判定反例测试（B 路 内部编号 修复的固化用例）。

两条被修复的真 bug（人/探针都没抓到，见 evidence_r39_agentB.json）：
1. `_latest_pipeline()` 只排除 *.acceptD.json，把 `_integrity.json` 登记账本
   当成"最新流水线"，对外报 as_of=_integrity（不存在的日期）。
2. `status()` 只要 state 文件存在就记 DONE，哪怕九步里 chain failed、accept skipped
   —— "有产物 = 绿"，与 P06 探针同一类病。

本测试用临时目录注入可控 state，与当天真实数据解耦，任何一天跑结论一致。
    python -m d.test_schedule_status
"""
from __future__ import annotations

import json
import sys
import tempfile
from datetime import datetime
from pathlib import Path

from d import schedule as S


def _write_state(d: Path, name: str, statuses: list[str]) -> None:
    steps = [{"key": f"k{i}", "status": st} for i, st in enumerate(statuses)]
    (d / name).write_text(
        json.dumps({"as_of": name[:-5], "updated_at": "T", "steps": steps}, ensure_ascii=False),
        encoding="utf-8",
    )


def _run(tmp: Path) -> list[tuple[str, bool, str]]:
    orig = S.PIPE_DIR
    S.PIPE_DIR = tmp
    try:
        res: list[tuple[str, bool, str]] = []
        # 从权威日历取一个真实交易日，避免探针日期落在节假日被判 NOT_DUE。
        from d import trade_cal as tc
        cal = tc.load()
        probe_day = next(d for d in sorted(cal.days) if cal.is_trade_day(d))
        dname = probe_day.isoformat()
        dfile = dname + ".json"
        now = datetime(probe_day.year, probe_day.month, probe_day.day, 16, 0)

        # ---- 反例 1：登记账本不得当最新流水线 ----
        _write_state(tmp, dfile, ["ok"] * 9)
        (tmp / "_integrity.json").write_text('{"accepted":{}}', encoding="utf-8")
        (tmp / "ALERT_9999-01-01.json").write_text('{"kind":"MISSED"}', encoding="utf-8")
        lp = S._latest_pipeline()
        res.append(("反例1 排除登记账本/告警",
                    lp is not None and lp[0] == dname,
                    f"latest={lp}（旧版会报 _integrity）"))

        # ---- 反例 2：有产物但 chain failed → INCOMPLETE，不许 DONE ----
        _write_state(tmp, dfile, ["ok"] * 7 + ["failed", "skipped"])
        s = S.status(now=now)
        res.append(("反例2 有产物≠全绿 → INCOMPLETE",
                    s["verdict"] == "INCOMPLETE" and s["step_health"]["failed"] == 1,
                    f"verdict={s['verdict']} health={s['step_health']}（旧版会报 DONE）"))

        # ---- 正例：九步全 ok → DONE（确保没把绿的也误伤）----
        _write_state(tmp, dfile, ["ok"] * 9)
        s2 = S.status(now=now)
        res.append(("正例 九步全 ok → DONE",
                    s2["verdict"] == "DONE",
                    f"verdict={s2['verdict']} health={s2['step_health']}"))
        return res
    finally:
        S.PIPE_DIR = orig


def main() -> int:
    with tempfile.TemporaryDirectory(prefix="sched_status_") as td:
        rows = _run(Path(td))
    for name, ok, detail in rows:
        print(f"{'PASS' if ok else 'FAIL'} | {name} | {detail}")
    n = sum(1 for _, ok, _ in rows if ok)
    print(f"\n{n}/{len(rows)} PASS")
    return 0 if n == len(rows) else 1


if __name__ == "__main__":
    sys.exit(main())
