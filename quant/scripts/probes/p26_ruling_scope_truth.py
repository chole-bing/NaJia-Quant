"""P26 · 「裁定已录入」不许冒充「代码已实现」。

为什么有这条（2026-12-03 第 55 轮实测，元规则 35）
--------------------------------------------------
`human_rulings.json` 里 `applied=true` 一个布尔同时表示两件事：
「老板的裁定已进台账」和「代码已实现」。两条混用后，出现了 7 条证据正文自己写着
「待施 / 完全没有 / current_state 只做算术」的裁定，却挂着 `applied=true`：

  HR-106 evidence.by          = "主Agent-落裁定(v2.8.29待施)"
  HR-109 evidence.current_state = "rebalance.py 只做算术…完全没有"

29 轮里没人发现，因为 `audit_human_rulings.py` 只问「有没有证据字段」，不问
「证据是不是在说没做」。这和 P01（反事实冒充事实）是同一类病：**声明与事实共用一本账**。

判据（三态，只认事实）
--------------------
事实：对每条 applied=true 用 `applied_evidence_lib` 抽证据并分类
      （runtime / declared / no_cmd / no_evidence / contradicted）。
声明：台账里该条的 `applied_scope`（implemented / decision_only）。

  ① 声明 implemented 但证据达不到 runtime            → RED（overclaim，最贵）
  ② 证据落进 bad 三档（no_evidence/no_cmd/contradicted）但未声明 decision_only → RED
  ③ bad 条目必须进机读欠账清单 `state/loop/ruling_evidence_<NN>.json` 的 bad_ids
     （缺清单 → BLOCKED，缺数据不许当绿）

控制组：--selftest 三组（overclaim→RED / 未声明→RED / 干净→GREEN）
"""
from __future__ import annotations

import json
import sys
import tempfile
from pathlib import Path

_HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(_HERE.parents[1]))
sys.path.insert(0, str(_HERE.parents[1] / "scripts"))

from scripts.probes._common import BLOCKED, GREEN, RED, emit  # noqa: E402
import ruling_evidence_audit as AUD  # noqa: E402

QUANT = _HERE.parents[1]
LOOP = QUANT / "state" / "loop"


def _latest_evidence_ledger() -> tuple[dict | None, str]:
    files = sorted(LOOP.glob("ruling_evidence_*.json"),
                   key=lambda p: p.stat().st_mtime)
    if not files:
        return None, "state/loop 下没有 ruling_evidence_*.json"
    p = files[-1]
    try:
        return json.loads(p.read_text(encoding="utf-8-sig")), str(p.relative_to(QUANT))
    except (OSError, ValueError) as exc:  # noqa: BLE001
        return None, f"{p.name} 读不了：{exc}"


def evaluate(doc: dict, ledger: dict | None, ledger_src: str) -> dict:
    res = AUD.audit(doc)
    by_id = {row["id"]: row for row in res["rows"]}
    overclaim, undeclared = [], []
    for r in doc.get("rulings") or []:
        if r.get("applied") is not True:
            continue
        rid = r.get("id")
        row = by_id.get(rid)
        if not row:
            continue
        scope = r.get("applied_scope")
        if scope == "implemented" and row["class"] != "runtime":
            overclaim.append(f"{rid}({row['class']})")
        if row["class"] in AUD.BAD_CLASSES and scope != "decision_only":
            undeclared.append(f"{rid}({row['class']},scope={scope})")
    bad_ids = set((ledger or {}).get("bad_ids") or [])
    missing_in_ledger = [row["id"] for row in res["rows"]
                         if row["class"] in AUD.BAD_CLASSES and row["id"] not in bad_ids]
    return {
        "applied_total": res["applied_total"],
        "counts": res["counts"],
        "bad_total": res["bad_total"],
        "overclaim": overclaim,
        "undeclared": undeclared,
        "missing_in_ledger": missing_in_ledger,
        "ledger_src": ledger_src,
    }


