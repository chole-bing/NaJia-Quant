"""DR4-02 迁移：把包等级字段统一到 `rank`（可重复运行）。

规则（与 ruling_4 DR4-02=A 及 constraints 第 1 条一致）：
  1. 若包内有旧键 package_rank 且没有 rank → 把旧值迁到 rank
  2. 任一来源为 "official" → 结果必须是 "official"（已 official 不被 draft 覆盖）
  3. 非法值/缺失 → "draft"
  4. 迁移完删掉 package_rank，避免两套名字长期并存
重复运行不会改变结果（幂等）。
"""
from __future__ import annotations

import glob
import json

changed = 0
for p in sorted(glob.glob("c/packages/*/package.json")):
    d = json.load(open(p, encoding="utf-8"))
    before = (d.get("rank"), d.get("package_rank"))
    vals = {v for v in (d.get("rank"), d.get("package_rank")) if v in ("draft", "official")}
    rank = "official" if "official" in vals else ("draft" if "draft" in vals else "draft")
    d["rank"] = rank
    d.pop("package_rank", None)
    after = (d.get("rank"), d.get("package_rank"))
    json.dump(d, open(p, "w", encoding="utf-8", newline="\n"), ensure_ascii=False, indent=2)
    if before != after:
        changed += 1
    print(f"{p.split(chr(92))[-2]}: {before} -> {after}")
print("changed_files", changed)
