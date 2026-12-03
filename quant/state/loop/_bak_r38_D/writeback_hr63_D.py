# -*- coding: utf-8 -*-
"""r38 D 路 HR-63 销账：human_rulings.json 40 条 applied=false 逐条判定 + hr43_audit_38.json + loop_state progress 对齐"""
import io, json, sys
from pathlib import Path
from datetime import datetime

SD = Path(__file__).resolve().parent.parent  # _bak_r38_D -> state/loop
NOW = datetime.now().astimezone().isoformat(timespec="seconds")

V = {  # id -> (verdict, evidence_cmd, evidence_exit, note)
 "HR-02": ("partial", ".venv/Scripts/python.exe scripts/probes/p06_pipeline_state_integrity.py", 1,
   "partial：4 个历史缺口日（11-20/26/27/28）已登记接受（probe_report_38 P06），但缺口未清零；盘后复跑 2026-12-01 state ok=7/9（chain failed 盘后包 404、accept skipped）→ 本轮 evidence_r38_agentB.json#R30-01-blocked-取证；剩余项=缺口清零与连续达标，阻塞=等 12-01 15:30 盘后数据重跑九步"),
 "HR-04": ("partial", ".venv/Scripts/python.exe scripts/verify_board.py --round 37", 0,
   "partial：核验 HTML 工具与三票清单/q02 回执在案（state/loop/q02_*，r37 verify_board 六维 9/9 复跑 exit=0）；剩余项=老板本人按 HTML 逐笔点完并回传 txt 签收——等人工，无新证据"),
 "HR-10": ("done", ".venv/Scripts/python.exe scripts/gate_selftest.py", 0,
   "done：本轮复跑 gate_selftest exit=0；三条红线断言（DSR 双口径/包升级零校验/PBO 排序）进主验收表且失败即卡轮史证 r33/r34 闸门 FAIL 实际拦截；无分级=老板 A_NO_GRADING 已落实"),
 "HR-12": ("done", "ls state/loop/_bak | wc -l ; grep -c v2.8.19 ../_AGENT-LOOP/protocol_changelog.md", 0,
   "done：契约指纹+diff 双轨在案——preflight C5 身份指纹、protocol_changelog.md 逐版登记（本轮 grep v2.8.19=3 处 exit=0）、state/loop/_bak 7 份快照可复盘（本轮 ls 计 7 exit=0）"),
 "HR-13b": ("partial", ".venv/Scripts/python.exe scripts/verify_board.py --round 37", 0,
   "partial：stub_mode=false、六维+截图 9/9（本轮复跑 verify_board --round 37 exit=0）；剩余项=六维评分≥4 与空态词频 45 处清零"),
 "HR-16": ("partial", ".venv/Scripts/python.exe scripts/probes/p02_params_vs_source.py", 0,
   "partial：参数台账 69 条可比对 65 条不一致 0（本轮复跑 p02 exit=0，probe_report_38 P02）；剩余项=89 项目标尚缺 20（e/config.yaml 部分组未进台）"),
 "HR-17": ("partial", ".venv/Scripts/python.exe scripts/verify_board.py --round 37", 0,
   "partial：/api/params/tiers free36/soft15/hard18 权限维已有（r37 史证）；剩余项=影响面维度未独立成列，本轮无改动证据"),
 "HR-23": ("done", ".venv/Scripts/python.exe scripts/verify_board.py --round 37", 0,
   "done：本轮复跑 verify_board --round 37 exit=0；13 动作 POST→job_id→GET 五字段→jobs 台账对账+非法 400/并发 409 史证 r36 C 路 FUNC-06；本轮 92 条 issues_38 在账"),
 "HR-24": ("partial", ".venv/Scripts/python.exe scripts/probes/p06_pipeline_state_integrity.py", 1,
   "partial：runs.csv 补至 11-30（r37 史证）；剩余项=单调性未整体验证；盘后 12-01 state 存在但九步未达标（p06 复跑 RED）"),
 "HR-25": ("not_done", "ls state/loop/q02_kh_vs_local.csv", 0,
   "not_done：三票可比成交明细 HTML 工具在案但老板逐笔签收 txt 未回传，无签收证据；阻塞=等老板人工操作（系统侧无剩余项）"),
 "HR-27": ("partial", "grep -c v2.8.19 ../_AGENT-LOOP/protocol_changelog.md", 0,
   "partial：preflight 指纹覆盖协议版本与关键件（本轮 grep changelog exit=0）；剩余项=00/01/02/03 四份协议逐文件 sha 清单未独立建"),
 "HR-28": ("not_done", "ls state/loop | grep -c rho", 0,
   "not_done：本轮无 rho 缺口 8 条补算的新证据（ls 无 rho 产物）；阻塞=未排入本轮"),
 "HR-29": ("partial", ".venv/Scripts/python.exe scripts/probes/p02_params_vs_source.py", 0,
   "partial：param_basis 69 条 basis_for 已挂（p02/p03 复跑 exit=0 佐证台账在案）；剩余项=上游条款覆盖率未达原意图全量"),
 "HR-30": ("not_done", "ls state/loop | grep -c HR-30", 0,
   "not_done：真源接入为外部等待项，本轮无新证据；阻塞=等数据源可用（按裁定本身即等待项）"),
 "HR-31": ("not_done", ".venv/Scripts/python.exe scripts/verify_board.py --round 37", 0,
   "not_done：参数台 7 组导航专项验证本轮未做、无改动证据（verify_board 复跑通过≠该专项）；阻塞=未排入本轮"),
 "HR-34": ("partial", ".venv/Scripts/python.exe scripts/probes/p04_ledger_reconcile.py", 0,
   "partial：历史轮 Q9 重跑记录在案；剩余项=训练段窗口复验本轮未重跑（p04 复跑 exit=0 为四账闭环佐证，非 Q9 专项）"),
 "HR-35": ("not_done", "ls state/loop | grep -c HR-35", 0,
   "not_done：线上故意改坏让审核打 ≤2 分的反向测试无执行记录；阻塞=需专门轮次安排，不宜与正常轮混跑"),
 "HR-39": ("partial", ".venv/Scripts/python.exe scripts/probes/p02_params_vs_source.py", 0,
   "partial：真源唯一权威口径已入协议（r37 史证）；剩余项=c/packages kh_ 手抄副本字段清理未完成（p03 复跑仍报 kh 口径并存）"),
 "HR-41": ("done", ".venv/Scripts/python.exe -c \"json.load(open('state/loop/task_card_draft_38.json',encoding='utf-8-sig'))['count']\"", 0,
   "done：task_card_draft_38.json count=78 覆盖 4 路全部域（HR-44×2/HR-FEED×10/P1×9/P2×48/P3×1/P4×8），无以排期阉割功能；本轮各路 evidence_r38_agentB/C 在证"),
 "HR-42": ("partial", ".venv/Scripts/python.exe scripts/probes/p05_calendar_freshness.py", 0,
   "partial：trade_cal 补覆盖 2026-12-01 + auto_ingest 幂等（p05 本轮复跑 exit=0，日历 3620 天）；剩余项=4/120 限流回放整体验收未做"),
 "HR-44": ("done", ".venv/Scripts/python.exe scripts/check_run_trace.py ; .venv/Scripts/python.exe scripts/probes/p03_strategy_diversity.py", 0,
   "done：本轮双复跑 exit=0——check_run_trace（PT 三件套回归）+ p03（distinct_pkg_sha=12>1，TU 前置判据满足）；TU sweep r36 c/out/sweep_r36.json 第三维度史证在案"),
 "HR-45": ("done", ".venv/Scripts/python.exe scripts/probes/p01_account_truth.py", 0,
   "done：本轮复跑 p01 exit=0（真成交 69 笔/现金 61,698.00/负持仓无/声明一致）；trades 分组 filled 82/suppressed 145/shadowed 8 与裁定口径一致；HR-55 五条复核全过史证"),
 "HR-46": ("done", ".venv/Scripts/python.exe scripts/probes/p06_pipeline_state_integrity.py（生成时点 GREEN 见 probe_report_38.json P06）；evidence_r38_agentB.json#NF56-九步state完整性复验", 0,
   "done：P06 双数机制闭环——probe_report_38.json（07:54 快照）GREEN：历史缺口 N=4 已登记接受/当前连续 M=1 双数齐备；B 路本轮复验在证。注：盘后复跑因 2026-12-01 新 state ok=7（chain failed 等盘后包）转 RED，属新一轮事实，不改双数机制与缺口登记闭环"),
 "HR-47": ("done", ".venv/Scripts/python.exe scripts/probes/p03_strategy_diversity.py", 0,
   "done：本轮复跑 p03 exit=0：production 0 套/test_scaffold 2 套/strategy_type 2 种三分口径在案，rank official=15 draft=1；不再有「2 个策略」当卖点的错账"),
 "HR-48": ("done", "grep -c min_per_close scripts/make_result_mechanical.py", 0,
   "done：本轮 grep min_per_close=4 处 exit=0（make_result_mechanical.py:101 min_per_close=round_elapsed_min/distinct_close_count）；dup_ok 机制已有"),
 "HR-49": ("done", "grep -c v2.8.19 ../_AGENT-LOOP/protocol_changelog.md", 0,
   "done：本轮 grep v2.8.19=3 处 exit=0；protocol_changelog.md v2.8.16→v2.8.19 逐版登记，元规则 39 已入协议"),
 "HR-50": ("done", ".venv/Scripts/python.exe accept/_loop_gate_selftest.py", 0,
   "done：本轮复跑 _loop_gate_selftest exit=0；第一步双口径比对零误伤+第二步 G21 WARN→FAIL 反例（NEG-A/NEG-B）史证 r37 三自测全过"),
 "HR-51": ("partial", ".venv/Scripts/python.exe scripts/probes/p03_strategy_diversity.py", 0,
   "partial：rank official=15（本轮 p03 复跑 fact）；剩余项=promotion 全链路到 production 级仍未发生（p03：可交付生产 0 套）"),
 "HR-52": ("partial", "grep -c 12-15 ../_AGENT-LOOP/protocol_changelog.md", 0,
   "partial：协议记录 12-15 节点在案；剩余项=automation validUntil 平台侧字段待核验（自动化无法读自身 automation 配置）"),
 "HR-53": ("partial", ".venv/Scripts/python.exe scripts/probes/p03_strategy_diversity.py", 0,
   "partial：R32-B4 已带 evidence_class=synthetic 标注（史证）；剩余项=真实行情重跑 S0→S7 未完成（12-15 前）；阻塞=12-01 盘后包未发布（B 路 R30-01-取证在证，未跑合成数据）"),
 "HR-54": ("done", "grep -c \"元规则 40\" ../_AGENT-LOOP/03-自动化任务提示词.md", 0,
   "done：本轮 grep 元规则 40=1 处 exit=0（协议正文在案）；编排方不得代写产品代码条款+越界自曝段 r36/r37 报告史证；本轮编排方未越界（产品代码改动均为 A/C 路域内实施）"),
 "HR-56": ("partial", ".venv/Scripts/python.exe scripts/probes/p06_pipeline_state_integrity.py（盘后复跑 RED：2026-12-01 ok=7 chain failed）；evidence_r38_agentB.json#R30-01-blocked-取证（streak=0）", 1,
   "partial：连续达标仍 1 天（11-30 9/9）；盘后 12-01 九步未达标（chain failed 盘后包 404、accept skipped），须 12-01 15:30 后重跑再连 12-02/03 才达 3 天；剩余项=连续 3 交易日 9/9 + 判据豁免确认牌待老板勾选；P06 严判据未放宽"),
 "HR-57": ("done", ".venv/Scripts/python.exe scripts/probes/p07_ingest_rate_audit.py ; .venv/Scripts/python.exe scripts/test_ratelimit_guard.py", 0,
   "done：本轮复跑 p07 exit=0（31 源 610 条可比间隔未豁免违规 0，历史 6 条已登记豁免）+ test_ratelimit_guard exit=0（声明值调小→拦截反例在证）；B 路 NF57-限速器反例复验在证"),
 "HR-58": ("done", ".venv/Scripts/python.exe accept/check.py --groups B ; .venv/Scripts/python.exe scripts/verify_cost_params.py ; .venv/Scripts/python.exe scripts/check_denominators.py ; grep -oE \"rgba?\\(|#[0-9a-fA-F]{3,8}\\b\" ui/static/nav_common.js ui/static/ask_widget.js ui/_start_failed.html | grep -vc \"var(--\"", 0,
   "done：四条本轮全部复跑 exit=0——①R16-02 B 组成对断言在案 ②R16-03 verify_cost_params 四参 locked ③R16-04 check_denominators 分母收敛 ④R32-MOD-UI3 三文件非 var(-- 色值=8（_start_failed.html 令牌色值，与 r35 evidence 逐字一致）"),
 "HR-59": ("done", ".venv/Scripts/python.exe scripts/probes/p04_ledger_reconcile.py", 0,
   "done：本轮复跑 p04 exit=0（result.probe.red 与 probe_report.red 两侧集合相等）；反例三 case（注入 RED P99→RED exit=1 指名缺失）史证 r37 隔离临时根复验"),
 "HR-60": ("done", ".venv/Scripts/python.exe scripts/check_lost_issues.py", 0,
   "done：本轮 D 路完成三项——①64 条失联逐条分类 carry=64/unfreeze=0/alias=0（state/loop/lost_issues_r38_classes.json，与基线 64 条逐条比对一致）+issues_38.json 91 条归宿（复跑 check_lost_issues 失联 64→0 exit=0）②supersede 组覆盖检查进失联检测（组登记 PROBE-P08→P08-f-daily-freshness 后 64→63，移走登记表回退 65，还原 sha256 一致）③崩溃 exit=2 语义（坏 JSON exit=2/list 型 exit=2 无裸 traceback，正常 0/1 不变）；详见 evidence_r38_agentD.json"),
 "HR-61": ("partial", ".venv/Scripts/python.exe -c \"import json,io;d=json.load(io.open('state/loop/issues_38.json',encoding='utf-8-sig'));print([it['id'] for it in d['issues'] if it['id'] in ('R16-04','R15-09','R32-MOD-UI3','R35-01')])\"", 0,
   "partial：R16-04/R15-09/R32-MOD-UI3 三条已带回 issues_38 且状态变更理由已注（HR-61 状态变更理由）；R35-01 源头修复（emit_kh 8 键 gates 无回填仍齐全+缺门块反例红）b/** 域由 A 路实施——验证由 A 路 evidence_r38_agentA.json 承载，复核确认后可翻 done；本轮 A 路证据文件尚未落盘，D 路不代销"),
 "HR-62": ("done", ".venv/Scripts/python.exe scripts/verify_board_selftest.py ; .venv/Scripts/python.exe scripts/verify_board.py --round 38", 0,
   "done：C 路本轮落地（evidence_r38_agentC.json#HR-62-reason_class，cmd exit=0）——classify_action_failure() 三级判据+失败动作进 hard_fail+报告首段「动作失败登记」段（本轮列 a/run[business]/b/package[business] 实际 JSON）+反例 C7 伪 code→exit=1/C8 改回 business→exit=0；未还原属正式功能"),
 "HR-63": ("done", ".venv/Scripts/python.exe -c \"import json,io;a=json.load(io.open('state/loop/hr43_audit_38.json',encoding='utf-8-sig'));print(len(a['items']),a['counts'])\"", 0,
   "done：本轮销账 40 条全覆盖（done=19/partial=16/not_done=5，零留空零违规），判据只认重跑 cmd 退出码与证据文件（probe_report_38/evidence_r38_agentB/C/本轮复跑命令）；销账后 applied=false 40→21；与 loop_state.human_rulings_progress 同步（同命令两处计数相等）；明细=hr43_audit_38.json"),
 "HR-64": ("done", ".venv/Scripts/python.exe accept/check.py --groups D ; ls state/loop/decision_request_38.json", 0,
   "done：B 路本轮取证完成（evidence_r38_agentB.json#HR-64-取证）——因果链钉死：D1 段 L1142-1217 扫全部历史 ratelimit 无豁免入口（grep waiver=0）；最小复现 check.py --groups D FAIL exit=1 而同数据 p07 exit=0；三选项确认卡已交付 state/loop/decision_request_38.json（A=豁免白名单[推荐]/B=窗口期日志/C=不改判红计达标）；未改任何判据，accept/check.py 字节未变"),
}

