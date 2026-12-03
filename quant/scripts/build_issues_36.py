# -*- coding: utf-8 -*-
"""R36 issues_36 建账（机械映射，元规则 34 相似度去重）。

规则（来自 r36 D 路任务书）：
  a) task_card_36.json 的每条 items → {id, claim=task 字段, severity, source, status:"doing"}
  b) recheck_35 still_open（R16-02/R30-01/R35-01/R35-02）原样带回（claim 不变）
  c) 相似度去重：新号条目与 backlog_frozen 或 issues_31..35 任一 claim 相似度>0.8 → 不许立，写 supersede 报告
  d) 最前是 P00 探针区（本轮探针 7/7 全绿，无 PROBE 红条）
id 解析：issue_ids[0]；issue_ids 为 ["PKG"]（泛号）时用 card item id（全局唯一）。
"""
from __future__ import annotations

import difflib
import json
from pathlib import Path

SD = Path(__file__).resolve().parents[1] / "state" / "loop"
THRESH = 0.8
STILL_OPEN = ("R16-02", "R30-01", "R35-01", "R35-02")


def load(p):
    return json.loads(p.read_text(encoding="utf-8-sig"))


def main() -> int:
    card = load(SD / "task_card_36.json")
    iss35 = load(SD / "issues_35.json")

    so = {it["id"]: it for it in iss35["issues"] if it.get("id") in STILL_OPEN}
    assert set(so) == set(STILL_OPEN), f"issues_35 缺 still_open 条目：{set(STILL_OPEN) - set(so)}"

    # 相似度语料：backlog_frozen + issues_31..35
    corpus = []
    seen = set()
    bf = load(SD / "backlog_frozen.json")
    for it in bf.get("items") or []:
        corpus.append((str(it.get("id")), str(it.get("claim") or "")))
        seen.add(str(it.get("id")))
    for n in (31, 32, 33, 34, 35):
        d = load(SD / f"issues_{n}.json")
        for it in d.get("issues") or []:
            i = str(it.get("id"))
            corpus.append((i, str(it.get("claim") or "")))
            seen.add(i)

    entries, superseded, reused = [], [], []
    for item in card.get("items") or []:
        iid0 = (item.get("issue_ids") or [None])[0]
        cid = str(item["id"])
        eid = cid if (not iid0 or iid0 == "PKG") else str(iid0)

        note = ""
        if eid in STILL_OPEN:
            claim = so[eid]["claim"]
            note = "r35 still_open 原样带回（claim 不变）"
        else:
            claim = str(item.get("task") or "")

        # 元规则 34：新号与旧条相似度>0.8 → 不许立新号，沿用老号（r35 先例），写 supersede 报告
        if eid not in seen:
            best_r, best_id = 0.0, None
            for rid, text in corpus:
                r = difflib.SequenceMatcher(None, claim, text).ratio()
                if r > best_r:
                    best_r, best_id = r, rid
            if best_r > THRESH:
                old = eid
                eid = best_id
                note = f"元规则34：候选新号 {old} 与 {best_id} 相似度 {best_r:.2f}>0.8，不许立新号，沿用老号"
                if eid in STILL_OPEN:
                    claim = so[eid]["claim"]
                superseded.append({"candidate_id": old, "card_id": cid, "superseded_by": eid,
                                   "ratio": round(best_r, 4), "action": "沿用老号（不立新号）"})
        elif eid in STILL_OPEN or eid in seen:
            reused.append({"id": eid, "card_id": cid, "why": "老号沿用（issue_ids/backlog 已有），非新立"})

        if eid in STILL_OPEN:
            entries.append({"id": eid, "card_id": cid, "issue_ids": item.get("issue_ids"),
                            "severity": item.get("severity"), "source": item.get("source"),
                            "claim": claim, "status": "doing", "note": note})
        else:
            entries.append({"id": eid, "card_id": cid, "issue_ids": item.get("issue_ids"),
                            "severity": item.get("severity"), "source": item.get("source"),
                            "claim": claim, "status": "doing"})

    # still_open 里不在卡片上的（R35-02）也要带回
    carried_only = []
    for k in STILL_OPEN:
        if k not in {e["id"] for e in entries}:
            entries.append({"id": k, "card_id": so[k].get("card_id"),
                            "severity": so[k].get("severity"), "source": None,
                            "claim": so[k]["claim"], "status": "doing",
                            "note": "r35 still_open 原样带回（claim 不变，card 无对应条）"})
            carried_only.append(k)

    # id 唯一性
    ids = [e["id"] for e in entries]
    dups = {i for i in ids if ids.count(i) > 1}
    assert not dups, f"issues_36 出现重复 id：{dups}"

    p00 = {"id": "P00", "card_id": None, "issue_ids": ["P00"], "severity": "-",
           "source": "task_card_36.json.driver_notes + r36 启动指令",
           "claim": "P00 探针区：本轮探针 7/7 全绿（P01–P07 全 GREEN），无 PROBE 红条",
           "status": "done"}

    doc = {
        "round": 36,
        "round_type": "dev_carry",
        "generated_by": "scripts/build_issues_36.py（dev-D-r36：机械映射 task_card_36 + still_open 带回 + 元规则34 去重）",
        "probe_zone": {"p00": "本轮探针 7/7 全绿（P01–P07），无 PROBE 红条", "red": []},
        "must_carry_back": list(STILL_OPEN),
        "dedup_note": f"元规则34：新号与 backlog_frozen/issues_31..35 相似度>{THRESH} 不许立，改沿用老号 {len(superseded)} 条（见 supersede_report）；"
                      f"老号沿用 {len(reused)} 条（id 与 backlog/近5轮已有一致，非新立）",
        "supersede_report": {"threshold": THRESH, "corpus": "backlog_frozen.json + issues_31..35.json",
                             "superseded_new_to_old": superseded, "reused_old": reused},
        "issues": [p00] + entries,
    }

    out = SD / "issues_36.json"
    out.write_text(json.dumps(doc, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(f"issues_36.json 写入 {out}")
    print(f"  P00 探针区 1 条 + 卡片映射 {len(entries)} 条（其中 still_open 带回 {len(STILL_OPEN)} 条，仅带回不在卡 {carried_only}）")
    print(f"  元规则34 改沿用老号 {len(superseded)} 条 / 老号沿用 {len(reused)} 条")
    for s in superseded:
        print(f"    沿用: {s['candidate_id']}（card {s['card_id']}）→ {s['superseded_by']} ratio={s['ratio']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
