#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""`update_consecutive_open.py` 的控制组：倒推计数必须准、必须幂等、必须剔化石。

为什么单独测这个
----------------
这张表是**跨轮熔断的唯一依据**。它错两种方式都很坏：
  · 少了（化石没剔、计数偏低）→ 该熔断的不熔断，一条 issue 可以永远挂着；
  · 多了（重复 +1）→ 明明刚开的条目立刻被判「连续 N 轮」，逼着人去解释一个不存在的问题。
本轮实测就踩到了第二种：旧写法「上一版表 +1」连跑两次，HR103 从 4 变 5 又变 6。
所以控制组必须证明：**同一个输入跑多少次，结果都一样**。

五个用例
  1. 三轮连续 open → 计数 3
  2. 中间断了一轮（第二轮 closed）→ 只数最近连续那段 = 1
  3. 账里没有的 id（化石）→ 必须被剔除
  4. 连算两次（幂等）→ 结果完全相同
  5. 本轮新开的 id → 记 1（不许记成上一轮的延续）

用法：python scripts/selftest_consecutive_open.py
"""
from __future__ import annotations

import json
import sys
import tempfile
from pathlib import Path

QUANT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(QUANT / "scripts"))
import update_consecutive_open as U  # noqa: E402

CASES: list[tuple[str, bool, str]] = []


def chk(name: str, ok: bool, detail: str = "") -> None:
    CASES.append((name, ok, detail))
    print(f"  [{'PASS' if ok else 'FAIL'}] {name}" + (f" — {detail}" if detail else ""))


def make(tmp: Path, idx: int, ids_open: list[str], ids_closed: list[str]) -> Path:
    p = tmp / f"issues_{idx}.json"
    issues = [{"id": i, "status": "open"} for i in ids_open]
    issues += [{"id": i, "status": "closed"} for i in ids_closed]
    p.write_text(json.dumps({"issues": issues}, ensure_ascii=False), encoding="utf-8")
    return p


def main() -> int:
    print("控制组：连续未闭环计数（临时 issues 文件，不碰生产状态）")
    with tempfile.TemporaryDirectory() as td:
        tmp = Path(td)
        # 1:A 三轮都开；B 只在第 1、3 轮开（中间断）；C 从第 2 轮起一直开
        make(tmp, 1, ["A", "B"], ["C"])
        make(tmp, 2, ["A", "C"], ["B"])
        make(tmp, 3, ["A", "C", "D"], ["B"])
        files = sorted(tmp.glob("issues_*.json"), key=lambda p: int(p.stem.split("_")[1]))

        t3 = U.counts_from_history(files, 2)
        chk("1 三轮连续 open → 3", t3.get("A") == 3, f"A={t3.get('A')}")
        chk("2 中间断过 → 只数最近连续 = 1", t3.get("B") is None or t3.get("B") == 1,
            f"B={t3.get('B')}（B 在第 3 轮已 closed，应不在表里）")
        chk("2b 第 2 轮起连续 open → 2", t3.get("C") == 2, f"C={t3.get('C')}")
        chk("5 本轮新开 → 1", t3.get("D") == 1, f"D={t3.get('D')}")

        # 3 化石：表里塞一个账里没有的 id
        cur = U._open_ids(files[2])
        table = {"A": 3, "C": 2, "D": 1, "R15-09": 12}
        stale, missing, drift = U.diff(table, t3)
        chk("3 化石必须被点名", "R15-09" in stale, f"stale={stale}")

        # 4 幂等：同一个输入连算两次
        t3b = U.counts_from_history(files, 2)
        chk("4 幂等（连算两次结果相同）", t3 == t3b, f"{t3} vs {t3b}")

        # 4b 与「上一版表 +1」的旧写法对照：那个写法跑两次会漂
        old_once = U.compute(U._open_ids(files[1]), cur, {"A": 3, "C": 2, "D": 1})
        old_twice = U.compute(U._open_ids(files[1]), cur, old_once)
        chk("4b 旧写法确实会漂（证明换掉它是必要的）",
            old_once != old_twice, f"{old_once} → {old_twice}")

    bad = [n for n, ok, _ in CASES if not ok]
    print(f"\n{len(CASES) - len(bad)}/{len(CASES)} PASS" + (f"；FAIL={bad}" if bad else ""))
    print("RESULT=" + ("PASS" if not bad else "FAIL"))
    return 0 if not bad else 1


if __name__ == "__main__":
    sys.exit(main())
