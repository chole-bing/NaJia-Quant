"""R1-03 复现/回归：promote（draft → official）必须先过包校验。

裁定 DR6-01 = A：复用 _run_check_pkg 的全部 11 项，verdict != PASS 即抛 ContractGap。

断言（坏实现上必红）：
  1. 调用 b.batch._promote_official(缺门草稿) 必须抛 ContractGap；
  2. 报错文本里必须列出不通过的检查 id；
  3. CLI `python -m b.batch promote-official` 退出码必须非 0（=3）；
  4. 源码顺序：promote 内 `_run_check_pkg(pkg_dir)` 必须出现在 `pj["rank"] = "official"`
     之前，且调用次数 >= 1（旧实现为 0 → 该断言红）。

跑法：cd quant; .venv\\Scripts\\python.exe scripts\\t2_r103_promote_gate.py
"""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, ".")

from b import batch as B  # noqa: E402

fails: list[str] = []


def check(name: str, cond: bool, detail: str = "") -> None:
    print(f"{'PASS' if cond else 'FAIL'} {name}" + (f"  [{detail}]" if detail and not cond else ""))
    if not cond:
        fails.append(name)


def main() -> int:
    root = Path(tempfile.mkdtemp(prefix="r103_", dir=os.environ.get("TEMP", ".")))
    pkg = root / "P-TEST-R103-0001"
    pkg.mkdir(parents=True)
    # 缺门草稿：只有最小的 package.json，无 gate_report / 06_signals / 产物
    (pkg / "package.json").write_text(json.dumps({
        "package_id": "P-TEST-R103-0001",
        "rank": "draft",
        "status": "DRAFT",
        "producer": "r103-test",
        "signal_type": "BUY",
        "pool_snapshot_id": "X",
        "config_json": {},
        "params_locked_at": None,
        "trial_ledger_id": "T0",
        "backtest_run_id": "R0",
        "parent_package_id": None,
        "gate_report": {},
        "n_trials": 1,
        "created_at": "2026-11-24T00:00:00",
        "operator": "r103-test",
        "source_formula": "C;",
        "formula_hash": "",
        "func_used": [],
        "rejected_funcs": [],
        "param_grid": {},
    }, ensure_ascii=False, indent=2), encoding="utf-8")

    try:
        err = None
        try:
            B._promote_official(pkg, run_id="RUN-TEST-R103", operator="r103-test", verbose=False)
        except B.ContractGap as e:                 # 期望路径
            err = str(e)
        except Exception as e:                     # 不该是别的异常
            check("缺门草稿抛 ContractGap（不是其他异常）", False, f"{type(e).__name__}: {e}")

        check("缺门草稿抛 ContractGap", err is not None)
        if err:
            print("  报错原文：", err[:400])
            # 报错里必须带出不通过的检查 id（check_pkg 的 C1/C2/... 之一）
            has_ids = any(tok in err for tok in ("C1", "C2", "C3", "C4", "C5"))
            check("报错列出不通过的检查 id", has_ids, err[:200])
            check("报错写明 verdict != PASS", "verdict=" in err, err[:200])

        # 升级失败后 package.json 必须仍是 draft（不许先写 official 再校验）
        rank_now = json.loads((pkg / "package.json").read_text(encoding="utf-8"))["rank"]
        check("失败后 rank 仍为 draft", rank_now == "draft", rank_now)

        # CLI 退出码非 0
        env = dict(os.environ, PYTHONIOENCODING="utf-8", PYTHONUTF8="1")
        r = subprocess.run([sys.executable, "-m", "b.batch", "promote-official",
                            "--pkg", str(pkg), "--run-id", "RUN-TEST-R103"],
                           capture_output=True, text=True, encoding="utf-8",
                           errors="replace", env=env)
        print(f"  CLI exit_code={r.returncode}  stdout_tail={r.stdout.strip()[-200:]!r}")
        check("CLI 退出码 = 3（契约冲突）", r.returncode == 3, str(r.returncode))

        # 源码顺序断言：坏实现（promote 内 0 次 check_pkg）必红
        src = Path("b/batch.py").read_text(encoding="utf-8")
        start = src.index("def _promote_official(")
        end = src.index("def _run_check_pkg(", start)
        seg = src[start:end]
        n_call = seg.count("_run_check_pkg(pkg_dir)")
        i_chk = seg.find("_run_check_pkg(pkg_dir)")
        i_rank = seg.find('pj["rank"] = "official"')
        check("promote 内调用 _run_check_pkg >= 1 次", n_call >= 1, f"n_call={n_call}")
        check("check_pkg 在写 rank=official 之前", 0 <= i_chk < i_rank,
              f"i_chk={i_chk} i_rank={i_rank}")
    finally:
        shutil.rmtree(root, ignore_errors=True)

    print(f"\n{'OK' if not fails else 'FAILED'}: {len(fails)} 条断言未通过")
    return 0 if not fails else 1


if __name__ == "__main__":
    sys.exit(main())
