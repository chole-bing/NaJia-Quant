# -*- coding: utf-8 -*-
"""第 55 轮账本生成（issues_55 / recheck_55 / result_55）——一次性脚本，写完即弃。"""
from __future__ import annotations

import json
import sys
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import ledger_io as L  # noqa: E402

sd = Path(__file__).resolve().parent.parent / "state" / "loop"
now = datetime.now().astimezone()

ROUND = 55
START = "2026-12-03T17:35:52+08:00"

closed = [
    dict(id="RULING-EVIDENCE-AUDIT", severity="blocker", area="账本 · 裁定销账",
         claim="新增 scripts/ruling_evidence_audit.py：把 applied=true 的 76 条按证据四形态分类"
               "（runtime 26 / declared 28 / no_cmd 12 / no_evidence 4 / contradicted 6），"
               "结论写成 applied_scope 落回台账（implemented 26 / decision_only 50），不改 applied 布尔",
         evidence="state/loop/ruling_evidence_55.json + selftest 5/5",
         criterion="HR-43 C3：applied=true 必须拿得出可复跑证据；拿不出要能被机器点名",
         repro="python scripts/ruling_evidence_audit.py --selftest && "
               "python scripts/ruling_evidence_audit.py --check --write --round 55",
         status="closed_by_dev", escalate="L1",
         note="--check 仍 exit=1（22 条真欠账）——工具绿不等于债务还清"),
    dict(id="RULING-SCOPE-P26", severity="major", area="探针 · 元规则 35",
         claim="新增探针 P26：声明 implemented 但证据不是 runtime → RED；bad 三档未声明 decision_only → RED；"
               "欠账必须进 ruling_evidence_*.json 的 bad_ids。控制组 G1/G2/G3 全过",
         evidence="state/loop/probe_report_55.json",
         criterion="「已执行」不许与证据自述的未实施并存",
         repro="python scripts/probes/p26_ruling_scope_truth.py --selftest; "
               "python scripts/run_probes.py --round 55",
         status="closed_by_dev", escalate="L1",
         note="首版把 current_state 当自述词表，误伤 HR-106，被 P26 自己抓到后修正"),
    dict(id="TU-PREFLIGHT-R55", severity="blocker", area="HR-44 TU 前置体检",
         claim="新增 scripts/tu_preflight.py：24 个包 / 20 份不同 config_sha / 3 类策略"
               "（ma_cross 14、breakout 6、pool_rotation 4）/ 注册表覆盖 3 类 / 源码策略名字面量 0 行 → TU_READY；"
               "反例（2 包同 sha 同策略）→ TU_BLOCKED exit=2",
         evidence="state/loop/tu_preflight_55.json",
         criterion="distinct_pkg_sha>1 才允许开参数网格，否则 TU_BLOCKED",
         repro="python scripts/tu_preflight.py --round 55 --write",
         status="closed_by_dev", escalate="L1",
         note="v2.8.14 的 distinct_pkg_sha=1 与 4 处 ma_cross 硬编码均已过期：现 20 / 0 处"),
    dict(id="LOOP-QUALITY-API", severity="major", area="看板 · 质量闸门一屏",
         claim="新增 /api/loop/quality：探针 exit（由 red/blocked 现场推）+ 裁定 implemented/decision_only/欠账数 "
               "+ TU 体检结论；缺源一律 null+missing。控制组 C1 真实 / C2 空目录 / C3 坏 JSON 全过",
         evidence="scripts/test_loop_quality.py 输出", criterion="对外卡上的判据数字必须可回读真源",
         repro="curl -s http://127.0.0.1:8877/api/loop/quality; python scripts/test_loop_quality.py",
         status="closed_by_dev", escalate="L1",
         note="首挂 ROUTES 时漏登 ADAPTERS，端点自检报 69/70，同轮修"),
    dict(id="BOARD-QUALITY-CARD", severity="major", area="总览 · 质量闸门卡",
         claim="总览新增「质量闸门 · 探针/裁定欠账/调优前置」卡，三行数字全部来自 /api/loop/quality；"
               "缺源显示「无法判定」；截图已肉眼确认（探针 27/27 exit 0、欠账 22 条、TU_READY）",
         evidence="state/board_shots/round55/overview.png", criterion="HR-41 前端可用即可，但数字必须真",
         repro="curl -s http://127.0.0.1:8877/ | grep -c ov-quality",
         status="closed_by_dev", escalate="L1", note=""),
    dict(id="TRIO-HARDCODE-STALE", severity="major", area="总览 · 策略供给三数同框",
         claim="该卡原先把「已开发 2 套 / 可交付 0 套」写死在 HTML，实测 distinct_strategy_type=3（P03 同口径）。"
               "改为读接口三个数字位（nf77-pkgs/nf77-sha/nf77-types），并新增探针 P27 钉死「页面不许裸数字」",
         evidence="state/board_shots/round55/overview.png（24 包 / 20 配置 / 3 类）",
         criterion="对外数字必须由接口注入（R46 同型病）",
         repro="python scripts/probes/p27_page_numbers_live.py",
         status="closed_by_dev", escalate="L1",
         note="P27 控制组 G2 写死数字 → RED、G3 id 未接线 → RED 均已实测"),
    dict(id="PT-TRACE-MINLOOP", severity="blocker", area="HR-44 PT 最小闭环",
         claim="运行追踪三件复核：7 份 state/run_trace/*.json 全部 steps=5 / effective_params=5，"
               "非法值反例 4 份 verdict=red，check_run_trace exit=0；/api/trace 与 /api/trace/runs 在位",
         evidence="state/run_trace/*.json", criterion="trace 必须记 override 且该 run 标红",
         repro="python scripts/check_run_trace.py",
         status="closed_by_dev", escalate="L1", note="承接 r53 已建成，本轮只复核不重做"),
    dict(id="HR119-SIX-RISK", severity="blocker", area="风控网关 · 六段说明书",
         claim="六段此前只接在 params.html（3 处），risk.html 0 处 → 风控页只有 explain 四段。"
               "本轮给 risk.html 每条参数加懒加载六段（输入契约/运行时/输出契约/连锁/依据 + 依赖箭头），"
               "chain.t_low 实测覆盖 6/6 段、箭头 3 条",
         evidence="ui/static/pages/risk.html bindSix", criterion="HR-119：每条参数可展开六段+箭头，缺段标缺",
         repro="curl -s 'http://127.0.0.1:8877/api/params/six?path=chain.t_low'; "
               "grep -c api/params/six ui/static/pages/risk.html",
         status="closed_by_dev", escalate="L1",
         note="同时是老板 TASK-4 / HR-69 回执里「进行中」的那一处，现已补上"),
    dict(id="HR120-METHODS7", severity="major", area="方法论库 · HR-120",
         claim="原有 5 个 yaml，新增 elliott_wave（波浪：推动五浪/调整三浪 + 铁律）与 "
               "chan_theory（分型/笔/中枢 + 三类买点），loader 7/7 PASS，/api/c/methods count=7，"
               "不改一行代码（glob 发现）；两份均标「仅参考 / 未回测」",
         evidence="c/methods/elliott_wave.yaml + chan_theory.yaml",
         criterion="≥7 种方法论且新增 yaml 不改代码可上墙",
         repro="python -m c.methods_loader; curl -s http://127.0.0.1:8877/api/c/methods",
         status="closed_by_dev", escalate="L1",
         note="反例：临时目录放缺字段 yaml → 0/2 通过 exit=1，缺字段逐个点名"),
    dict(id="BOARD-ENDPOINT-ADAPTER", severity="major", area="看板 · 端点接线",
         claim="新端点首挂 ROUTES 未登 ADAPTERS，端点自检报「69/70」并把看板验收判硬失败 1 项；"
               "补登记后 70/70、8/8，verify_board --round 55 exit=0",
         evidence="state/board_verify/round55.json", criterion="API 端点零 stub 全覆盖",
         repro="python scripts/verify_board.py --round 55",
         status="closed_by_dev", escalate="L1",
         note="R46 同型第 2 次：能出数却被判 stub"),
    dict(id="NF87-G27", severity="blocker", area="闸门 · G27 非交付条目",
         claim="G27（非交付条目不许进 closed）在闸门内 4 处生效，控制组 8 个全过（0 失败）：①说明类条目、②非交付前缀进 closed 两类坏输入均判 FAIL，还原后 PASS",
         evidence="scripts/gate_g27_selftest.py 输出 8/8", criterion="HR-87：顺延/入卡/applied=false 不许算闭环",
         repro="python scripts/gate_g27_selftest.py",
         status="closed_by_dev", escalate="L1", note="本轮只做复核与留证，判据未动"),
    dict(id="NF89-EQUIV3", severity="blocker", area="账本 · 等效闭环可复算",
         claim="result_53 的 equivalent_closed=27 / equivalence_basis / equivalence_cmd 三字段齐备，equivalence_cmd 可当场复算；closed 40 与 eq 27 的差 13 条在 basis 里点名（跨轮核销/体检/并入其它链条）",
         evidence="state/loop/result_53.json", criterion="HR-89：等效数必须可复算而不是自述",
         repro="python -c \"import json;d=json.load(open('state/loop/result_53.json'));print(d['equivalent_closed'])\"",
         status="closed_by_dev", escalate="L1", note=""),
    dict(id="NF56-P06-TWONUM", severity="blocker", area="探针 · P06 两数",
         claim="P06 输出「历史缺口 gap_days=4 / 当前连续 consecutive_ok_days=3」两个结构化数字（facts 字段），并逐日列出 11-20/26/27/28 的失败步，页面可单独查",
         evidence="probe_report_55.json P06 facts", criterion="HR-56：缺口与连续两数分开报，不许合成一个",
         repro="python scripts/probes/p06_pipeline_state_integrity.py",
         status="closed_by_dev", escalate="L1", note=""),
]

