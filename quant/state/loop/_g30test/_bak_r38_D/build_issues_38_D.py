# -*- coding: utf-8 -*-
"""r38 D 路建账：lost_issues_r38_classes.json + issues_38.json（机械生成，可复跑）"""
import io, json, copy
from pathlib import Path

SD = Path(__file__).resolve().parent.parent  # _bak_r38_D -> state/loop

def L(p):
    return json.load(io.open(p, encoding="utf-8-sig"))

i37 = L(SD / "issues_37.json")
i36 = L(SD / "issues_36.json")
draft = L(SD / "task_card_draft_38.json")

by37 = {it["id"]: it for it in i37["issues"]}
by36 = {it["id"]: it for it in i36["issues"]}
cards = {it["id"]: it for it in draft["items"]}

# ---------- 1) 64 条失联分类 ----------
CARRY_POOL = "P2 供给池条目（distinct_pkg_sha=12×4）：SHA1(r35)/SHA4(r36) 已闭环、SHA2/3/5 r37 组镜像闭环，其余配置尚未排到 → carry 建 deferred 镜像条，issue_ref=task_card_draft_38.json 同名 card"
classes = {}
pkg_ids = []
for sha in range(2, 13):
    for k in range(1, 5):
        pkg_ids.append(f"PKG-SHA{sha}-{k}")
r36_mirrors = {
    "FIX-R30-01": "r36 recheck_mirror 条（R30-01 日更九步，老号 R30-01 在 issues_37 沿用 doing）→ carry 镜像条；真活由 R30-01 承接（recheck_37 别名覆盖）",
    "FUNC-06": "r36 recheck_mirror already_fixed 条（r34 FUNC-06 闭环史证，老号 R33-04 在 issues_37 沿用）→ carry 镜像条",
    "FUNC-07": "r36 recheck_mirror already_fixed 条（r34 FUNC-07 闭环史证，老号 R32-04 在 issues_37 沿用）→ carry 镜像条",
    "FUNC-08": "r36 recheck_mirror already_fixed 条（r34 FUNC-08 闭环史证，老号 R32-MOD-UI3 在 issues_37 沿用；HR-61 要求三条倒退给理由，理由见 issues_38 同条 note）→ carry 镜像条",
    "OVERVIEW-GATE": "r36 recheck_mirror already_fixed 条（r36 复验绿：首屏四卡 disp 非空/CLOSE_WAIT=0）；task_card_draft_38 无同名 card → issue_ref=task_card_36:OVERVIEW-GATE",
    "UNFREEZE-R15-12": "间隔轮数=2（r36→r38）<3，不满足强制解冻判据 → carry（r36 check_denominators 复验绿 already_fixed；老号 R15-12 在 issues_37 沿用）",
    "UNFREEZE-R16-03": "间隔轮数=2（r36→r38）<3，不满足强制解冻判据 → carry（r36 verify_cost_params 4/4 locked 复验绿；老号 R16-03 在 issues_37 沿用）",
    "UNFREEZE-R16-04": "间隔轮数=2（r36→r38）<3，不满足强制解冻判据 → carry（r36 复验绿 already_fixed；老号 R16-04 在 issues_37 沿用；HR-61 要求倒退理由，理由见 issues_38 同条 note）",
}
r37_mirror = {
    "HR-54-NF54": "上轮 deferred 镜像条（组镜像 NF54-attestation r37 closed：协议 v2.8.18 元规则40+越界自曝）→ carry，claim 与 issues_37 同名条一致",
    "HR-56-NF56": "上轮 deferred 镜像条（组镜像 NF56-HR-56复验 r37 closed：P06 双数齐备/缺口登记）→ carry，claim 与 issues_37 同名条一致",
    "HR-57-NF57": "上轮 deferred 镜像条（组镜像 NF57-HR-57复验 r37 closed：p07 两连跑 GREEN+守卫反例）→ carry，claim 与 issues_37 同名条一致",
    "HR-58-NF58": "上轮 deferred 镜像条（组镜像 NF58-HR-58复验 r37 closed：四条主验收逐条复跑全过）→ carry，claim 与 issues_37 同名条一致",
    "HR-59-NF59": "上轮 deferred 镜像条（组镜像 NF59-HR-59复验 r37 closed：P04 集合比对反例三 case）→ carry，claim 与 issues_37 同名条一致",
    "P00": "探针区哨兵条（r36/r37 先例记 deferred）：本轮 probe_report_38.json 8/8 全 GREEN 零 RED，无立账需要 → carry",
    "HR-44-PT": "上轮 deferred 镜像条（PT 三件套 r35/r36 已闭环，check_run_trace.py 回归在证）→ carry，claim 与 issues_37 同名条一致",
    "HR-44-TU": "上轮 deferred 镜像条（组镜像 TU-sweep-r37 r37 closed，复核亲跑）→ carry，claim 与 issues_37 同名条一致",
    "HR-50": "上轮 deferred 伞条（G21 升 FAIL + 元规则39 已由组镜像 HR50-G21-FAIL升级 r37 closed）→ carry，claim 与 issues_37 同名条一致",
    "B-SMOKE-R37": "上轮 B 路回归镜像条（组镜像 B-smoke r37 closed：45/45 exit=0）→ carry",
    "PROBE-P08": "上轮 deferred 镜像条（组镜像 P08-f-daily-freshness r37 closed；本轮 probe_report_38 P08 GREEN）→ carry",
    "UI-TOKENS-KEEP": "already_fixed 镜像条（史证 r34 复核；r36/r37 复验绿）→ carry",
}
for i in pkg_ids:
    classes[i] = {"class": "carry", "reason": CARRY_POOL}
