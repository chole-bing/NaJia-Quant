# -*- coding: utf-8 -*-
"""裁定「已执行」真伪体检（HR43-C3-NOEVID 的机器化口子）。

为什么有这条（2026-12-03 第 55 轮实测）
--------------------------------------
`audit_human_rulings.py --check` 报 25 条违规，其中 22 条是 C3「applied=true 但抽不出
cmd/out」。人工逐条看下去发现**不止是缺证据**，有一类是证据自己写着「还没做」：

    HR-106 evidence.by  = "主Agent-落裁定(v2.8.29待施)"        ← 待施
    HR-109 evidence.current_state = "rebalance.py 只做算术…完全没有"  ← 自述未实现

也就是说 `applied=true` 被当成了「老板的裁定已录入」，而验收要的是「代码已实现」。
两件事共用一个布尔，才会出现「册子上已执行、代码里不存在」。

判据（只分类，不改业务结论）
--------------------------
对每条 applied=true 的裁定，用 `applied_evidence_lib` 的唯一口径抽证据，再分四档：

  no_evidence   四种形态都没抽出任何证据            → 必须立账
  no_cmd        有 out 没有 cmd（不可复跑）          → 必须立账
  contradicted  证据正文自述「待施 / 未实现 / 只做 / 完全没有」→ 必须立账（最贵的一类）
  declared      有 cmd 文本但没跑过 exit             → 记录，不算实现
  runtime       有 cmd + 数字 exit                   → 才允许标 implemented

`--annotate` 把结论写进台账的 `applied_scope`（implemented / decision_only）与
`applied_scope_reason`，**不改 applied 布尔**——改了会连带 22 条 status 判定，
那是另一批工作量（已在 issues 里挂着）。这样做的价值是：把「录了裁定」与「落了代码」
分开记账，看板上不再把前者算成后者。

用法
  python scripts/ruling_evidence_audit.py --check      # 有 no_evidence/no_cmd/contradicted 即 exit=1
  python scripts/ruling_evidence_audit.py --write      # 另写 state/loop/ruling_evidence_<NN>.json
  python scripts/ruling_evidence_audit.py --annotate   # 写 applied_scope（走 ledger_io 锁）
  python scripts/ruling_evidence_audit.py --selftest   # 4 条控制组
"""
from __future__ import annotations

import argparse
import copy
import json
import sys
import tempfile
from pathlib import Path

_HERE = Path(__file__).resolve().parent
if str(_HERE) not in sys.path:
    sys.path.insert(0, str(_HERE))
import applied_evidence_lib as EL  # noqa: E402

ROOT = _HERE.parent
LOOP = ROOT / "state" / "loop"
RULINGS = LOOP / "human_rulings.json"

# 证据正文里出现这些词 = 作者自己承认「还没做」。只收强标记，避免误伤
# 「不要等到…」「尚未定稿但已生效」这类叙述；宁少不多，中了要人工复核原文。
# 注意：不要把 `current_state` 这类**字段名**当标记——HR-106 的证据里有个
# current_state 键，第一版把字段名当自述，直接误伤成 contradicted（P26 当场抓到）。
CONTRA_MARKERS = ("待施", "待落地", "未落地", "未实施", "尚未实现", "完全没有",
                  "不存在该")

BAD_CLASSES = ("no_evidence", "no_cmd", "contradicted")


def _evidence_text(r: dict) -> str:
    """把这条裁定的全部证据字段拍平成一段文本（只用于关键词判定）。"""
    parts = []
    for k in EL.EVIDENCE_KEYS:
        if k in r:
            parts.append(json.dumps(r.get(k), ensure_ascii=False))
    return "\n".join(parts)


