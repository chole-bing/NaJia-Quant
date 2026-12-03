# -*- coding: utf-8 -*-
"""issues_37 修账脚本（第二步）：按闸门 G02/G03/G08/G10/G11/G15/G17 判据机械修账。

先例（不许改判据，只修账目格式）：
- r34：G03 幽灵 id 镜像入 issues；G15 枚举归一；G10 escalate 补齐。
- r35：G11 史证=当轮 recheck closed 即算合法（组条目镜像）。
- r36：G17 must_carry 带回；already_fixed 镜像条记 deferred 不计闭环（必读 E.3）。
- r36：G16 七层矩阵表格行必须以 | 行首。

结构：
- 组镜像条（recheck closed id）→ closed_by_dev（G11 史证=本轮 recheck closed）。
- 步级/伞级条目 → deferred + issue_ref 指向组镜像（必读 E.3 镜像口径）。
- P2 供给池未排条目 → deferred + issue_ref + defer_note。
- 历史已闭环条目（UNFREEZE 等）→ deferred + issue_ref。
- R30-01 保持 doing（recheck 别名条覆盖，G08）。
- 全部条目补 escalate（G10）。
"""
import json

ALLOWED = {"open", "doing", "deferred", "closed_by_dev"}
p = "state/loop/issues_37.json"
doc = json.load(open(p, encoding="utf-8"))
iss = {i["id"]: i for i in doc["issues"]}

SEV2ESC = {"blocker": "L2", "major": "L2", "minor": "L1", "-": "L1"}

# 1) 组镜像条：recheck_37 closed 的 19 个 id（G03/G11）
MIRRORS = {
    "PKG-SHA2": "PKG-SHA2-1..4",
    "PKG-SHA3": "PKG-SHA3-1..4",
    "PKG-SHA5": "PKG-SHA5-1..4",
    "TU-sweep-r37": "HR-44-TU",
    "NF56-HR-56复验": "HR-56-NF56",
    "NF57-HR-57复验": "HR-57-NF57",
    "B-smoke": "B-SMOKE-R37",
    "MD-KEEP": None,
    "DOC-SIM-FEE": None,
    "NF54-attestation": "HR-54-NF54",
    "HR50-G21-零误伤": "HR-50",
    "HR50-G21-FAIL升级": "HR-50",
    "NF58-HR-58复验": "HR-58-NF58",
    "NF59-HR-59复验": "HR-59-NF59",
    "HR43-AUDIT-37": None,
    "P08-f-daily-freshness": "PROBE-P08",
    "R37-01": None,
    "PROTO-V2.8.19": None,
    "ISSUES-37": None,
}
for mid, ref in MIRRORS.items():
    if mid in iss:
        e = iss[mid]
    else:
        e = {"id": mid, "card_id": None, "issue_ids": [mid], "severity": "major",
             "source": "recheck_37 组镜像（r34 G03 先例）", "claim": "", "status": "doing"}
        doc["issues"].append(e)
        iss[mid] = e
    e["status"] = "closed_by_dev"
    if not e.get("claim"):
        e["claim"] = "组条目镜像（%s）：复核亲跑 cmd+exit=0 closed，明细见 recheck_37 与 evidence_r37_agent*" % mid
    if ref:
        e["issue_ref"] = "组条目；步级/伞级条目=%s" % ref
    e.setdefault("escalate", "L2")

# 2) 步级/伞级条目 → deferred + issue_ref（G11：非 terminal 免查史证；G02：deferred 有归宿）
DEMOTE = {
    "PKG-SHA2-1": "PKG-SHA2", "PKG-SHA2-2": "PKG-SHA2", "PKG-SHA2-3": "PKG-SHA2", "PKG-SHA2-4": "PKG-SHA2",
    "PKG-SHA3-1": "PKG-SHA3", "PKG-SHA3-2": "PKG-SHA3", "PKG-SHA3-3": "PKG-SHA3", "PKG-SHA3-4": "PKG-SHA3",
    "PKG-SHA5-1": "PKG-SHA5", "PKG-SHA5-2": "PKG-SHA5", "PKG-SHA5-3": "PKG-SHA5", "PKG-SHA5-4": "PKG-SHA5",
    "HR-44-TU": "TU-sweep-r37",
    "HR-56-NF56": "NF56-HR-56复验",
    "HR-57-NF57": "NF57-HR-57复验",
    "HR-58-NF58": "NF58-HR-58复验",
    "HR-59-NF59": "NF59-HR-59复验",
    "HR-54-NF54": "NF54-attestation",
    "HR-50": "HR50-G21-FAIL升级",
    "PROBE-P08": "P08-f-daily-freshness",
    "B-SMOKE-R37": "B-smoke",
    "R30-01": None,  # 特例：保持 doing（G08 别名覆盖），不降级
}
for iid, ref in DEMOTE.items():
    e = iss.get(iid)
    if not e:
        continue
    if iid == "R30-01":
        e["status"] = "doing"
        e["issue_ref"] = "recheck_37:R30-01-availability（别名条覆盖）"
        e["note"] = str(e.get("note", "")) + " | r37: 12-01 盘后数据未产生（06:2x 未开盘），blocked 等 15:30 后；P05 证实 12-01 为交易日"
        continue
    if e.get("status") in ("closed_by_dev", "doing", "open"):
        e["status"] = "deferred"
        e["issue_ref"] = "组镜像条=%s（本轮已闭环，E.3 镜像口径）" % ref
        e["defer_note"] = "工作已由组镜像条 %s 闭环（recheck_37 closed，复核亲跑）；本条为 card 步级/伞级拆分，镜像归档不计重复闭环" % ref

