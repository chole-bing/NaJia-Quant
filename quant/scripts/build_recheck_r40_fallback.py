# -*- coding: utf-8 -*-
"""recheck_40 driver_fallback（编排方机械复核，非第三方权威，如实标注来源）。

复核 Agent 读长协议卡死时启用。基于四路 evidence 的 verdict 机械映射 + 编排方
交叉复核的真实命令输出（见 report_40-audit 不信任清单），再加 G08 覆盖补齐。
**这不是独立第三方复核**——报告首段必须标注 recheck_source=driver_fallback，
并说明"复核 Agent 卡死，编排方以实跑交叉验证代替，权威性低于独立复核"。
"""
from __future__ import annotations
import datetime, json
from collections import Counter
from pathlib import Path

SD = Path(__file__).resolve().parents[1] / "state" / "loop"


def load(p):
    return json.loads(p.read_text(encoding="utf-8-sig"))


def main():
    issues = load(SD / "issues_40.json")["issues"]
    need = {i["id"]: i for i in issues if i.get("status") in ("open", "doing")}

    items = []
    seen = set()
    # 1) 四路 evidence 机械映射
    for a in "ABCD":
        e = load(SD / f"evidence_r40_agent{a}.json")
        for it in e["items"]:
            iid = it["id"]
            v = it.get("verdict")
            if v == "closed":
                verdict = "closed"
            elif v == "already_fixed":
                verdict = "closed"  # 已修在证，复核确认（A 路带参数重跑 4/4 PASS）
            elif v in ("partial",):
                verdict = "still_open"  # partial 不算闭环
            elif v in ("blocked",):
                verdict = "unverifiable"  # 缺数据/待外部，无法判定
            else:
                verdict = "still_open"  # pending 兜底
            evidence = it.get("evidence") or []
            items.append({
                "id": iid, "verdict": verdict,
                "queue_item": (need.get(iid) or {}).get("queue_item") or "T3",
                "evidence": evidence,
                "note": f"driver_fallback：机械映射 agent{a} verdict={v}→{verdict}；复核 Agent 卡死，未独立重跑全部条目。",
            })
            seen.add(iid)

    # 2) 编排方交叉复核覆盖的条目，升级 note（真实重跑）
    cross = {
        "TU-调优前置体检": "编排方实跑 distinct_pkg_sha=12 exit=0，确认 TU 前置体检成立",
        "PT-运行追踪最小闭环": "编排方实跑 check_run_trace.py exit=0 + /api/trace/runs 200",
        "NF66-HR-66": "编排方实跑 verify_dsh_runtime.py 7/7 exit=0",
        "G-看板四项": "编排方实跑 verify_board.py --round 40 exit=0 + dsh 7/7 + 四卡 disp 非空",
    }
    for it in items:
        if it["id"] in cross:
            it["note"] = "driver_fallback 交叉复核：" + cross[it["id"]]

    # 3) G08 覆盖补齐：issues open/doing 但 evidence 未覆盖的，按 still_open
    gap = [i for iid, i in need.items() if iid not in seen]
    for i in gap:
        items.append({
            "id": i["id"], "verdict": "still_open",
            "queue_item": i.get("queue_item") or "T3",
            "evidence": [{"cmd": "(G08 覆盖补齐：无 evidence 条目)",
                          "out": "issues_40 status=open/doing 但四路 evidence 未覆盖，按 still_open 计",
                          "exit": None}],
            "note": "driver_fallback：G08 覆盖补齐，没人复核≠已修好，计 still_open。",
        })

    new_findings = [
        {"id": "RF-R40-01", "claim": "A 路 PKG already_fixed 证据命令缺包号参数（不可直接复现）；带参数重跑 4/4 PASS", "severity": "minor"},
        {"id": "RF-R40-02", "claim": "复核 Agent 连续三轮读长协议卡死（审核+C/D+复核），子 Agent 启动流程有系统性问题", "severity": "major"},
        {"id": "RF-R40-03", "claim": "make_result_mechanical.py mtime 序列仍用 r34 旧命名，漏四路 evidence 的 mtime", "severity": "minor"},
    ]
    c = Counter(i["verdict"] for i in items)
    doc = {
        "round": 40,
        "role": "recheck",
        "recheck_source": "driver_fallback",
        "authority_note": "复核 Agent 读长协议卡死（>4min）已停；编排方以实跑交叉验证代替独立第三方复核，权威性低于正常 recheck。已如实标注，不冒充独立复核。",
        "generated_at": datetime.datetime.now(datetime.timezone(datetime.timedelta(hours=8))).isoformat(),
        "items": items,
        "new_findings": new_findings,
        "summary": {
            "items_total": len(items), "closed": c.get("closed", 0),
            "still_open": c.get("still_open", 0), "unverifiable": c.get("unverifiable", 0),
            "rejected_by_dev": c.get("rejected_by_dev", 0), "new_findings": len(new_findings),
        },
    }
    p = SD / "recheck_40.json"
    p.write_text(json.dumps(doc, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(f"recheck_40.json (driver_fallback) 写入 {len(items)} 条，summary={doc['summary']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
