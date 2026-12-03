# -*- coding: utf-8 -*-
"""r41 issues_42 机械生成器（编排方，元规则40：账本机械生成合法）。

输入：
  task_card_draft_41.json + evidence_r41_agent{A,B,C,D}.json + probe_report_41.json
机械映射 task_card.items -> issues_43 同款 schema：
  - P00 三条 PROBE-* 排最前（G20：RED 探针必须有完整编号立账，且 RED 状态=open）
  - 元规则34 相似度>0.8 沿用老号（探针红条不参与去重）
  - must_carry 从上轮 result 的 must_carry_next 原样带回
  - 字段口径（id/card_id/issue_ids/severity/source/claim/status/defer_note/
    issue_ref/escalate/close_evidence/queue_item/area）与 issues_43 一致

⚠ 默认 --dry-run：只统计、不写 issues_42.json。真正的生成由编排方在证据齐后
   显式加 --write 执行（本脚本交付时四路 evidence 尚在填充中，故禁止默认落盘）。
"""
from __future__ import annotations

import argparse
import difflib
import json
from collections import Counter
from pathlib import Path

SD = Path(__file__).resolve().parents[1] / "state" / "loop"
THRESH = 0.8


def load(p: Path):
    return json.loads(p.read_text(encoding="utf-8-sig"))


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--write", action="store_true",
                    help="真正写 issues_42.json；默认 dry-run 不落盘")
    ap.add_argument("--dry-run", action="store_true",
                    help="显式 dry-run（默认行为）：只统计不写盘")
    ap.add_argument("--round", type=int, default=44)
    args = ap.parse_args()
    if args.write and args.dry_run:
        ap.error("--write 与 --dry-run 互斥")
    args.write = args.write and not args.dry_run

    NN = args.round
    card_p = SD / f"task_card_{NN}.json"
    if not card_p.exists():
        card_p = SD / f"task_card_draft_{NN}.json"
    card = load(card_p)  # r41：终卡（草稿+编排方插入项 NF76/NF77）优先
    pr = load(SD / f"probe_report_{NN}.json")

    # 本轮 RED 探针（P00 三条），来自 probe_report_41 的 RED 集合
    red_probes = sorted({f"PROBE-{r.get('probe')}" for r in (pr.get("results") or [])
                         if r.get("verdict") == "RED" and r.get("probe")})
    green_probes = sorted({f"PROBE-{r.get('probe')}" for r in (pr.get("results") or [])
                           if r.get("verdict") == "GREEN" and r.get("probe")})

    # 语料：backlog_frozen + issues_39..43
    corpus = {}
    for n in range(NN - 5, NN):
        p = SD / f"issues_{n}.json"
        if p.exists():
            for it in load(p).get("issues") or []:
                corpus[str(it.get("id"))] = str(it.get("claim") or "")
    bf = SD / "backlog_frozen.json"
    if bf.exists():
        for it in load(bf).get("items") or []:
            corpus.setdefault(str(it.get("id")), str(it.get("claim") or ""))

    prev = load(SD / f"issues_{NN - 1}.json")
    prev_by_id = {str(i.get("id")): i for i in prev.get("issues") or []}

    # must_carry 来源：上轮 result.must_carry_next
    must_carry = []
    try:
        must_carry = load(SD / f"result_{NN - 1}.json").get("must_carry_next") or []
    except Exception:
        pass

    # 四路 evidence 存在性（只用于统计留痕，不逐条改判；账本机械映射以 card 为准）
    ev_files = [SD / f"evidence_r{NN}_agent{a}.json" for a in ("A", "A2", "B", "C", "D")]
    ev_stat = {}
    for f in ev_files:
        if f.exists():
            d = load(f)
            items = d.get("items") if isinstance(d, dict) else d
            ev_stat[f.name] = len(items or [])
        else:
            ev_stat[f.name] = None

    superseded = []
    seen_ids = set()
    entries = []

    # 先按 card 顺序映射，但 P00 三条 PROBE-* 必须排最前（单独抽出）
    p00_entries, other_entries = [], []
    for item in card.get("items") or []:
        cid = str(item["id"])
        iid0 = (item.get("issue_ids") or [None])[0]
        if item.get("source") == "P00":
            eid = cid  # 完整编号 PROBE-PXX（G20），不被 issue_ids 裸 PXX 覆盖
        else:
            eid = cid if (not iid0 or iid0 == "PKG") else str(iid0)
        claim = str(item.get("task") or "")
        note = ""

        old = prev_by_id.get(eid) or {}
        queue_item = old.get("queue_item", "T3")
        escalate = old.get("escalate", "L2")
        area = old.get("area", "loop")

        # 元规则34：探针红条不参与去重
        if eid not in corpus and eid not in red_probes:
            best_r, best_id = 0.0, None
            for rid, text in corpus.items():
                r = difflib.SequenceMatcher(None, claim, text).ratio()
                if r > best_r:
                    best_r, best_id = r, rid
            if best_r > THRESH:
                superseded.append({"candidate": eid, "by": best_id, "ratio": round(best_r, 4)})
                eid = best_id
                note = f"元规则34：相似度{best_r:.2f}>0.8，沿用老号{best_id}"

        entry = {
            "id": eid, "card_id": cid, "issue_ids": item.get("issue_ids"),
            "severity": item.get("severity", "major"), "source": item.get("source"),
            "claim": claim,
            "status": "open" if eid in red_probes else "doing",
            "defer_note": None, "issue_ref": None, "escalate": escalate,
            "close_evidence": None, "queue_item": queue_item, "area": area,
            "_note": note or None,
        }
        if item.get("source") == "P00":
            p00_entries.append((eid, entry))
        else:
            other_entries.append((eid, entry))

    # 组装：P00 三条排最前（按 PROBE 编号排序），其余按 card 原序；重复 id 只留一条
    for eid, entry in p00_entries + other_entries:
        if eid in seen_ids:
            continue
        # 若 P00 未在 card 出现但 RED 报告有，补立账
        seen_ids.add(eid)
        entries.append(entry)
    for rp in red_probes:
        if rp not in seen_ids:
            entries.insert(0, {
                "id": rp, "card_id": None, "issue_ids": [rp.replace("PROBE-", "")],
                "severity": "blocker", "source": "P00",
                "claim": f"探针 {rp} RED（probe_report_{NN}），须修至 GREEN",
                "status": "open", "defer_note": None, "issue_ref": None,
                "escalate": "L2", "close_evidence": None, "queue_item": "T3", "area": "loop",
                "_note": "probe_report RED 补立账（card 未含该编号）",
            })
            seen_ids.add(rp)

    # must_carry 原样带回
    carried = []
    for mc in must_carry:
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
        "round": NN,
        "round_type": "dev_carry",
        "generated_by": "scripts/build_issues_44.py（编排方机械生成，元规则40账本合法；默认 dry-run）",
        "probe_zone": {
            "p00": f"本轮探针 {pr.get('total')} 条：RED {len(red_probes)}（{'/'.join(r.replace('PROBE-','') for r in red_probes)}）/ GREEN {len(green_probes)}；RED 已立账",
            "red": red_probes,
            "green": [g.replace("PROBE-", "") for g in green_probes],
        },
        "must_carry_back": must_carry,
        "dedup_note": f"元规则34：相似度>{THRESH} 沿用老号 {len(superseded)} 条",
        "supersede_report": {"threshold": THRESH, "corpus": f"issues_{NN-5}..{NN-1} + backlog_frozen",
                             "superseded": superseded},
        "evidence_stat": ev_stat,
        "issues": entries,
        "sync_note": "机械生成；P00 三条 PROBE-* 排最前；正常生成由编排方证据齐后加 --write 执行",
    }

    # 统计留痕
    dist = Counter(str(i.get("status")) for i in entries)
    print(f"[{'WRITE' if args.write else 'DRY-RUN'}] issues_{NN}: 总 {len(entries)} 条 "
          f"（card {len(card.get('items') or [])} 映射 + must_carry 带回 {len(carried)}）")
    print(f"  status 分布: {dict(dist)}")
    print(f"  PROBE RED 立账（排最前）: {[e['id'] for e in entries[:len(red_probes)]]}")
    print(f"  元规则34 沿用老号 {len(superseded)} 条")
    print(f"  四路 evidence 条目数: {ev_stat}")

    if args.write:
        out = SD / f"issues_{NN}.json"
        out.write_text(json.dumps(doc, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
        print(f"  已写入 {out}")
    else:
        print("  [dry-run] 未写盘（需 --write 才生成 issues_42.json）")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
