# -*- coding: utf-8 -*-
"""R30-04 反例测试（must_carry · blocker）。

历史缺陷：accept/check.py 的退出码判定曾写成 `r["group"] in "ABCDEF"`，
把 MOD 组（模块完成定义核对）排除在外 —— MOD 组哪怕有 FAIL，
整个验收仍返回 exit=0，调度器据此误判「验收通过」。
2026-11-29 已修：改为 `hard_fail = bool(_fails)`，RESULTS+MODULES
里任何一条 FAIL 都让退出码为 1（WARN 仍不算硬失败）。

本脚本用两条受控反例证明修复真实生效（不靠静态读码）：
  反例 1（FAIL 场景）：通过真实 API `check.mod()` 向 MODULES 注入一条
          FAIL（chk_modules 被替换为最小桩，避免依赖 pandas/parquet 等
          环境数据，保证场景确定性），跑真实 main() 聚合与退出码路径，
          断言 exit==1；同时用**老判定式**复算，证明老逻辑会给出 0
          （即：同样这组结果，老代码会漏放行）。
  反例 2（无 FAIL 场景）：MODULES 全 PASS，断言 exit==0（不误伤绿灯）。

用法（cwd=quant）：
    .venv/Scripts/python.exe scripts/repro_R30_04_mod_fail_exit.py

退出码：0 = 两条反例全部符合预期（修复成立）；1 = 任一反例不符。
"""
from __future__ import annotations

import contextlib
import io
import sys
from pathlib import Path

QUANT = Path(__file__).resolve().parents[1]
if str(QUANT) not in sys.path:
    sys.path.insert(0, str(QUANT))

import accept.check as check  # noqa: E402

TMP = QUANT / "scripts" / "_tmp_repro_R30_04"
TMP.mkdir(exist_ok=True)

results: list[tuple[str, int, int, bool]] = []  # (场景, 实际exit, 老判定exit, 断言通过)


def run_case(name: str, rows: list[tuple[str, str]]) -> tuple[int, int]:
    """注入模块行 → 跑真实 main() → 返回 (实际exit, 老判定会给出的exit)。"""
    check.RESULTS.clear()
    check.MODULES.clear()
    check.chk_modules = lambda: [check.mod(cid, st, f"R30-04 反例注入：{st}") for cid, st in rows]
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        rc = check.main(["--modules", "--json", str(TMP / "out.json")])
    # 老判定式（修复前）：只看 A–F 组，MOD 组被排除 → 本场景 RESULTS 为空，
    # 无论 MODULES 里有没有 FAIL，老逻辑都会返回 0。
    old_rc = 1 if any(r["status"] == "FAIL" and r["group"] in "ABCDEF"
                      for r in check.RESULTS) else 0
    return rc, old_rc


# 反例 1：MOD 组一条 FAIL（复刻历史事故 MOD-D4 FAIL → EXIT=0 的形态）
rc1, old1 = run_case("MOD_FAIL", [("MOD-D4", "FAIL"), ("MOD-D1", "PASS")])
ok1 = rc1 == 1 and old1 == 0
results.append(("MOD组含FAIL", rc1, old1, ok1))
print(f"[反例1] MOD组注入 FAIL → 实际 exit={rc1}（期望 1）；"
      f"老判定式会给出 exit={old1}（即老代码漏放行）→ {'PASS' if ok1 else 'FAIL'}")

# 反例 2：MOD 组全 PASS（无 FAIL）→ 不许误伤，必须仍是 0
rc2, old2 = run_case("MOD_ALL_PASS", [("MOD-D1", "PASS"), ("MOD-D4", "PASS")])
ok2 = rc2 == 0
results.append(("MOD组全PASS", rc2, old2, ok2))
print(f"[反例2] MOD组全 PASS → 实际 exit={rc2}（期望 0）→ {'PASS' if ok2 else 'FAIL'}")

for name, rc, old, ok in results:
    (TMP / f"{name}_exit.txt").write_text(
        f"scenario={name} actual_exit={rc} old_predicate_exit={old} assert={'ok' if ok else 'MISMATCH'}\n",
        encoding="utf-8")

if not all(r[3] for r in results):
    print("✗ R30-04 反例不成立：修复未生效或误伤绿灯")
    sys.exit(1)
print("✓ R30-04 修复成立：MOD 组 FAIL → exit=1（老逻辑为 0）；无 FAIL → exit=0")
sys.exit(0)
