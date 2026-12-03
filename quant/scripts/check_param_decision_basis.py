# -*- coding: utf-8 -*-
"""R32-04 校验：参数「为什么是这个值」必须逐条有据，且不许编造裁定 id。

断言（任一不满足 → exit≠0 并点名参数）：
  1. 每条参数都有非空 decision_ref；
  2. basis_kind ∈ {decision, contract_only, default_undeclared}；
  3. decision 类：decision_ref 必须在裁定登记簿里真实存在（HR-xx / DRxx-yy / W-n），
     且 decision_quote 能在该裁定原文里**逐字搜到** —— 这条防「手写一个看起来合理的 id」；
  4. contract_only 类：decision_ref 必须以「契约·」开头、参数 must be locked=true、
     basis 非空（值由契约钉死，不是随手默认）；
  5. default_undeclared 类：decision_ref 必须正好是「未裁定·默认值」，且原 basis 契约
     章节仍在（不许把契约出处一起抹掉）。

用法：
  python scripts/check_param_decision_basis.py                    # 校验真源
  python scripts/check_param_decision_basis.py --file <副本>      # 控制组（负例）
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

QUANT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(QUANT / "scripts"))

import param_decisions as pd  # noqa: E402

LINEAGE = QUANT / "state" / "params_lineage.json"
KINDS = ("decision", "contract_only", "default_undeclared")


def check(path: Path) -> int:
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as e:
        print(f"FAIL 读不到 {path}: {type(e).__name__}: {e}")
        return 2
    params = payload.get("params") or []
    reg = pd.load_registry()
    bad: list[str] = []

    for p in params:
        name = p.get("name") or "<无名>"
        ref = p.get("decision_ref")
        kind = p.get("basis_kind")
        if kind not in KINDS:
            bad.append(f"{name}: basis_kind={kind!r} 不在 {KINDS}")
            continue
        if not isinstance(ref, str) or not ref.strip():
            bad.append(f"{name}: decision_ref 为空")
            continue
        if kind == "decision":
            rec = reg.get(ref)
            if not rec:
                bad.append(f"{name}: decision_ref={ref} 在 human_rulings/ruling_*/契约定夺里找不到（疑似编造）")
                continue
            quote = p.get("decision_quote")
            if not isinstance(quote, str) or not quote.strip():
                bad.append(f"{name}: decision 类缺 decision_quote（无法复核引用）")
            elif pd._norm(quote) not in pd._norm(rec["text"]):
                bad.append(f"{name}: decision_quote 在 {ref} 原文里搜不到 → {quote[:40]}")
        elif kind == "contract_only":
            if not ref.startswith("契约·"):
                bad.append(f"{name}: contract_only 的 decision_ref 必须以「契约·」开头，实际 {ref!r}")
            if p.get("locked") is not True:
                bad.append(f"{name}: contract_only 但 locked≠true（契约钉死与锁定状态自相矛盾）")
            if not str(p.get("basis") or "").strip():
                bad.append(f"{name}: contract_only 但 basis 为空（契约条款丢了）")
        else:  # default_undeclared
            if ref != pd.REF_UNDECLARED:
                bad.append(f"{name}: default_undeclared 的 decision_ref 必须是「{pd.REF_UNDECLARED}」，实际 {ref!r}")
            if not str(p.get("basis") or "").strip():
                bad.append(f"{name}: default_undeclared 但原 basis 契约章节被抹掉了")

    stat = {k: sum(1 for p in params if p.get("basis_kind") == k) for k in KINDS}
    total = len(params)
    covered = stat["decision"] + stat["contract_only"]
    print(f"文件: {path}")
    print(f"参数总数: {total}；decision={stat['decision']} "
          f"contract_only={stat['contract_only']} default_undeclared={stat['default_undeclared']}")
    print(f"可追到裁定/契约: {covered}/{total}；未裁定默认值: {stat['default_undeclared']}/{total}")

    if bad:
        print(f"\nFAIL {len(bad)} 条：")
        for b in bad:
            print("  ✗ " + b)
        return 1
    print("\nPASS：%d/%d 条参数都有 decision_ref，basis_kind 合法，"
          "decision 类引文可在裁定原文逐字搜到" % (total, total))
    return 0


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--file", default=str(LINEAGE), help="血缘表路径（控制组用副本）")
    return check(Path(ap.parse_args().file))


if __name__ == "__main__":
    raise SystemExit(main())
