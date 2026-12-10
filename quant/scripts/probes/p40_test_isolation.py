# -*- coding: utf-8 -*-
"""P40 · 测试集隔离守卫必须纳入每轮探针（内部编号 留尾 · 内部编号 TEST-LIT-MENTIONS 闭环交付）。

为什么有这条（2026-12-08 内部编号）
----------------------------------
`check_test_isolation.py` 自 内部编号 起能抓「测试集字面量越界」（scripts/ 内出现
data/_test 路径且未按 policy 登记），但它**从未纳入 run_probes**——内部编号 之前
它是盲区：越界发生后只有人工想起来跑才知道。内部编号 TEST-LIT-MENTIONS 抓出
4 处越界，证明盲区真实存在过。本探针把它接进 run_probes，从此每轮必跑。

判据（只认文件与命令事实）
--------------------
  A 主检查：`check_test_isolation.py` exit=0（访问日志全归因 + guard 自检过 +
    字面量越界 0 或已按 policy 登记）
  B policy 结构完整：`state/test_isolation_policy.json` 必须存在，
    deny_by_default=true、allow_env=NAJIA_TESTSET_ALLOW、
    allowed_scripts 非空（空白名单 = 默认拒绝形同虚设的红）
  C 白名单存在性复核（independent）：allowed_scripts 里每个脚本必须真实存在
    且 purpose 非空——独立实现，不信任 checker 内部同判据
  D 反例（防恒绿）：把「不存在的脚本」喂进本探针自己的 C 判据函数，
    必须判 FAIL——证明这条复核不是摆设

RED 时的 impact：测试集隔离守卫失效 = R1-07/Q08 裁定（默认拒绝 + 显式放行）
的执行面失守，测试数据可能被生产代码静默读走。
"""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _common import BLOCKED, GREEN, QUANT, RED, emit  # noqa: E402

REPRO = "python scripts/probes/p40_test_isolation.py"
CHECKER = QUANT / "scripts" / "check_test_isolation.py"
POLICY = QUANT / "state" / "test_isolation_policy.json"


def _whitelist_audit(policy: dict, root: Path) -> list[str]:
    """C 判据：白名单脚本必须存在且 purpose 非空。返回问题列表（空 = 过）。

    抽成函数是为了让 D 反例能直接喂假数据进来（元规则 46：判据必须可证伪）。
    """
    problems: list[str] = []
    allow = policy.get("allowed_scripts") or {}
    if not isinstance(allow, dict):
        return ["allowed_scripts 不是 dict"]
    for script, purpose in allow.items():
        if not (root / script).is_file():
            problems.append(f"白名单脚本不存在: {script}")
        if not str(purpose or "").strip():
            problems.append(f"白名单 purpose 为空: {script}")
    return problems


def main() -> int:
    # ---- 前置：checker 与 policy 必须存在 ----
    if not CHECKER.is_file():
        emit("P40", RED, "测试集隔离守卫纳入探针",
             fact=f"checker 不存在: {CHECKER}", expect="scripts/check_test_isolation.py 在",
             actual="缺失", source=str(CHECKER), repro=REPRO,
             impact="守卫整个没了，测试集隔离回到无人看管状态")
        return 1
    if not POLICY.is_file():
        emit("P40", RED, "测试集隔离守卫纳入探针",
             fact=f"policy 不存在: {POLICY}", expect="state/test_isolation_policy.json 在",
             actual="缺失", source=str(POLICY), repro=REPRO,
             impact="无 policy = 默认拒绝无依据，R1-07/Q08 裁定失守")
        return 1
    try:
        policy = json.loads(POLICY.read_text(encoding="utf-8-sig"))
    except Exception as e:  # noqa: BLE001
        emit("P40", BLOCKED, "测试集隔离守卫纳入探针",
             fact=f"policy 不可解析: {type(e).__name__}: {e}",
             expect="合法 JSON", actual="解析失败", source=str(POLICY), repro=REPRO,
             impact="无法判定")
        return 2

    # ---- B policy 结构 ----
    b_problems: list[str] = []
    if policy.get("deny_by_default") is not True:
        b_problems.append(f"deny_by_default={policy.get('deny_by_default')!r}（必须 true）")
    if policy.get("allow_env") != "NAJIA_TESTSET_ALLOW":
        b_problems.append(f"allow_env={policy.get('allow_env')!r}（必须 NAJIA_TESTSET_ALLOW）")
    if not (policy.get("allowed_scripts") or {}):
        b_problems.append("allowed_scripts 为空（默认拒绝形同虚设）")

    # ---- C 白名单存在性复核（独立实现）----
    c_problems = _whitelist_audit(policy, QUANT)

    # ---- D 反例（防恒绿）----
    fake = {"allowed_scripts": {"scripts/__definitely_missing__.py": "反例"}}
    d_caught = bool(_whitelist_audit(fake, QUANT))
    if not d_caught:
        emit("P40", RED, "测试集隔离守卫纳入探针",
             fact="反例未被抓：喂不存在的脚本进 C 判据返回空问题列表",
             expect="反例必须判 FAIL", actual="恒绿",
             source="scripts/probes/p40_test_isolation.py::_whitelist_audit", repro=REPRO,
             impact="本探针的复核判据是摆设，须修")
        return 1

    # ---- A 主检查：真跑 checker ----
    cp = subprocess.run([sys.executable, str(CHECKER)], capture_output=True,
                        text=True, encoding="utf-8", errors="replace", timeout=120)
    a_fail: list[str] = []
    if cp.returncode != 0:
        tail = (cp.stdout or cp.stderr or "").strip().splitlines()[-3:]
        a_fail.append(f"checker exit={cp.returncode}: {' | '.join(tail)}")

    all_problems = b_problems + c_problems + a_fail
    if all_problems:
        emit("P40", RED, "测试集隔离守卫纳入探针",
             fact="; ".join(all_problems)[:600],
             expect="B/C/D 全过且 checker exit=0",
             actual=f"{len(all_problems)} 项问题（D 反例 {'活着' if d_caught else '失效'}）",
             source=str(CHECKER), repro=REPRO,
             impact="测试集隔离守卫失守，测试数据可能被静默读走")
        return 1

    n_allow = len(policy.get("allowed_scripts") or {})
    emit("P40", GREEN, "测试集隔离守卫纳入探针",
         fact=(f"checker exit=0；policy 结构完整（deny_by_default=True，"
               f"allowed_scripts={n_allow} 条全部存在且 purpose 非空）；"
               f"反例控制组命中（喂不存在脚本 → 判 FAIL）"),
         expect="checker 过 + policy 完整 + 反例必红",
         actual="全部满足", source=str(POLICY), repro=REPRO,
         impact="内部编号 盲区（check_test_isolation 未入探针）已闭合")
    return 0


if __name__ == "__main__":
    sys.exit(main())
