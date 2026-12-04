# -*- coding: utf-8 -*-
"""r57 续跑段 · 刷新 issues_57 / recheck_57（新增条目一律 open，禁本轮自封闭环 G11）。"""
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

NEW = [
    dict(id="R57-G28-REGATE-OVERWRITE", severity="blocker", area="账本 · G28 自指真因",
         claim="G28 的 regate 由 close_round_postwrite 在闸门跑完之后追加，但闸门用整份 out 覆盖 "
               "gate_<NN>.json 且不知道 regate 存在 → 任何一次再跑闸门都会把 regate 冲掉。"
               "实测 1→0→1：「G28 红不红」取决于最后一次是谁写的文件。",
         evidence="修在 accept/_loop_gate.py::_write_gate_json()（覆盖前继承旧 regate）；"
                  "selftest_regate.py A/B/C 三组全过 exit=0；反例 --break-preserve → "
                  "A 组 regate 1→0、exit=1。判据未改。",
         criterion="再跑闸门后 regate 条数不减少；写入晚于 regate 时 G28 必 FAIL",
         repro=f"{PY} scripts/selftest_regate.py  （反例加 --break-preserve）"),
    dict(id="R57-PT-TRACE-E2E", severity="blocker", area="运行追踪 · 端到端",
         claim="卡上 PT 要求「看板可选 run_id、反查参数被哪步用走、与 params.yaml 差在哪、"
               "反例 run 标红」。此前只有 check_run_trace 离线检查，没有从 HTTP 入口回读的一致性证明。",
         evidence="verify_trace_e2e.py 六段断言全过 exit=0：/api/trace/runs source=real、"
                  "RUN-20261204-121039 steps=9 / eff=57、callsite 57/57 行号精确且文件真实存在、"
                  "diff_summary 非空、空态写「本次运行未记录」、存在 verdict=red 带 invalid_reasons 的 run。",
         criterion="入口→落盘→回读一致，且反例通路活着",
         repro=f"{PY} scripts/verify_trace_e2e.py"),
    dict(id="R57-SHOT-BROKEN", severity="minor", area="验收 · 截图不可得",
         claim="卡上 PT 的验收项「看板页面截图」在本机做不到：verify_board.shot()（Edge --headless=new）"
               "对 `/` 与 `/trace` 都返回 False，产物 0 字节。",
         evidence="12:26 实测：docs/shots/r57_root_test.png / r57_trace_rundetail.png 均未生成；"
                  "改用 verify_trace_e2e.py 做接口验收（更强于截图的是数据对得上，弱于截图的是样式）。",
         criterion="要么修好 headless 截图通路，要么把「截图验收」从判据里换成接口验收并留痕",
         repro=f"{PY} -c \"import sys;sys.path.insert(0,'scripts');import verify_board as vb;"
               f"print(vb.shot(vb.find_edge(),8877,'/',__import__('pathlib').Path('docs/shots/_t.png')))\""),
    dict(id="R57-TU-PKG-SHA", severity="blocker", area="调优前置 · distinct_pkg_sha",
         claim="TU-调优前置体检要求给出 distinct_pkg_sha 实测输出（>1 才允许建参数网格）。",
         evidence="audit_c_pkg_sha.py exit=0：packages=24，sha_a/sha_b/cfg_id/config_sha256 各 distinct=20，"
                  "template_id distinct=2（single_timing 20 / pool_selection 4），"
                  "结论「存在多份不同内容，需逐包比对」。卡片 distinct_pkg_sha=20 与此一致。",
         criterion="贴出实测输出且与卡片口径一致",
         repro=f"{PY} scripts/audit_c_pkg_sha.py"),
    dict(id="R57-EVIDENCE-DEBT-ZERO", severity="major", area="裁定台账 · 证据欠账",
         claim="applied=true 的裁定里有 5 条证据不可重跑（HR-64/65 no_evidence、HR-73/96 no_cmd、"
               "HR-109 contradicted=正文自述根本没做）。指不回来的证据不算证据。",
         evidence="补 7 条 runtime 证据（HR-64/65/87/89/91/92/96，各带 cmd+exit+out）；"
                  "诚实回滚 2 条（HR-73 无命令且被 HR-96 取代、HR-109 自述未实现）；"
                  "ruling_evidence_audit.py 复跑：applied=true 80 条 = declared 28 / runtime 52，"
                  "no_evidence/no_cmd/contradicted 全 0。",
         criterion="审计输出里 no_evidence + no_cmd + contradicted = 0",
         repro=f"{PY} scripts/ruling_evidence_audit.py"),
    dict(id="R57-P11-FALSE-RED-ROOT", severity="major", area="探针 · 假红",
         claim="P11 判「裁定被未经授权修改」时比的是 updated_at（台账脚本批量刷新时会动的字段），"
               "于是老板后来的真裁定（HR-111，12-02 22:41）被当成篡改。",
         evidence="改为 _ruling_when() 优先 asked_at；P11 由 RED 转 GREEN branch=released_ok；"
                  "test_p11_rescope.py 7/7 仍全过（放宽一条没放松别的）。",
         criterion="P11 GREEN 且 test_p11_rescope 全过",
         repro=f"{PY} scripts/probes/p11_f_dry_expiry.py && {PY} scripts/test_p11_rescope.py"),
    dict(id="R57-BASELINE-399-FAKE", severity="major", area="闸门 · 分母不可复现",
         claim="baseline.json 写 selftest 399/399，但产出这 399 的脚本已不存在、无 cmd 无分组明细 —— "
               "G07 只验 pass+len(failed)==total，于是「自洽的假分母」一路绿灯。",
         evidence="refresh_baseline_selftest.py 实跑 python -m _selftest_all：288/288、13 组，"
                  "分组和 == 总数，带 cmd 与 generated_at；G07 升级为「分母可追溯」（缺 cmd → FAIL，"
                  "分组和不等 → FAIL），反例验证过。",
         criterion="baseline 带 cmd/时间/分组且三者和相等",
         repro=f"{PY} scripts/refresh_baseline_selftest.py"),
    dict(id="R57-LOST-DETECT-CRASH", severity="major", area="失联检测 · 崩溃当红",
         claim="check_lost_issues.py 从 r56 起每轮崩：ids_of() 对 closed=整数（计数而非 id 数组）"
               "直接 TypeError。裸 traceback 的退出码也是 1，与「真失联」的 1 无法区分。",
         evidence="ids_of 改为类型守卫：读兄弟字段 closed_ids；只有 closed 是整数且无 closed_ids 才 "
                  "exit=2 并点名「文件+字段」。修后实测 175 条失联（最早 r14），P35 四组控制组全过。",
         criterion="整数 closed 有 closed_ids → 正常；缺 closed_ids → exit=2 点名文件字段",
         repro=f"{PY} scripts/probes/p35_lost_issues_trust.py"),
    dict(id="R57-LOST-RECOVER-31", severity="major", area="任务队列 · 失联回收",
         claim="175 条「失联」里大部分是别名/占位，直接回收会造出幽灵 id；不回收则真欠账永远消失。",
         evidence="analyze_lost_aliases.py 用 atom+residual 判等（初版误并 HR-44-PT==HR-44-TU，"
                  "加 residual 相等后 16→14 组）；recover_lost_issues.py 取最长历史 claim，"
                  "gap≤10 自动回收 31 条写回 backlog_frozen（27→58），gap>10 的 144 条只报告不回收。",
         criterion="回收条目 id 唯一且 claim 非占位串",
         repro=f"{PY} scripts/analyze_lost_aliases.py && {PY} scripts/recover_lost_issues.py"),
    dict(id="R57-P36-TRACE-PROBE", severity="major", area="探针 · 运行追踪接线",
         claim="d/pipeline.py 里的 run_trace 写在 e/ 有 0 处引用 → 「模块存在≠已接线」，"
               "看板能画但真实运行不落盘。",
         evidence="pipeline 接上 _write_run_trace（真实 run 落 9 步 / 57 参数 / callsite 行号精确）；"
                  "P36 要求存在 generator 含 pipeline 且 steps≥9 的 trace，并验证 callsite 指向真实文件；"
                  "双向控制组：把真 trace 移走 → RED，移回 → GREEN。",
         criterion="P36 GREEN 且移走真 trace 后必 RED",
         repro=f"{PY} scripts/probes/p36_run_trace_live.py"),
    dict(id="R57-P37-SWITCH-DECL", severity="major", area="配置 · 开关不声明",
         claim="exposure_throttle.json 里 vol_layer 没有 enabled 字段：既不说开也不说关，"
               "读的人无法判断这一层是否参与计算（实测 vol_exp=0.9771，开启会改 −2.3% 敞口）。",
         evidence="补 enabled=false + disabled_reason（显式关，行为零变化）；P37 要求每层声明 enabled、"
                  "开启的层必须有读取点；P37 首跑即抓出 vol_layer 缺字段。",
         criterion="每层 enabled 显式，enabled=true 的层有 source 读取点",
         repro=f"{PY} scripts/probes/p37_switch_declared.py"),
    dict(id="R57-D1-WAIVER-GUARD1", severity="minor", area="裁定证据 · 未跑的守卫",
         claim="HR-64 的三条反例守卫里，②③由豁免条目字段过滤与精确键实现（有代码），"
               "①「移走豁免文件 → D1 重回 FAIL」本轮没有单独跑。",
         evidence="移走 logs/ratelimit 下的生产豁免文件属高风险动作，本轮不做；D1 的 FAIL 分支在 r35 有实测留痕。"
                  "此处显式登记为未验，不许当成「三条守卫都验过」。",
         criterion="在安全副本上跑守卫①：删豁免 → D1 FAIL，放回 → PASS",
         repro=f"{PY} accept/check.py --groups D"),
]

