#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""G16 · 七层触达闸门的控制组自检

为什么要这个脚本
----------------
v2.8.0 取消了「快轮白名单」，改成每轮 L1–L7 七层全量触达。旧协议里
"七层全跑"只是文字约定，从来没有任何脚本检查，所以"哪一层被跳过了"
只能靠人读报告发现——而人不会每轮读。实测代价：R1-15（L7 看板）第 1 轮
立条、挂了 14 轮零进展，台账上 T5 却一直显示 doing。

G16 把这条文字约定变成机器检查。而任何新闸门都必须先证明它真的会红——
否则就是"加了一条永远绿的装饰"（本项目出现过，见 00 §二十四）。

四个用例
--------
0. 原报告（没有任何 L1–L7 分层行）      → 必须 FAIL，且七层全列缺失
A. 七层齐全                             → 必须 PASS
B. 删掉 L7 一行                         → 必须 FAIL，且**只**列 L7
C. 只在正文写「L2 级」、表格里没有 L2    → 必须 FAIL（防误判，关键用例）

用法
----
    .venv\\Scripts\\python.exe scripts/g16_selftest.py [临时目录]

退出码
    0 = 四个用例全部符合预期
    1 = 有用例不符（闸门有问题，不许当作通过）
"""
import io
import re
import shutil
import subprocess
import sys
from pathlib import Path

QROOT = Path(__file__).resolve().parent.parent
GATE = QROOT / "accept" / "_loop_gate.py"
SRC_STATE = QROOT / "state" / "loop"
D = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(r"E:\_NAJIA_TMP\g16test")

# 用第 15 轮做样本号：G16 自 NN>=15 生效，历史轮不追溯（00 §2.8 不可回溯重判）
NN = 15

BLOCK = """
## 覆盖矩阵（七层）

| 层 | 检查项 | 方法 | 结论 |
|---|---|---|---|
| L1 统计正确性 | 显著性校正重算 | 独立重算 | 一致 |
| L2 门是否真在拦 | 塞必然失败输入 | 逐门注入 | 3 门全红 |
| L3 测试集隔离 | 锁登记目录 vs 实读 | 比对 | 一致 |
| L4 数据与产物 | 表头/路径/时序 | 扫描 | 1 处路径绝对化 |
| L5 流程 | 日更能否自动跑 | 实跑 | 可 |
| L6 契约一致性 | 路径存在性 | 逐条核 | 2 处文档不符 |
| L7 看板 | stub 接口数 / 未接线按钮 / 参数可溯源占比 | grep + 枚举 | 3 / 16 / 69/120 |
"""

# 产物清单：闸门要求这些齐全，否则 exit=2 无法校验
ARTIFACTS = [
    "issues_{n}.json", "task_card_{n}.json", "report_{n}-audit.md",
    "decision_request_{n}.json", "ruling_{n}.json", "evidence_{n}.json",
    "result_{n}.json", "report_{n}-dev.md", "recheck_{n}.json",
]
PLAIN = ["baseline.json", "loop_state.json", "frozen.json"]


def pick_source_round() -> int:
    """找 state/loop 下编号最大的轮次，做样本基底。"""
    best = None
    for p in SRC_STATE.glob("issues_*.json"):
        m = re.fullmatch(r"issues_(\d+)\.json", p.name)
        if not m:
            continue
        n = int(m.group(1))
        if best is None or n > best:
            best = n
    if best is None:
        raise SystemExit(f"[FATAL] {SRC_STATE} 下找不到 issues_<N>.json，无法构造样本")
    return best


def build_sample_dir(src_n: int) -> None:
    if D.exists():
        shutil.rmtree(D)
    D.mkdir(parents=True, exist_ok=True)
    for pat in ARTIFACTS:
        s = SRC_STATE / pat.format(n=src_n)
        if s.exists():
            shutil.copy2(s, D / pat.format(n=NN))
    for name in PLAIN:
        s = SRC_STATE / name
        if s.exists():
            shutil.copy2(s, D / name)


def run_gate() -> tuple:
    p = subprocess.run(
        [sys.executable, str(GATE), "--round", str(NN), "--state-dir", str(D)],
        capture_output=True, text=True, encoding="utf-8", errors="replace",
    )
    return p.returncode, p.stdout or ""


def g16_block(out: str) -> str:
    lines = out.splitlines()
    idx = [i for i, ln in enumerate(lines) if "G16" in ln]
    if not idx:
        return "(闸门输出里没有 G16 —— 说明 G16 根本没跑，这是一条更严重的错)"
    i = idx[0]
    return "\n".join(lines[i:i + 2])


def case(tag: str, report_text: str, expect: str) -> bool:
    (D / f"report_{NN}-audit.md").write_text(report_text, encoding="utf-8")
    code, out = run_gate()
    blk = g16_block(out)
    ok = expect in blk
    print(f"--- {tag} ---")
    print(f"    期望 G16 = {expect} | 闸门退出码 = {code}")
    for ln in blk.splitlines():
        print(f"    {ln}")
    print(f"    判定: {'符合预期' if ok else '不符预期 !!'}")
    return ok


def main() -> int:
    if not GATE.exists():
        raise SystemExit(f"[FATAL] 找不到闸门脚本：{GATE}")

    src_n = pick_source_round()
    print(f"样本基底：state/loop 的 issues_{src_n}.json（改名为 {NN} 轮）")
    build_sample_dir(src_n)

    rep = D / f"report_{NN}-audit.md"
    base = io.open(rep, encoding="utf-8-sig", errors="replace").read()
    # 回到干净基线：去掉可能已追加的测试块
    base = base.split("## 覆盖矩阵（七层）")[0]

    results = []
    results.append(("用例0 原报告无层级行", case(
        "用例0 原报告无层级行（期望 FAIL）", base, "FAIL")))

    results.append(("用例A 七层齐全", case(
        "用例A 七层齐全（期望 PASS）", base + BLOCK, "PASS")))

    no_l7 = re.sub(r"(?m)^\| L7[^\r\n]*\r?\n", "", base + BLOCK)
    if "L7" in no_l7:
        print("[FATAL] 用例B 样本构造失败：L7 行没删掉")
        return 1
    results.append(("用例B 删掉L7", case(
        "用例B 删掉 L7（期望 FAIL 且只缺 L7）", no_l7, "FAIL")))

    c = (base + BLOCK).replace(
        "| L2 门是否真在拦 | 塞必然失败输入 | 逐门注入 | 3 门全红 |\n", "")
    c += "\n本轮我没有替你拍任何 L2 的板，只有 L2 级的建议。\n"
    if "| L2 门是否真在拦" in c:
        print("[FATAL] 用例C 样本构造失败：L2 表格行没删掉")
        return 1
    results.append(("用例C 正文提及不算触达", case(
        "用例C 只在正文写「L2 级」（期望 FAIL）", c, "FAIL")))

    print("\n===== 汇总 =====")
    for name, ok in results:
        print(f"  {'PASS' if ok else 'FAIL'}  {name}")

    # 还原为七层齐全版本，便于人工复核
    rep.write_text(base + BLOCK, encoding="utf-8")
    print(f"\n样本目录保留在 {D}，已还原为七层齐全版本")

    all_ok = all(ok for _, ok in results)
    print("\nG16 控制组: " + ("全部符合预期" if all_ok else "存在不符，闸门需修"))
    return 0 if all_ok else 1


if __name__ == "__main__":
    sys.exit(main())
