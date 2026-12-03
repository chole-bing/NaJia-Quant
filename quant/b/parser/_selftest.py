# -*- coding: utf-8 -*-
"""统一自检入口：`python -m b.parser._selftest`（P-B §五 要求）。

跑批之前必须 100% 绿。任何一项红，`batch.py run` 直接拒绝启动——
理由：白名单实现错一个函数，整批指标的一致率全部作废，而且是静默作废。
"""
from __future__ import annotations

import sys

from ..lib import normalize
from . import funcs, strip, tokenize


def run_all() -> list[tuple[str, str, bool, str]]:
    """返回 [(模块, 用例名, 通过, 详情)]。"""
    out: list[tuple[str, str, bool, str]] = []
    for mod_name, mod in (("normalize", normalize), ("strip", strip),
                          ("tokenize", tokenize), ("funcs", funcs)):
        for name, ok, detail in mod._selftest():      # noqa: SLF001
            out.append((mod_name, name, ok, detail))
    return out


def render(rows: list[tuple[str, str, bool, str]]) -> str:
    lines = []
    cur = None
    for mod, name, ok, detail in rows:
        if mod != cur:
            lines.append(f"\n## {mod}")
            cur = mod
        lines.append(("  PASS " if ok else "  FAIL ") + name
                     + (f"  | {detail}" if detail and not ok else ""))
    bad = sum(1 for r in rows if not r[2])
    lines.append(f"\n合计 {len(rows) - bad}/{len(rows)} PASS")
    return "\n".join(lines)


def main() -> int:
    rows = run_all()
    print(render(rows))
    bad = [r for r in rows if not r[2]]
    if bad:
        print(f"\nFAIL {len(bad)} 项，禁止跑批。", file=sys.stderr)
        return 1
    cov = funcs.coverage()
    print(f"白名单：core {cov['n_core']} / extended {cov['n_extended']} / 共 {cov['n_total']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