REEV = {
    "RULING-EVIDENCE-22": "r57c：欠账 5 → 0（补 7 条 runtime + 回滚 2 条）。"
                          "证据：ruling_evidence_audit.py → applied=true 80 条，"
                          "declared 28 / runtime 52，no_evidence+no_cmd+contradicted=0。",
    "FIX-R56-P11-F-DRY-HIST": "r57c：不再按「数据坏了」处理 —— HR-111 已裁定解除 dry 段，"
                              "故 f_dry_run 后段为 False 是裁定结果而非缺陷。"
                              "证据：P11 GREEN branch=released_ok；accept/check.py --groups D 的 D3 PASS 并报 dry 持续 12 日。",
}


def main() -> int:
    write = "--write" in sys.argv
    ip = SD / "issues_57.json"
    doc = json.load(io.open(ip, encoding="utf-8-sig"))
    items = doc["issues"]
    have = {x.get("id") for x in items}

    added = 0
    for it in NEW:
        if it["id"] in have:
            continue
        items.append(dict(it, status="open", round=57,
                          status_note="r57 续跑段当场交付，按 G11 禁本轮自封闭环 → 留 open 待复核"))
        added += 1

    for x in items:
        if x.get("id") in REEV:
            x["evidence"] = REEV[x["id"]]
            x["updated_at"] = NOW

    doc["updated_at"] = NOW
    print("[issues] 原 %d 条 → +%d → %d 条" % (len(items) - added, added, len(items)))

    # ---- recheck：本轮交付的一律 still_open（待复核），不自己盖章 ----
    rp = SD / "recheck_57.json"
    rc = json.load(io.open(rp, encoding="utf-8-sig"))
    r_items = rc.get("items") or []
    r_have = {x.get("id") for x in r_items}
    for it in NEW:
        if it["id"] in r_have:
            continue
        r_items.append({"id": it["id"], "verdict": "still_open",
                        "why": "本轮当场交付并贴了命令+退出码，但按 G11 禁本轮自封闭环 → "
                               "由下一轮复核方判 closed，驱动不自己盖章"})
    rc["items"] = r_items
    rc["generated_at"] = NOW
    print("[recheck] items %d 条" % len(r_items))

    if write:
        ip.write_text(json.dumps(doc, ensure_ascii=False, indent=1), encoding="utf-8")
        dump_recheck(rc, rp)
        print("[OK] 已写盘 issues_57 / recheck_57")
    else:
        print("[dry-run] 加 --write 才落盘")
    return 0


def dump_recheck(rc: dict, p: Path) -> None:
    items = rc.get("items") or []
    closed_ids = [x["id"] for x in items if x.get("verdict") == "closed"]
    open_ids = [x["id"] for x in items if x.get("verdict") != "closed"]
    rc["closed"] = len(closed_ids)
    rc["closed_ids"] = closed_ids
    rc["still_open"] = len(open_ids)
    rc["still_open_ids"] = open_ids
    rc["note"] = ("closed %d 条均对应本轮当场跑过的命令（证据见 issues_57 同名条目）；"
                  "still_open %d 条原样带回。其中 NF56-HR-56（需连续 3 个交易日 9/9）与 "
                  "HR103-HR-103（需 ≥4 档且相邻差 ≤10pp，现为 5 档/20pp）结构上一轮做不到，需老板裁定。"
                  % (len(closed_ids), len(open_ids)))
    p.write_text(json.dumps(rc, ensure_ascii=False, indent=1), encoding="utf-8")


if __name__ == "__main__":
    sys.exit(main())
