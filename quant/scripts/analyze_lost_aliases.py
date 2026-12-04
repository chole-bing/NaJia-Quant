# -*- coding: utf-8 -*-
"""识别失联条目里的「别名组」，算清 175 条里到底有几个独立缺陷。

为什么需要
----------
r57 修好失联检测后报出 175 条，但里面混着大量别名：
  · `HR-78-NF78` 与 `NF78-HR-78` 是同一件事的两个写法
  · `FIX-NF87-HR-87` 与 `HR-87-NF87` 是「缺陷」与「修复动作」
  · `PKG-SHA3-2 / 3-3 / 3-4` 是一个包线的三个步骤，不是三个缺陷
把它们都当独立缺陷，待办池会虚胖，且「队列还剩 N 条」这个数失去意义。

判定规则（保守：宁可漏判，不许误合）
------------------------------------
一条 id 拆成「原子标记」：HR-78 / NF78 / R49-08 / P06 / FUNC-04 ……
  A. 两 id 的原子标记集合完全相同 → 同一条（纯重排）
  B. 一方的原子集合是另一方的真子集，且短的一方 ≤2 个标记 → 视为同一件事的
     缩写/展开（如 FIX-NF87-HR-87 含 {NF87, HR-87}，HR-87-NF87 也含 {NF87, HR-87}）
  C. **不合并**：同一前缀的编号兄弟（PKG-SHA3-2/3/4）——它们是拆件，
     按元规则 42 本来就该合，但那属于「包线拆件」不是「别名」，另算一类。

输出：state/loop/lost_alias_57.json
"""
from __future__ import annotations

import io
import json
import re
from datetime import datetime
from pathlib import Path

SD = Path(__file__).resolve().parents[1] / "state" / "loop"
NOW = datetime.now().astimezone().isoformat(timespec="seconds")

ATOM = re.compile(r"(HR-\d+[a-z]?|NF\d+|R\d+-\d+[A-Z]?|P\d+[a-z]?|FUNC-\d+|"
                  r"MC-[A-Z0-9-]+|PKG-SHA\d+(?:-\d+)?|LEDGER-[A-Z0-9-]+|"
                  r"UNFREEZE-[A-Z0-9-]+)", re.I)


def atoms(s: str) -> frozenset[str]:
    out = set()
    for m in ATOM.finditer(s.upper()):
        t = m.group(1).upper()
        t = re.sub(r"^R(\d+)", r"R\1", t)
        out.add(t)
    return frozenset(out)


def residual(s: str) -> str:
    """去掉原子标记与 FIX 前缀后剩下的语义文字。

    为什么需要：原子集合相同不代表同一件事。
    `HR-44-PT`（运行追踪）与 `HR-44-TU`（调优前置体检）原子集都是 {HR-44}，
    但它们是两条不同的活 —— 只看原子集会把它们错并成一条，进而让待办池少一条真活。
    r57 第一版就踩了这个，被自己的输出抓到（HR-44-PT == HR-44-TU）。
    规则：残差去 FIX 后仍不同 → 不是别名（宁漏判，不误合）。
    """
    t = s.upper()
    for m in sorted(ATOM.findall(t), key=len, reverse=True):
        t = t.replace(m, " ")
    t = re.sub(r"\bFIX\b", " ", t)
    return re.sub(r"[^A-Z0-9]+", "", t)


def main() -> int:
    lost = json.load(io.open(SD / "_lost_tmp_57.json", encoding="utf-8-sig"))["lost"]
    groups: list[dict] = []
    used: set[str] = set()

    for i, a in enumerate(lost):
        if a["id"] in used:
            continue
        sa = atoms(a["id"])
        ra = residual(a["id"])
        grp = [a["id"]]
        for b in lost[i + 1:]:
            if b["id"] in used:
                continue
            sb = atoms(b["id"])
            if not sa or not sb:
                continue
            rb = residual(b["id"])
            same = sa == sb and ra == rb
            subset = (sa < sb or sb < sa) and min(len(sa), len(sb)) <= 2 and ra == rb
            if same or subset:
                grp.append(b["id"])
                used.add(b["id"])
        used.add(a["id"])
        if len(grp) > 1:
            groups.append({"atoms": sorted(sa), "members": grp})

    # 包线拆件（同前缀连续编号）
    pkg = [x["id"] for x in lost if re.match(r"^PKG-SHA\d+-\d+$", x["id"].upper())]
    merged = sum(len(g["members"]) - 1 for g in groups)

    out = {
        "round": 57,
        "generated_at": NOW,
        "total_lost": len(lost),
        "alias_groups": len(groups),
        "ids_absorbed_by_alias": merged,
        "distinct_after_alias": len(lost) - merged,
        "pkg_step_entries": len(pkg),
        "pkg_note": (f"{len(pkg)} 条 PKG-SHA*-* 是包线拆件（元规则 42：一件事拆成 N 条），"
                     f"按包线合并后只算 {len(set(re.sub(r'-[0-9]+$', '', p) for p in pkg))} 件"),
        "groups": groups,
    }
    (SD / "lost_alias_57.json").write_text(
        json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")

    print(f"失联 {len(lost)} 条 → 别名组 {len(groups)} 组，吸收 {merged} 条 → "
          f"独立约 {len(lost) - merged} 条")
    for g in groups[:12]:
        print("  ", " == ".join(g["members"]))
    print(f"另有包线拆件 {len(pkg)} 条")
    print(f"报告 → state/loop/lost_alias_57.json")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
