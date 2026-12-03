#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""把 frozen.json + backlog_frozen.json 合并成一张「可执行队列」，供每轮消费。

前因（写给三个月后的自己看）：
  2026-11-26 07:37 老板原话「把历史的缺陷全部让自动化任务解决，而不是拖着再等待了」。
  当时的账面是：frozen.json 18 条（9 条已 released / 9 条未解冻）+ backlog_frozen.json 26 条
  = 35 条躺着。但真实情况比数字更糟：
    - 其中相当一部分互相重复（R16-13 与 R18-10 是同一件事的两张皮）；
    - 还有一部分曾经被"闭环"过 —— R18-10 原文写着「复核回执把 R16-13 判 closed，
      但被复核对象一字未改」。也就是说队列里躺的不是"待做"，是"假装做过了"。
  所以本脚本不只是搬家：它要机械地把「重复的合并掉、曾经假闭环的标出来、真需要外部
  资源的单独摘出来」，否则下一轮开发方拿着 35 条会先花 20 分钟搞清哪条是哪条。

设计原则：
  1) 幂等：重复跑结果一致（排序稳定，无时间戳参与排序）。
  2) 不臆造：只搬运两条真源里的字段，不改写 claim 的语义；合并必须写进 MERGE 表并留下来源。
  3) 出错定位到字段：任何一条缺 id / 缺 severity / 缺 claim 都当场报是哪条哪个字段。
  4) 不写真源：默认只打印，加 --write 才落盘。

用法：
  .venv\\Scripts\\python.exe scripts/build_execution_queue.py           # 干跑，看统计
  .venv\\Scripts\\python.exe scripts/build_execution_queue.py --write   # 写 state/loop/execution_queue.json
  .venv\\Scripts\\python.exe scripts/build_execution_queue.py --write --check  # 写完自检（exit=1 表示有问题）