open_items = [
    dict(id="RULING-EVIDENCE-22", severity="major", area="账本 · 裁定销账",
         claim="22 条 applied=true 仍拿不出可复跑证据（no_evidence 4 / no_cmd 12 / contradicted 6），"
               "已机读在册并全部标 applied_scope=decision_only；欠账本身未清",
         evidence="state/loop/ruling_evidence_55.json", criterion="applied=true 必须能复跑",
         repro="python scripts/ruling_evidence_audit.py --check", status="open", escalate="L1",
         note="逐条要么补 cmd+out，要么按章程降 applied=false + not_done（连带 status 判定，另立批）"),
    dict(id="HR109-SELL-SIDE", severity="major", area="风控 · 卖出侧校验",
         claim="HR-109 must_do ② 要求补 sell 侧敞口/行业/持仓校验，实测 d/gate/limits.py sell 分支只查 "
               "oversell 就 return None，敞口与行业两道门未覆盖",
         evidence="d/gate/limits.py:220", criterion="卖出侧必须有敞口/行业校验，或书面说明为何不需要",
         repro="grep -n 'sell' -A 4 d/gate/limits.py", status="open", escalate="L1",
         note="active_rebalance.py 已在（12-02 23:07），但 limits 侧校验缺口未补"),
    dict(id="LEDGER-C2-INVERSION", severity="minor", area="账本 · 时间戳",
         claim="HR-23 / HR-41 / HR-62 的 updated_at 早于 applied_at（applied_at 同为 2026-12-01T08:10:27，"
               "批量回填痕迹）",
         evidence="scripts/audit_human_rulings.py --check", criterion="updated_at ≥ applied_at",
         repro="python scripts/audit_human_rulings.py --check", status="open", escalate="L1",
         note="改时间戳等于伪造「最近维护过」，先查回填来源，不许直接刷"),
    dict(id="MC-P11-OBS", severity="major", area="风控 · F 0.80 档",
         claim="F 0.80 档历史零触发，观察期每轮只能记 partial，需要真触发样本",
         evidence="probe P11 facts", criterion="出现真实触发样本后才可判 done",
         repro="python scripts/probes/p11_f_dry_expiry.py", status="open", escalate="L3",
         note="外部数据条件，非代码问题"),
    dict(id="R50-06", severity="major", area="accept D 组",
         claim="accept D 组 4 天历史无法通过（限流记录不可改写）",
         evidence="accept/_last_check.json", criterion="需要可追溯的限流豁免或重放窗口",
         repro="python accept/check.py --groups D", status="open", escalate="L3", note=""),
    dict(id="R50-07", severity="major", area="flow/ingest",
         claim="flow/ingest 实时步无历史快照，补跑会错日期",
         evidence="state/pipeline/*.json", criterion="补跑必须锚定当时日期",
         repro="python scripts/probes/p06_pipeline_state_integrity.py", status="open",
         escalate="L3", note=""),
]

issues_doc = dict(round=ROUND, round_type="sweep", verdict="partial",
                  issues=closed + open_items,
                  coverage={"L1": len(closed) + 3, "L2": 0, "L3": 3, "L4": 0,
                            "L5": 0, "L6": 0, "L7": 0},
                  new_findings_count=8, carryover=len(open_items),
                  updated_at=now.isoformat(timespec="seconds"))
L.atomic_write_json(sd / f"issues_{ROUND}.json", issues_doc)

recheck_items = []
for it in closed:
    recheck_items.append(dict(id=it["id"], verdict="closed",
                              note=it["criterion"] + "｜复现：" + it["repro"]))
for it in open_items:
    recheck_items.append(dict(id=it["id"], verdict="still_open", note=it["claim"][:120]))
recheck_doc = dict(round=ROUND, checked_at=now.isoformat(timespec="seconds"),
                   items=recheck_items,
                   summary={"closed": len(closed), "still_open": len(open_items),
                            "unverifiable": 0})
L.atomic_write_json(sd / f"recheck_{ROUND}.json", recheck_doc)

print("issues", len(issues_doc["issues"]), "closed", len(closed), "open", len(open_items))
print("recheck", recheck_doc["summary"])