def classify_ruling(r: dict) -> tuple[str, str]:
    """返回 (档位, 说明)。档位见模块 docstring 四档 + runtime。"""
    tier, cand = EL.best_tier(r)
    # 现场复跑证据（runtime）优先于旧叙述：一条裁定后来补了 cmd+exit，就说明当初那句
    # 「待施」已被事实覆盖，不该再拿旧文案判它 contradicted。
    if tier == "runtime" and cand is not None and isinstance(cand.exit, int):
        return "runtime", "%s:%s 有 cmd + exit=%s" % (cand.field, cand.path, cand.exit)
    # 「证据自己说没做」比「没有证据」更贵，其次判：它证明作者知道没做还标了 applied=true。
    txt = _evidence_text(r)
    hits = [m for m in CONTRA_MARKERS if m in txt]
    if hits:
        return "contradicted", "证据正文自述未实现（命中 %s）" % ",".join(hits)
    if cand is None or tier == "empty":
        return "no_evidence", "4 种证据形态都没有 cmd/out"
    if not str(cand.cmd or "").strip():
        return "no_cmd", "%s:%s 有 out 无 cmd" % (cand.field, cand.path)
    return "declared", "%s:%s 有 cmd 文本但无数字 exit" % (cand.field, cand.path)


def audit(doc: dict) -> dict:
    rulings = doc.get("rulings") or []
    rows = []
    for r in rulings:
        if r.get("applied") is not True:
            continue
        klass, why = classify_ruling(r)
        rows.append({
            "id": r.get("id"),
            "class": klass,
            "why": why,
            "scope_should_be": "implemented" if klass == "runtime" else "decision_only",
            "scope_now": r.get("applied_scope"),
        })
    counts: dict[str, int] = {}
    for row in rows:
        counts[row["class"]] = counts.get(row["class"], 0) + 1
    bad = [row for row in rows if row["class"] in BAD_CLASSES]
    return {
        "applied_total": len(rows),
        "counts": counts,
        "bad_total": len(bad),
        "bad_ids": [row["id"] for row in bad],
        "rows": rows,
    }


def annotate(path: Path, result: dict, round_no: int) -> dict:
    """把 applied_scope 写进台账。只在字段缺失/需要变化时改，走 ledger_io 锁。"""
    sys.path.insert(0, str(_HERE))
    import ledger_io as L  # noqa: E402

    want = {row["id"]: row for row in result["rows"]}
    changed = []

    def _mut(doc):
        for r in doc.get("rulings") or []:
            row = want.get(r.get("id"))
            if not row:
                continue
            if r.get("applied_scope") == row["scope_should_be"]:
                continue
            r["applied_scope"] = row["scope_should_be"]
            r["applied_scope_reason"] = row["why"]
            changed.append(r.get("id"))

    L.update_json(path, _mut, round_no=round_no, actor="ruling_evidence_audit")
    return {"changed": len(changed), "ids": changed}


