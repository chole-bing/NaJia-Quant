# -*- coding: utf-8 -*-
"""selftest_shot_coverage.py · 第四方对账（截图清单 ⊇ 服务端页面）的控制组

为什么要有这个文件：
  r49 实测的缺口是「/trace 三份源码清单都有、截图清单没有」——
  这类缺口的共性是**判据只比它已经比过的那几份清单**。
  如果这条判据内联在 verify_board.main() 里，就只能在真文件上跑一次，
  永远无法证明「漏一页时它真的会红」。本文件把 shot_coverage() 拉到夹具上验。

控制组（红绿都必须出现，只绿不红说明判据恒真）：
  C1 截图 9 页 / 服务端 10 页（漏 /trace）      → 期望 FAIL 且 missing == ['/trace']
  C2 截图 10 页 == 服务端 10 页                → 期望 PASS 且 missing == []
  C3 截图比服务端多一页（多余的 /ghost）        → 期望 PASS（多不算漏）
  C4 输入 list 而非 set（解析路径常给 list）     → 期望结果与 set 一致
  C5 空服务端清单（解析失败）                   → 期望 PASS 但 missing 空；
     注意：解析失败必须由 plugin_pages() 的 errors 单独判红，不许靠本函数兜底

用法：
  .venv/Scripts/python.exe scripts/selftest_shot_coverage.py
  退出码 0 = 五个控制组全部符合期望；1 = 有不符合
"""
from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

HERE = Path(__file__).resolve()
QUANT = HERE.parent.parent


def _load():
    spec = importlib.util.spec_from_file_location(
        "vb", QUANT / "scripts" / "verify_board.py")
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def main() -> int:
    m = _load()
    srv10 = ["/", "/a", "/b", "/c", "/d", "/e", "/params", "/admin", "/help", "/trace"]
    shot9 = [r for r in srv10 if r != "/trace"]

    cases = [
        ("C1 截图漏 /trace（r49 真实缺口）", srv10, shot9, "FAIL", ["/trace"]),
        ("C2 截图与服务端对齐", srv10, list(srv10), "PASS", []),
        ("C3 截图多一页（多不算漏）", srv10, list(srv10) + ["/ghost"], "PASS", []),
        ("C4 入参是 list 不是 set", srv10, shot9, "FAIL", ["/trace"]),
        ("C5 服务端清单为空（解析失败）", [], shot9, "PASS", []),
    ]

    bad = 0
    for name, srv, shots, want_v, want_miss in cases:
        v, miss = m.shot_coverage(srv, shots)
        ok = (v == want_v and miss == want_miss)
        print("[%s] %s\n      verdict=%s（期望 %s） missing=%s（期望 %s）"
              % ("OK  " if ok else "FAIL", name, v, want_v, miss, want_miss))
        if not ok:
            bad += 1

    print("-" * 66)
    print("控制组 %d 个，失败 %d 个" % (len(cases), bad))
    return 0 if bad == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