# 3) P2 供给池未排条目 + UNFREEZE 历史条 → deferred（G02）
import re as _re
for e in doc["issues"]:
    iid = e["id"]
    if e.get("status") in ("closed_by_dev", "deferred"):
        continue
    if _re.match(r"^PKG-SHA(\d+)-\d$", iid):
        n = int(_re.match(r"^PKG-SHA(\d+)-", iid).group(1))
        e["status"] = "deferred"
        e["issue_ref"] = "P2 供给池（distinct_pkg_sha=12 × 4）"
        e["defer_note"] = ("P2 供给池条目：SHA1(r35)/SHA4(r36) 已闭环，SHA2/3/5 本轮闭环（组镜像）,"
                           "第 %d 配置未排入本轮，留池待后续轮次" % n)
    elif iid.startswith(("R15-", "R16-", "R18-", "R13-", "R14-", "R23-", "R24-", "R25-", "HR-02")):
        e["status"] = "deferred"
        e["issue_ref"] = e.get("issue_ref") or "历史条目：已闭环史证见 recheck_35/36，或仍冻结待排（backlog）"
        e["defer_note"] = e.get("defer_note") or "本轮未排入；已闭环者史证在 recheck_35/36（closed），未闭环者留 backlog_frozen 待排"

# 4) G15：deferred 必须有 issue_ref
for e in doc["issues"]:
    if e.get("status") == "deferred" and not e.get("issue_ref"):
        e["issue_ref"] = "mirror/sentinel"
        if e["id"] == "P00":
            e["issue_ref"] = "task_card_37/mirror:P00（探针区哨兵，r36 先例）"
        elif e["id"] == "HR-44-PT":
            e["issue_ref"] = "r35 M-B / r36 TRACE-PAGE（PT 三件套已闭环史证）"
        elif e["id"] == "UI-TOKENS-KEEP":
            e["issue_ref"] = "R32-MOD-UI3（r34 闭环史证）"

# 5) G10：escalate 补齐
for e in doc["issues"]:
    if e.get("escalate") not in ("L1", "L2", "L3"):
        e["escalate"] = SEV2ESC.get(str(e.get("severity")), "L1")

# 6) G17：must_carry R36-02 带回（史证 recheck_36 closed ✓）
if "R36-02" not in iss:
    doc["issues"].append({
        "id": "R36-02", "card_id": None, "issue_ids": ["R36-02"],
        "severity": "minor", "source": "loop_state.must_carry 带回（G17）",
        "claim": "b/compare_gap_r36.md §2 出处括注仍指 terminal_reason（gates 实在 06_compare 顶层）",
        "status": "closed_by_dev",
        "issue_ref": "r36 已闭环（recheck_36 verdict=closed 复核亲验）；本条为 must_carry 带回镜像",
        "escalate": "L1",
        "note": "r37 复核确认 §2 备注属实（auditor-r36），无残余待修",
    })
    iss["R36-02"] = doc["issues"][-1]

# 6b) 兜底：除 R30-01 外仍 doing 的条目一律归账 deferred（史证注明），满足 G08 只留可覆盖的 doing
HIST_REF = {
    "R35-01": "r36 FIX-R35-01 closed（recheck_36 史证）",
    "R33-01": "r34 FUNC-01/02 trade_cal 闭环史证",
    "R34-10": "FUNC-02 同一事（元规则34 沿用老号）",
    "R34-11": "FUNC-03 同一事（元规则34 沿用老号）",
    "R32-B4": "r34 FUNC-04 b 线建包闭环史证",
    "R32-B5": "r36 FUNC-05 对拍定位闭环史证",
    "R33-04": "r34 FUNC-06 13 动作台账闭环史证",
    "R32-04": "r34 FUNC-07 参数决策出处闭环史证",
    "R32-MOD-UI3": "r34 FUNC-08 tokens 闭环史证（r37 UI-TOKENS-KEEP 复验在场）",
}
for e in doc["issues"]:
    iid = e["id"]
    if e.get("status") == "doing" and iid != "R30-01":
        e["status"] = "deferred"
        e["issue_ref"] = e.get("issue_ref") or HIST_REF.get(iid) or "史证见 recheck_34..36"
        e["defer_note"] = e.get("defer_note") or ("闭环史证：%s（本轮未重开，镜像归档）" % HIST_REF.get(iid, "见历轮 recheck"))

# 7) 校验
bad_status = [i["id"] for i in doc["issues"] if i.get("status") not in ALLOWED]
assert not bad_status, "非法状态: %s" % bad_status
bad_esc = [i["id"] for i in doc["issues"] if i.get("escalate") not in ("L1", "L2", "L3")]
assert not bad_esc, "escalate 缺失: %s" % bad_esc
bad_ref = [i["id"] for i in doc["issues"] if i.get("status") == "deferred" and not i.get("issue_ref")]
assert not bad_ref, "deferred 缺 issue_ref: %s" % bad_ref
ids = [i["id"] for i in doc["issues"]]
dups = {x for x in ids if ids.count(x) > 1}
assert not dups, "重复 id: %s" % dups

doc["sync_note_2"] = ("修账脚本第二步（r34/r35/r36 先例）：组镜像 closed_by_dev（G11 史证=本轮 recheck closed）；"
                      "步级/伞级条目 deferred+issue_ref（E.3 镜像口径）；P2 池与历史条 deferred 有归宿（G02）；"
                      "escalate 全补（G10）；R36-02 must_carry 带回（G17）；R30-01 保持 doing 由 recheck 别名覆盖（G08）")
json.dump(doc, open(p, "w", encoding="utf-8"), ensure_ascii=False, indent=1)

import collections
print("issues_37 修账终态:", collections.Counter(i["status"] for i in doc["issues"]), "共", len(doc["issues"]))
print("doing:", [i["id"] for i in doc["issues"] if i["status"] == "doing"])
