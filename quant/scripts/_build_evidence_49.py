# -*- coding: utf-8 -*-
"""一次性：生成 r49 的 evidence_49.json（每条都真跑命令，取真实退出码）。"""
from __future__ import annotations

import datetime
import json
import subprocess

Q = r"E:\Deepseek Harness Project\纳佳量化工作台\quant"
PY = r".venv\Scripts\python.exe"


def sh(cmd: str):
    r = subprocess.run(cmd, shell=True, cwd=Q, capture_output=True, text=True,
                       encoding="utf-8", errors="replace")
    out = (r.stdout or "").strip() or (r.stderr or "").strip()
    return {"cmd": cmd, "exit": r.returncode, "out": out[-1400:]}


now = datetime.datetime.now().astimezone().isoformat(timespec="seconds")

ITEMS = {}

ITEMS["BOARD-TRACE-COVERAGE"] = {
    "what": "/trace（运行追踪）纳入看板验收：verify_board PAGES 9→10，并新增「截图清单必须覆盖服务端页面」的第四方对账",
    "why": "server.py / client.js / nav_common.js 三份清单自 2026-11-30 就有 /trace，三方对账全绿；但截图清单只有 9 页，这页从未被截图、从未进六维评分",
    "positive": sh(PY + r" scripts\verify_board.py --round 49"),
    "coverage": sh(PY + r" -c \"import json;d=json.load(open('state/board_verify/round49.json',encoding='utf-8-sig'));p=d['stats']['plugin_pages'];print(p.get('shot_coverage'),p.get('shot_missing'),d['stats']['pages_ok'],d['stats']['pages_total'],len(d['hard_fail']))\""),
    "counterexample": sh(PY + r" scripts\selftest_shot_coverage.py"),
    "artifact": ["quant/scripts/verify_board.py", "quant/scripts/selftest_shot_coverage.py",
                 "quant/state/board_shots/round49/trace.png", "quant/state/board_verify/round49.json"],
}

ITEMS["TRACE-FOCUS-TRISTATE"] = {
    "what": "参数反查把「运行时默认值」与「当前 yaml 默认值」拆成两个时点，两者不同时显示红警示；修复前把两个数合成一个还判「一致」",
    "why": "实测 PT-R45-002：运行记录 default=5000，当前 params.yaml=100000，页面显示「yaml 默认值 100000 · 与默认值一致」——相差 20 倍却说一致",
    "positive": sh(PY + r" scripts\selftest_trace_focus.py"),
    "one_liner": sh(PY + r" -c \"import sys;sys.path.insert(0,'ui');from api import trace_api as t;f=t.get_trace({'run_id':'PT-R45-002-bad-default-total-asset','p':'total_asset'})['focused'];print(f['run_time_default'],f['yaml_default_now'],f['yaml_changed_since_run'],bool(f['note']))\""),
    "screenshot": "quant/state/board_shots/round49/trace_focus.png",
    "artifact": ["quant/ui/api/trace_api.py", "quant/ui/static/pages/trace.html",
                 "quant/scripts/selftest_trace_focus.py"],
}

ITEMS["TRACE-DEEPLINK"] = {
    "what": "运行追踪页恢复深链接：URL 的 run_id 与 p 不再被丢弃（原写死 load(runSel.value, '')，永远只加载第一条）",
    "why": "这页的用途就是「把链接发给别人看某次运行的某个参数」，丢 URL 等于发出去的链接都指向错的东西",
    "positive": "见 TRACE-FOCUS-TRISTATE 截图：URL 带 run_id 与 p 时输入框已回填、反查卡片已展开",
    "counterexample": "URL 给不在记录中的 run_id 时回落最新一条，并在 selNote 明示",
    "artifact": ["quant/ui/static/pages/trace.html"],
}

ITEMS["R41-WRITEOFF"] = {
    "what": "r41 的 10 条非交付条目移出 closed → milestone；closed 25→15，closed_count 与去重后相等",
    "why": "HR-87：把一句「顺延 8+7」交代当成一件活计入闭环，账面虚增",
    "positive": sh(PY + r" -c \"import json,importlib.util;s=importlib.util.spec_from_file_location('g','accept/_loop_gate.py');m=importlib.util.module_from_spec(s);s.loader.exec_module(m);d=json.load(open('state/loop/result_41.json',encoding='utf-8-sig'));w=json.load(open('state/loop/gate_whitelist.json',encoding='utf-8-sig'));print(m.g27_judge(d['closed'],None,[],d.get('closed_count'),whitelist=w));print('closed',len(d['closed']),d['closed_count'])\""),
    "fixture": "quant/state/loop/fixtures/r41_closed_original.json（修复前原样，供永久回归）",
}

