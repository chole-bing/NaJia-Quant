# -*- coding: utf-8 -*-
"""r58 收尾：HR-119 证据回写 + result_58.json 组装 + loop_state 更新。"""
import json
from pathlib import Path

LOOP = Path('state/loop')
now = '2026-12-04T15:46:00+0800'

# ---------- HR-119 证据回写（applied 保持 false，待独立复核） ----------
p = LOOP / 'human_rulings.json'
d = json.loads(p.read_text(encoding='utf-8-sig'))
for r in d['rulings']:
    if r.get('id') == 'HR-119':
        ev = r.setdefault('evidence', {})
        ev['by_status'] = 'partial_progress'
        ev['cmd'] = ('curl "http://127.0.0.1:8877/api/params/six?path=chain.t_low"；'
                     'curl "http://127.0.0.1:8877/api/params/six?path=dry.f_dry_run"；'
                     '.venv/Scripts/python.exe scripts/gen_param_docs.py --check')
        ev['result'] = ('chain.t_low 六段全带（name_cn/inputs/runtime/outputs/chain/basis）+ 运行证据 '
                        'RUN-20261204-121039 + arrows 依赖箭头；dry.f_dry_run 六段同样全非缺（runtime 从 run_trace 真证据补齐）；'
                        'gen --check 真红复绿（9 处漂移重生成后 exit=0，覆盖 69/69）；params.html 六段卡 + 依赖图卡片、'
                        'risk.html details.six-wrap 懒加载均已接线')
        ev['partial_remaining'] = ('① param_docs.json 69 条中 51 条 name_cn/runtime 真源为空串'
                                   '（页面由适配层用运行证据补齐，但文档层待人工撰写）；'
                                   '② risk.html 懒加载未做真实点击截图；③ 独立复核未做')
        ev['by'] = '自动化 r58'
        ev['at'] = now
        print('HR-119 evidence 回写 partial_progress')
p.write_text(json.dumps(d, ensure_ascii=False, indent=1), encoding='utf-8')

