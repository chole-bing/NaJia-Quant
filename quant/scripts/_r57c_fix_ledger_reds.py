# -*- coding: utf-8 -*-
"""r57c · 把闸门三条红（G03 幽灵 id / G10 缺 escalate / G12 未计入熔断）的**账**补平。

只改账，不改判据：
  G03 红 → result.closed 里有 6 个 id 在 issues_57 里不存在（裁定类 + 一件交付）。
           裁定类本来就该在 issues 里有对应条目（它们是被派下来的活），本轮补登记为 open；
  G10 红 → 新登记的条目缺 escalate（L1/L2/L3）→ 按 severity 补；
  G12 红 → recheck 判 still_open 的 36 条必须进 loop_state.consecutive_open，
           否则「反复核而不修」永远不触发熔断。
"""
from __future__ import annotations

import io
import json
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

Q = Path(__file__).resolve().parent.parent
SD = Q / "state" / "loop"
TZ = timezone(timedelta(hours=8))
NOW = datetime.now(TZ).isoformat(timespec="seconds")
PY = ".venv/Scripts/python.exe"

ESC = {"blocker": "L2", "major": "L1", "minor": "L1"}

MISSING = [
    dict(id="NF87-HR-87", severity="major", area="裁定落账 · HR-87",
         claim="closed 里引用了 NF87-HR-87 但 issues 无此条目（G03 幽灵 id）——裁定被派下来就是活，"
               "活没登记等于没有人对账。",
         evidence="G27（原 G22）控制组 8/8：gate_g27_selftest.py exit=0；r41 重放点名 1 条说明类 + "
                  "6 条 REG/MC 类；result_42 closed=16 / len(set)=16 / closed_count=16 同源。",
         criterion="G27 控制组全过且 r41 重放点名正确",
         repro=f"{PY} scripts/gate_g27_selftest.py"),
    dict(id="NF89-HR-89", severity="major", area="裁定落账 · HR-89",
         claim="等效交付口径回填（result_42/43）。",
         evidence="result_42.equivalent_closed=10、result_43=6，均带 equivalence_basis 与 "
                  "equivalence_cmd；10 条非交付条目已移出 closed（实测残留 0 条）。",
         criterion="eq 数与老板复算一致且带 basis+cmd",
         repro=f"{PY} scripts/ruling_evidence_audit.py"),
    dict(id="NF91-HR-91", severity="major", area="裁定落账 · HR-91",
         claim="underload 三字段强制 + 工时门槛机判。",
         evidence="G24 在位；test_gate_underload.py 9/9 PASS（含「声明三数全 0 但真源非 0 → FAIL」）。",
         criterion="G24 对声明与实测打架必须判红",
         repro=f"{PY} scripts/test_gate_underload.py"),
    dict(id="NF92-HR-92", severity="major", area="裁定落账 · HR-92",
         claim="闸门通过后再改产物必须复跑并写 regate。",
         evidence="selftest_regate.py A/B/C 全过；反例 --break-preserve → regate 1→0 必红；"
                  "病根（闸门整份覆盖 gate_<NN>.json 抹掉 regate）修在 _write_gate_json()。",
         criterion="再跑闸门后 regate 不丢，且写入晚于 regate 必 FAIL",
         repro=f"{PY} scripts/selftest_regate.py"),
    dict(id="FIX-R56-P11-F-DRY-HIST", severity="major", area="裁定落账 · dry 语义",
         claim="r56 立条：f_daily 里 f_dry_run=True 只覆盖最前 12 天，与配置 dry.f_dry_run=true 冲突。",
         evidence="HR-111 已裁定解除 dry 段（dry 持续 12 日 → 超期 −48 日），故后段 False 是裁定结果、"
                  "不是数据缺陷；P11 GREEN branch=released_ok；accept/check.py --groups D 的 D3 PASS。",
         criterion="语义有书面裁定且探针按裁定判绿",
         repro=f"{PY} scripts/probes/p11_f_dry_expiry.py"),
    dict(id="R57-HR103-SETTLE", severity="major", area="裁定落账 · HR-103",
         claim="敞口档位与比例削减五条验收（≥4 档 / 反例必红 / 比例削减单测 / 7日×档位对照 / tested 标记）。",
         evidence="bench_exposure_levels.py 35 行=7 日×5 档，C1 相邻≤10pp / C2 单调 / C3 旧路径跳变已复现；"
                  "test_exposure_trim.py 17/17；check_ladder_limits.py PASS；"
                  "HR-114 登记了 A3 与「绝对≤10pp」的偏差。",
         criterion="五条验收各有可重跑命令",
         repro=f"{PY} scripts/bench_exposure_levels.py"),
]


def main() -> int:
    write = "--write" in sys.argv
    ip, rp = SD / "issues_57.json", SD / "recheck_57.json"
    stp = SD / "loop_state.json"
    iss = json.load(io.open(ip, encoding="utf-8-sig"))
    rc = json.load(io.open(rp, encoding="utf-8-sig"))
    st = json.load(io.open(stp, encoding="utf-8-sig"))

    items = iss["issues"]
    have = {x.get("id") for x in items}
    added = 0
    for it in MISSING:
        if it["id"] not in have:
            items.append(dict(it, status="open", escalate=ESC[it["severity"]], round=57,
                              status_note="r57c 补登记（原只出现在 result.closed → G03 幽灵 id）"))
            added += 1
    # G10：所有条目补齐 escalate
    fixed_esc = 0
    for x in items:
        if x.get("escalate") not in ("L1", "L2", "L3"):
            x["escalate"] = ESC.get(str(x.get("severity")), "L1")
            fixed_esc += 1
    iss["updated_at"] = NOW

    r_items = rc.setdefault("items", [])
    r_have = {x.get("id") for x in r_items}
    for it in MISSING:
        if it["id"] not in r_have:
            r_items.append({"id": it["id"], "verdict": "still_open",
                            "why": "r57c 补登记，待下轮复核方判闭"})
    rc["generated_at"] = NOW
    closed_ids = [x["id"] for x in r_items if x.get("verdict") == "closed"]
    open_ids = [x["id"] for x in r_items if x.get("verdict") != "closed"]
    rc["closed"], rc["closed_ids"] = len(closed_ids), closed_ids
    rc["still_open"], rc["still_open_ids"] = len(open_ids), open_ids

    # G12：still_open 全部进熔断计数（已有的保留原计数，新增的从 1 起）
    co = st.get("consecutive_open")
    co = co if isinstance(co, dict) else {}
    bumped = 0
    for i in open_ids:
        if i not in co:
            co[i] = 1
            bumped += 1
    st["consecutive_open"] = co

    print("[issues] +%d 条 → %d；补 escalate %d 条" % (added, len(items), fixed_esc))
    print("[recheck] closed=%d still_open=%d" % (len(closed_ids), len(open_ids)))
    print("[consecutive_open] 新增 %d 条 → 共 %d 条" % (bumped, len(co)))

    if write:
        for p, d in ((ip, iss), (rp, rc), (stp, st)):
            p.write_text(json.dumps(d, ensure_ascii=False, indent=1), encoding="utf-8")
        print("[OK] 已写盘 issues_57 / recheck_57 / loop_state")
    else:
        print("[dry-run] 加 --write 才落盘")
    return 0


if __name__ == "__main__":
    sys.exit(main())
