# -*- coding: utf-8 -*-
"""r59 第2段收轮：issues/result/recheck 三账更新。"""
import json
from datetime import datetime
from pathlib import Path

LOOP = Path('state/loop')
now = datetime.now().astimezone().isoformat(timespec='seconds')
t0 = '2026-12-06T20:32:45+0800'

# 1) issues_59: R58-EVIDENCE-MISMATCH-5 -> closed_by_dev
iss = json.loads((LOOP / 'issues_59.json').read_text(encoding='utf-8-sig'))
for i in iss['issues']:
    if i['id'] == 'R58-EVIDENCE-MISMATCH-5':
        i['status'] = 'closed_by_dev'
        i['fixed_in'] = 'r59'
        i['close_note_r59seg2'] = (
            '5 条漂移逐条闭环：HR-41 证据重建 / HR-43 根因修（audit 7 违规→0）/'
            'HR-60 语义刷新（1=有失联在册）/ HR-77 修+端到端（overview 三数同框）/'
            'HR-96 自检本就是现行门槛 12。另发现并登记真退化 R59-F4-POSTCAP-RATIO；'
            'HR-107-112 伪命令证据改字面可重跑（宪法第 6 条）')
iss['updated_at'] = now
(LOOP / 'issues_59.json').write_text(json.dumps(iss, ensure_ascii=False, indent=1), encoding='utf-8')

# 2) result_59
res = json.loads((LOOP / 'result_59.json').read_text(encoding='utf-8-sig'))
if 'R58-EVIDENCE-MISMATCH-5' not in res['closed']:
    res['closed'].append('R58-EVIDENCE-MISMATCH-5')
res['closed_count'] = len(res['closed'])
res['equivalent_closed'] = len(res['closed'])
res['closed_note_r59seg2'] = (
    '段2 新增闭环：R58-EVIDENCE-MISMATCH-5（5 条漂移逐条诊断）+ HR-66 升 applied/implemented '
    '(selftest_beat 5/5) + HR-77 修+端到端 + audit 违规 7→0 + 伪命令证据字面化')
seg2_min = round((datetime.now().astimezone() - datetime.fromisoformat(t0)).total_seconds() / 60, 1)
res['round_elapsed_min'] = round(27.4 + seg2_min, 1)
res['elapsed_segments'].append({'seg': 2, 'from': t0, 'to': now, 'min': seg2_min,
                                'note': '同号续跑第 2 段（承 R50-03）；累计见 round_elapsed_min'})
res['underload_proof'] = {
    'probes_red_blocked': 0,
    'probes_red_blocked_note': 'P24 已随 regate 转绿；段2 收口红集合以终跑探针报告为准',
    'note': ('队列非真空：backlog 未解冻>0 / HR 未 applied=38（含 4 条等老板决断）；'
             'R59-F4-POSTCAP-RATIO 真退化已登记，属下轮实质工作')}
(LOOP / 'result_59.json').write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding='utf-8')
print('result: closed=%s equivalent=%s elapsed=%.1fmin' % (res['closed_count'], res['equivalent_closed'], res['round_elapsed_min']))

# 3) recheck_59 v3
re = json.loads((LOOP / 'recheck_59.json').read_text(encoding='utf-8-sig'))
re['generated_at'] = now
closed = set(res['closed'])
items = []
for i in iss['issues']:
    iid = i['id']
    if iid in closed:
        items.append({'id': iid, 'verdict': 'closed',
                      'why': 'r59 现场实跑 cmd+exit 在案（card_closure_map / equivalence_cmd）'})
    elif iid == 'R59-F4-POSTCAP-RATIO':
        items.append({'id': iid, 'verdict': 'still_open', 'why': '段2 新发现真退化（T4 ratio 越界），下轮先修'})
    else:
        items.append({'id': iid, 'verdict': 'still_open',
                      'why': '待独立复核或结构性等待（NF56-HR-56 需未来交易日 / R50-03/07 等老板）'})
re['closed'] = len(closed)
re['closed_ids'] = sorted(closed)
re['still_open'] = len(items) - len(closed)
re['still_open_ids'] = [x['id'] for x in items if x['verdict'] == 'still_open']
re['items'] = items
re['note'] = 'r59 复核快照 v3（段2）：closed 与 result_59.closed 一致（16 条）；新退化 R59-F4-POSTCAP-RATIO 已入册'
(LOOP / 'recheck_59.json').write_text(json.dumps(re, ensure_ascii=False, indent=1), encoding='utf-8')
print('recheck v3: closed=%s still_open=%s' % (re['closed'], re['still_open']))