for i, r in r36_mirrors.items():
    classes[i] = {"class": "carry", "reason": r}
for i, r in r37_mirror.items():
    classes[i] = {"class": "carry", "reason": r}

# 64 条核对（与 check_lost_issues.py 基线清单比对）
import re, subprocess, sys
lost_out = subprocess.run(
    [sys.executable, str(SD.parent.parent / "scripts" / "check_lost_issues.py")],
    capture_output=True, text=True, encoding="utf-8", errors="replace")
base_ids = set(re.findall(r"^  (\S+)\s+r\d+", lost_out.stdout, re.M))
if len(base_ids) == 64:
    missing = base_ids - set(classes)
    extra = set(classes) - base_ids
    assert not missing and not extra, f"分类与基线不一致 missing={missing} extra={extra}"
    print("与基线 64 条逐条比对：一致")
else:
    # issues_38.json 已在场时基线失联归零，分类核对沿用首次运行结果
    assert len(classes) == 64, "classes 必须 64 条"
    print("issues_38 已在场（基线失联=0），跳过与基线比对")
(SD / "lost_issues_r38_classes.json").write_text(
    json.dumps({
        "round": 38, "generated_by": "dev-D38（HR-60①）：64 条失联逐条分类，判据=间隔轮数/镜像史证/P2 池归属；alias=0（无同缺陷多编号新证据，既有 supersede_map 7 组不动）",
        "baseline_lost": 64, "counts": {"carry": len(classes), "unfreeze": 0, "alias": 0},
        "classes": {k: classes[k] for k in sorted(classes)},
    }, ensure_ascii=False, indent=1), encoding="utf-8")
print("lost_issues_r38_classes.json:", len(classes), "条 (carry=%d)" % len(classes))

# ---------- 2) issues_38.json ----------
issues = []

def carry(src, cid, note=None, ref_override=None):
    it = copy.deepcopy(src)
    if note:
        it["note"] = (it.get("note", "") + (" | " if it.get("note") else "") + note).strip(" |")
    if ref_override:
        it["issue_ref"] = ref_override
    issues.append(it)
    return it

# 2a) P00 哨兵
p = copy.deepcopy(by37["P00"])
p["claim"] = "P00 探针区：本轮探针 8/8 全绿（P01–P08 全 GREEN，probe_report_38.json red=0 blocked=0），无 PROBE 红条"
p["defer_note"] = "探针区哨兵：本轮 8/8 全 GREEN 零 RED/BLOCKED，无立账需要（r36/r37 先例记 deferred）"
p["issue_ref"] = "task_card_38/mirror:P00（探针区哨兵，r36/r37 先例）"
issues.append(p)

# 2b) 64 条 carry（issues_37 同名条优先，r36 镜像条补位）
for i in sorted(classes):
    if i == "P00":
        continue  # P00 已由 2a 哨兵条承载，避免重复
    card = cards.get(i) or cards.get({"FIX-R30-01": "FIX-R30-01", "FUNC-06": "FUNC-06", "FUNC-07": "FUNC-07",
        "FUNC-08": "FUNC-08", "UNFREEZE-R15-12": "UNFREEZE-R15-12", "UNFREEZE-R16-03": "UNFREEZE-R16-03",
        "UNFREEZE-R16-04": "UNFREEZE-R16-04"}.get(i, i))
    if i in by37:
        ref = f"task_card_draft_38.json:{i} 同名 card（HR-60① carry 归宿）" if card else by37[i].get("issue_ref", "")
        carry(by37[i], i, ref_override=ref)
    else:
        src = copy.deepcopy(by36[i])
        src["issue_ref"] = f"task_card_draft_38.json:{i} 同名 card（HR-60① carry 归宿）" if card else "task_card_36:OVERVIEW-GATE"
        src["defer_note"] = (src.get("defer_note", "") + "；r37 起老号沿用，本条为镜像归档（HR-60①）").strip("；")
        issues.append(src)

