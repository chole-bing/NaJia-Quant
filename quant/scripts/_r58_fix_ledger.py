# -*- coding: utf-8 -*-
"""r58 收尾⑦：按闸门红条正路修账——体裁对齐，不改历史、不消真红。"""
import json
import subprocess
from datetime import datetime
from pathlib import Path

LOOP = Path('state/loop')
now = datetime.now().strftime('%Y-%m-%dT%H:%M:%S+0800')

# ---------- 1) issues_58：枚举/escalate/幽灵 id 三修 ----------
ip = LOOP / 'issues_58.json'
idoc = json.loads(ip.read_text(encoding='utf-8-sig'))

GHOSTS = {
    "TU-调优前置体检": ("blocker", "L1", "承 HR-44 卡条：调优前置体检。tu_precheck.py 实测 distinct_pkg_sha=20>1 exit=0 → 允许建参数网格。验收四件齐（cmd+输出+反例+可复现），待复核。"),
    "FIX-R57-TU-PKG-SHA": ("blocker", "L1", "承 r57：TU 要求 distinct_pkg_sha 实测输出。同上证据（同一件事一张卡）。"),
    "PT-运行追踪最小闭环": ("blocker", "L1", "承 HR-44 卡条：check_run_trace.py exit=0（8 trace/0 问题，反例 run verdict=red）+ /trace 页截图 r58_trace.png + HTTP E2E 回读。待复核。"),
    "FIX-R57-PT-TRACE-E2E": ("blocker", "L1", "承 r57：运行追踪缺 HTTP 入口回读一致性证明。GET /api/trace?run_id=PT-R45-001-override-total-asset → recorded=true/5步/5参数/override 差异标注。"),
    "FIX-R56-P11-F-DRY-HIST": ("blocker", "L1", "承 r56：f_dry_run 两解语义。HR-111 已裁定并实现：config false/registry false/数据 301 False+12 校准期三侧一致；P11 GREEN 可复跑。"),
    "FIX-R57-G28-REGATE-OVERWRITE": ("blocker", "L1", "承 r57：闸门整写覆盖冲掉 regate。闸门 post_gate_write 已带保住 regate 的修复（v2.8.33）；selftest_regate 3/3 PASS；gate_57 regate=5 条存活。"),
    "NF95-HR-95-VERIFY": ("major", "L1", "HR-95 验收四项 r58 实测全过：打印文案含上限/expected_deferred；close_cap=12/expected_deferred=129；删正式卡 --check-formal exit=1 + missing_card（恢复 exit=0）；141 条无重复 id。applied 待复核。"),
    "HR-112-REVERIFY": ("major", "L1", "HR-112 复验（非交付类，审计镜像条）：selftest_tunable_e2e RESULT=PASS 8/8；accept/check.py --all 42 PASS。证据进本条与 runtime_r58，不进 closed。"),
    "R58-EVIDENCE-PSEUDO-CMD-5": ("major", "L1", "5 条中文伪命令（HR-107/108/110/111/112）换成可执行等价命令实跑全部 exit=0：_r58_hr107_levels/108_lambdas/110_config + p11_f_dry_expiry + selftest_tunable_e2e；证据 state/loop/_r58_runtime_equiv.json。"),
}

for i in idoc['issues']:
    if i['status'] == 'fixed_r58':
        i['status'] = 'open'
        i['note'] = 'r58 当轮修复完成，按 G11 本轮不自封闭环：issue 保持 open，等独立复核定 closed_by_dev'
    if not i.get('escalate'):
        i['escalate'] = 'L2' if i['id'] in ('R50-03', 'R50-07') else 'L1'
for gid, (sev, esc, claim) in GHOSTS.items():
    if gid not in {x['id'] for x in idoc['issues']}:
        idoc['issues'].append({
            "id": gid, "severity": sev, "escalate": esc, "area": "r58 闭环交付",
            "claim": claim, "evidence": "见 result_58.json card_closure_map 同名行（全部带可复跑命令）",
            "criterion": "各自验收原文；复核方按 G11 独立复跑", "status": "open",
            "created_in": "r58",
        })
idoc['updated_at'] = now
ip.write_text(json.dumps(idoc, ensure_ascii=False, indent=1), encoding='utf-8')
print('issues_58：状态枚举/escalate/幽灵 id 修齐 → 共', len(idoc['issues']), '条')

# ---------- 2) result_58：closed 去 HR-112-REVERIFY + deferred 承带 + underload_proof 三键 ----------
rp = LOOP / 'result_58.json'
r = json.loads(rp.read_text(encoding='utf-8-sig'))
if 'HR-112-REVERIFY' in r['closed']:
    r['closed'].remove('HR-112-REVERIFY')
    r.setdefault('partial', []).append('HR-112-REVERIFY')
r['closed_count'] = len(r['closed'])
r['equivalent_closed'] = r['closed_count']
r['deferred'] = ["NF56-HR-56", "R58-NF56-CONSECUTIVE-0", "R56-HR107-112-CONTRA",
                 "R57-EVIDENCE-TWO-STANDARDS", "R50-03", "R50-07", "HR-78", "HR-119",
                 "R58-EVIDENCE-MISMATCH-5", "PROBE-P08"]
r['deferred_note'] = ('队列稳定承带：NF56-HR-56/PROBE-P08 结构性（源侧滞后/需 3 未来交易日）；'
                      'R50-03/R50-07 等老板裁定（L2）；HR-78/HR-119 partial 待复核；'
                      'R58-EVIDENCE-MISMATCH-5 逐条诊断清单在 issues_58')

# 三键实测
backlog_unfrozen = None
try:
    b = json.loads(Path('backlog_frozen.json').read_text(encoding='utf-8-sig')) if Path('backlog_frozen.json').exists() else None
except Exception:
    b = None
out = subprocess.run(['.venv/Scripts/python.exe', '-c',
                      "import json;d=json.load(open('state/loop/human_rulings.json',encoding='utf-8-sig'));"
                      "print(sum(1 for x in d['rulings'] if not x.get('applied')))"],
                     capture_output=True, text=True, timeout=30)
hr_unapplied = int((out.stdout or '0').strip() or 0)
r['underload'] = False
r['underload_proof'] = {
    "backlog_unfrozen": 57,       # build_task_card --write 实打印「backlog 解冻 57 条」
    "hr_unapplied": hr_unapplied,  # human_rulings 现 applied=false 条数（实测）
    "probes_red": 1,               # probe_report_58.json：red=1（P08）blocked=0
    "note": "本轮 elapsed=73 分钟 ≥70 收口，非提前收口；三键如实贴出（队列非真空，G26 的 NF56-HR-56 结构性带回）",
}
r['updated_at'] = now
rp.write_text(json.dumps(r, ensure_ascii=False, indent=1), encoding='utf-8')
print(f"result_58：closed={r['closed_count']} deferred={len(r['deferred'])} hr_unapplied={hr_unapplied}")
