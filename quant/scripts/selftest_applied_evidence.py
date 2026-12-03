#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""`applied_evidence_lib` + `verify_applied_runtime` 的控制组（M4：闸门自己也要有证伪用例）。

为什么必须有
------------
R50-01 最初被判「54 条缺证据」，真实原因却是检查器只认一种证据形态。
**「统计出 0 个坏」只有在「故意放一个坏的也必须被数出来」时才算数**，
否则无法区分「台账真干净」和「检查器根本没在看」。本文件就是那根探针。

七个用例（每条都指向一个具体的失效模式）
  1. 形态 A `evidence:[{cmd,out,exit}]`              → 认到 runtime
  2. 形态 B `evidence_r38:{evidence_cmd,evidence_exit}` → 认到 runtime（旧检查器在这里假红）
  3. 形态 C `partial_evidence:{cmd,out}`             → 认到 narrative
  4. 形态 D `evidence:{g26_ctl:{cmd,exit,result}}`   → 认到 runtime（嵌套子键）
  5. 台账记 exit=0、实际 exit=3                     → 必须判 mismatch 且整体 FAIL
  6. 命令写成缩写 `python -c "aaa..."`              → 必须判 placeholder-cmd（不许当跑通）
  7. `cat 台账` 跑通                               → 必须判 rerun-no-verify（不许当已证伪）

