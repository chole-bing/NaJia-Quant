# -*- coding: utf-8 -*-
"""d/verify/streak.py 的反例测试。

全部用临时目录 + 手工构造的 Calendar（不联网、不碰真实 state/pipeline），
覆盖五类反例：缺文件 / 步骤失败 / skipped / 步骤不全 / 非交易日文件混入。
跑法：./.venv/Scripts/python.exe -m d.verify.test_streak   （exit 0 = 全过）
"""
from __future__ import annotations

import datetime as dt
import json
import sys
import tempfile
from pathlib import Path

from d.trade_cal import Calendar
from d.verify.streak import TARGET, day_report, streak

ROOT = Path(__file__).resolve().parents[2]

# 测试用交易日历：2026-11-25(三) 26(四) 27(五) 30(一)，28/29 为周末——与真实日历一致
TRADE_DAYS = [dt.date(2026, 11, 25), dt.date(2026, 11, 26),
              dt.date(2026, 11, 27), dt.date(2026, 11, 30)]
CAL = Calendar(days=TRADE_DAYS, source="test-fixed")

KEYS = ["probe", "flow", "ingest", "events", "breadth",
        "factors", "config", "chain", "accept"]


def _write_state(state_dir: Path, as_of: str, statuses: dict[str, str]) -> None:
    steps = [{"key": k, "name": k, "status": statuses.get(k, "ok")}
             for k in KEYS if k in statuses or True]
    # statuses 未给出的键默认 ok
    for s in steps:
        s["status"] = statuses.get(s["key"], "ok")
    payload = {"as_of": as_of, "updated_at": "2026-11-30T17:00:00", "steps": steps}
    (state_dir / f"{as_of}.json").write_text(
        json.dumps(payload, ensure_ascii=False), encoding="utf-8")


def _all_ok(statuses: dict[str, str] | None = None) -> dict[str, str]:
    base = {k: "ok" for k in KEYS}
    if statuses:
        base.update(statuses)
    return base


def _fresh_dir() -> tuple[Path, "tempfile.TemporaryDirectory"]:
    tmp = tempfile.TemporaryDirectory(prefix="streak_test_")
    return Path(tmp.name), tmp


def t1_three_trade_days_all_ok_across_weekend() -> None:
    """30/27/26 三天全 ok（周末无文件）→ streak=3、met=True；周末文件被忽略。"""
    d, tmp = _fresh_dir()
    with tmp:
        _write_state(d, "2026-11-30", _all_ok())
        _write_state(d, "2026-11-27", _all_ok())
        _write_state(d, "2026-11-26", _all_ok())
        # 反例素材：周六的 state 文件混在里面，绝不能计入
        (d / "2026-11-28.json").write_text("{}", encoding="utf-8")
        res = streak(state_dir=d, cal=CAL, upto="2026-11-30")
        assert res["streak"] == 3, f"streak 应为 3，实为 {res['streak']}"
        assert res["met"] is True
        assert res["break"] is None
        assert [w["date"] for w in res["ignored_non_trade_days"]] == ["2026-11-28"], \
            f"周六文件应列入 ignored，实为 {res['ignored_non_trade_days']}"


def t2_missing_day_file_breaks_streak() -> None:
    """27 号缺 state 文件 → streak 只数到 30 号那天（=1），断点=missing_state。"""
    d, tmp = _fresh_dir()
    with tmp:
        _write_state(d, "2026-11-30", _all_ok())
        _write_state(d, "2026-11-26", _all_ok())   # 27 缺失，26 白跑
        res = streak(state_dir=d, cal=CAL, upto="2026-11-30")
        assert res["streak"] == 1, f"streak 应为 1，实为 {res['streak']}"
        assert res["met"] is False
        assert res["break"]["reason"] == "missing_state"
        assert res["break"]["date"] == "2026-11-27"


def t3_skipped_step_is_not_ok() -> None:
    """某天 flow=skipped（补历史日必 skip）→ 该天不达标，streak 停。"""
    d, tmp = _fresh_dir()
    with tmp:
        _write_state(d, "2026-11-30", _all_ok())
        _write_state(d, "2026-11-27", _all_ok({"flow": "skipped", "ingest": "skipped"}))
        res = streak(state_dir=d, cal=CAL, upto="2026-11-30")
        assert res["streak"] == 1, f"skipped 不算 ok，streak 应为 1，实为 {res['streak']}"
        assert res["break"]["date"] == "2026-11-27"
        assert res["break"]["non_ok_steps"] == {"flow": "skipped", "ingest": "skipped"}


def t4_partial_state_file_fewer_steps() -> None:
    """只落了 1 步的 state 文件（11-28 真实事故的形态）→ 不达标。"""
    d, tmp = _fresh_dir()
    with tmp:
        (d / "2026-11-27.json").write_text(json.dumps({
            "as_of": "2026-11-27", "updated_at": "2026-11-29T21:28:00",
            "steps": [{"key": "config", "name": "配置闸门", "status": "ok"}],
        }, ensure_ascii=False), encoding="utf-8")
        rep = day_report("2026-11-27", d, KEYS)
        assert rep["ok"] is False
        assert rep["reason"] == "steps_not_all_ok"
        assert len(rep["missing_steps"]) == 8, \
            f"九步缺八步，实为 {rep['missing_steps']}"


def t5_non_trade_day_never_evaluated() -> None:
    """upto 是周六：latest/upto 非交易日时从上一个交易日判定，周六文件不影响。"""
    d, tmp = _fresh_dir()
    with tmp:
        _write_state(d, "2026-11-27", _all_ok())
        (d / "2026-11-28.json").write_text("{}", encoding="utf-8")  # 周六
        res = streak(state_dir=d, cal=CAL, upto="2026-11-28")
        assert res["upto"] == "2026-11-28"
        assert res["streak"] == 1, f"应只判 27 号交易日，streak=1，实为 {res['streak']}"
        assert res["days"][0]["date"] == "2026-11-27"


def t6_failed_step_counts() -> None:
    """failed 同样不算 ok。"""
    d, tmp = _fresh_dir()
    with tmp:
        _write_state(d, "2026-11-30", _all_ok({"accept": "failed"}))
        res = streak(state_dir=d, cal=CAL, upto="2026-11-30")
        assert res["streak"] == 0 and res["met"] is False
        assert res["break"]["non_ok_steps"] == {"accept": "failed"}


TESTS = [t1_three_trade_days_all_ok_across_weekend,
         t2_missing_day_file_breaks_streak,
         t3_skipped_step_is_not_ok,
         t4_partial_state_file_fewer_steps,
         t5_non_trade_day_never_evaluated,
         t6_failed_step_counts]


def main() -> int:
    n_fail = 0
    for t in TESTS:
        try:
            t()
            print(f"  PASS {t.__name__}")
        except AssertionError as e:
            n_fail += 1
            print(f"  FAIL {t.__name__}: {e}")
    print(f"合计 {len(TESTS) - n_fail}/{len(TESTS)} 通过（TARGET={TARGET}）")
    return 1 if n_fail else 0


if __name__ == "__main__":
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:                            # noqa: BLE001
        pass
    sys.exit(main())
