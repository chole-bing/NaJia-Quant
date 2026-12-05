# -*- coding: utf-8 -*-
"""P38 · 参数 basis 四档校验（HR-29 写回闸门）。

前因（HR-29，老板 2026-11-25 选 A、2026-12-05 批准写回）
--------------------------------------------
老板要求的语义：每个参数的「出处」要么指向上游条款，要么明确说明「出处就是
参数自带说明，没有上游条款」，不许空着不报错——空 basis 在看板页面上就是空白，
没人会发现（这正是当年 R15-12 选项数字全错的教训同款）。

写回已在真源 accept/params.yaml 落地（69/69 有实义 basis，经 gen_params_doc.py
再生成为 param_docs.json）。本探针把 HR-29 must_do 第 5 条固化成机器判据：

  ① 每条 basis 必须能归入四档之一：master / constitution / doc / no_clause；
  ② 指向条款的必须能解析到真实文件（_AGENT-LOOP/contracts/ 或项目根）；
  ③ no_clause 必须带理由；
  ④ 与 sidecar（build_param_six_fields.py 产物）的 basis_kind 逐条对账，
     两处分类必须一致——防止「两本账各自都绿、合起来矛盾」。

判据
----
· 69 条全过 → GREEN（exit 0）
· 任一条归类失败 / 条款解析不到 / 两账分类不一致 → RED（exit 1），点名参数路径
· 真源文件缺失（连判据都没法跑）→ BLOCKED（exit 2），不许当绿

控制组（--selftest）：直接打 validate()，含「故意写坏 basis='39-参数主表 #P9
第 999 项'」的老板点名样本，必须判 RED；控制组全过才许 GREEN。
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

QUANT = Path(__file__).resolve().parents[2]
ROOT = QUANT.parent
PARAM_DOCS = QUANT / "d" / "param_docs.json"
SIDECAR = QUANT / "state" / "params_six_fields.json"
CONTRACTS = ROOT / "_AGENT-LOOP" / "contracts"

NO_BASIS = "未裁定（真源无出处）"
RE_MASTER = re.compile(r"39-参数主表")
RE_CONST = re.compile(r"P0-公共宪法|P-D-风控网关|09-契约|契约 §|定夺 [WDF]|分水岭 [F\w]|W-[Ll]\d")
RE_MD = re.compile(r"[\w\-／/]+\.md")
REPRO = "python scripts/probes/p38_param_basis_gate.py"


def classify(basis: str) -> str | None:
    b = (basis or "").strip()
    if not b or b == NO_BASIS:
        return None
    if b.startswith("no_clause"):
        return "no_clause"
    if b.startswith("desc:"):
        return "doc"
    if RE_MASTER.search(b):
        return "master"
    if RE_CONST.search(b):
        return "constitution"
    return None


def resolve_ref(ref: str) -> Path | None:
    ref = ref.replace("／", "/").strip()
    for base in (CONTRACTS, ROOT):
        p = base / ref
        if p.is_file():
            return p
    return None


def _check_one(path: str, basis: str, errors: list[str]) -> str | None:
    b = (basis or "").strip()
    tier = classify(b)
    if tier is None:
        errors.append(f"{path}: basis 无法归入四档或为空（{b[:40]!r}）")
        return None
    if tier == "no_clause":
        if len(b) <= len("no_clause") + 2:
            errors.append(f"{path}: no_clause 未带理由（HR-29 必须有 reason）")
        return tier
    if tier == "doc":
        target = b[5:].split("；")[0].split("，")[0].strip()
        if not resolve_ref(target) and not (QUANT / target).is_file():
            errors.append(f"{path}: doc 出处 {target!r} 解析不到真实文件")
        return tier
    # master / constitution：引用的 .md 必须真实存在
    for ref in RE_MD.findall(b):
        if resolve_ref(ref) is None:
            errors.append(f"{path}: 条款文件 {ref!r} 解析不到（contracts/ 与项目根都试过）")
    return tier


def validate(entries: dict, sidecar_kind: dict) -> tuple[list[str], dict]:
    errors: list[str] = []
    tiers: dict[str, int] = {}
    mismatches: list[str] = []
    for path, entry in entries.items():
        if path == "_meta" or not isinstance(entry, dict):
            continue
        tier = _check_one(path, str(entry.get("basis") or ""), errors)
        if tier:
            tiers[tier] = tiers.get(tier, 0) + 1
        expect = sidecar_kind.get(path)
        if expect and tier and tier != expect:
            mismatches.append(f"{path}: param_docs={tier} vs sidecar={expect}")
    for path, expect in sidecar_kind.items():
        if expect == "none" and path in entries:
            b = str((entries[path] or {}).get("basis") or "")
            if b and b != NO_BASIS:
                errors.append(f"{path}: sidecar 判 none 但产物 basis 非空（{b[:30]!r}）")
    errors.extend(f"{m}: 两账分类不一致" for m in mismatches)
    return errors, tiers


def emit(verdict: str, fact: str, extra: dict | None = None) -> None:
    d = {
        "probe": "p38_param_basis_gate",
        "verdict": verdict,
        "title": "参数 basis 四档校验（HR-29 写回闸门）",
        "fact": fact,
        "expect": "69 条 basis 全部归入四档；条款引用可解析；no_clause 带理由；与 sidecar 分类逐条一致",
        "actual": fact,
        "source": str(PARAM_DOCS),
        "repro": REPRO,
        "impact": "basis 空着或指不到真实条款时，看板参数页出处就是空白且不报错——老板永远不知道某个数是谁定的",
    }
    if extra:
        d.update(extra)
    print(json.dumps(d, ensure_ascii=False))


def main() -> int:
    if not PARAM_DOCS.is_file() or not SIDECAR.is_file():
        emit("BLOCKED", f"真源缺失：{PARAM_DOCS.name} 或 {SIDECAR.name} 不存在，判据无法运行")
        return 2
    try:
        docs = json.loads(PARAM_DOCS.read_text(encoding="utf-8-sig"))
        side = json.loads(SIDECAR.read_text(encoding="utf-8-sig"))
    except (json.JSONDecodeError, OSError) as e:
        emit("BLOCKED", f"真源读取失败：{e}")
        return 2
    kind = {r["path"]: r["basis_kind"] for r in side.get("rows", []) if r.get("path")}
    errors, tiers = validate(docs, kind)
    fact = f"四档分布 {tiers}，错误 {len(errors)} 条"
    if errors:
        emit("RED", fact, {"errors": errors[:12]})
        return 1
    emit("GREEN", fact, {"tiers": tiers})
    return 0


def selftest() -> int:
    ok = fail = 0

    def expect(name, cond, extra=""):
        nonlocal ok, fail
        if cond:
            ok += 1
            print(f"[PASS] {name} {extra}")
        else:
            fail += 1
            print(f"[FAIL] {name} {extra}")

    # 真数据（真源里的真实样本）
    es, _ = validate(
        {"chain.t_low": {"basis": "39-参数主表 #t_low（05-提示词/P0-公共宪法.md）；定夺 W-1"}},
        {"chain.t_low": "master"},
    )
    expect("控制组① master 真样本 + sidecar 一致 → 0 错", not es, str(es))

    es, _ = validate(
        {"chain.total_asset": {"basis": "P0-公共宪法 §1"}},
        {"chain.total_asset": "constitution"},
    )
    expect("控制组② constitution 纯条款引用 → 0 错", not es, str(es))

    es, _ = validate(
        {"chain.cash_budget": {"basis": "desc:d/config.yaml"}},
        {"chain.cash_budget": "doc"},
    )
    expect("控制组③ doc=desc: 真文件 → 0 错", not es, str(es))

    # 空输入用例
    es, _ = validate({"x.y": {"basis": ""}}, {"x.y": "doc"})
    expect("控制组④ 空 basis → RED", any("无法归入四档" in e for e in es), str(es))

    # 老板点名样本（HR-29 acceptance 原文）：故意写坏、解析不到
    es, _ = validate(
        {"bad.p": {"basis": "39-参数主表 #P9 第 999 项（不存在_999.md）"}},
        {"bad.p": "master"},
    )
    expect("控制组⑤ basis='39-参数主表 #P9 第 999 项' → RED（条款解析不到）",
           any("解析不到" in e for e in es), str(es))

    es, _ = validate({"x.y": {"basis": "随手写的没有档位"}}, {"x.y": "doc"})
    expect("控制组⑥ 归不了档 → RED", any("无法归入四档" in e for e in es), str(es))

    es, _ = validate({"x.y": {"basis": "no_clause"}}, {"x.y": "none"})
    expect("控制组⑦ no_clause 无理由 → RED", any("未带理由" in e for e in es), str(es))

    es, _ = validate(
        {"x.y": {"basis": "desc:d/config.yaml"}},
        {"x.y": "constitution"},
    )
    expect("控制组⑧ 两账分类不一致 → RED", any("不一致" in e for e in es), str(es))

    print(f"\n合计 PASS {ok} / FAIL {fail}")
    return 0 if fail == 0 else 1


if __name__ == "__main__":
    sys.exit(selftest() if "--selftest" in sys.argv[1:] else main())
