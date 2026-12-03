# coding: utf-8
"""结构闸门 `_loop_gate.py` 的坏输入固化用例（ruling_6 DR6-02 = A）。

存在理由
--------------------------------------------------------------------------
G11/G12/G13/G14 是 2026-11-24 22:39 那次**没走会签**的改动（R5-01）。当轮审核方手工
注入坏输入，看到四个闸门确实变红；但仓库里没有留下任何一条用例——下一个人改坏了
不会有人知道，「红过」只是一次口头记忆。本文件把四组坏输入固化成可重跑的断言：

    G11  terminal 状态没有前轮史证          → 必须 FAIL
    G12  recheck 判 still_open 但没进熔断计数 → 必须 FAIL
    G13  heartbeat_at 超前当前时刻           → 必须 FAIL
    G14  熔断豁免给了 escalate=L1 的条目      → 必须 FAIL
    干净输入（同样四门）                      → 都不许 FAIL（防「永远红」）

实现方式：`_loop_gate.py` 支持 `--state-dir`，所以每条用例在临时目录里造一份最小
state 集，跑真脚本、读它自己的 JSON 输出。不 mock 判定逻辑，改坏了用例会真红。
"""
from __future__ import annotations

import json
import subprocess
import sys
import tempfile
from datetime import datetime, timedelta
from pathlib import Path

GATE = Path(__file__).with_name("_loop_gate.py")


def _write(tmp: Path, name: str, doc) -> None:
    (tmp / name).write_text(json.dumps(doc, ensure_ascii=False, indent=2), encoding="utf-8")


def _base(tmp: Path) -> None:
    """一套「四门都不该红」的最小 state。"""
    _write(tmp, "issues_1.json", {
        "round": 1,
        "issues": [{"id": "R1-01", "level": "L1", "status": "open",
                    "escalate": "L1", "ask": ""}],
    })
    _write(tmp, "result_1.json", {
        "closed": [{"id": "R1-01"}], "partial": [], "deferred": [], "rejected_by_dev": [],
    })
    _write(tmp, "recheck_1.json", {"items": []})
    _write(tmp, "loop_state.json", {"consecutive_open": {}, "frozen_disposition": {}})


def _run(tmp: Path) -> dict[str, str]:
    out = tmp / "_gate_out.json"
    subprocess.run(
        [sys.executable, str(GATE), "--round", "1", "--state-dir", str(tmp),
         "--json", str(out)],
        capture_output=True, text=True, encoding="utf-8", errors="replace",
        env=None, check=False,
    )
    doc = json.loads(out.read_text(encoding="utf-8"))
    return {c["id"]: c["verdict"] for c in doc["checks"]}


def _case(mutate) -> dict[str, str]:
    with tempfile.TemporaryDirectory(prefix="loopgate_") as d:
        tmp = Path(d)
        _base(tmp)
        mutate(tmp)
        return _run(tmp)


def _g11_bad(tmp: Path) -> None:
    _write(tmp, "issues_1.json", {
        "round": 1,
        "issues": [{"id": "R1-01", "level": "L1", "status": "closed_by_dev",
                    "escalate": "L1", "ask": ""}],
    })
    _write(tmp, "result_1.json", {
        "closed": [], "partial": [], "deferred": [], "rejected_by_dev": [],
    })


def _g12_bad(tmp: Path) -> None:
    _write(tmp, "recheck_1.json", {"items": [{"id": "R1-01", "verdict": "still_open"}]})
    _write(tmp, "loop_state.json", {"consecutive_open": {"R9-99": 1},
                                    "frozen_disposition": {}})


def _g13_bad(tmp: Path) -> None:
    ahead = (datetime.now().astimezone() + timedelta(hours=2)).isoformat(timespec="seconds")
    _write(tmp, "loop_state.json", {"consecutive_open": {},
                                    "frozen_disposition": {},
                                    "heartbeat_at": ahead})


def _g14_bad(tmp: Path) -> None:
    _write(tmp, "loop_state.json", {
        "consecutive_open": {"R1-01": 3},
        "frozen_disposition": {"R1-01": {"issue_ref": "Q99"}},
    })


def _g15_bad(tmp: Path) -> None:
    """DR11-03=A：status 写成 00 §2.1 里不存在的值（done），G15 必须拦。"""
    _write(tmp, "issues_1.json", {
        "round": 1,
        "issues": [{"id": "R1-01", "level": "L1", "status": "done",
                    "escalate": "L1", "ask": ""}],
    })


def _selftest() -> list[tuple[str, bool, str]]:
    res: list[tuple[str, bool, str]] = []

    def check(name: str, cond: bool, detail: str = "") -> None:
        res.append((name, bool(cond), detail))

    clean = _case(lambda _t: None)
    check("干净 input 下 G11–G15 均不 FAIL（用例不是永远红）",
          all(clean.get(g) != "FAIL" for g in ("G11", "G12", "G13", "G14", "G15")),
          f"G11={clean.get('G11')} G12={clean.get('G12')} "
          f"G13={clean.get('G13')} G14={clean.get('G14')} G15={clean.get('G15')}")

    c11 = _case(_g11_bad)
    check("G11 坏输入（terminal 无前轮史证）必须 FAIL", c11.get("G11") == "FAIL",
          f"G11={c11.get('G11')}")

    c12 = _case(_g12_bad)
    check("G12 坏输入（still_open 未计入熔断计数）必须 FAIL", c12.get("G12") == "FAIL",
          f"G12={c12.get('G12')}")

    c13 = _case(_g13_bad)
    check("G13 坏输入（heartbeat_at 超前 2 小时）必须 FAIL", c13.get("G13") == "FAIL",
          f"G13={c13.get('G13')}")

    c14 = _case(_g14_bad)
    check("G14 坏输入（L1 条目拿到熔断豁免）必须 FAIL", c14.get("G14") == "FAIL",
          f"G14={c14.get('G14')}")

    c15 = _case(_g15_bad)
    check("G15 坏输入（status=done 不在 00 §2.1 枚举）必须 FAIL", c15.get("G15") == "FAIL",
          f"G15={c15.get('G15')}")

    return res


if __name__ == "__main__":
    rows = _selftest()
    for name, ok, detail in rows:
        print(("PASS " if ok else "FAIL ") + name + (f"  [{detail}]" if detail else ""))
    raise SystemExit(0 if all(ok for _, ok, _ in rows) else 1)