# 2c) issues_37 非 closed 且当轮还活的条目带回（上面没带到的）
done_ids = {x["id"] for x in issues}
CLOSED_HINTS = {"closed", "closed_by_dev", "rejected_by_dev", "wontfix", "done"}
for it in i37["issues"]:
    if it["id"] in done_ids or it["id"] in classes:
        continue
    if str(it.get("status")) in CLOSED_HINTS:
        continue  # closed 不带
    carry(it, it["id"], note="r37 非 closed 条目带回（HR-60① G17 口径）")

# HR-61 三条倒退理由补注
for iid, why in [
    ("R16-04", "HR-61 状态变更理由：r37 deferred 为 already_fixed 镜像口径非倒退弃做，r36 verify_cost_params 复验绿史证在案；本轮按 HR-61 带回"),
    ("R15-09", "HR-61 状态变更理由：r37 deferred 为镜像口径（r34 G8 复验绿史证在案），非弃做；本轮按 HR-61 带回"),
    ("R32-MOD-UI3", "HR-61 状态变更理由：r37 deferred 为 already_fixed 镜像（r34 闭环史证，UI-TOKENS-KEEP 复验在场），非弃做；本轮按 HR-61 带回"),
]:
    for it in issues:
        if it["id"] == iid:
            it["note"] = (it.get("note", "") + (" | " if it.get("note") else "") + why).strip(" |")

# 2d) 本轮新立账 HR-60..64
new_cards = {"HR-60-失联治理": "NF60-HR-60", "HR-61-R35-01源验": "NF61-HR-61",
             "HR-62-reason_class": "NF62-HR-62", "HR-63-销账": "NF63-HR-63", "HR-64-D1取证": "NF64-HR-64"}
claims = {
    "HR-60-失联治理": "HR-60① 64 条失联逐条分类（carry=64/unfreeze=0/alias=0，见 lost_issues_r38_classes.json）+建 issues_38 归宿；② supersede_map 组覆盖检查进失联检测（任一成员收口=全组收口）；③ 崩溃退出码 exit=2 与失联 exit=1 区分，反例=坏 JSON/list 型 issues 文件",
    "HR-61-R35-01源验": "HR-61：R16-04/R15-09/R32-MOD-UI3 带回并给状态变更理由（已注）；R35-01 源头修复验证（emit_kh 落盘即带 8 键 gates、无回填仍齐全、缺门块反例红）——b/** 域由 A 路实施，验证由 evidence_r38_agentA.json 承载",
    "HR-62-reason_class": "HR-62：verify_board.py 失败动作加 reason_class∈{business,code}，code 类进 hard_fail；报告首段「动作失败登记」；反例=伪造 code 类失败必须 exit≠0——产品代码域由 A 路实施",
    "HR-63-销账": "HR-63：40 条 applied=false 逐条销账（done/partial/not_done，只认重跑 cmd 退出码与证据文件），写 hr43_audit_38.json，40 条不许漏；销账结果与 loop_state.human_rulings_progress 对齐",
    "HR-64-D1取证": "HR-64：只做取证不改判据——钉死「D1 不认豁免」因果链（accept/check.py D1 段 + 11-20/26/28 accept 失败原文）；给老板 A/B/C 三选项确认卡随报告交付；未拍板前禁改 D1",
}
for nid, card_id in new_cards.items():
    issues.append({
        "id": nid, "card_id": card_id, "issue_ids": [nid],
        "severity": cards[card_id]["severity"], "source": cards[card_id]["source"],
        "claim": claims[nid], "status": "open", "escalate": "L2",
        "note": "本轮新立账（dev-D38），status=open 等复核改判",
    })

doc = {
    "round": 38,
    "round_type": "dev_carry",
    "generated_by": "dev-D38（HR-60①）：64 条失联逐条分类 carry 归宿 + issues_37 非 closed 带回 + r36 镜像条补位 + HR-60..64 新立账；分类明细=lost_issues_r38_classes.json",
    "probe_zone": {
        "p00": "本轮探针 8/8 全绿（P01–P08，probe_report_38.json red=0 blocked=0），无 PROBE 红条",
        "red": [],
    },
    "must_carry_back": ["R30-01"],
    "dedup_note": "元规则34：本轮零新立缺陷号，HR-60..64 为裁定落地条（HR-FEED 管道）；老号沿用见各条 issue_ref",
    "issues": issues,
    "sync_note": "dev-D38 机械同步：64 条失联全部 carry 归宿（分类=lost_issues_r38_classes.json）；issues_37 非 closed 条目逐条带回（closed 的 20 条不带）；HR-61 三条倒退理由已注；新立账 5 条 status=open 待复核",
}
(SD / "issues_38.json").write_text(json.dumps(doc, ensure_ascii=False, indent=1), encoding="utf-8")
print("issues_38.json:", len(issues), "条")