ITEMS["G27-TRUNC-FIX"] = {
    "what": "G27 的 FAIL 明细原用 [:8]/[:6] 静默截断，实测 9 条只列 8 条（第 9 条 MC-HR64-PENDING 被切）；改为显式「共 N 条，此处只列前 8」",
    "why": "少报比不报更坏——它让人以为「已经看全了」，于是按 8 条去修，第 9 条永远留着",
    "positive": sh(PY + r" scripts\gate_g27_selftest.py"),
    "counterexample": "脚本 C8 断言明细必须含「共 9 条」，不含即判该控制组失败",
    "artifact": ["quant/accept/_loop_gate.py", "quant/scripts/gate_g27_selftest.py"],
}

ITEMS["STILL-OPEN-RECOMPUTE"] = {
    "what": "r42/r43 的 still_open_count 改为从 issues 台账复算并写 still_open_basis；r42 79→73（93−20），r43 73（95−22）",
    "why": "HR-89 ④ 要求 73 且写明算法；原值 79 无算法说明，无从复核",
    "positive": sh(PY + r" scripts\backfill_still_open_42_43.py --check"),
    "counterexample": sh(PY + r" scripts\backfill_still_open_42_43.py --selftest"),
    "artifact": ["quant/scripts/backfill_still_open_42_43.py", "quant/state/loop/result_42.json",
                 "quant/state/loop/result_43.json"],
}

ITEMS["AUDIT-MIRROR-OUT"] = {
    "what": "NF69-74-HR43-AUDIT 移出 result_42.closed 并记 milestone；消除「已扣除」与「仍在账上」并存的矛盾，等效交付仍 10",
    "why": "HR-89 ③ 要求 closed 不含该条；原状态既在 closed 里又被列进 cross_round_duplicates_removed",
    "positive": sh(PY + r" scripts\backfill_equiv_42_43.py --check"),
    "artifact": ["quant/state/loop/result_42.json"],
}

ITEMS["HR77-EVIDENCE"] = {
    "what": "HR-77 补 evidence 三键（cmd / produced_files / rotation_defect）；hrfed_rotation 的 HR-77 40→41",
    "why": "HR-89 ⑤；40 的成因是 r41 的卡由审核方手写落盘，绕过 build_task_card.py --write",
    "positive": sh(PY + r" -c \"import json;d=json.load(open('state/loop/human_rulings.json',encoding='utf-8-sig'));r={x['id']:x for x in d['rulings']}['HR-77'];print(sorted(r['evidence']));o=json.load(open('state/loop/hrfed_rotation.json',encoding='utf-8-sig'));print('HR-77 =',o['last_carded_round']['HR-77'])\""),
    "grep_count": sh("grep -c HR-77 state/loop/hrfed_rotation.json"),
}

ITEMS["P06-WINDOW"] = {
    "what": "P06 增 consecutive_window：把「当前连续 3 天」摊成逐日 9 步明细（日期 + 每步名与 status），fact 尾部追加窗口摘要",
    "why": "HR-56 要「日期 + 每日 9 步明细」；原来只给聚合数 3，读者无法核对是哪三天、每天是否真 9 步",
    "positive": sh(PY + r" scripts\probes\p06_pipeline_state_integrity.py"),
    "judgement_unchanged": "只加输出字段，未改 P06 判据（改判据须老板勾选 + 升协议版本，元规则 39）",
    "artifact": ["quant/scripts/probes/p06_pipeline_state_integrity.py"],
}

ITEMS["TU-SELFTEST-DYN"] = {
    "what": "TU 自检去掉写死的 task_card_47（数字 12），改为自动发现最新一轮；计数改用动态 TOTAL",
    "why": "写死轮次后每过一轮这条永久变红，而「永久红」与「永久绿」一样没信息量",
    "positive": sh(PY + r" scripts\selftest_task_card_tu.py"),
    "artifact": ["quant/scripts/selftest_task_card_tu.py"],
}

