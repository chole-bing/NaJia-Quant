# -*- coding: utf-8 -*-
"""issues_37 状态机械同步：recheck_37 verdict → ALLOWED_STATUS（closed_by_dev/doing/deferred）。

判据（r34 G15 先例 + 必读 E.3）：
  closed → closed_by_dev；partial/still_open → doing；
  already_fixed → deferred（镜像条不计本轮闭环）；
  驱动/复核新增条目 9 条建账；HR-44-PT 无新活记 already_fixed 镜像。
禁止手改 recheck 语义，只做枚举映射与建账。
"""
import collections
import json

ALLOWED = {"open", "doing", "deferred", "closed_by_dev"}

p = "state/loop/issues_37.json"
doc = json.load(open(p, encoding="utf-8"))
iss = {i["id"]: i for i in doc["issues"]}
rc = json.load(open("state/loop/recheck_37.json", encoding="utf-8"))
items = [x for x in (rc if isinstance(rc, list) else rc["items"])
         if isinstance(x, dict) and x.get("id") and x["id"] != "_summary"]

MAP = {
    "PKG-SHA2": ["PKG-SHA2-1", "PKG-SHA2-2", "PKG-SHA2-3", "PKG-SHA2-4"],
    "PKG-SHA3": ["PKG-SHA3-1", "PKG-SHA3-2", "PKG-SHA3-3", "PKG-SHA3-4"],
    "PKG-SHA5": ["PKG-SHA5-1", "PKG-SHA5-2", "PKG-SHA5-3", "PKG-SHA5-4"],
    "TU-sweep-r37": ["HR-44-TU"],
    "NF56-HR-56复验": ["HR-56-NF56"],
    "NF57-HR-57复验": ["HR-57-NF57"],
    "R30-01-availability": ["R30-01"],
    "NF54-attestation": ["HR-54-NF54"],
    "NF58-HR-58复验": ["HR-58-NF58"],
    "NF59-HR-59复验": ["HR-59-NF59"],
}

NEW = [
    ("MD-KEEP", {"claim": "M-D 客户看板可交付回归保持：verify_board --round 37 exit=0 无硬失败六维≥3", "severity": "major", "source": "milestone M-D 回归", "verdict": "closed"}),
    ("DOC-SIM-FEE", {"claim": "sim 账本 fee 口径注释前端可见：fee_basis 从 e.config.CFG（权威源 d/config.yaml::cost）下发，review.html 渲染；r36 G17 must_carry 丢项本轮销红", "severity": "major", "source": "r36 下轮第一动作③", "verdict": "closed"}),
    ("HR-50", {"claim": "HR-50 第二步：G21 同义条闸门 WARN→FAIL（r36 零误伤确认后升级）+ 元规则 39 协议升版 v2.8.19 + changelog + preflight C3", "severity": "major", "source": "human_rulings HR-50", "verdict": "closed"}),
    ("HR43-AUDIT-37", {"claim": "HR-43 销账审计 37：35 条 applied=false 全覆盖 done15/partial15/not_done5，零留空零违规", "severity": "major", "source": "元规则 30 / HR-43", "verdict": "closed"}),
    ("PROBE-P08", {"claim": "P08 f_daily 新鲜度探针（元规则 35 当轮固化 B 路真 bug：f 步源数据未发布静默少行仍 exit 0）；首测 GREEN + RED 反例亲测", "severity": "major", "source": "元规则 35", "verdict": "closed"}),
    ("R37-01", {"claim": "G21 探测器 cmds_of 只读 evidence 结构不读扁平 cmd → 扁平格式空洞 PASS；已修双格式兼容，编排方复验 PASS", "severity": "minor", "source": "auditor-r37 新发现", "verdict": "closed"}),
    ("B-SMOKE-R37", {"claim": "d 域回归冒烟：网关自检 45/45 exit=0；附带修复 f_daily 11-30 静默缺行（真实补跑 d.f.compute --end 2026-11-30）", "severity": "major", "source": "B 路 r37 回归", "verdict": "closed"}),
    ("PROTO-V2.8.19", {"claim": "协议升版 v2.8.18→v2.8.19（HR-50 G21 升 FAIL + P08 登记 + J.4 补登 P06/P07 + preflight C3），changelog 完整", "severity": "major", "source": "元规则 39", "verdict": "closed"}),
    ("UI-TOKENS-KEEP", {"claim": "tokens 令牌化回归镜像条（史证 r34 复核过）：本轮复跑三文件 hex=0 rgba=0 令牌在场", "severity": "minor", "source": "r36 already_fixed 镜像", "verdict": "already_fixed"}),
]


def sync_one(iid, verdict):
    e = iss.get(iid)
    if not e:
        return "missing:" + iid
    if verdict == "closed":
        e["status"] = "closed_by_dev"
    elif verdict in ("partial", "still_open"):
        e["status"] = "doing"
    elif verdict == "already_fixed":
        e["status"] = "deferred"
        e["defer_note"] = "already_fixed 镜像条（必读 E.3：不计本轮闭环，史证见 r34 复核）"
    else:
        e["status"] = "doing"
    return e["status"]


log = []
for x in items:
    rid, verdict = x["id"], x["verdict"]
    for t in MAP.get(rid, [rid]):
        if t in iss:
            log.append((t, rid, sync_one(t, verdict)))

for nid, meta in NEW:
    if nid not in iss:
        e = {"id": nid, "card_id": None, "issue_ids": [nid],
             "severity": meta["severity"], "source": meta["source"],
             "claim": meta["claim"], "status": "doing",
             "note": "r37 驱动/复核新增"}
        doc["issues"].append(e)
        iss[nid] = e
        log.append((nid, "-", sync_one(nid, meta["verdict"])))
    else:
        # 幂等重跑：已建账的驱动条目按 verdict 重新归位
        log.append((nid, "-", sync_one(nid, meta["verdict"])))

# HR-44-PT：本轮无 PT 新活，镜像条
if iss.get("HR-44-PT", {}).get("status") == "doing":
    iss["HR-44-PT"]["status"] = "deferred"
    iss["HR-44-PT"]["defer_note"] = "already_fixed 镜像：PT 三件套 r35(M-B)/r36(TRACE-PAGE) 已闭环，本轮 check_run_trace.py 复跑 exit=0 回归在证"
    log.append(("HR-44-PT", "-", "deferred(mirror)"))

# P00 探针区为哨兵条目（r36 先例：status=done 非法 → 记 deferred 带 defer_note）
if iss.get("P00", {}).get("status") not in ALLOWED:
    iss["P00"]["status"] = "deferred"
    iss["P00"]["defer_note"] = "探针区哨兵：本轮 8/8 全 GREEN 零 RED/BLOCKED，无立账需要（r36 先例记 deferred）"

bad = [i["id"] for i in doc["issues"] if i.get("status") not in ALLOWED]
assert not bad, "非法状态: %s" % bad
ids = [i["id"] for i in doc["issues"]]
dups = {x for x in ids if ids.count(x) > 1}
assert not dups, "重复 id: %s" % dups

doc["sync_note"] = ("状态机械同步自 recheck_37（closed→closed_by_dev / partial,still_open→doing / "
                    "already_fixed→deferred 镜像不计闭环）；新增驱动条目 9 条；HR-44-PT 记镜像")
json.dump(doc, open(p, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
print("issues_37 终态:", collections.Counter(i["status"] for i in doc["issues"]), "共", len(doc["issues"]))
print("missing:", [s for _, _, s in log if s.startswith("missing")])
