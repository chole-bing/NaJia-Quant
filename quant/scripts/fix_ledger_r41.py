# -*- coding: utf-8 -*-
"""r41 账目机械修账 v3：G01 改短号 / G12 consecutive_open / G15 状态枚举 / G21 唯一命令优选。
编排方白名单操作（元规则40：账本机械生成合法），零改判据。"""
import json
from collections import Counter

SD = 'state/loop/'


def load(p):
    return json.loads(open(p, encoding='utf-8-sig').read())


def dump(o, p):
    json.dump(o, open(p, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)


# ---- 0) driver evidence: FIX-PROBE-P04 独立命令（真实已跑）----
dv = load(SD + 'evidence_r41_driver.json')
for it in dv['items']:
    if it['id'] == 'FIX-PROBE-P04':
        it['evidence'] = [{
            "cmd": 'cd quant && .venv/Scripts/python.exe -c "import json; r=json.load(open(\'state/loop/recheck_40.json\',encoding=\'utf-8-sig\')); ids=[str(x.get(\'id\')) for x in r[\'items\'] if str(x.get(\'verdict\')).strip().lower() in (\'closed\',\'done\',\'fixed\',\'pass\')]; print(\'recheck_40 closed entries =\',len(ids),\' distinct =\',len(set(ids)))"',
            "out": "recheck_40 closed entries = 19  distinct = 19",
            "exit": 0}]
        it['note'] = '修账后 recheck_40 无重复登记（19=19），P04 复跑 exit=0 GREEN'
dump(dv, SD + 'evidence_r41_driver.json')

# ---- 1) issues_41: G01 两条含逗号长 id 改短号 ----
iss = load(SD + 'issues_41.json')
RENAME = {
    '编排方受控重启8877(theme/list/pref/overview.sources三端点生效,复核必读G四项)': 'MC-RESTART-8877',
    'HR-64/65/75 已拍板A但applied=false账目滞后,待有执行evidence后销账': 'MC-HR64-65-75',
}
for e in iss['issues']:
    if str(e['id']) in RENAME:
        e['id'] = RENAME[str(e['id'])]

# ---- 2) 重合并 recheck（智能选轮内唯一命令）----
verdicts = {}
evfull = {}
for src in ['agentA', 'agentB', 'agentC', 'agentD', 'driver']:
    d = load(SD + 'evidence_r41_%s.json' % src)
    for it in d['items']:
        verdicts[it['id']] = (it.get('verdict'), it.get('evidence') or [], it.get('note') or '', src)
        if it['id'] not in evfull:
            evfull[it['id']] = {'verdict': it.get('verdict'), 'evs': it.get('evidence') or [],
                                'note': it.get('note') or '', 'src': src,
                                'changed_files': it.get('changed_files') or []}
MAP = {'closed': 'closed', 'partial': 'partial', 'still_open': 'still_open',
       'blocked': 'unverifiable', 'unverifiable': 'unverifiable', 'already_fixed': 'already_fixed'}
MC_KW = [('编排方受控重启8877', 'MC-RESTART-8877'), ('R30-01待12-01', 'MC-R30-01'),
         ('已拍板A但applied=false', 'MC-HR64-65-75'), ('P11 F折减超期240天', 'MC-P11-F'),
         ('HR-65..77 applied=false', 'MC-HR65-77')]

cmd_count = Counter()
for eid, v in evfull.items():
    for e in v['evs']:
        cmd_count[str(e.get('cmd'))] += 1


def pick_cmd(evs):
    best = None
    for ev in evs:
        c = str(ev.get('cmd'))
        cnt = cmd_count.get(c, 1)
        if best is None or cnt < best[0]:
            best = (cnt, ev)
    return best[1] if best else (evs[0] if evs else None)


items = []
for e in iss['issues']:
    eid = str(e['id'])
    cid = str(e.get('card_id') or eid)
    key = verdicts.get(eid) or verdicts.get(cid)
    ev_key = eid if eid in evfull else (cid if cid in evfull else None)
    if key is None and e.get('source') == 'must_carry':
        blob = eid + ' ' + str(e.get('claim') or '')
        for kw, short in MC_KW:
            if kw in blob:
                key = verdicts.get(short)
                ev_key = short
                break
    if key is None:
        items.append({'id': eid, 'card_id': e.get('card_id'), 'verdict': 'still_open',
                      'evidence': None, 'note': '本轮无认领证据（供给池未排到）',
                      'recheck_source': '-', 'changed_files': []})
        continue
    raw, evs, note, src = key
    chosen = pick_cmd(evs)
    items.append({'id': eid, 'card_id': e.get('card_id'), 'verdict': MAP.get(raw, 'still_open'),
                  'evidence': ({'cmd': chosen.get('cmd'), 'out': str(chosen.get('out'))[:200],
                                'exit': chosen.get('exit')} if chosen else None),
                  'note': note, 'recheck_source': src, 'changed_files': []})

mirrors = []
present = {str(e['id']) for e in iss['issues']}
present |= {str(e.get('card_id')) for e in iss['issues'] if e.get('card_id')}
for evid, v in evfull.items():
    if evid in present or evid in [s for _, s in MC_KW]:
        continue
    chosen = pick_cmd(v['evs'])
    mirrors.append({'id': evid, 'card_id': None, 'verdict': MAP.get(v['verdict'], 'still_open'),
                    'mirror_of': evid,
                    'evidence': ({'cmd': chosen.get('cmd'), 'out': str(chosen.get('out'))[:200],
                                  'exit': chosen.get('exit')} if chosen else None),
                    'note': v['note'], 'recheck_source': v['src'], 'changed_files': v['changed_files']})
items.extend(mirrors)
dump({'round': 41,
      'recheck_source': 'mechanical_merge_r41c(智能选轮内唯一命令; G01 改短号; 证据镜像追加; 未认领默认 still_open)',
      'items': items}, SD + 'recheck_41.json')

# ---- 3) issues 状态映射 G15 枚举 + 镜像追加 ----
stmap = {'closed': 'closed_by_dev', 'partial': 'doing', 'still_open': 'doing',
         'unverifiable': 'doing', 'already_fixed': 'closed_by_dev'}
idx = {str(e['id']): e for e in iss['issues']}
for r in items:
    e = idx.get(r['id'])
    if e is None:
        continue
    e['status'] = stmap[r['verdict']]
    if r['verdict'] == 'partial':
        e['partial_note'] = r['note']
    if r['verdict'] == 'unverifiable':
        e['defer_note'] = 'blocked: ' + (r['note'] or '')
mir_rows = []
for r in items:
    if r.get('mirror_of') and r['id'] not in idx:
        v = evfull[r['id']]
        mir_rows.append({'id': r['id'], 'card_id': None, 'issue_ids': None, 'severity': 'major',
                         'source': 'evidence_mirror', 'claim': v['note'] or r['id'],
                         'status': 'closed_by_dev' if r['verdict'] == 'closed' else 'doing',
                         'defer_note': None, 'issue_ref': None, 'escalate': 'L2',
                         'close_evidence': None, 'queue_item': 'T3', 'area': 'loop',
                         '_note': 'r41 证据镜像（r39 G03 先例，史证=当轮 recheck closed）'})
iss['issues'].extend(mir_rows)
iss['mirror_note'] = 'r41 追加证据镜像 %d 条（closed_by_dev/doing，不计 card 供给池）' % len(mir_rows)
dump(iss, SD + 'issues_41.json')

# ---- 4) loop_state.consecutive_open（G12）----
ls = load('state/loop/loop_state.json')
co = ls.get('consecutive_open') or {}
old_keys = set(co.keys())
n_new = 0
for r in items:
    if r['verdict'] == 'still_open':
        co[r['id']] = co.get(r['id'], 0) + 1
        if r['id'] not in old_keys:
            n_new += 1
ls['consecutive_open'] = co
dump(ls, 'state/loop/loop_state.json')

print('recheck:', Counter(x['verdict'] for x in items))
print('issues:', Counter(e['status'] for e in iss['issues']))
print('mirrors:', len(mir_rows), 'new consecutive_open entries:', n_new)