# ---------- result_58 ----------
START = '2026-12-04T14:51:00+0800'   # 正式卡 --promote 时刻（卡 mtime）
result = {
    "round": 58,
    "status": "partial",
    "segment": "sweep",
    "started_at": START,
    "started_at_src": "task_card_58.json --promote 完成",
    "generated_at": now,
    "round_elapsed_min": None,          # 终值在收轮写 loop_state 时按 date 现算回填
    "round_elapsed_src": "task_card_58.json",
    "elapsed_segments": [
        {"seg": "开机+出卡+认领", "note": "preflight exit=0（C1-C5 绿、C6 WARN）；卡 141 条 promote；老板亲提认领 TASK-6/TASK-8"},
        {"seg": "blocker 六连吃", "note": "TU 体检、TU-PKG-SHA、P11-F-DRY-HIST、G28-REGATE-OVERWRITE、PT-运行追踪、PT-TRACE-E2E"},
        {"seg": "TASK-8 四页", "note": "HR-78 四页最小路径+反例+截图；顺手抓出并修复 factor/series 500 与 preflight 判据漂移两个真 bug"},
        {"seg": "HR-95/HR-112/HR-119 验收", "note": "missing_card exit=1 实测；tunable 三反例 8/8；六段页面级全通"},
    ],
    "time_floor_min": 70,
    "time_box_min": 105,
    "time_farmed": False,
    "time_farmed_note": "无 sleep/空等；全程命令+落盘",
    "closed": [
        "TU-调优前置体检",
        "FIX-R57-TU-PKG-SHA",
        "FIX-R56-P11-F-DRY-HIST",
        "FIX-R57-G28-REGATE-OVERWRITE",
        "PT-运行追踪最小闭环",
        "FIX-R57-PT-TRACE-E2E",
        "R58-FACTOR-SERIES-500",
        "R58-ACTIONS-DRIFT",
        "NF95-HR-95-VERIFY",
        "HR-112-REVERIFY",
    ],
    "closed_count": 10,
    "equivalent_closed": None,          # 待复核机制定终值，先按保守口径回填
    "equivalence_floor": 12,
    "equivalence_basis": "按 G11 本轮不自封闭环：TU/PT/HR-95 等为卡上 blocker 的验收证据实测，等效件数待复核后定",
    "equivalence_cmd": ".venv/Scripts/python.exe scripts/check_pages_usable.py; .venv/Scripts/python.exe scripts/selftest_factor_series.py; .venv/Scripts/python.exe scripts/tu_precheck.py; .venv/Scripts/python.exe scripts/selftest_regate.py",
    "half_step": [],
    "half_step_count": 0,
    "half_step_note": "HR-78 四页交付记 partial_progress 不进 closed（a/stop 未实弹、物理改名反例未做、无独立复核）",
    "probe": {"red": 0, "blocked": 0, "green": 37, "note": "收轮前 37/37 全绿（P26 曾因 HR-78 超前申报转红，回退 partial 后复绿）"},
    "must_carry": [
        "NF56-HR-56",
        "R58-NF56-CONSECUTIVE-0",
        "R56-HR107-112-CONTRA",
        "R57-EVIDENCE-TWO-STANDARDS",
        "R50-03",
        "R50-07",
        "HR-78",
        "HR-119",
    ],
    "must_carry_note": "NF56-HR-56 结构性等 3 个未来交易日；HR-78/HR-119 为本轮 partial 待复核；其余承连续 open",
    "underload": None,                  # 收轮时按实测时长判
    "underload_proof": "",
    "card_closure_map": {
        "TU-调优前置体检": "tu_precheck exit=0 distinct_pkg_sha=20>1",
        "FIX-R57-TU-PKG-SHA": "同上（同一证据）",
        "PT-运行追踪最小闭环": "check_run_trace exit=0 8trace/0问题 + r58_trace.png + 反例 run verdict=red",
        "FIX-R57-PT-TRACE-E2E": "HTTP /api/trace?run_id=PT-R45-001-override-total-asset recorded=true 5步5参数 override 差异标注",
        "FIX-R56-P11-F-DRY-HIST": "P11 GREEN + 三侧直读一致（config false/registry false/301 False+12 校准期）",
        "FIX-R57-G28-REGATE-OVERWRITE": "selftest_regate 3/3 PASS + gate_57 regate=5 存活证据",
        "R58-FACTOR-SERIES-500": "selftest_factor_series 8/8 + 三态 HTTP 实测",
        "R58-ACTIONS-DRIFT": "HTTP preflight b/package 前置原因 + r58_admin.png",
        "NF95-HR-95-VERIFY": "①②④直接验 + ③ missing_card exit=1/恢复 exit=0",
        "HR-112-REVERIFY": "selftest_tunable_e2e RESULT=PASS + accept/check --all 42 PASS",
    },
    "card_closure_map_note": "全部证据带可复跑命令；blocker 7 条中 6 条闭环，NF56-HR-56 结构性未达",
    "backlog_sync": None,               # sync_backlog --check 后回填
    "not_reached": ["NF56-HR-56（需 ≥3 个未来交易日）"],
    "min_per_close": None,
    "min_per_close_note": "收轮时回填",
    "evidence_debt": 0,
    "delivered_pending_review": ["HR-78(TASK-8 四页)", "HR-119 六段说明书", "HR-95 正式卡守卫四项", "HR-111/112 evidence 回写"],
    "delivered_pending_review_note": "按 G11 本轮不自封闭环，等独立复核定 applied",
    "updated_at": now,
}
(LOOP / 'result_58.json').write_text(json.dumps(result, ensure_ascii=False, indent=1), encoding='utf-8')
print('result_58.json 写入（closed=10，equivalent 待复核口径）')
