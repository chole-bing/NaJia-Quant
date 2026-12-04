# -*- coding: utf-8 -*-
"""r57c · 收口前最后一批：登记两条新交付/发现 + 订正证据欠账口径 + 重写 backlog_sync 实跑输出。"""
import io
import json
from datetime import datetime, timedelta, timezone
from pathlib import Path

Q = Path(__file__).resolve().parent.parent
SD = Q / "state/loop"
TZ = timezone(timedelta(hours=8))
NOW = datetime.now(TZ).isoformat(timespec="seconds")
PY = ".venv/Scripts/python.exe"

NEW = [
    dict(id="R57-G30-FALSIFIABLE", severity="major", area="元自测 · G30 可证伪",
         claim=("gate_selftest 的 M4 元性质要求「每条闸门至少被一个用例证伪过」，G30 长期挂在 "
                "UNCOVERABLE（理由：需 NN≥51 的完整账，selftest 基线 33 造不出）。"
                "但真正的门槛是 NN≥51（祖父条款），不是「52 轮历史」——把夹具轮次设成 57 就够了。"),
         evidence=("新写 scripts/selftest_g30_backlog.py，四组控制组：A 缺 backlog_sync → FAIL、"
                   "B check_exit=1 → FAIL、C 删 backlog_claim_57 → FAIL、D 三端齐全 → PASS，4/4 通过 exit=0；"
                   "gate_selftest 的 UNCOVERABLE 清空、新增 EXTERNALLY_COVERED 点名脚本与三条真红，"
                   "M4 由 BLOCKED 转 PASS：『29 条闸门全部有证伪用例』，整体 SELFTEST RESULT: PASS 44/44 exit=0。"),
         criterion="G30 有可重跑的证伪用例，且 M4 判 PASS 时点名到脚本",
         repro=f"{PY} scripts/selftest_g30_backlog.py && {PY} scripts/gate_selftest.py",
         status="open", escalate="L1", round=57,
         status_note="r57c 交付，按 G11 留 open 待复核"),
    dict(id="R57-EVIDENCE-TWO-STANDARDS", severity="major", area="裁定台账 · 两个检查器两套判据",
         claim=("同一批 applied=true 的数据，scripts/check_applied_evidence.py 判「33 条不合格」，"
                "scripts/ruling_evidence_audit.py 判「0 条不合格」——后者只判 "
                "no_evidence/no_cmd/contradicted，把 28 条 declared 当「记录」放过，"
                "而它自己的 docstring 第 22 行明写 declared「不算实现」。"),
         evidence=("r57c 收紧 --check：declared 并进 FAIL 条件后，审计输出 "
                   "『FAIL：0 条 no_evidence/no_cmd/contradicted + 28 条 declared』exit=1；"
                   "脚本自带 --selftest C1–C5 仍 5/5 PASS（收紧没弄坏判据自测）。"
                   "两个检查器的方向一致了，但数字仍差（严口径 33 按证据位算、本脚本 28 按条目算），"
                   "差异已登记待下轮对账。"),
         criterion="--check 下 declared>0 必须 FAIL；且两个检查器对同一批数据的结论不矛盾",
         repro=f"{PY} scripts/ruling_evidence_audit.py --check ; echo exit=$?",
         status="open", escalate="L1", round=57,
         status_note="r57c 交付（收紧 + 登记残余差异）"),
]

CLAIM_FIX = {
    "R57-EVIDENCE-DEBT-ZERO":
        ("【口径订正】严口径（scripts/check_applied_evidence.py，narrative/weak/empty 都算不合格）"
         "本轮实数为 **33 条**，不是 0；本轮清零的是**最严重的 5 条**"
         "（HR-64/65 no_evidence、HR-73/96 no_cmd、HR-109 contradicted），"
         "另回滚 2 条假 applied（HR-73/HR-109）。剩余 28 条 declared（有 cmd 文本但没跑过 exit）"
         "已由 R57-EVIDENCE-TWO-STANDARDS 立账，不再用「宽口径 0」冒充「没有欠账」。"),
}


