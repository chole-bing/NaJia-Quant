# -*- coding: utf-8 -*-
"""M-E 资料准备台账校验（HR-76 / NF76）：每轮 task_card 含且仅含 1 条 ME- 条目，
资料文档含「这套方法需要哪些数据 / 我们现在有哪些 / 缺什么」三列表。

裁定边界（HR-76，老板 2026-12-01 08:52 勾选 A）
------------------------------------------------
· 12-15 交付完成后才启动 M-E 开发；现在只做「资料收集 + 技术选型对比」；
· 每轮 task_card 匀 1 条 M-E 资料类条目，id 前缀 ME-；
· 产出物落 docs/m-e/ 下的 markdown，必须含三列表；
· 禁止：对现有 2 套测试策略下优劣结论；把 ME- 算进主链闭环数；12-15 前写策略代码。

本脚本只做校验与台账，不编译策略代码、不编造资料文档。三态：
  0 = GREEN    恰好 1 条 ME- 且资料文档三列表齐全
  1 = RED      ME- 条目 >1（违反有且仅 1 条）或 1 条但文档三列表缺失
  2 = BLOCKED  本轮无 ME- 条目（not_started，建议下轮补），或缺数据无法判定

产物：state/loop/me_material_check_<round>.json（脚本产出台账）。
反例控制组用环境变量 NAJIA_TASK_CARD 覆盖 task_card 路径，NAJIA_ME_DOCS 覆盖 docs/m-e 路径。

用法：
    python scripts/gen_me_material_check.py --round 39
    python scripts/gen_me_material_check.py --round 39 --check-only   # 不写台账
退出码：0 GREEN / 1 RED / 2 BLOCKED(not_started)
"""
from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path

QUANT = Path(__file__).resolve().parents[1]
GREEN, RED, BLOCKED = 0, 1, 2
THREE_COLS = ("这套方法需要哪些数据", "我们现在有哪些", "缺什么")


def _task_card(round_no: int) -> Path:
    ov = os.environ.get("NAJIA_TASK_CARD")
    return Path(ov) if ov else QUANT / "state" / "loop" / f"task_card_{round_no}.json"


def _me_docs() -> Path:
    ov = os.environ.get("NAJIA_ME_DOCS")
    return Path(ov) if ov else (QUANT / "docs" / "m-e")


def _three_column_check(docs_dir: Path):
    """返回 (状态, 明细)。状态：ok / missing_docs / incomplete / none。"""
    md_files = sorted(docs_dir.glob("*.md")) if docs_dir.is_dir() else []
    if not md_files:
        return "missing_docs", {"files": [], "note": "docs/m-e/ 下无 markdown 资料文档"}
    results, all_ok = [], True
    for f in md_files:
        txt = f.read_text(encoding="utf-8-sig", errors="replace")
        found = {c: (c in txt) for c in THREE_COLS}
        ok = all(found.values())
        all_ok = all_ok and ok
        results.append({"file": f.name, "three_columns": found, "ok": ok})
    return ("ok" if all_ok else "incomplete"), results


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--round", type=int, required=True)
    ap.add_argument("--check-only", action="store_true")
    args = ap.parse_args()

    tc = _task_card(args.round)
    docs = _me_docs()
    if not tc.is_file():
        verdict, status = BLOCKED, "blocked"
        detail = f"缺 task_card：{tc}"
        me_items = []
        tres = {"state": "none", "detail": "task_card 缺失，未检查文档"}
    else:
        card = json.loads(tc.read_text(encoding="utf-8-sig"))
        items = card.get("items") if isinstance(card, dict) else None
        if not isinstance(items, list):
            verdict, status = BLOCKED, "blocked"
            detail = "task_card.items 不是 list"
            me_items = []
            tres = {"state": "none", "detail": "items 损坏，未检查文档"}
        else:
            me_items = [it for it in items
                        if isinstance(it, dict) and str(it.get("id", "")).startswith("ME-")]
            n = len(me_items)
            if n == 0:
                verdict, status = BLOCKED, "not_started"
                detail = (f"第 {args.round} 轮 task_card 无 ME- 条目（0 条）；"
                          "按 HR-76「每轮匀 1 条」建议下轮补 1 条 ME- 资料条目；"
                          "本轮不编造资料文档")
                tres = {"state": "none", "detail": "无 ME- 条目，未检查文档（不编文档）"}
            elif n > 1:
                verdict, status = RED, "red"
                detail = (f"第 {args.round} 轮 task_card 含 {n} 条 ME- 条目，"
                          f"违反「有且仅 1 条」：{[it.get('id') for it in me_items]}")
                tres = {"state": "none", "detail": "条目数违规，未检查文档"}
            else:
                dstate, ddetail = _three_column_check(docs)
                tres = {"state": dstate, "detail": ddetail}
                if dstate == "ok":
                    verdict, status = GREEN, "ok"
                    detail = f"恰好 1 条 ME-（{me_items[0].get('id')}）且资料文档三列表齐全"
                else:
                    verdict, status = RED, "red"
                    detail = (f"恰好 1 条 ME-（{me_items[0].get('id')}）但资料文档三列表"
                              f"校验不通过：{dstate}")

    payload = {
        "round": args.round,
        "generated_by": "scripts/gen_me_material_check.py",
        "by": "dev-D39",
        "verdict": {GREEN: "GREEN", RED: "RED", BLOCKED: "BLOCKED"}[verdict],
        "status": status,
        "me_count": len(me_items),
        "me_items": [{"id": it.get("id"), "task": str(it.get("task", ""))[:120]} for it in me_items],
        "three_column_check": tres,
        "suggestion": ("下轮 task_card 补 1 条 ME- 资料条目（id 前缀 ME-），"
                       "资料范围：量价关系/波浪理论/缠论/其他主流方法论；"
                       "产出 docs/m-e/<方法>.md 含三列；不占主链闭环数"
                       if status == "not_started" else ""),
        "detail": detail,
        "source": f"task_card_{args.round}.json + docs/m-e/",
    }
    print(json.dumps(payload, ensure_ascii=False, indent=1))

    if not args.check_only:
        out = QUANT / "state" / "loop" / f"me_material_check_{args.round}.json"
        out.write_text(json.dumps(payload, ensure_ascii=False, indent=1), encoding="utf-8")
        print(f"已写 {out.relative_to(QUANT)}")

    return verdict


if __name__ == "__main__":
    sys.exit(main())