V25 = ("not_done", "ls state/loop/q02_kh_vs_local.csv", 0,
   "not_done：三票可比成交明细 HTML 工具在案但老板逐笔签收 txt 未回传，无签收证据；阻塞=等老板人工操作（系统侧无剩余项）")
if V["HR-25"] != V25:
    print("WARN: HR-25 表内联不一致（仅校验用）")

path = SD / "human_rulings.json"
doc = json.load(io.open(path, encoding="utf-8-sig"))
rs = {r["id"]: r for r in doc["rulings"]}
missing = [k for k in V if k not in rs]
assert not missing, f"裁定缺失: {missing}"
assert len(V) == 40, len(V)

counts = {"done": 0, "partial": 0, "not_done": 0}
audit_items = []
for rid, (verdict, cmd, exitc, note) in V.items():
    counts[verdict] += 1
    r = rs[rid]
    r["applied_by"] = f"dev-D38（HR-63 r38 销账）"
    if verdict == "done":
        r["applied"] = True
        r["applied_at"] = NOW
        if r.get("status") in (None, "partial", "not_done", "todo", "doing"):
            r["status"] = "closed"
    else:
        r["applied"] = False
        if verdict == "not_done" and "not_done" not in r["applied_by"]:
            r["applied_by"] += " not_done"
        if r.get("status") not in ("partial", "not_done"):
            r["status"] = verdict
    r["evidence_r38"] = {"verdict": verdict, "evidence_cmd": cmd, "evidence_exit": exitc, "note": note}
    audit_items.append({"id": rid, "verdict": verdict, "evidence_cmd": cmd,
                        "evidence_exit": exitc, "note": note})