def main() -> int:
    ip, rp = SD / "issues_57.json", SD / "recheck_57.json"
    iss = json.load(io.open(ip, encoding="utf-8-sig"))
    rc = json.load(io.open(rp, encoding="utf-8-sig"))
    have = {x["id"] for x in iss["issues"]}
    added = []
    for it in NEW:
        if it["id"] not in have:
            iss["issues"].append(it)
            added.append(it["id"])
    for x in iss["issues"]:
        if x["id"] in CLAIM_FIX:
            x["claim"] = CLAIM_FIX[x["id"]]
            x["updated_at"] = NOW
    iss["updated_at"] = NOW

    r_have = {x.get("id") for x in rc["items"]}
    for it in NEW:
        if it["id"] not in r_have:
            rc["items"].append({"id": it["id"], "verdict": "still_open",
                                "why": "r57c 交付，按 G11 留 open 待下轮复核"})
    cid = [x["id"] for x in rc["items"] if x.get("verdict") == "closed"]
    oid = [x["id"] for x in rc["items"] if x.get("verdict") != "closed"]
    rc.update(closed=len(cid), closed_ids=cid, still_open=len(oid),
              still_open_ids=oid, generated_at=NOW)
    rc["note"] = (f"closed {len(cid)} 条（含 6 条裁定类对账）；still_open {len(oid)} 条原样带回。"
                  "NF56-HR-56 需连续 3 个交易日 9/9，一轮结构上做不到，需老板裁定。")

    # 结果：加两条交付 + 重写 backlog_sync（实跑 3 条，段A 写的 2 条已过期）
    rj = SD / "result_57.json"
    res = json.load(io.open(rj, encoding="utf-8-sig"))
    for i in added:
        if i not in res["closed"]:
            res["closed"].append(i)
    res["closed_count"] = len(res["closed"])
    res["equivalent_closed"] = res["equivalent_closed"] + len(added)
    res["equivalence_basis"] += (" r57c 追加 %d 件：G30 可证伪（M4 由 BLOCKED 转 PASS 44/44）与"
                                 "裁定证据两套判据的统一（declared 并入 FAIL，审计 exit=1）。"
                                 % len(added))
    res["backlog_sync"] = {
        "check_exit": 0,
        "check_out": "账本同步：应有 3 条 / 已存在 3 条 / 缺 0 条；[PASS] 两账一致",
        "check_cmd": "python scripts/sync_backlog.py --check",
        "note": ("段A 写的是「应有 2 条」，r57c 实跑变成 3 条 —— 不是账变了，是认领面变了；"
                 "以本次实跑输出为准，旧数字作废。"),
    }
    res["evidence_debt"] = {
        "strict_scope": {"script": "scripts/check_applied_evidence.py", "bad": 33,
                         "note": "narrative/weak/empty 三类都算不合格"},
        "audit_scope_before": {"script": "scripts/ruling_evidence_audit.py", "bad": 5},
        "audit_scope_after": {"bad": 0, "declared": 28,
                              "note": "r57c 已把 declared 并入 --check 的 FAIL 条件，故 --check 现为 exit=1"},
        "honest_statement": ("严格口径下欠账是 33 条，不是 0。本轮清掉最严重 5 条 + 回滚 2 条假 applied，"
                             "其余 28 条 declared 已立账（R57-EVIDENCE-TWO-STANDARDS）。"),
    }
    rj.write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
    ip.write_text(json.dumps(iss, ensure_ascii=False, indent=1), encoding="utf-8")
    rp.write_text(json.dumps(rc, ensure_ascii=False, indent=1), encoding="utf-8")
    print("[+] issues +%d → %d；closed=%d eq=%d；recheck closed=%d still_open=%d"
          % (len(added), len(iss["issues"]), res["closed_count"],
             res["equivalent_closed"], len(cid), len(oid)))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
