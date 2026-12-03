#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""check_actions 分类反例（HR-72 · r50 修的假分类）。

病根（r50 实测）
----------------
旧判据 `need = [w for w in ("as_of","date","package","mode","answer") if w in msg]`
是**猜英文子串**。b/package 在包全部已是 official 时抛 ALL_OFFICIAL，消息原文是
「b/packages 下 1 个包全部已是 official，没有可升级对象…」——里面的 `packages`
命中了 `package`，于是 13 动作表把 b/package 标成「需参数：package」。
可 pkg 早就不是必填（jobs.pick_b_package 会自动挑 draft，全 official 才 409）。
后果：看板提示一个不存在的必填参数，人想填也不知道填什么。

现在按 `ActionError.code` 分类。本文件把三个分支各自钉一条反例，外加一条
「消息里塞满干扰词但 code 明确」的用例，确保不会退回到猜子串。

判据（四条全过 exit=0）
  C1 BAD_MODE             → 「需参数：mode」
  C2 ALL_OFFICIAL（消息含 package）→ 「前置不满足（ALL_OFFICIAL）」，且**不含**「需参数」
  C3 BAD_PKG              → 「需参数：package」
  C4 不抛错               → 「可执行」

用法：.venv/Scripts/python.exe scripts/selftest_check_actions_classify.py
"""
from __future__ import annotations

import sys
from pathlib import Path

QUANT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(QUANT / "ui" / "api"))
sys.path.insert(0, str(QUANT))


class _FakeServer:
    ROUTES = {}


def _run_case(case_name: str, exc, expect_sub: str, forbid_sub: str = "") -> bool:
    import check_actions as ca
    import jobs

    def _boom(action, params, payload):
        if exc is None:
            return {"argv": ["python", "-c", "pass"]}
        raise exc

    orig = jobs.plan
    jobs.plan = _boom
    try:
        r = ca.probe(jobs, _FakeServer(), "b/package")
    finally:
        jobs.plan = orig
    v = r["verdict"]
    ok = (expect_sub in v) and (forbid_sub not in v if forbid_sub else True)
    print(f"[{'PASS' if ok else 'FAIL'}] {case_name} → {v}")
    return ok


def main() -> int:
    import jobs

    results = [
        _run_case("C1 BAD_MODE → 需参数：mode",
                  jobs.ActionError("BAD_MODE", "mode 只能是 guided / freeform", http=400),
                  "需参数：mode"),
        _run_case("C2 ALL_OFFICIAL（消息含 package）→ 前置不满足，不许说需参数",
                  jobs.ActionError("ALL_OFFICIAL",
                                   "b/packages 下 1 个包全部已是 official，没有可升级对象："
                                   "['P20261201-B-0002']；下一步先跑 b/parse → b/translate",
                                   http=409),
                  "前置不满足（ALL_OFFICIAL）", forbid_sub="需参数"),
        _run_case("C3 BAD_PKG → 需参数：package",
                  jobs.ActionError("BAD_PKG", "pkg 必须是含 package.json 的包目录", http=400),
                  "需参数：package"),
        _run_case("C4 不抛错 → 可执行", None, "可执行"),
    ]
    n = sum(results)
    print(f"\n控制组 {len(results)} 个，通过 {n} 个")
    return 0 if n == len(results) else 1


if __name__ == "__main__":
    sys.exit(main())
