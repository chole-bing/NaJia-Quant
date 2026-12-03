# -*- coding: utf-8 -*-
"""REG-LOST43：把 r38 遗留的 10 条 deferred 组镜像冗余条登记进 supersede_map.json。

依据（逐条可核）：
  - state/loop/lost_issues_r38_classes.json：10 条均判 class=carry，
    理由为「组镜像已闭环，真活由组镜像/新号承接」，即老号冗余、被接管。
  - recheck_36/37.json：对应组镜像 verdict=closed 或 already_fixed（闭环史证）。
  - check_lost_issues.py v2.8.12：supersede_map 登记过的旧号算已收口（被接管），
    不计失联；组内任一成员收口则全组收口。

不改历史 issues 快照；只追加登记项，已有键不覆盖。
"""
import json
from pathlib import Path

SD = Path(__file__).resolve().parents[1] / "state" / "loop"

# old_id -> (真实接管者, 登记理由, 证据定位)
REG = {
    "B-SMOKE-R37": ("B-smoke",
        "上轮 B 路回归镜像冗余条；组镜像 B-smoke 在 r37 recheck 判 closed(45/45 exit=0)，真活已闭环",
        "lost_issues_r38_classes.json#B-SMOKE-R37 + recheck_37.json[B-smoke]=closed"),
    "HR-50": ("HR50-G21-FAIL升级",
        "deferred 伞条；组镜像 HR50-G21-FAIL升级/零误伤 在 r37 recheck 判 closed，真活已闭环",
        "lost_issues_r38_classes.json#HR-50 + recheck_37.json[HR50-G21-FAIL升级]=closed"),
    "HR-54-NF54": ("NF54-attestation",
        "deferred 镜像冗余条；组镜像 NF54-attestation 在 r37 recheck 判 closed（协议 v2.8.18 元规则40+越界自曝）",
        "lost_issues_r38_classes.json#HR-54-NF54 + recheck_37.json[NF54-attestation]=closed"),
    "HR-56-NF56": ("NF56-HR-56复验",
        "deferred 镜像冗余条；组镜像 NF56-HR-56复验 在 r37 recheck 判 closed（P06 双数齐备/缺口登记）",
        "lost_issues_r38_classes.json#HR-56-NF56 + recheck_37.json[NF56-HR-56复验]=closed"),
    "HR-57-NF57": ("NF57-HR-57复验",
        "deferred 镜像冗余条；组镜像 NF57-HR-57复验 在 r37 recheck 判 closed（p07 两连跑 GREEN+守卫反例）",
        "lost_issues_r38_classes.json#HR-57-NF57 + recheck_37.json[NF57-HR-57复验]=closed"),
    "HR-58-NF58": ("NF58-HR-58复验",
        "deferred 镜像冗余条；组镜像 NF58-HR-58复验 在 r37 recheck 判 closed（四条主验收逐条复跑全过）",
        "lost_issues_r38_classes.json#HR-58-NF58 + recheck_37.json[NF58-HR-58复验]=closed"),
    "HR-59-NF59": ("NF59-HR-59复验",
        "deferred 镜像冗余条；组镜像 NF59-HR-59复验 在 r37 recheck 判 closed（P04 集合比对反例三 case）",
        "lost_issues_r38_classes.json#HR-59-NF59 + recheck_37.json[NF59-HR-59复验]=closed"),
    "OVERVIEW-GATE": ("closed_in_r36",
        "r36 recheck_mirror already_fixed 条（首屏四卡 disp 非空/CLOSE_WAIT=0 复验绿）；老号冗余，真活已闭环",
        "lost_issues_r38_classes.json#OVERVIEW-GATE + recheck_36.json[OVERVIEW-GATE]=already_fixed"),
    "PROBE-P08": ("P08-f-daily-freshness",
        "deferred 镜像冗余条；组镜像 P08-f-daily-freshness 在 r37 recheck 判 closed，probe_report_38 P08 GREEN",
        "lost_issues_r38_classes.json#PROBE-P08 + recheck_37.json[P08-f-daily-freshness]=closed"),
    "UI-TOKENS-KEEP": ("closed_in_r37",
        "already_fixed 镜像冗余条（r36/r37 复验绿）；老号自身 recheck_37 判 already_fixed，真活已闭环",
        "lost_issues_r38_classes.json#UI-TOKENS-KEEP + recheck_37.json[UI-TOKENS-KEEP]=already_fixed"),
}


def main() -> int:
    p = SD / "supersede_map.json"
    d = json.loads(p.read_text(encoding="utf-8-sig"))
    added = []
    for old, (new, reason, evidence) in REG.items():
        if old in d:
            continue
        d[old] = {
            "superseded_by": new,
            "reason": reason,
            "evidence": evidence + " + dev-D43 r43 REG-LOST43 逐条亲核",
            "registered_by": "dev-D43 REG-LOST43",
        }
        added.append(old)
    p.write_text(json.dumps(d, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(f"supersede_map.json 新增 {len(added)} 条：{added}")
    print(f"当前总键数（含下划线元信息）= {len(d)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