def _emit(ev: dict) -> int:
    problems = []
    if ev["overclaim"]:
        problems.append("① overclaim：%s 声明 implemented 但证据不是 runtime" % ev["overclaim"])
    if ev["undeclared"]:
        problems.append("② 未声明：%s 属于 bad 三档却没有 applied_scope=decision_only"
                        % ev["undeclared"])
    if ev["missing_in_ledger"]:
        problems.append("③ 未入欠账清单：%s 不在 %s 的 bad_ids 里"
                        % (ev["missing_in_ledger"], ev["ledger_src"]))
    if problems:
        return emit("P26", RED, "「已执行」与证据打架或有未声明欠账",
                    fact="；".join(problems)[:600],
                    expect="applied=true 要么证据 runtime 且声明 implemented，要么声明 decision_only 并进欠账清单",
                    actual="overclaim=%d undeclared=%d 未入清单=%d"
                           % (len(ev["overclaim"]), len(ev["undeclared"]),
                              len(ev["missing_in_ledger"])),
                    source="state/loop/human_rulings.json",
                    repro="python scripts/probes/p26_ruling_scope_truth.py",
                    impact="看板与报告会把「录了裁定」当「落了代码」，对外数字失真")
    return emit("P26", GREEN, "「已执行」与证据一致，欠账条目全部机读在册",
                fact="applied=%d（runtime %d / 其余已声明 decision_only %d），欠账 %d 条全在 %s"
                     % (ev["applied_total"], ev["counts"].get("runtime", 0),
                        ev["applied_total"] - ev["counts"].get("runtime", 0),
                        ev["bad_total"], ev["ledger_src"]),
                expect="overclaim=0 且 undeclared=0 且欠账全在册",
                actual="overclaim=0 undeclared=0 未入清单=0",
                source="state/loop/human_rulings.json",
                repro="python scripts/probes/p26_ruling_scope_truth.py",
                impact="本探针绿=「声明与证据一致、欠账在册」；它不代表那 24 条已实现")


def _selftest() -> int:
    ok = True

    def run(name, rulings, want):
        ev = evaluate({"rulings": rulings}, {"bad_ids": [r["id"] for r in rulings
                                                         if AUD.classify_ruling(r)[0] in AUD.BAD_CLASSES]},
                      "inline")
        verdict = "RED" if (ev["overclaim"] or ev["undeclared"] or ev["missing_in_ledger"]) else "GREEN"
        good = verdict == want
        print(f"{name:26s} expect={want:6s} actual={verdict:6s} "
              f"overclaim={ev['overclaim']} {'OK' if good else 'FAIL'}")
        return good

    ok &= run("G1 自述待施未声明", [{"id": "X1", "applied": True,
                                     "evidence": {"by": "v2.8.29待施"}}], "RED")
    ok &= run("G2 空证据硬说 implemented",
              [{"id": "X2", "applied": True, "evidence": None,
                "applied_scope": "implemented"}], "RED")
    ok &= run("G3 干净", [{"id": "X3", "applied": True, "applied_scope": "implemented",
                           "evidence": [{"cmd": "python scripts/x.py",
                                         "out": "exit=0 PASS", "exit": 0}]}], "GREEN")
    print(f"[selftest] {'PASS' if ok else 'FAIL'}")
    return 0 if ok else 1


def main() -> int:
    if "--selftest" in sys.argv:
        return _selftest()
    p = LOOP / "human_rulings.json"
    if not p.is_file():
        return emit("P26", BLOCKED, "台账缺失，无法判定", fact=str(p), expect="文件存在",
                    actual="不存在", source=str(p), repro="ls state/loop/human_rulings.json",
                    impact="无台账则本探针无法判定，按 BLOCKED 处理，不许当绿")
    doc = json.loads(p.read_text(encoding="utf-8-sig"))
    ledger, src = _latest_evidence_ledger()
    if ledger is None:
        return emit("P26", BLOCKED, "缺裁定证据欠账清单，无法判定",
                    fact=src, expect="state/loop/ruling_evidence_<NN>.json 存在",
                    actual="无清单",
                    source=str(p), repro="python scripts/ruling_evidence_audit.py --write --round 55",
                    impact="没有机读清单就无法确认「哪几条只录了裁定」，不许当绿")
    return _emit(evaluate(doc, ledger, src))


if __name__ == "__main__":
    sys.exit(main())
