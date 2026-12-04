# -*- coding: utf-8 -*-
"""失联条目恢复（lost issues recovery）· 2026-12-04 r57

背景
----
`check_lost_issues.py` 从 r56 起一直崩（`recheck.closed` 是计数整数，`ids_for` 抛
TypeError，裸 traceback 退出码也是 1），与「真有失联」不可区分 → 判据整支静默失效。
r57 修好脚本后第一次跑出真相：**175 条失联**，最早丢在 r14。

但 175 不等于 175 个独立缺陷：
  · 大量是**别名 / 包线拆件**（`HR-78-NF78` 与 `NF78-HR-78` 是同一件事，
    `PKG-SHA3-2..4` 是同一个包线的步骤拆条）；
  · 还有 `PROBE-P14` 这种探针编号本身被当成 issue。
一律塞进 must_carry 会让下一轮 issues 爆炸，且把「别名」当「缺陷」复活 ——
这跟当年「按 id 去重静默丢 13 条真缺陷」是同一个病的两个方向。

策略（按间隔分档，不搞一刀切）
------------------------------
  gap ≤ 10（近期）：**真活**，从历史 issues 里取回最长的那版 claim（原始内容），
                    追加进 backlog_frozen，下一轮就会进卡。
  gap > 10        ：只登记进报告，不自动复活 —— 需要人看一眼是不是早被别的更名接管了。

为什么不自动复活全部：复活错的条目会挤掉真正该做的活，且虚假的待办会让
「队列真空」这个唯一合法提前收工理由永远不成立。
"""
from __future__ import annotations

import argparse
import glob
import io
import json
import sys
from datetime import datetime
from pathlib import Path

QUANT = Path(__file__).resolve().parents[1]
SD = QUANT / "state" / "loop"
RECENT_GAP = 10


def load(p, default=None):
    p = Path(p)
    if not p.exists():
        return default
    return json.load(io.open(p, encoding="utf-8-sig"))


def best_claim(ids: set[str]) -> dict[str, tuple[int, str]]:
    """对每个 id，在全部历史 issues 快照里找**最长**的 claim（最可能是原始描述）。

    为什么取最长而不是最新：承前轮的写法是「承前轮 must_carry：X 本轮仍未闭环」，
    新但无信息。取最新会拿到占位符，等于把内容再丢一次。
    """
    out: dict[str, tuple[int, str]] = {}
    for p in sorted(glob.glob(str(SD / "issues_*.json"))):
        try:
            rn = int(Path(p).stem.split("_")[1])
            d = json.load(io.open(p, encoding="utf-8-sig"))
        except Exception:               # noqa: BLE001 —— 单个坏文件不该打断整体
            continue
        for it in d.get("issues") or []:
            i = it.get("id")
            if i not in ids:
                continue
            c = str(it.get("claim") or it.get("title") or "")
            if len(c) > len(out.get(i, (0, ""))[1]):
                out[i] = (rn, c)
    return out


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--round", type=int, required=True)
    ap.add_argument("--write", action="store_true",
                    help="真写 backlog_frozen（默认 dry-run 只报数）")
    ap.add_argument("--gap", type=int, default=RECENT_GAP,
                    help=f"近期阈值（默认 {RECENT_GAP} 轮以内自动复活）")
    args = ap.parse_args()

    lost_p = SD / f"_lost_tmp_{args.round}.json"
    if not lost_p.exists():
        print(f"[FATAL] 缺 {lost_p.name}；先跑："
              f"python scripts/check_lost_issues.py --json state/loop/{lost_p.name}")
        return 2
    lost = load(lost_p, {}).get("lost") or []
    if not lost:
        print("失联 0 条，无需恢复")
        return 0

    recent = [x for x in lost if x["gap_rounds"] <= args.gap]
    rest = [x for x in lost if x["gap_rounds"] > args.gap]
    claims = best_claim({x["id"] for x in recent})

    bf = load(SD / "backlog_frozen.json", {}) or {}
    items = bf.get("items") or []
    have = {str(x.get("id")) for x in items}
    added, kept, weak = [], [], []
    now = datetime.now().astimezone().isoformat(timespec="seconds")

    for x in recent:
        i = x["id"]
        if i in have:
            kept.append(i)
            continue
        rn, claim = claims.get(i, (x["last_seen_round"], ""))
        if not claim or claim.startswith("承前轮 must_carry"):
            # 取不到原始内容 → 不许把占位符当 claim 复活（那就是把丢失再固化一次）
            weak.append(i)
            continue
        items.append({
            "id": i,
            "severity": "major",
            "area": f"失联恢复（原见 r{rn}）",
            "claim": claim,
            "escalate": "L2",
            "frozen_at": now,
            "reason": (f"lost_recovery：自 r{x['last_seen_round']} 后从 issues 消失，"
                       f"gap={x['gap_rounds']} 轮无人处理；check_lost_issues 判失联"),
            "recovered_from_round": rn,
            "recovered_at_round": args.round,
            "unfrozen_at_round": args.round,   # 立刻可被下一轮卡取用
        })
        added.append(i)

    report = {
        "round": args.round,
        "generated_at": now,
        "total_lost": len(lost),
        "recent_threshold": args.gap,
        "buckets": {
            "recent": len(recent),
            "older": len(rest),
        },
        "recovered": added,
        "already_in_backlog": kept,
        "skipped_no_claim": weak,
        "not_recovered_older": [
            {"id": x["id"], "gap": x["gap_rounds"], "last_status": x["last_status"]}
            for x in sorted(rest, key=lambda z: z["gap_rounds"])
        ],
        "note": ("older 档不自动复活：可能是被更名接管的别名（如 HR-78-NF78 / NF78-HR-78），"
                 "需人确认；盲目复活会挤掉真活并让「队列真空」永不成立"),
    }
    out_p = SD / f"lost_recovery_{args.round}.json"
    out_p.write_text(json.dumps(report, ensure_ascii=False, indent=1), encoding="utf-8")

    print(f"失联 {len(lost)} 条 → 近期(≤{args.gap} 轮) {len(recent)} 条 / 更早 {len(rest)} 条")
    print(f"  可复活 {len(added)}：{added}")
    print(f"  已在池 {len(kept)}：{kept}")
    print(f"  取不到原始内容(跳过) {len(weak)}：{weak}")
    print(f"  报告 → {out_p.relative_to(QUANT)}")

    if args.write:
        if not added:
            print("无新增，backlog_frozen 不动")
            return 0
        bf["items"] = items
        bf["count"] = len(items)
        bf["last_appended_at"] = now
        bf["last_appended_round"] = args.round
        (SD / "backlog_frozen.json").write_text(
            json.dumps(bf, ensure_ascii=False, indent=1), encoding="utf-8")
        print(f"已写 backlog_frozen：{len(have)} → {len(items)} 条")
    else:
        print("（dry-run，未写盘；加 --write 生效）")
    return 0


if __name__ == "__main__":
    sys.exit(main())
