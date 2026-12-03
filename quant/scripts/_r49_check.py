# -*- coding: utf-8 -*-
"""r49 验收小工具：把两条「一句话就能验」的判据收成真命令，别再用内联引号。

用法：
  .venv/Scripts/python.exe scripts/_r49_check.py r41    # r41 清账后的 G27 判定
  .venv/Scripts/python.exe scripts/_r49_check.py hr77   # HR-77 证据三键 + 轮转轮次
退出码：0 = 符合预期；1 = 不符合
"""
from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path

QUANT = Path(__file__).resolve().parent.parent
SD = QUANT / "state" / "loop"


def _load_gate():
    spec = importlib.util.spec_from_file_location("g", QUANT / "accept" / "_loop_gate.py")
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def check_r41() -> int:
    m = _load_gate()
    d = json.loads((SD / "result_41.json").read_text(encoding="utf-8-sig"))
    wl = json.loads((SD / "gate_whitelist.json").read_text(encoding="utf-8-sig"))
    v, det = m.g27_judge(d["closed"], None, [], d.get("closed_count"), whitelist=wl)
    print("G27 on r41:", v, "| closed=%d closed_count=%s" % (len(d["closed"]), d.get("closed_count")))
    print(det)
    ok = (v == "PASS" and len(d["closed"]) == d.get("closed_count") == 15)
    return 0 if ok else 1


def check_hr77() -> int:
    d = json.loads((SD / "human_rulings.json").read_text(encoding="utf-8-sig"))
    r = {x["id"]: x for x in d["rulings"]}["HR-77"]
    ev = r.get("evidence") or {}
    keys = sorted(ev)
    rot = json.loads((SD / "hrfed_rotation.json").read_text(encoding="utf-8-sig"))
    rnd = rot["last_carded_round"].get("HR-77")
    print("HR-77 evidence keys:", keys)
    print("hrfed_rotation HR-77 =", rnd)
    ok = all(k in ev for k in ("cmd", "produced_files", "rotation_defect")) and rnd == 41
    print("PASS" if ok else "FAIL")
    return 0 if ok else 1


def check_coverage() -> int:
    """看板验收的覆盖结论（供 evidence 引用；不为它再写一条内联引号命令）。"""
    d = json.loads((QUANT / "state" / "board_verify" / "round49.json").read_text(encoding="utf-8-sig"))
    st = d["stats"]
    pp = st["plugin_pages"]
    print("pages %d/%d" % (st["pages_ok"], st["pages_total"]))
    print("shots %d/%d" % (sum(1 for s in st["shots"] if s["ok"]), len(st["shots"])))
    print("shot_coverage", pp.get("shot_coverage"), "shot_missing", pp.get("shot_missing"))
    print("hard_fail", len(d.get("hard_fail") or []))
    ok = (st["pages_ok"] == st["pages_total"] == 10
          and pp.get("shot_coverage", {}).get("verdict") == "PASS"
          and not pp.get("shot_missing")
          and not (d.get("hard_fail") or []))
    print("PASS" if ok else "FAIL")
    return 0 if ok else 1


def check_focus() -> int:
    """参数反查三态的机器断言（一条命令说清，别再拼引号）。"""
    sys.path.insert(0, str(QUANT / "ui"))
    from api import trace_api  # noqa: E402

    f1 = trace_api.get_trace({"run_id": "PT-R45-002-bad-default-total-asset",
                              "p": "total_asset"})["focused"]
    f2 = trace_api.get_trace({"run_id": "PT-R34-001-normal", "p": "total_asset"})["focused"]
    f3 = trace_api.get_trace({"run_id": "PT-R45-002-bad-default-total-asset",
                              "p": "no.such.param"})["focused"]
    a = (f1["run_time_default"], f1["yaml_default_now"], f1["yaml_changed_since_run"], bool(f1["note"]))
    b = (f2["run_time_default"], f2["yaml_default_now"], f2["yaml_changed_since_run"], f2["note"])
    c = (f3["recorded"], bool(f3.get("entries")), "未记录" in str(f3.get("message")))
    print("① 改过的参数 (run_time_default, yaml_now, changed, note?) =", a)
    print("② 未改过的参数 (run_time_default, yaml_now, changed, note) =", b)
    print("③ 不存在的参数 (recorded, has_entries, 未记录字样) =", c)
    ok = (a == (5000, 100000, True, True) and b[2] is False and b[3] is None
          and c == (False, False, True))
    print("PASS" if ok else "FAIL")
    return 0 if ok else 1


if __name__ == "__main__":
    what = (sys.argv[1] if len(sys.argv) > 1 else "").strip()
    if what == "r41":
        sys.exit(check_r41())
    elif what == "hr77":
        sys.exit(check_hr77())
    elif what == "coverage":
        sys.exit(check_coverage())
    elif what == "focus":
        sys.exit(check_focus())
    print("用法: _r49_check.py r41|hr77|coverage|focus")
    sys.exit(2)