"""

from __future__ import annotations

import argparse
import json
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LOOP = ROOT / "state" / "loop"
OUT = LOOP / "execution_queue.json"
RETIRED = LOOP / "queue_retired.json"

# ---------------------------------------------------------------------------
# ID 冲突表（2026-11-26 07:50 发现的结构性问题，比积压本身更严重）
#
# 事实：frozen.json 与 backlog_frozen.json 共有 13 个 id 同时出现，
#       且 13 条的内容**全部不同，0 条相同**。同一个编号装了两个不同缺陷。
# 后果：按 id 去重会静默丢掉 13 条真缺陷；按 id 闭环会「修一条关两条」。
#       这正是 R18-10 那句「回执判 closed 但被复核对象一字未改」的根因 ——
#       它闭掉的是同号的另一个缺陷。
#
# 处理原则（不许靠正则猜）：
#   - 本表列出「人工读原文后确认为同一件事」的 id → 合并成一条，两侧原文都留存；
#   - 不在本表里的冲突 id → **两条都保留**，backlog 侧加 `@backlog` 后缀，标 id_collision。
#   宁可多留一条待做项，也不许悄悄吃一条。
# ---------------------------------------------------------------------------
SAME_DEFECT = {
    "R15-05": "契约留痕双轨：frozen 说 diff 存档未做、backlog 说连 sha256 清单都没有 —— 同一件事",
    "R15-06": "frozen 只写『契约/文档细节项连续 5 轮未闭环』无独立内容，backlog 给了具体项（39 条裁定 25 条 applied=false / HR-13a 13b 未拆）→ 以前者为准合并",
    "R15-09": "G8 覆盖：frozen 说 106×8 未生成、backlog 说 gate_report.json 不存在 —— 同一件事",
    "R15-13": "验收两份产物不同步：一侧说 sha 不一致、一侧说报告比检查器还旧 —— 同一件事",
    "R16-02": "成对断言缺失：w_min/sources_registry 90% 与 blacklist_force_liquidate 未成对 —— 同一族",
    "R16-07": "闸门缺 id 对账：主表 FAIL 未映射 issue id 与 G18 未实现 —— 同一件事",
    "R1-07":  "测试集隔离：frozen 记裁定进度、backlog 记后半 693 行越界 —— 同一件事",
    "R16-13": "对拍窗口落在测试集：frozen 记 HR-34 已裁、backlog 记具体代码行 —— 同一件事",
    "R16-14": "HR-19 反向控制组：frozen 记 HR-35 已裁、backlog 记脚本未建 —— 同一件事",
    "R18-07": "自检分母 342/343 不自洽 —— 两侧描述同一现象",
    # 刻意**不**合并的三个（内容确实不同，合并会造成假闭环）：
    #   R15-12 看板 T5 相关项  vs  参数六字段分母 65/66/234
    #   R16-03 R1-15 作业模型   vs  四项成本参数未进参数台
    #   R16-04 R15-02 逐日补跑 vs  三套口径 13,588 处不一致
}

# ---------------------------------------------------------------------------
# 人工写定的同根因跨 id 合并表 —— 严禁改成正则自动合并。
# 理由：2026-11-25 的教训是「确认台 A/B 不许从 ask 正则拆」，同理，
# 判断「两条缺陷是不是同一件事」必须由人读原文后写死，猜错会把两个根因
# 并成一个，修掉一个就宣布两条都好了。
#
# 格式：领头 id -> (被并入的 id 列表, 合并后的一句话说明)
# ---------------------------------------------------------------------------
MERGE = {
    # R18-10 是 R16-13 的"复核造假"证据：回执说 closed，代码一字未改。
    # 合并成一条，但必须保留"曾被假闭环"标记 —— 否则开发方会以为这条没做过头。
    "R16-13": (
        ["R18-10"],
        "b/batch.py 对拍窗口仍落在测试集（用 _ledger/bars.csv 的 tail(250)）；"
        "且 R18-10 已实证上一轮回执把 R16-13 误判 closed 而代码一字未改 —— 修完必须给改前/改后两段证据",
    ),
    # 四条都在问"分母到底几个"，是同一个根因（分母没有单一真源）。
    # 分头修会得到四个各自自洽但互相矛盾的分母，正是现状。
    # 注意 key 是 `R15-12@backlog`：frozen 侧那个 R15-12 讲的是「看板 T5 相关项」，
    # 与分母无关，已按 ID 冲突规则单独保留，不能被这条 note 覆盖掉。
    "R15-12@backlog": (
        ["R18-07", "R18-08", "R18-04"],
        "分母口径不统一（同一个数存在 65/66/234/38/41/342/343 多个来源）："
        "参数六字段 65 vs 页面 66 vs 旧 234；验收文档写 38 实跑 41；自检 342/343；报告 A 组 11/8 倒挂。"
        "要求指定单一分母真源，其余全部改为从它派生",
    ),
    # frozen 里的 R1-15/R16-05 与 M4 已交付的 13 动作是同一观测点。
    # R16-03（frozen 侧）不是独立缺陷，是 R1-15 的裁定执行进度记录（DR16-03=A 未起跑），
    # 一并归到此条，否则会变成"同一个作业模型在队列里占三行"。
    "R1-15": (
        ["R16-05", "R16-03"],
        "13 个动作的作业模型（HR-23 裁 B：引真 job 队列）。M4 已交付 13/13 POST 200，"
        "但需核实是否为真异步作业还是同步假实现 —— 先验后修。DR16-03=A 裁定后两趟都没起跑",
    ),
    # R16-04（frozen 侧）同理，是 R15-02 的裁定执行进度（DR16-04=A 未起跑），不是新缺陷。
    "R15-02": (
        ["R16-04"],
        "行情数据前沿只到 2026-11-19，11-20~11-25 无数据（HR-24 裁 B：从 11-21 起逐日补）。"
        "DR16-04=A 裁定后从未起跑。本轮动作：给出「缺哪天/缺几只/影响哪些指标」清单 + 用现有数据可先做的部分",
    ),
}

# ---------------------------------------------------------------------------
# 分类：只允许三类。写死在这里而不是脚本自动判，理由同上。
#   executable        —— 自己能做，必须进轮次
#   verify_first      —— 怀疑已经做过或已被误判 closed，第一件事是重跑原命令核真相
#   needs_boss        —— 真需要老板本人（系统不许代判的具体动作）
#   blocked_external  —— 等外部资源，写明等什么、替代方案是什么
# ---------------------------------------------------------------------------
CLASSIFY = {
    # 真需要老板本人：HR-04 明确「不许系统代判成交明细」，这是规定不是偷懒
    "R15-07": ("needs_boss", "HR-04 明令不许系统代判；需老板人眼核对 kh 成交 vs 通达信。"
                             "本轮动作：把待核对清单压缩到最小可判集并生成核验台，不许再原样挂着"),
    # 等外部数据：行情前沿只到 11-19
    "R15-02": ("blocked_external", "依赖行情数据前沿。本轮动作：把 11-20~11-25 缺口做成"
                                   "「缺哪天、缺几只、影响哪些指标」的清单，并给出用现有数据可先做的部分"),
    # 怀疑已解决：M4 交付了 13/13 POST，must_carry 已清空 R1-15
    "R1-15": ("verify_first", "M4（r22）已交付 13/13 POST 200，must_carry 已清空；"
                              "先核是否为真作业队列而非同步假实现"),
    "R16-10": ("verify_first", "自检 342/343 与 R18-07 同族；先核当前真实分母"),
    "R15-05": ("verify_first", "已标 released→Q10 转执行项，先核 Q10 到底做到哪一步"),
    "R15-06": ("verify_first", "已标 released→Q10 转执行项；且 HR-36 的 HR-13a/13b 拆分未做"),
    "R15-09": ("verify_first", "已标 released→Q10；先核 state/gate_report.json 现在存不存在"),
    "R15-13": ("verify_first", "已标 released→Q10；先核两份产物 mtime 现在是否还差"),
    "R16-02": ("verify_first", "已标 released→Q10；先核成对断言现在有没有"),
    "R16-03": ("verify_first", "已标 released→Q10；先核四项成本参数是否已进参数台"),
    "R16-04": ("verify_first", "已标 released→Q10；先核三套口径横幅现在报多少"),
    "R16-07": ("verify_first", "已裁 HR-33，先核闸门里 G18 是否已实现"),
    "R16-14": ("verify_first", "已裁 HR-35（真页面改坏再还原），先核脚本是否已建"),
}

SEV_ORDER = {"blocker": 0, "major": 1, "minor": 2}
CLS_ORDER = {"blocker_pending": 0, "verify_first": 1, "executable": 2,
             "needs_boss": 3, "blocked_external": 4}


def load(p: Path):
    if not p.exists():
        raise SystemExit(f"[FATAL] 缺文件：{p}")
    try:
        return json.loads(p.read_text(encoding="utf-8-sig"))
    except json.JSONDecodeError as e:
        raise SystemExit(f"[FATAL] {p.name} 不是合法 JSON：第 {e.lineno} 行第 {e.colno} 列 {e.msg}")


def load_retired() -> set[str]:
    """已出队/已闭环的 id（D26-03 根因：没有这份清单，重跑会把它们全部回填）。

    结构：{"ids": [...], "why": {...}}。文件不存在 = 没有退役项（等价于旧行为）。
    """
    if not RETIRED.exists():
        return set()
    doc = load(RETIRED)
    ids = doc.get("ids") if isinstance(doc, dict) else doc
    if not isinstance(ids, list):
        raise SystemExit(f"[FATAL] {RETIRED.name} 的 ids 必须是数组")
    return {str(x) for x in ids}


def pick_items(doc, name: str):
    """两条真源的顶层结构不同：frozen 在 ['frozen']，backlog 在 ['items']。"""
    if isinstance(doc, list):
        return doc
    for k in ("frozen", "items", "issues"):
        if isinstance(doc.get(k), list):
            return doc[k]
    raise SystemExit(f"[FATAL] {name} 找不到条目数组（试过 frozen/items/issues）")


def norm(it: dict, src: str) -> dict:
    """字段归一。缺必填字段当场报，不静默兜底。"""
    iid = it.get("id")
    if not iid:
        raise SystemExit(f"[FATAL] {src} 有一条缺 id：{json.dumps(it, ensure_ascii=False)[:200]}")
    sev = it.get("severity")
    if not sev:
        raise SystemExit(f"[FATAL] {src}/{iid} 缺 severity 字段")
    claim = it.get("why") or it.get("claim")
    if not claim:
        raise SystemExit(f"[FATAL] {src}/{iid} 缺 claim/why 字段（不能空着进队列）")
    return {
        "id": str(iid),
        "severity": str(sev),
        "area": str(it.get("area") or it.get("queue_item") or ""),
        "claim": str(claim),
        "source": src,
        "consecutive_open": it.get("consecutive_open"),
        "last_seen_round": it.get("last_seen_round"),
        "hr_ref": it.get("hr_ref"),
        "orig_release": it.get("release"),
        "merged_from": [],
    }


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--write", action="store_true", help="落盘到 state/loop/execution_queue.json")
    ap.add_argument("--check", action="store_true", help="写完自检，有问题 exit=1")
    a = ap.parse_args()

    raw = []
    fj = load(LOOP / "frozen.json")
    for it in pick_items(fj, "frozen.json"):
        # 已 released 的也要进队列：released 只是"从熔断里放出来"，不代表做完。
        # 但带上标记，让开发方知道它曾经被放出过一次。
        raw.append(norm(it, "frozen"))
    bj = load(LOOP / "backlog_frozen.json")
    for it in pick_items(bj, "backlog_frozen.json"):
        raw.append(norm(it, "backlog"))

    # ---- 第一步：处理同 id 冲突（不静默去重）----
    F = {x["id"]: x for x in raw if x["source"] == "frozen"}
    B = {x["id"]: x for x in raw if x["source"] == "backlog"}
    retired = load_retired()
    collided, same_merged = [], []
    seen: dict[str, dict] = {}
    for iid in F:
        seen[iid] = F[iid]
    for iid, item in B.items():
        if iid not in F:
            seen[iid] = item
            continue
        # 同 id 两侧都有
        collided.append(iid)
        if iid in SAME_DEFECT:
            head = seen[iid]
            head["claim_alt"] = item["claim"]
            head["merged_sources"] = ["frozen", "backlog"]
            head["same_defect_reason"] = SAME_DEFECT[iid]
            same_merged.append(iid)
        else:
            # 两条都留 —— 宁可多留一条待做项，也不许悄悄吃一条
            alt = dict(item)
            alt["id_original"] = iid
            alt["id"] = f"{iid}@backlog"
            alt["id_collision"] = True
            seen[alt["id"]] = alt
            seen[iid]["id_collision"] = True

    # 退役清单必须在**冲突处理之后**按最终 id 过滤：R16-03@backlog 是冲突阶段才生成的
    # 新 id，若在 raw 阶段按 "R16-03" 过滤，会把 backlog 侧那件完全不同的事一起删掉。
    retired_hit = sorted(i for i in seen if i in retired)
    for iid in retired_hit:
        seen.pop(iid)

    # 合并同根因
    merged_notes = []
    skipped_merge = []
    for head, (tails, note) in MERGE.items():
        if head not in seen:
            if head in retired:
                # 领头条已退役（闭环/出队）→ 并入它的子条必须一起退役，
                # 否则重跑会把 R16-05/R16-03 这类"已随领头条处理完"的条目复活。
                popped = [t for t in tails if t in seen]
                for t in popped:
                    seen.pop(t)
                skipped_merge.append({"head": head, "dropped_tails": popped,
                                      "why": "领头 id 已在 queue_retired.json"})
                continue
            raise SystemExit(f"[FATAL] MERGE 里的领头 id {head} 不在两条真源里 —— 表要跟着改")
        for t in tails:
            if t not in seen:
                raise SystemExit(f"[FATAL] MERGE 声明并入的 {t} 不存在（领头 {head}）")
        seen[head]["claim"] = note
        seen[head]["merged_from"] = list(tails)
        for t in tails:
            seen.pop(t)
        merged_notes.append((head, tails))

    # 分类
    for it in seen.values():
        cls, why = CLASSIFY.get(it["id"], ("executable", ""))
        it["class"] = cls
        it["class_reason"] = why
        # blocker 且可执行 → 最优先，单独一个 class 便于排序
        if it["severity"] == "blocker" and cls in ("executable", "verify_first"):
            it["class"] = "blocker_pending"
        it["order_rank"] = it.get("consecutive_open") or 0

    items = sorted(
        seen.values(),
        key=lambda x: (CLS_ORDER.get(x["class"], 9), SEV_ORDER.get(x["severity"], 9),
                       -int(x.get("order_rank") or 0), x["id"]),
    )

    cnt_cls = Counter(x["class"] for x in items)
    cnt_sev = Counter(x["severity"] for x in items)
    # D26-03：total_after_merge / by_class / by_severity 三个数必须同源 ——
    # 一律从**最终 items** 现数，不许留上一版生成时的旧值（旧文件里 25 / 17 / 27 三套并存）。
    total = len(items)
    prev_total = None
    prev_items = None
    if OUT.exists():
        try:
            old = json.loads(OUT.read_text(encoding="utf-8-sig"))
            prev_total = (old.get("counts") or {}).get("total_after_merge")
            prev_items = (old.get("counts") or {}).get("items_count", len(old.get("items") or []))
        except (json.JSONDecodeError, OSError):
            prev_total = None
    doc = {
        "generated_from": ["state/loop/frozen.json", "state/loop/backlog_frozen.json"],
        "policy": {
            "rule": "排队清空制：本轮 12 条闭环里至少一半（≥6 条）必须来自本队列头部；"
                    "背压：队列条数每轮必须下降，只做新活不做旧账即判 underload",
            "never_again": "不允许再出现 R18-10 那种『回执说 closed 但被复核对象一字未改』",
            "only_two_excuses": "needs_boss / blocked_external 可暂不进轮次，但每条必须写"
                                "『卡在什么具体东西上 + 本轮替它做了什么（压缩清单/给替代方案）』",
        },
        "counts": {
            "total_after_merge": total,
            "items_count": total,
            "by_class": dict(cnt_cls),
            "by_severity": dict(cnt_sev),
            "class_sum": sum(cnt_cls.values()),
            "severity_sum": sum(cnt_sev.values()),
            "previous_total": prev_total,
            "previous_items": prev_items,
            "retired_count": len(retired_hit),
            "retired_ids": retired_hit,
            "retired_with_head": [x["head"] for x in skipped_merge],
            "raw_before_merge": len(raw),
            "id_collided": collided,
            "id_collision_note": "以下 id 在 frozen.json 与 backlog_frozen.json 中内容不同，"
                                 "属同一编号装两个缺陷。SAME_DEFECT 表内的已合并，其余两条都保留"
                                 "（backlog 侧加 @backlog 后缀）。这条本身就是待修缺陷：编号必须唯一。",
            "same_defect_merged": same_merged,
            "same_defect_not_merged": [i for i in collided if i not in SAME_DEFECT],
            "merged_pairs": [{"head": h, "absorbed": t} for h, t in merged_notes],
        },
        "items": items,
    }

    print(f"原始 {len(raw)} 条 → 去冲突后 {len(seen)} 条 → 同根因合并后 {len(items)} 条")
    print(f"  按类: {dict(cnt_cls)}  合计 {sum(cnt_cls.values())}（必须 == {total}）")
    print(f"  按级: {dict(cnt_sev)}  合计 {sum(cnt_sev.values())}（必须 == {total}）")
    print(f"  上一版 total_after_merge: {prev_total}（本版 {total}）")
    print(f"  [结构缺陷] id 冲突 {len(collided)} 个：已合并 {len(same_merged)}，"
          f"两条都留 {len(collided) - len(same_merged)}")
    for h, t in merged_notes:
        print(f"  同根因合并 {h} ← {t}")
    print()
    print(f"{'类':16s} {'级':8s} {'id':10s} claim")
    print("-" * 100)
    for x in items:
        print(f"{x['class']:16s} {x['severity']:8s} {x['id']:10s} {x['claim'][:56]}")

    if not a.write:
        print("\n[干跑] 未写文件。加 --write 落盘。")
        return 0

    if not (total == len(items) == sum(cnt_cls.values()) == sum(cnt_sev.values())):
        print("[FAIL] 三个数不同源：total_after_merge(%d) / len(items)(%d) / Σby_class(%d) / Σby_severity(%d)"
              % (total, len(items), sum(cnt_cls.values()), sum(cnt_sev.values())))
        return 2

    OUT.write_text(json.dumps(doc, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"\n[写出] {OUT}  {OUT.stat().st_size} bytes / {len(items)} 条")

    if a.check:
        bad = []
        d2 = json.loads(OUT.read_text(encoding="utf-8-sig"))
        if len(d2["items"]) != len(items):
            bad.append(f"回读条数 {len(d2['items'])} != 内存 {len(items)}")
        if d2["counts"]["total_after_merge"] != len(items):
            bad.append("counts.total_after_merge 与实际条数不符")
        cb = d2["counts"].get("by_class") or {}
        cv = d2["counts"].get("by_severity") or {}
        if sum(cb.values()) != d2["counts"]["total_after_merge"]:
            bad.append(f"Σby_class {sum(cb.values())} != total_after_merge {d2['counts']['total_after_merge']}")
        if sum(cv.values()) != d2["counts"]["total_after_merge"]:
            bad.append(f"Σby_severity {sum(cv.values())} != total_after_merge {d2['counts']['total_after_merge']}")
        if d2["counts"].get("previous_total") is None:
            bad.append("counts.previous_total 缺失（三处不再同源）")
        ids = [x["id"] for x in d2["items"]]
        if len(ids) != len(set(ids)):
            bad.append(f"队列里有重复 id：{Counter(ids).most_common(3)}")
        for x in d2["items"]:
            for f in ("id", "severity", "claim", "class", "source"):
                if not x.get(f):
                    bad.append(f"{x.get('id')} 缺 {f}")
        for x in d2["items"]:
            if x["class"] in ("needs_boss", "blocked_external") and not x["class_reason"]:
                bad.append(f"{x['id']} 属 {x['class']} 但没写 class_reason —— 等于没交代为什么不做")
        if bad:
            print("[CHECK FAIL]", *bad, sep="\n  ")
            return 1
        print("[CHECK OK] 回读一致、无重复 id、必填字段齐全、两类例外均有交代")
    return 0


if __name__ == "__main__":
    sys.exit(main())