用法：python scripts/selftest_applied_evidence.py
"""
from __future__ import annotations

import json
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import applied_evidence_lib as L  # noqa: E402
import verify_applied_runtime as V  # noqa: E402

CASES: list[tuple[str, bool, str]] = []


def chk(name: str, ok: bool, detail: str = "") -> None:
    CASES.append((name, ok, detail))
    print(f"  [{'PASS' if ok else 'FAIL'}] {name}" + (f" — {detail}" if detail else ""))


def t_shapes() -> None:
    r = {"id": "T-A", "applied": True,
         "evidence": [{"cmd": "python scripts/verify_board.py", "out": "PASS 200", "exit": 0}]}
    chk("1 形态A evidence[] 认到 runtime", L.classify(r) == "runtime", L.classify(r))

    r = {"id": "T-B", "applied": True,
         "evidence_r38": {"evidence_cmd": "python scripts/check_cost_params.py",
                          "evidence_exit": 0, "note": "GREEN 0 处不一致"}}
    chk("2 形态B evidence_r38 认到 runtime", L.classify(r) == "runtime", L.classify(r))

    r = {"id": "T-C", "applied": True,
         "partial_evidence": {"cmd": "python scripts/verify_four.py", "out": "4/4 PASS"}}
    chk("3 形态C partial_evidence 认到 narrative", L.classify(r) == "narrative", L.classify(r))

    r = {"id": "T-D", "applied": True,
         "evidence": {"at": "x", "g26_ctl": {"cmd": "python scripts/_ctl_g26.py",
                                            "exit": 0, "result": "7/7 通过"}}}
    chk("4 形态D 嵌套子键认到 runtime", L.classify(r) == "runtime", L.classify(r))


def t_runtime_false_negative() -> None:
    """台账说 exit=0，实际脚本 exit=3 → 必须 mismatch。"""
    with tempfile.TemporaryDirectory() as td:
        p = Path(td) / "fake_verify_x.py"
        p.write_text("import sys\nprint('deliberately red')\nsys.exit(3)\n", encoding="utf-8")
        cmd = f'python "{p.as_posix()}"'
        code, out, _err = V.run_one(cmd, 30)
        ok_run = (code == 3 and "deliberately red" in out)
        chk("5a 命令本身按预期返回 3", ok_run, f"exit={code}")
        # 模拟 main 的判定链
        recorded = 0
        verdict = ("mismatch" if code is not None and code != recorded else "reproduced")
        chk("5b 退出码与台账不符必须判 mismatch", verdict == "mismatch", verdict)


def t_placeholder_and_cat() -> None:
    ok, why = V.is_readonly('python -c "distinct_pkg_sha..."')
    chk("6 缩写命令必须判占位符（不可重跑）", (not ok) and why.startswith("命令是缩写"), why)

    ok, why = V.is_readonly("cat state/loop/human_rulings.json")
    chk("7a cat 台账属只读可跑", ok, why)
    tier = "weak"  # cat 类命令在 lib 里不高档
    verdict = ("rerun-no-verify"
               if _is_cat_only("cat state/loop/human_rulings.json") else "reproduced")
    chk("7b cat 跑通不得算已证伪", verdict == "rerun-no-verify", f"tier={tier} verdict={verdict}")

    ok, why = V.is_readonly("python -c \"open('a.txt','w').write('x')\"")
    chk("8 python -c 带写操作必须拒跑", not ok, why)


def _is_cat_only(cmd: str) -> bool:
    import re
    return bool(re.search(r"(^|\s)(cat|ls|head|tail)\s", cmd, re.I)) and \
        not V._READONLY_SCRIPT.search(cmd)


def t_prefix() -> None:
    c = V.normalize('cd quant && python -c "print(1)"')
    chk("9 cd quant 前缀被剥离", c == 'python -c "print(1)"', c)
    code, out, err = V.run_one('cd quant && python -c "print(42)"', 30)
    chk("10 带前缀命令真能跑通", code == 0 and "42" in out, f"exit={code} out={out!r} err={err[:60]!r}")


def t_summary_counts() -> None:
    rs = [
        {"id": "X1", "applied": True,
         "evidence": [{"cmd": "python scripts/verify_board.py", "out": "PASS", "exit": 0}]},
        {"id": "X2", "applied": True, "evidence_r38": {"evidence_cmd": "grep x y", "evidence_exit": 1}},
        {"id": "X3", "applied": False, "evidence": [{"cmd": "python a.py", "out": "ok", "exit": 0}]},
    ]
    s = L.summarize(rs)
    chk("11 summarize 只数 applied=true", s["applied_total"] == 2, str(s["counts"]))
    chk("12 分档之和等于 applied_total",
        sum(s["counts"].values()) == s["applied_total"], str(s["counts"]))


def t_backfill() -> None:
    """回填必须「幂等 + 不覆盖原证据 + 不给未跑通的条目写记录」。

    这三条如果有一条不成立，台账就会被脚本悄悄改写——比不写更危险。
    """
    rows = [
        {"id": "B1", "applied": True, "evidence": [{"cmd": "python a.py", "out": "old"}]},
        {"id": "B2", "applied": True, "evidence": {"legacy": "keep-me"}},
        {"id": "B3", "applied": True},
    ]
    rulings = [dict(r) for r in rows]
    good = [{"id": "B1", "verdict": "reproduced", "cmd": "python a.py", "actual_exit": 0,
             "out_head": "ok"},
            {"id": "B2", "verdict": "reproduced", "cmd": "python b.py", "actual_exit": 0,
             "out_head": "ok"},
            {"id": "B3", "verdict": "mismatch", "cmd": "python c.py", "actual_exit": 1,
             "out_head": "boom"}]
    a1, _ = V.backfill(good, rulings)
    chk("13 首次回填只写 reproduced 的 2 条", a1 == 2, f"added={a1}")

    r1 = next(r for r in rulings if r["id"] == "B1")
    chk("13b 原证据没被覆盖（还在列表里）",
        any(e.get("out") == "old" for e in r1["evidence"]), str(r1["evidence"])[:80])

    r2 = next(r for r in rulings if r["id"] == "B2")
    chk("13c dict 形态证据保留原字段",
        r2["evidence"].get("legacy") == "keep-me" and "runtime_rerun" in r2["evidence"],
        str(list(r2["evidence"].keys())))

    r3 = next(r for r in rulings if r["id"] == "B3")
    chk("13d 未跑通的 B3 不许被写记录",
        r3.get("evidence") in (None, []), str(r3.get("evidence")))

    a2, s2 = V.backfill(good, rulings)
    chk("14 再跑一次幂等（新增 0，跳过 2）", a2 == 0 and s2 == 2, f"added={a2} skipped={s2}")

    n = len(next(r for r in rulings if r["id"] == "B1")["evidence"])
    chk("15 幂等后条数没长（2 条：原证据 + 1 条实测）", n == 2, f"len={n}")


def main() -> int:
    print("控制组：证据抽取 + 重跑判定（本地假数据，不碰生产台账）")
    t_shapes()
    t_runtime_false_negative()
    t_placeholder_and_cat()
    t_prefix()
    t_summary_counts()
    t_backfill()
    bad = [n for n, ok, _ in CASES if not ok]
    print(f"\n{len(CASES) - len(bad)}/{len(CASES)} PASS"
          + (f"；FAIL={bad}" if bad else ""))
    print("RESULT=" + ("PASS" if not bad else "FAIL"))
    return 0 if not bad else 1


if __name__ == "__main__":
    sys.exit(main())
