# -*- coding: utf-8 -*-
"""切分点回退必须「有声」的自测（R47）。

背景：`d/data_root.cutover_date()` 原实现是 `except Exception: pass` + 返回
`DEV_MAX_DATE`。yaml 被写坏（缺引号 / BOM 变动 / 手滑）时，全项目的「切分点」
静默变成常量，而切分点是防作弊阈值 —— 可调而无痕等于没有阈值。
老板 2026-11-25 原话：「静默使用默认值继续跑是逃避责任」。

本测试钉三条：
  1. 正常 yaml → 返回值来自 yaml，且 **stderr 不出现告警**（证明不是常喊）
  2. yaml 缺失 → 返回兜底值，且 stderr **必须**出现「已回退兜底值」
  3. yaml 里 cutover_date 格式不对 → 同上，且报出实际值

用法：.venv/Scripts/python.exe scripts/selftest_cutover_fallback.py
退出码：0 全过 / 1 有反例不成立
"""
from __future__ import annotations

import contextlib
import io
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from d import data_root as dr                                     # noqa: E402

fails = 0


def check(name: str, cond: bool, got: object) -> None:
    global fails
    if cond:
        print(f"PASS {name}")
    else:
        print(f"FAIL {name} → {got!r}")
        fails += 1


def run_with_split(path: Path) -> tuple[str, str]:
    """把 SPLIT_YAML 指到 path 后调 cutover_date()，返回 (返回值, stderr)。"""
    orig = dr.SPLIT_YAML
    err = io.StringIO()
    try:
        dr.SPLIT_YAML = path
        with contextlib.redirect_stderr(err):
            v = dr.cutover_date()
    finally:
        dr.SPLIT_YAML = orig
    return v, err.getvalue()


def main() -> int:
    real = ROOT / "data" / "_split.yaml"

    # 1 正常路径：不喊
    v, err = run_with_split(real)
    check("1a 正常 yaml → 返回 yaml 里的值", v == dr.cutover_date(), v)
    check("1b 正常 yaml → stderr 无「回退兜底」告警（不是常喊）",
          "回退兜底值" not in err, err[:200])

    tmp = Path(tempfile.mkdtemp(prefix="split_selftest_"))

    # 2 反例：文件不存在
    gone = tmp / "_split_missing.yaml"
    v2, err2 = run_with_split(gone)
    check("2a 缺 yaml → 返回兜底值 DEV_MAX_DATE", v2 == dr.DEV_MAX_DATE, v2)
    check("2b 缺 yaml → stderr 必须出现「已回退兜底值」", "已回退兜底值" in err2, err2[:300])
    check("2c 缺 yaml → 告警里带出兜底值本身", dr.DEV_MAX_DATE in err2, err2[:300])
    check("2d 缺 yaml → 告警里说明「切分点不来自配置」",
          "不来自配置" in err2, err2[:300])

    # 3 反例：字段格式不对（少了日）
    bad = tmp / "_split_badfmt.yaml"
    bad.write_text("cutover_date: 2023-12\nnote: 手滑\n", encoding="utf-8")
    v3, err3 = run_with_split(bad)
    check("3a 格式不对 → 返回兜底值", v3 == dr.DEV_MAX_DATE, v3)
    check("3b 格式不对 → stderr 报出实际值 '2023-12'", "'2023-12'" in err3, err3[:300])
    check("3c 格式不对 → stderr 说明期望格式 YYYY-MM-DD", "YYYY-MM-DD" in err3, err3[:300])

    # 4 控制组：正常 yaml 下 cutover_source() 仍报 yaml（不是 fallback）
    check("4a cutover_source() 在正常路径报 source=yaml",
          dr.cutover_source().get("source") == "yaml", dr.cutover_source())

    for f in tmp.glob("*"):
        f.unlink()
    tmp.rmdir()

    print(f"\n{'全部通过' if not fails else str(fails) + ' 条不成立'}")
    return 0 if not fails else 1


if __name__ == "__main__":
    raise SystemExit(main())
