# -*- coding: utf-8 -*-
"""d/pipeline.py 补跑守卫（_guard_backfill）的反例测试。

背景：2026-11-29 晚的补跑把 11-27 的九步记录覆盖成 7 ok + 2 skipped、
11-28 只剩 1 步（内部编号 01 根因之一）。守卫规则：
  · 历史 as_of + state 已存在 + 非 --resume + 非 --force-backfill → 拒绝 exit 2；
  · state 不存在（首次补跑）/ dry-run / --force-backfill / 当日 → 放行。

跑法：./.venv/Scripts/python.exe -m d.test_backfill_guard   （exit 0 = 全过）
"""
from __future__ import annotations

import hashlib
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PY = sys.executable
STATE_DIR = ROOT / "state" / "pipeline"


def _sha(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def _run(args: list[str]) -> int:
    p = subprocess.run([PY, "-m", "d.pipeline", *args], cwd=str(ROOT),
                       capture_output=True, text=True, encoding="utf-8",
                       errors="replace", timeout=120,
                       env={"PYTHONIOENCODING": "utf-8", "PYTHONUTF8": "1",
                            **__import__("os").environ})
    return p.returncode


def t1_refuse_overwrite_existing_state() -> None:
    """反例（修复前会静默清空覆盖）：历史日已有 state，非 resume/force → 拒绝。"""
    target = STATE_DIR / "2026-11-20.json"
    before = _sha(target)
    rc = _run(["--as-of", "2026-11-20"])
    assert rc == 2, f"应拒绝（exit 2），实为 {rc}"
    assert _sha(target) == before, "拒绝时不得改动 state 文件"


def t2_force_backfill_dry_run_allowed() -> None:
    """--force-backfill + --dry-run：守卫放行且不写盘。"""
    target = STATE_DIR / "2026-11-20.json"
    before = _sha(target)
    rc = _run(["--as-of", "2026-11-20", "--force-backfill", "--dry-run"])
    assert rc == 0, f"--force-backfill --dry-run 应放行（exit 0），实为 {rc}"
    assert _sha(target) == before, "dry-run 不得改动 state 文件"


def t3_first_backfill_no_state_allowed() -> None:
    """state 不存在的历史日（auto-ingest D2-6 的补抓路径）→ 放行可跑。"""
    # 用一个绝不会与真实业务重叠的远古日期；--only config 毫秒级、不联网。
    target = STATE_DIR / "2020-01-02.json"
    assert not target.exists(), "测试前置：2020-01-02 不应已有 state 文件"
    try:
        rc = _run(["--as-of", "2020-01-02", "--only", "config"])
        assert rc == 0, f"首次补跑应放行（exit 0），实为 {rc}"
        assert target.exists(), "放行后应产出 state 文件"
    finally:
        if target.exists():
            target.unlink()               # 清理测试自建产物，不污染真实 state


def t4_resume_allowed_without_force() -> None:
    """--resume 不清空文件，是历史日修复的推荐路径 → 守卫放行（函数级验证，
    不真跑步骤，避免动真实 state）。"""
    from d.pipeline import _guard_backfill
    blocked = _guard_backfill("2026-11-20", force=False, resume=True)
    assert blocked is None, f"--resume 应放行，实被拦：{blocked}"
    blocked = _guard_backfill("2020-01-02", force=False, resume=False)  # 无 state 文件
    assert blocked is None, "无 state 文件的首次补跑应放行"
    blocked = _guard_backfill("2026-11-20", force=False, resume=False)
    assert blocked is not None, "已有 state 的裸补跑必须被拦"


def _state_dir_exists() -> bool:
    return STATE_DIR.exists()


TESTS = [t1_refuse_overwrite_existing_state,
         t2_force_backfill_dry_run_allowed,
         t3_first_backfill_no_state_allowed,
         t4_resume_allowed_without_force]


def main() -> int:
    n_fail = 0
    for t in TESTS:
        try:
            t()
            print(f"  PASS {t.__name__}")
        except AssertionError as e:
            n_fail += 1
            print(f"  FAIL {t.__name__}: {e}")
    print(f"合计 {len(TESTS) - n_fail}/{len(TESTS)} 通过")
    return 1 if n_fail else 0


if __name__ == "__main__":
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:                            # noqa: BLE001
        pass
    sys.exit(main())
