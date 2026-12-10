"""内部编号 · 策略多样性的正例/反例试验（只动临时目录，不碰 c/packages）。

正例：两个不同策略（ma_cross vs breakout）→ 两个不同 config_sha256。
反例：同一策略配置复制两次 → 两个包同 sha，被 distinct_shas 判为假供给。

用法：python -m c.test_diversity ；退出码 0 = 两个判例都成立。
"""
from __future__ import annotations

import sys
import tempfile
from pathlib import Path

from c import build as B
from c import strategy_registry as SR


def _build_two(cfg_a: dict, cfg_b: dict, root: Path) -> tuple[int, dict]:
    old_work, old_pkgs = B.WORK, B.PKGS
    B.WORK, B.PKGS = root / "work", root / "packages"
    try:
        for cfg in (cfg_a, cfg_b):
            rc, s = B.build(cfg, package=True, rank="draft", verbose=False)
            if rc != B.EXIT_OK:
                raise RuntimeError(f"出包失败 rc={rc} {s}")
    finally:
        B.WORK, B.PKGS = old_work, old_pkgs
    return SR.distinct_shas(root / "packages")


def main() -> int:
    tmp = Path(tempfile.mkdtemp(prefix="r34_diversity_"))

    # --- 正例：两个不同策略 → distinct = 2 ---
    n_pos, _ = _build_two(SR.ma_cross_cfg(), SR.breakout_cfg(), tmp / "pos")
    print(f"[正例] ma_cross + breakout 各出 1 包 → distinct_sha = {n_pos}")
    ok_pos = n_pos == 2

    # --- 反例：同一策略同参数复制 2 份 → distinct = 1（假供给）---
    n_neg, by_sha = _build_two(SR.ma_cross_cfg(), SR.ma_cross_cfg(), tmp / "neg")
    dup = [p for ps in by_sha.values() for p in ps] if n_neg == 1 else []
    print(f"[反例] 同一 ma_cross 配置复制 2 包 → distinct_sha = {n_neg}，"
          f"同 sha 包 = {dup}")
    ok_neg = n_neg == 1 and len(dup) == 2

    print(f"\n结论：正例{'成立' if ok_pos else '不成立'}，"
          f"反例{'成立（distinct_shas 能识别假供给）' if ok_neg else '不成立'}")
    return 0 if (ok_pos and ok_neg) else 1


if __name__ == "__main__":
    sys.exit(main())