ITEMS["STUB-COPY-ALIGN"] = {
    "what": "ui/api/stubs.py 的 f_dry_run 兜底副本 True→False 对齐真源；新增 check_stub_copy_drift.py（3 控制组）机检副本漂移；参数台 mismatch 1→0",
    "why": "v2.8.29 已解除 dry，兜底副本还写 True 且标注「dry 模式（前 3 个月）」；真源读不到时页面会说「还在干跑」",
    "positive": sh(PY + r" scripts\check_stub_copy_drift.py"),
    "counterexample": sh(PY + r" scripts\check_stub_copy_drift.py --selftest"),
    "param_gate": sh(PY + r" scripts\check_param_ui_coverage.py"),
    "artifact": ["quant/ui/api/stubs.py", "quant/scripts/check_stub_copy_drift.py",
                 "quant/scripts/check_param_ui_coverage.py"],
}

ITEMS["PARAM-GAP-DOC"] = {
    "what": "参数缺口清册落盘 state/loop/param_gap_49.md：69 条参数里 48 条无页面入口，机械分类 31 结构性 / 12 建议补入口 / 5 只读",
    "why": "PARAMS-PAGE-GAP 一直是口头数，且分类理由不可复核；改成逐条可核对的文件供老板决定开放哪些",
    "positive": sh(PY + r" scripts\check_param_ui_coverage.py --gap-doc state\loop\param_gap_49.md"),
    "artifact": ["quant/state/loop/param_gap_49.md"],
}

ITEMS["P17-SELFTEST"] = {
    "what": "为 r49 审核新建的 P17 探针补 4 个反例控制组（缺配置→BLOCKED / channel 非法→RED / d/gate 出现 import requests→RED / 无 limits 快照→RED）",
    "why": "探针没有反例只能证明「现在报绿」，证明不了「会不会报红」；恒绿与恒红一样不携带信息",
    "positive": sh(PY + r" scripts\probes\_selftest_p17.py"),
    "artifact": ["quant/scripts/probes/_selftest_p17.py"],
}

F_OBS = sh(PY + r" scripts\build_f_obs_ledger.py --write")

header = {
    "round": 49,
    "closed": ["BOARD-TRACE-COVERAGE", "TRACE-FOCUS-TRISTATE", "TRACE-DEEPLINK",
               "R41-WRITEOFF", "G27-TRUNC-FIX", "STILL-OPEN-RECOMPUTE", "AUDIT-MIRROR-OUT",
               "HR77-EVIDENCE", "P06-WINDOW", "TU-SELFTEST-DYN", "STUB-COPY-ALIGN",
               "PARAM-GAP-DOC", "P17-SELFTEST"],
    "partial_progress": [{
        "id": "F-OBS-DAY",
        "what": "F 折减观察台账 1→2 天（12-02 追加），status 仍 observing（2/10）",
        "why_not_closed": "观察期类任务只能记 partial_progress，不许当闭环",
        "cmd": "python scripts/build_f_obs_ledger.py --write",
        "out_tail": F_OBS["out"][-200:],
    }],
    "env_correction": {
        "at": "2026-12-03",
        "what": "派单信封写 kh 数据根/kh.exe 均 False，实测均 True",
        "evidence": "E:/Quant/khQuant/data 与 E:/Quant/khQuant/kh.exe 均 exists → True True；data 下见 SH/SZ/BJ",
        "cause": "派单侧只探了 E:/kh、D:/kh、C:/kh 三个猜测路径，真实路径是 E:/Quant/khQuant",
        "by": "driver（自曝）",
    },
    "self_errors": [
        "误把 .log 当 .json 解析，一度以为作业记录损坏（实为我的 glob 写错）",
        "误用字段名 focus 去查 focused，一度以为参数反查未实现",
        "kh 路径只探三个猜测目录就下结论 False",
        "用 cmd | tail 读 $? 取到的是 tail 的退出码，一度误判 TU 自检假绿",
    ],
}

doc = {
    "_doc": "r49 交付证据包。每条含 what / why / positive(真跑+退出码) / counterexample(反例) / artifact。",
    "header": header,
    "items": ITEMS,
    "generated_at": now,
}
p = Q + r"\state\loop\evidence_49.json"
open(p, "w", encoding="utf-8").write(json.dumps(doc, ensure_ascii=False, indent=1))
print("written", p, "items =", len(ITEMS))
for k, v in ITEMS.items():
    pos = v.get("positive")
    ex = pos["exit"] if isinstance(pos, dict) else "n/a"
    print("  %-24s exit=%s" % (k, ex))
