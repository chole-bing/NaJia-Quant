"""P25 · 账本条目不许被并发写入静默抹掉（丢失更新检测）。

为什么有这条（2026-12-03 人工发现的真事故）
------------------------------------------
16:31 一次不是本进程起的闸门运行，把 `result_53 / issues_53 / recheck_53` 整体回滚到
段一版本；16:46 另一个实例又整份重写了 `issues_53.json`，把本轮刚立的 4 条 issue
（FRONTIER-CACHE-PERF / PKG-DUP-DECLARE 已闭环，CHECK-LEDGERS-NOEV / HR43-STATUS-GAP
仍 open）全部抹掉。**四条 issue 从「账上有」变成「账上从来没有」，P04 照样全绿**——
P04 只比四本账彼此一致，两边一起被重写时它是瞎的。

这也是老板 HR-84 的验收第 ④ 条：「同轮不得出现两个进程写 human_rulings.json 或
loop_state.json」。该条从未销账，事故等于又发生了一次。

判据（三态）
------------
  事实：`state/loop/_ledger_journal.jsonl` 记录每次写入后的 id 快照；
  声明：当前 issues/result/recheck 里的 id 集合；
  对撞：某个 id **曾经出现、现在不见**，且没有在 `supersede_map.json` 登记被接管 → RED。
  journal 不存在或为空 → BLOCKED（没有基线，不能判绿）。

控制组（--selftest，在临时目录里跑，不碰生产账本）
  C1 正常追加          → 必须 GREEN（不误报）
  C2 整份替换丢一条 id → 必须 RED  （这是 16:46 的真实形态）
  C3 丢的 id 已登记接管 → 必须 GREEN（supersede 生效，不误报）
  C4 无 journal        → 必须 BLOCKED（缺数据不许当绿）
"""
from __future__ import annotations

import json
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from scripts import ledger_io as L  # noqa: E402
from scripts.probes._common import BLOCKED, GREEN, RED, emit  # noqa: E402


def _selftest() -> int:
    ok = True
    with tempfile.TemporaryDirectory() as td:
        base = Path(td)
        jp = base / "_ledger_journal.jsonl"
        target = base / "issues_test.json"
        target.write_text(json.dumps({"issues": [{"id": "A"}, {"id": "B"}]}, ensure_ascii=False),
                          encoding="utf-8")
        # 基线快照（等价于生产里第一次 seed）
        L.journal_append({"file": target.name, "ids": ["A", "B"]}, journal_path=jp)

        # C1 正常追加
        L.update_json(target, lambda d: d["issues"].append({"id": "C"}), round_no=1,
                      actor="selftest", journal_path=jp)
        r1 = L.detect_lost_updates(journal_path=jp, loop_dir=base)
        c1 = r1["status"] == "GREEN"
        print(f"C1 追加不误报         expect=GREEN  actual={r1['status']}  {'OK' if c1 else 'FAIL'}")
        ok &= c1

        # C2 整份替换丢 B（真实事故形态：后写者按旧快照覆盖）
        target.write_text(json.dumps({"issues": [{"id": "A"}, {"id": "C"}]}, ensure_ascii=False),
                          encoding="utf-8")
        L.journal_append({"file": target.name, "ids": ["A", "C"]}, journal_path=jp)
        r2 = L.detect_lost_updates(journal_path=jp, loop_dir=base)
        c2 = r2["status"] == "RED" and any("B" in str(x.get("missing_id")) for x in r2["lost"])
        print(f"C2 覆盖丢 B           expect=RED    actual={r2['status']}  {'OK' if c2 else 'FAIL'}")
        ok &= c2

        # C3 把 B 登记为被接管 → 不许再报
        (base / "supersede_map.json").write_text(
            json.dumps({"pairs": {"B": "A"}}, ensure_ascii=False), encoding="utf-8")
        r3 = L.detect_lost_updates(journal_path=jp, loop_dir=base)
        c3 = r3["status"] == "GREEN"
        print(f"C3 已登记接管不误报   expect=GREEN  actual={r3['status']}  {'OK' if c3 else 'FAIL'}")
        ok &= c3

        # C4 无 journal
        r4 = L.detect_lost_updates(journal_path=base / "nope.jsonl", loop_dir=base)
        c4 = r4["status"] == "BLOCKED"
        print(f"C4 无 journal         expect=BLOCKED actual={r4['status']}  {'OK' if c4 else 'FAIL'}")
        ok &= c4

    print(f"selftest {'PASS' if ok else 'FAIL'} / 4")
    return 0 if ok else 1


def main() -> int:
    if "--selftest" in sys.argv[1:]:
        return _selftest()

    res = L.detect_lost_updates()
    if res["status"] == "BLOCKED":
        return emit(
            "P25", BLOCKED, "账本不许被并发写入抹掉条目",
            fact=res.get("reason", "无 journal"),
            expect="journal 里出现过的 id 必须在当前账本里仍存在，或被 supersede_map 登记接管",
            actual="无基线，无法判定",
            source="state/loop/_ledger_journal.jsonl",
            repro="python scripts/probes/p25_ledger_lost_update.py",
            impact="缺基线时只能说「不知道有没有丢」，不能说没丢；先跑 ledger_io 的 seed 建立基线",
        )

    lost = res["lost"]
    if lost:
        detail = "；".join(
            f"{x['file']}: 丢 {x['missing_id']}" for x in lost[:4]
        )
        return emit(
            "P25", RED, "账本不许被并发写入抹掉条目",
            fact=f"journal {res['records']} 次写入，覆盖 {res['files']}；发现 {len(lost)} 处 id 消失：{detail}",
            expect="任何曾出现过的 id 要么仍在，要么在 state/loop/supersede_map.json 登记被接管",
            actual=f"{len(lost)} 处丢失，未登记",
            source="state/loop/_ledger_journal.jsonl ↔ issues/result/recheck",
            repro="python scripts/probes/p25_ledger_lost_update.py --selftest  # 4 条控制组",
            impact="闭环条目/未闭 issue 会静默消失，P04 因两边一起被重写而照样全绿",
        )

    return emit(
        "P25", GREEN, "账本不许被并发写入抹掉条目",
        fact=f"journal {res['records']} 次写入，跟踪 {res['files']}，无 id 消失",
        expect="journal 里出现过的 id 必须在当前账本里仍存在，或被 supersede_map 登记接管",
        actual="0 处丢失",
        source="state/loop/_ledger_journal.jsonl ↔ issues/result/recheck",
        repro="python scripts/probes/p25_ledger_lost_update.py --selftest",
        impact="无：条目可追溯，不会出现「上轮立的条这轮凭空没了」",
        facts={"records": res["records"], "lost": 0},
    )


if __name__ == "__main__":
    sys.exit(main())