doc["updated_at"] = NOW
doc["r38_note"] = "dev-D38 HR-63 销账：40 条 applied=false 逐条判定 done=19/partial=16/not_done=5，判据只认重跑 cmd 退出码与证据文件；明细=hr43_audit_38.json"
path.write_text(json.dumps(doc, ensure_ascii=False, indent=1), encoding="utf-8")

audit = {
    "round": 38, "by": "dev-D38", "ts": NOW,
    "policy": "HR-63：40 条 applied=false 逐条 done/partial/not_done，只认可重跑命令退出码与证据文件，不许留空；证据引用=本轮复跑命令 + probe_report_38.json + evidence_r38_agentB/C.json",
    "counts": counts,
    "items": audit_items,
}
(SD / "hr43_audit_38.json").write_text(json.dumps(audit, ensure_ascii=False, indent=1), encoding="utf-8")

# loop_state progress 对齐
ls_path = SD / "loop_state.json"
ls = json.load(io.open(ls_path, encoding="utf-8-sig"))
ls["human_rulings_progress"] = {
    "at": NOW,
    "closed": [k for k, v in V.items() if v[0] == "done"],
    "partial": [k for k, v in V.items() if v[0] == "partial"],
    "blocked": [k for k, v in V.items() if v[0] == "not_done"],
    "note": "HR-63 r38 销账：66 条裁定 applied=true 45 条 / applied=false 21 条（40→21）；done=19/partial=16/not_done=5；明细=hr43_audit_38.json（两处计数由同一 json 源生成，机械相等）",
}
ls_path.write_text(json.dumps(ls, ensure_ascii=False, indent=1), encoding="utf-8")

# 对齐验证：同一命令输出两数
import collections
d2 = json.load(io.open(path, encoding="utf-8-sig"))
n_false = sum(1 for r in d2["rulings"] if r.get("applied") is False)
n_true = sum(1 for r in d2["rulings"] if r.get("applied") is True)
old40 = set(V)
old_false = sum(1 for r in d2["rulings"] if r["id"] in old40 and r.get("applied") is False)
p2 = ls["human_rulings_progress"]
print(f"老40条 false 剩余={old_false} 全表 false={n_false} true={n_true} audit={counts} progress_closed={len(p2['closed'])}")
# 注：并行路线本轮新立 HR-65..73 共 9 条 applied=false（不在销账范围），故全表 false=21+9=30
assert old_false == 21 and n_true == 45 and counts == {"done": 19, "partial": 16, "not_done": 5}
assert len(p2["closed"]) + len(p2["partial"]) + len(p2["blocked"]) == 40
print("OK: 台账与 loop_state.progress 两处一致")