def _selftest() -> int:
    ok = True

    def _run(name, rulings, want_classes, want_bad):
        doc = {"rulings": rulings}
        res = audit(doc)
        got = [row["class"] for row in res["rows"]]
        good = got == want_classes and res["bad_total"] == want_bad
        print(f"{name:28s} expect={want_classes} bad={want_bad}  actual={got} bad={res['bad_total']}"
              f"  {'OK' if good else 'FAIL'}")
        return good

    ok &= _run("C1 有 cmd+exit 判 runtime",
               [{"id": "C1", "applied": True,
                 "evidence": [{"cmd": "python scripts/x.py", "out": "exit=0 PASS", "exit": 0}]}],
               ["runtime"], 0)
    ok &= _run("C2 空证据判 no_evidence",
               [{"id": "C2", "applied": True, "evidence": None}],
               ["no_evidence"], 1)
    ok &= _run("C3 自述待施判 contradicted",
               [{"id": "C3", "applied": True,
                 "evidence": {"at": "x", "by": "主Agent-落裁定(v2.8.29待施)"}}],
               ["contradicted"], 1)
    ok &= _run("C4 未 applied 不参与",
               [{"id": "C4", "applied": False, "evidence": None}],
               [], 0)

    # 第五组：--annotate 真写盘 + 回读一致（用临时文件，不碰生产台账）
    with tempfile.TemporaryDirectory() as td:
        p = Path(td) / "human_rulings.json"
        p.write_text(json.dumps({"rulings": [
            {"id": "A1", "applied": True,
             "evidence": [{"cmd": "python scripts/y.py", "out": "exit=0 PASS", "exit": 0}]},
            {"id": "A2", "applied": True, "evidence": None},
        ]}, ensure_ascii=False), encoding="utf-8")
        res = audit(json.loads(p.read_text(encoding="utf-8")))
        info = annotate(p, res, 0)
        back = json.loads(p.read_text(encoding="utf-8"))["rulings"]
        scopes = {r["id"]: r.get("applied_scope") for r in back}
        good = scopes == {"A1": "implemented", "A2": "decision_only"} and info["changed"] == 2
        print(f"{'C5 annotate 回读一致':28s} expect={{A1:implemented,A2:decision_only}} "
              f"actual={scopes} changed={info['changed']}  {'OK' if good else 'FAIL'}")
        ok &= good
    return 0 if ok else 1


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--check", action="store_true")
    ap.add_argument("--write", action="store_true")
    ap.add_argument("--annotate", action="store_true")
    ap.add_argument("--round", type=int, default=None)
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--selftest", action="store_true")
    args = ap.parse_args()

    if args.selftest:
        rc = _selftest()
        print(f"[selftest] {'PASS' if rc == 0 else 'FAIL'} exit={rc}")
        return rc

    if not RULINGS.is_file():
        print(f"[BLOCKED] 台账不存在：{RULINGS}")
        return 2

    doc = json.loads(RULINGS.read_text(encoding="utf-8-sig"))
    res = audit(doc)

    if args.write:
        nn = args.round if args.round is not None else "latest"
        out = LOOP / f"ruling_evidence_{nn}.json"
        payload = dict(res)
        payload["round"] = args.round
        payload["source"] = str(RULINGS.relative_to(ROOT))
        from datetime import datetime
        payload["generated_at"] = datetime.now().astimezone().isoformat(timespec="seconds")
        out.write_text(json.dumps(payload, ensure_ascii=False, indent=1), encoding="utf-8")
        print(f"已写 {out.relative_to(ROOT)}")

    if args.annotate:
        nn = args.round if args.round is not None else 0
        info = annotate(RULINGS, res, nn)
        print(f"已标注 applied_scope：变更 {info['changed']} 条 {info['ids']}")

    if args.json:
        # r57d：补 declared_ids。此前 --json 把 rows 整个丢掉，只留计数，
        # scripts/reconcile_evidence_count.py 想做 id 级对账拿不到 id，
        # 只好去解析人类可读输出 —— 结果严口径那边默认 --limit 20，28 条只抓到 20 条，
        # 对账得出「20 条」的假数字。id 列表必须在 JSON 里，不许让人猜。
        _rows = res.get("rows") or []
        print(json.dumps({**{k: v for k, v in res.items() if k != "rows"},
                          "declared_ids": sorted(r["id"] for r in _rows
                                                 if r.get("class") == "declared")},
                         ensure_ascii=False, indent=1))
    else:
        print(f"applied=true {res['applied_total']} 条：{res['counts']}")
        for row in res["rows"]:
            if row["class"] in BAD_CLASSES:
                print(f"  - {row['id']:8s} {row['class']:12s} {row['why']}")

    if args.check:
        # r57c：`declared` 也计入欠账。
        #
        # 为什么改（自陈：这是收紧，不是放宽）：本文件第 22 行自己写着
        #   declared  有 cmd 文本但没跑过 exit → **记录，不算实现**
        # 但 --check 只判 BAD_CLASSES（no_evidence / no_cmd / contradicted），
        # 于是 28 条「有 cmd 文本、从没跑过」的条目一路 PASS。同一批数据，
        # scripts/check_applied_evidence.py 判 33 条不合格、本脚本判 0 条不合格 ——
        # 两个检查器各说各话，正是项目宪法第 1 条要防的「同一事实两套判据」。
        # 现在把 declared 并进 FAIL 条件，两个检查器的方向一致了（数字仍可能差几条：
        # 那边的 weak/narrative 划分按证据位算，这边按条目算，差异下一轮对账）。
        _declared = int(res["counts"].get("declared") or 0)
        if res["bad_total"] or _declared:
            print(f"[audit] FAIL：{res['bad_total']} 条 applied=true 未被证实执行"
                  f"（no_evidence/no_cmd/contradicted）"
                  + (f" + {_declared} 条 declared（有 cmd 文本但没跑过 exit，按本文件定义"
                     f"「不算实现」）" if _declared else "")
                  + (f" → {res['bad_ids']}" if res["bad_total"] else ""))
            return 1
        print("[audit] PASS：applied=true 均有可复跑证据")
    return 0


if __name__ == "__main__":
    sys.exit(main())
