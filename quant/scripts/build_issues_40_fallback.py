# -*- coding: utf-8 -*-
"""r40 issues_40 兜底机械生成（编排方，元规则40：账本机械生成合法，非产品代码）。

仅在审核 Agent 读长协议卡死时启用。机械映射 task_card_40.items -> issues schema，
带回 must_carry 5 条 + PROBE-P04/P06/P11 立账 + 元规则34 相似度去重。
产到 issues_40.json（若审核方已落实质内容则不要用本脚本覆盖）。
"""
from __future__ import annotations
import difflib, json
from pathlib import Path

SD = Path(__file__).resolve().parents[1] / "state" / "loop"
THRESH = 0.8
MUST_CARRY = [
    "编排方下一轮受控重启8877(theme/list,pref,overview.sources三端点在8877生效,复核必读G四项)",
    "R30-01待12-01 15:30盘后包发布后重跑当日九步(P06预期回GREEN)",
    "HR-64 decision_request_38三选项待老板拍板(推荐A),未拍板不许改accept/check.py",
    "P11 F折减超期240天待HR-65探针上线收敛",
    "HR-65..77 applied=false 顺延(本轮入卡8+顺延7)",
]
PROBE_RED = ["PROBE-P04", "PROBE-P06", "PROBE-P11"]


def load(p):
    return json.loads(Path(p).read_text(encoding="utf-8-sig"))


def main():
    card = load(SD / "task_card_40.json")
    prev = load(SD / "issues_39.json")

    # 语料：backlog_frozen + issues_35..39
    corpus = {}
    for n in (35, 36, 37, 38, 39):
        p = SD / f"issues_{n}.json"
        if p.exists():
            for it in load(p).get("issues") or []:
                corpus[str(it.get("id"))] = str(it.get("claim") or "")
    bf = SD / "backlog_frozen.json"
    if bf.exists():
        for it in load(bf).get("items") or []:
            corpus.setdefault(str(it.get("id")), str(it.get("claim") or ""))

    prev_by_id = {str(i.get("id")): i for i in prev.get("issues") or []}

    entries, superseded = [], []
    seen_ids = set()
    for item in card.get("items") or []:
        cid = str(item["id"])
        iid0 = (item.get("issue_ids") or [None])[0]
        # P00 探针红条必须用完整编号 PROBE-PXX 立账（G20）；issue_ids 里的裸 PXX 会覆盖它
        if item.get("source") == "P00":
            eid = cid
        else:
            eid = cid if (not iid0 or iid0 == "PKG") else str(iid0)
        claim = str(item.get("task") or "")
        note = ""

        # 元数据沿用旧 issue 的 queue_item / escalate / area（若存在）
        old = prev_by_id.get(eid) or {}
        queue_item = old.get("queue_item", "T3")
        escalate = old.get("escalate", "L2")
        area = old.get("area", "loop")

        # 元规则34：新号与旧条相似度>0.8 -> 沿用老号
        # 但探针红条 id 必须原样保留（G20 硬判据：RED 必须有对应编号立账），不参与去重
        if eid not in corpus and eid not in PROBE_RED:
            best_r, best_id = 0.0, None
            for rid, text in corpus.items():
                r = difflib.SequenceMatcher(None, claim, text).ratio()
                if r > best_r:
                    best_r, best_id = r, rid
            if best_r > THRESH:
                superseded.append({"candidate": eid, "by": best_id, "ratio": round(best_r, 4)})
                eid = best_id
                note = f"元规则34：相似度{best_r:.2f}>0.8，沿用老号{best_id}"

        if eid in seen_ids:
            continue
        seen_ids.add(eid)
        entries.append({
            "id": eid, "card_id": cid, "issue_ids": item.get("issue_ids"),
            "severity": item.get("severity", "major"), "source": item.get("source"),
            "claim": claim, "status": "doing" if eid not in PROBE_RED else "open",
            "defer_note": None, "issue_ref": None, "escalate": escalate,
            "close_evidence": None, "queue_item": queue_item, "area": area,
            "_note": note or None,
        })

    # must_carry 5 条原样带回（若未在卡里）
    carried = []
    for mc in MUST_CARRY:
        if mc not in seen_ids:
            entries.append({
                "id": mc, "card_id": None, "issue_ids": [mc], "severity": "major",
                "source": "must_carry", "claim": mc, "status": "open",
                "defer_note": None, "issue_ref": None, "escalate": "L2",
                "close_evidence": None, "queue_item": "T3", "area": "loop",
                "_note": "must_carry 原样带回（上轮掉队，不得再掉）",
            })
            seen_ids.add(mc)
            carried.append(mc)

    doc = {
        "round": 40,
        "round_type": "dev_carry",
        "generated_by": "scripts/build_issues_40_fallback.py（编排方机械生成，审核Agent卡死兜底；元规则40账本合法）",
        "probe_zone": {
            "p00": "本轮探针 11 条：RED 3（P04/P06/P11）/ GREEN 8；RED 已立账 PROBE-P04/P06/P11",
            "red": PROBE_RED, "green": ["P01", "P02", "P03", "P05", "P07", "P08", "P09", "P10"],
        },
        "must_carry_back": MUST_CARRY,
        "dedup_note": f"元规则34：相似度>{THRESH} 沿用老号 {len(superseded)} 条",
        "supersede_report": {"threshold": THRESH, "corpus": "issues_35..39 + backlog_frozen",
                             "superseded": superseded},
        "issues": entries,
        "sync_note": "编排方兜底生成；若审核Agent后续落实质内容，以其为准（审核方权威更高）",
    }
    out = SD / "issues_40.json"
    out.write_text(json.dumps(doc, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(f"issues_40.json 写入：{len(entries)} 条（卡映射 + must_carry 带回 {len(carried)}）")
    print(f"PROBE RED 立账：{[x for x in PROBE_RED if x in seen_ids]}")
    print(f"元规则34 沿用老号 {len(superseded)} 条")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
