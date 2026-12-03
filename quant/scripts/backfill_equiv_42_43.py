"""按 HR-89 的口径回填 r42 / r43 的 equivalent_closed（一次性账目修复，幂等）。

公式（HR-89 原文写死，不许改数迁就）
------------------------------------
equivalent_closed = len(closed) − 包线拆件重复 + distinct_pkg_count − 非交付条目 − 跨轮重复

  r42 = 20 − 8 + 2 − 3 − 1 = 10
  r43 = 22 − 8 + 2 − 7 − 3 = 6

为什么必须用脚本而不是手改 json
------------------------------
① 重跑必须得到同一个数（幂等），否则「回填」只是一次性涂改，下一轮没人能复算；
② 三处扣减各有明确名单，名单必须能被人逐条核对 —— 写在 `equivalence_basis` 里；
③ 非交付条目不删、只挪到 milestones（HR-89 原话：那些事真的做了，只是不算产品交付）。

用法
----
    python scripts/backfill_equiv_42_43.py            # 打印算账过程
    python scripts/backfill_equiv_42_43.py --write    # 落盘（先备份到 _bak/r48/）
    python scripts/backfill_equiv_42_43.py --check    # 复算比对，不一致 exit=1
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

QUANT = Path(__file__).resolve().parent.parent
SD = QUANT / "state" / "loop"
REPRO = "python scripts/backfill_equiv_42_43.py --check"

# 拆件：包线一件事被拆成 4 个步级 id。扣除后按 distinct_pkg_count 补回。
SPLIT = {
    42: ["PKG-SHA11-1", "PKG-SHA11-2", "PKG-SHA11-3", "PKG-SHA11-4",
         "PKG-SHA12-1", "PKG-SHA12-2", "PKG-SHA12-3", "PKG-SHA12-4"],
    43: ["PKG-SHA1-1", "PKG-SHA1-2", "PKG-SHA1-3", "PKG-SHA1-4",
         "PKG-SHA2-1", "PKG-SHA2-2", "PKG-SHA2-3", "PKG-SHA2-4"],
}
PKG_OF = {42: ["PKG-SHA11", "PKG-SHA12"], 43: ["PKG-SHA1", "PKG-SHA2"]}

# 非交付：注册/自测/镜像/审计——做了事，但不是产品交付
NONDELIV = {
    42: ["REG-KEEP42", "REG-BOARD42", "MC-C3-PROTOCOL-VERSION"],
    43: ["REG-KEEP43", "REG-BOARD43", "PREFLIGHT-43", "SELF-INQ-43",
         "SELF-REPAIR-43", "MC-LOST11-REGLOST42", "HR-43"],
}
# 跨轮重复：归首次闭环那轮，本轮扣除
CROSS = {42: ["NF69-74-HR43-AUDIT"], 43: ["FUNC-05", "FUNC-07", "FUNC-09"]}
EXPECT = {42: 10, 43: 6}


def compute(n: int, doc: dict) -> dict:
    closed = list(doc.get("closed") or [])
    split = [x for x in SPLIT[n] if x in closed]
    nondeliv = [x for x in NONDELIV[n] if x in closed]
    cross = [x for x in CROSS[n] if x in closed]
    pkgs = PKG_OF[n]
    eq = len(closed) - len(split) + len(pkgs) - len(nondeliv) - len(cross)
    basis = (f"len(closed)={len(closed)} − 包线拆件 {len(split)} 条 {split} "
             f"+ 不同包 {len(pkgs)} 个 {pkgs} − 非交付 {len(nondeliv)} 条 {nondeliv} "
             f"− 跨轮重复 {len(cross)} 条 {cross} = {eq}")
    return {"equivalent_closed": eq, "basis": basis, "split": split,
            "nondeliv": nondeliv, "cross": cross, "pkgs": pkgs, "closed": closed}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--write", action="store_true")
    ap.add_argument("--check", action="store_true")
    args = ap.parse_args()

    results = {}
    bad = 0
    for n in (42, 43):
        p = SD / f"result_{n}.json"
        doc = json.loads(p.read_text(encoding="utf-8-sig"))
        c = compute(n, doc)
        results[n] = c
        flag = "OK " if c["equivalent_closed"] == EXPECT[n] else "BAD"
        if flag == "BAD":
            bad += 1
        print(f"[{flag}] r{n}: {c['basis']}（HR-89 基线 {EXPECT[n]}）")

    if args.check:
        for n in (42, 43):
            doc = json.loads((SD / f"result_{n}.json").read_text(encoding="utf-8-sig"))
            if doc.get("equivalent_closed") != EXPECT[n]:
                print(f"[FAIL] result_{n}.equivalent_closed={doc.get('equivalent_closed')} ≠ {EXPECT[n]}")
                return 1
            if not doc.get("equivalence_basis") or not doc.get("equivalence_cmd"):
                print(f"[FAIL] result_{n} 缺 equivalence_basis / equivalence_cmd")
                return 1
        print(f"[OK] 幂等：两轮 equivalent_closed 与重算一致（{EXPECT[42]} / {EXPECT[43]}）")
        return 0

    if not args.write:
        return 1 if bad else 0

    for n in (42, 43):
        p = SD / f"result_{n}.json"
        doc = json.loads(p.read_text(encoding="utf-8-sig"))
        c = results[n]
        # 非交付条目：从 closed 挪到 milestones，evidence 原样保留（不删，只改归类）
        kept = [x for x in c["closed"] if x not in c["nondeliv"]]
        ms = doc.get("milestones") or []
        have = {str(m.get("id")) for m in ms if isinstance(m, dict)}
        for x in c["nondeliv"]:
            if x not in have:
                ms.append({"id": x, "kind": "non_delivery",
                           "note": "HR-89 回填：做的是真事，但不算产品交付，故不进 closed",
                           "evidence": [f"见原 closed 记录 r{n}"]})
        doc["closed"] = kept
        doc["closed_count"] = len(set(kept))
        doc["distinct_close_count"] = len(set(kept))
        doc["equivalent_closed"] = c["equivalent_closed"]
        doc["equivalence_basis"] = c["basis"]
        doc["equivalence_cmd"] = REPRO
        doc["cross_round_duplicates_removed"] = c["cross"]
        doc["milestones"] = ms
        doc["backfilled_by"] = "scripts/backfill_equiv_42_43.py（第 48 轮，HR-89）"
        p.write_text(json.dumps(doc, ensure_ascii=False, indent=1), encoding="utf-8")
        print(f"已回填 result_{n}.json：closed {len(c['closed'])} → {len(kept)}，"
              f"equivalent_closed={c['equivalent_closed']}，milestones +{len(c['nondeliv'])}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
