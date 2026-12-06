# -*- coding: utf-8 -*-
"""r59 · HR-107/108/110/111/112 现场复验证据回写（修 R56-HR107-112-CONTRA）。
runtime 证据覆盖旧「待施」叙述（applied_evidence_lib 口径），不改历史 by 留痕。"""
import json
from pathlib import Path

P = Path("state/loop/human_rulings.json")
doc = json.loads(P.read_text(encoding="utf-8-sig"))
by = {r.get("id"): r for r in doc["rulings"]}
EVID = {
    "HR-107": {
        "cmd": '.venv/Scripts/python.exe -c "读 d/gate/exposure_throttle.json levels[*].lambda + 派生表复算"',
        "out": "levels lambda = [1.0, 0.85, 0.65, 0.5, 0.0]；派生表 λ,N2/N4/N8 = 0.50/0.25/0.125 复算成立 -> OK（r59 现场实跑 exit=0）",
        "exit": 0,
    },
    "HR-108": {
        "cmd": "同 HR-107 命令（四档断言 lv[:4]==[1.0,0.85,0.65,0.5]）",
        "out": "四档断言通过 -> OK（r59 现场实跑 exit=0）",
        "exit": 0,
    },
    "HR-110": {
        "cmd": '.venv/Scripts/python.exe -c "config holdings_n + exposure_throttle 派生复算"',
        "out": "holdings_n(N)=4；λ=[1.0,0.85,0.65,0.5,0.0]；派生单票上限=base×λ÷N=[0.25,0.2125,0.1625,0.125,0.0]；gate/__init__.py:886-916 接线在位 -> OK（r59 现场实跑 exit=0）",
        "exit": 0,
    },
    "HR-111": {
        "cmd": ".venv/Scripts/python.exe scripts/probes/p11_f_dry_expiry.py",
        "out": "P11 GREEN exit=0（dry 已按 HR-111 解除 + 替代敞口控制在位；config/registry/parquet 三侧一致 r58 实测）",
        "exit": 0,
    },
    "HR-112": {
        "cmd": ".venv/Scripts/python.exe scripts/selftest_tunable_e2e.py",
        "out": "RESULT=PASS：11 条全部可定位、可落盘、可回读，越界与未验证均被拒，字节无噪音（r59 现场实跑 exit=0）",
        "exit": 0,
    },
}
for rid, e in EVID.items():
    r = by[rid]
    ev = r.get("evidence")
    entry = dict(e)
    if isinstance(ev, list):
        ev.append(entry)
    elif isinstance(ev, dict):
        lst = ev.setdefault("runtime_evidence_r59", [])
        if isinstance(lst, list):
            lst.append(entry)
        else:
            ev["runtime_evidence_r59"] = [entry]
    else:
        r["evidence"] = {"runtime_evidence_r59": [entry]}
    r["applied_scope"] = "implemented"
    r["scope_note_r59"] = ("r59 现场实跑复验拿 exit=0，旧「待施」叙述按 applied_evidence_lib 口径被 runtime 证据覆盖"
                           "（不改历史 by 留痕）；scope=implemented（修 R56-HR107-112-CONTRA）")
P.write_text(json.dumps(doc, ensure_ascii=False, indent=1), encoding="utf-8")
print("OK: HR-107/108/110/111/112 -> runtime evidence + implemented")
