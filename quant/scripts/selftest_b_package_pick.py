# coding: utf-8
"""R45 · 出包按钮选包逻辑的反例测试（`ui/api/jobs.pick_b_package`）。

为什么需要它
------------
旧逻辑 `cands[-1]` 无条件取最大包号，实测 2026-12-01 的 b/packages 只剩一个
rank=official 的包 → 每次点「出包」都 exit 3。修成「优先选非 official」之后，
必须证明三件事，否则修与不修都看不出来：

  C1 全是 official          → 必须 409 ALL_OFFICIAL，且不返回任何包路径
  C2 draft + official 混装  → 必须选 draft（哪怕官方包号更大）
  C3 显式点名 official 包   → 必须原样返回（看板不替 b.batch 放行，让它真报错）

用法：python scripts/selftest_b_package_pick.py
退出码：0 三条全过 / 1 有反例被放行
"""
from __future__ import annotations

import json
import sys
import tempfile
from pathlib import Path

QUANT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(QUANT))

from ui.api.jobs import ActionError, pick_b_package  # noqa: E402


def _mk(root: Path, name: str, rank: str) -> Path:
    d = root / name
    d.mkdir(parents=True, exist_ok=True)
    (d / "package.json").write_text(json.dumps(
        {"package_id": name, "rank": rank}, ensure_ascii=False), encoding="utf-8")
    return d


def main() -> int:
    fails = 0
    with tempfile.TemporaryDirectory(prefix="bpick_") as td:
        root = Path(td)

        # C1 全是 official
        _mk(root, "PX-0001", "official")
        _mk(root, "PX-0002", "official")
        try:
            got = pick_b_package(root, "")
            print(f"C1 FAIL 全是 official 却返回了 {got}（应 409）")
            fails += 1
        except ActionError as exc:
            ok = exc.code == "ALL_OFFICIAL" and getattr(exc, "http", None) == 409
            print(f"C1 {'PASS' if ok else 'FAIL'} 全是 official → code={exc.code} http={exc.http} "
                  f"msg={str(exc)[:60]}…")
            fails += 0 if ok else 1

        # C2 混装：官方包号更大，仍须选 draft
        root2 = Path(td) / "mix"
        _mk(root2, "PX-0001", "draft")
        _mk(root2, "PX-0009", "official")
        got = pick_b_package(root2, "")
        ok = Path(got).name == "PX-0001"
        print(f"C2 {'PASS' if ok else 'FAIL'} 混装 → 选中 {Path(got).name}（应为 PX-0001 这个 draft）")
        fails += 0 if ok else 1

        # C3 显式点名 official：原样返回，不替它放行
        got = pick_b_package(root2, str(root2 / "PX-0009"))
        ok = Path(got).name == "PX-0009"
        print(f"C3 {'PASS' if ok else 'FAIL'} 显式点名 official → 返回 {Path(got).name}"
              f"（应为 PX-0009，由 b.batch 报 exit 3）")
        fails += 0 if ok else 1

    print(f"\nselftest 出包选包：{'PASS 3/3' if fails == 0 else f'FAIL {fails} 条'}")
    return 0 if fails == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
