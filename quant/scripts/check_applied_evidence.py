#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""裁定销账的「证据最小集」检查：applied=true 必须带可重跑证据。

为什么要有（HR-74 ③ / 红线 3）
------------------------------
台账里 `applied=true` 的意思是「这条老板裁定已经落进产品了」。它是个**承诺**，
而承诺本身不带证据就会退化成「谁写谁算」。实测约定（03 §三 红线 3）：
  · 不许 applied=true 却没有 evidence；
  · 老板拍了板 ≠ 做完了；
  · 做了一次 ≠ 持续性任务结案。

本文件的判据只有一个来源
------------------------
证据形态的识别**全部交给 `applied_evidence_lib`**，本文件不再自己写正则。
原因（R50-01 根因）：台账跨 50 轮，证据存在 4 种形态（`evidence[]` /
`evidence_r38` / `partial_evidence` / 自由嵌套 dict）；旧版只读 `evidence`
且用正则猜，于是把 `evidence_r38` 的 18 条真证据全判成「无任何可重跑命令」，
得出「54 条缺证据」的假红。**检查器只认一种形态，就会把另一种形态的对账判成错。**

分档与判据
----------
  runtime   = 有命令 + 有实际退出码 + 有结果 → 合格（可复算）
  narrative = 有命令 + 有结果、缺退出码     → 不合格（没写退出码就无法判断跑没跑对）
  weak      = 只有命令或只有结论文字         → 不合格
  empty     = 什么都没有                    → 不合格

退出码：0 = 全部 runtime；1 = 有非 runtime 条目；2 = 台账缺失/不可解析。
注意：本脚本**只报不改**——销账是否成立要人或复核方判，机器只负责把缺口点出来。
真正的「跑一遍」在 `verify_applied_runtime.py`（它会把 narrative/weak 重跑成 runtime）。

用法：python scripts/check_applied_evidence.py [--limit 20]
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import applied_evidence_lib as L  # noqa: E402

QUANT = Path(__file__).resolve().parents[1]
RULINGS = QUANT / "state" / "loop" / "human_rulings.json"


def main() -> int:
    limit = 20
    if "--limit" in sys.argv:
        try:
            limit = int(sys.argv[sys.argv.index("--limit") + 1])
        except (IndexError, ValueError):
            pass
    if not RULINGS.is_file():
        print(f"[FAIL] 缺台账：{RULINGS}")
        return 2
    rulings = L.load_rulings(RULINGS)
    s = L.summarize(rulings)
    c = s["counts"]

    _json_mode = "--json" in sys.argv
    if not _json_mode:
        print(f"applied=true 共 {s['applied_total']} 条（口径：scripts/applied_evidence_lib.py）")
        for k in ("runtime", "narrative", "weak", "empty"):
            print(f"  {k:10s} {c[k]:2d}")

    bad = [(k, rid) for k in ("narrative", "weak", "empty") for rid in s[k]]
    # r57c：加 --json。理由不是「方便」，是**两个检查器必须能逐条对账**：
    # 同一批 applied=true，本脚本判「不合格 N 条」、scripts/ruling_evidence_audit.py
    # 判「bad_total M 条」，两边若只吐总数，读账的人无从知道是不是同一批 id。
    # 加了这个 flag 之后 scripts/reconcile_evidence_count.py 能做 id 级对账。
    if "--json" in sys.argv:
        print(json.dumps({
            "applied_total": s["applied_total"],
            "counts": {k: c[k] for k in ("runtime", "narrative", "weak", "empty")},
            "bad_total": len(bad),
            "bad_ids": sorted({rid for _k, rid in bad}),
            "tiers": {rid: k for k, rid in bad},
        }, ensure_ascii=False, indent=1))
        return 0 if not bad else 1
    if bad:
        print(f"\n不合格 {len(bad)} 条（列前 {min(limit, len(bad))}）：")
        for k, rid in bad[:limit]:
            tier, cand = L.best_tier(next(r for r in rulings if r.get("id") == rid))
            where = f"{cand.field}:{cand.path}" if cand else "无"
            print(f"  - {rid} [{k}] 证据位={where}")
        if len(bad) > limit:
            print(f"  …另 {len(bad) - limit} 条未列出（共 {len(bad)} 条）")
        print("\nRESULT=FAIL：存在销账缺证据的条目；逐条要么补证据、"
              "要么用 verify_applied_runtime.py 重跑一遍取真实退出码，要么回滚 applied=false")
        return 1

    print("\nRESULT=PASS：全部 applied=true 的裁定都是 runtime 档（命令 + 退出码 + 结果）")
    return 0


if __name__ == "__main__":
    sys.exit(main())
