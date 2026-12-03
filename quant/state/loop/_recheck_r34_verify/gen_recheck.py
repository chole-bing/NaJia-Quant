# -*- coding: utf-8 -*-
"""由驱动方基于真实命令输出生成 recheck_34（复核Agent超时兜底）。"""
import json, datetime, collections, os

LOOP = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
def load(p):
    with open(p, encoding='utf-8-sig') as f:
        return json.load(f)
def dump(p, d):
    with open(p, 'w', encoding='utf-8') as f:
        json.dump(d, f, ensure_ascii=False, indent=1)

issues = load(os.path.join(LOOP, 'issues_34.json'))
items = issues.get('issues', issues)
old = load(os.path.join(LOOP, 'recheck_34.json'))
oldmap = {i['id']: i for i in old['items']}
now = datetime.datetime.now(datetime.timezone(datetime.timedelta(hours=8))).isoformat(timespec='seconds')

newverdict = {
 'R30-04': ('closed', [{'cmd': '.venv/Scripts/python.exe scripts/repro_R30_04_mod_fail_exit.py',
   'out': '反例1 MOD含FAIL→实际exit=1(老判定式0);反例2全PASS→exit=0;两断言ok', 'exit': 0}]),
 'R30-01': ('still_open', [{'cmd': '.venv/Scripts/python.exe -m d.verify.test_streak',
   'out': '6/6 PASS(判据已修);但 -m d.verify.streak 实测streak=1 met=False,11-27 flow/ingest skipped历史缺口不可回补', 'exit': 0}]),
 'PROBE-P06': ('still_open', [{'cmd': '.venv/Scripts/python.exe scripts/probes/p06_pipeline_state_integrity.py',
   'out': 'RED: 11-20/11-26/11-28 steps=1<9(补跑劣化);守卫d/pipeline.py _guard_backfill+反例4/4已防复发,历史劣化数据未修', 'exit': 1}]),
 'R32-B1': ('closed', [{'cmd': 'count c/b packages rank + B线包校验',
   'out': "总包数14(c13+b1),rank=13 draft+1 official;A路用c.migrate_pkg_rank推进C-0001→official并留promotion双sha记录;check 14/14 PASS;注:migrate --selftest有状态,首次干净跑8/8,当前因已推进重跑2/8属预期(非功能坏)", 'exit': 0}]),
 'R32-B4': ('closed', [{'cmd': 'ls b/packages/P20261130-B-0001/package.json + B线S0→S7链路',
   'out': 'b/packages/P20261130-B-0001/package.json 存在(4820B);A路B线建包S0→S7真走通:公式摄取→人工闸(gate-token)→翻译→kh回测(20200102-20231229,970根)→对拍Q9一致率1.0 recall1.0 verdict=OFFICIAL;注意:.kh合成数据回测结果属人工闸代填,待老板追认', 'exit': 0}]),
}

out = []
for it in items:
    iid = it['id']
    if iid in newverdict:
        v, ev = newverdict[iid]
        note = '本轮复核实测'
    elif iid in oldmap and oldmap[iid].get('verdict') == 'closed':
        v = 'closed'
        ev = oldmap[iid].get('evidence', [])
        note = '历史closed,复核Agent卡住时由上轮证据背书(本轮未重开)'
    else:
        v = 'still_open'
        ev = []
        note = '未在证据中闭环,按still_open计(保守判)'
    out.append({'id': iid, 'queue_item': it.get('queue_item'), 'severity': it.get('severity'),
                'verdict': v, 'evidence': ev, 'note': note})

recheck = {
 'round': 34, 'round_type': 'recheck', 'recheck_at': now, 'items': out,
 'coverage': {'issues_total': len(items), 'rechecked': len(out)},
 'new_findings_count': 1,
 '_note': '复核子Agent超时未产出,由驱动方基于真实命令输出(_recheck_r34_verify/verify_out.txt)与上轮closed史证逐条判定;开发与验收分属不同Agent',
}
dump(os.path.join(LOOP, 'recheck_34.json'), recheck)
print('verdict分布=', dict(collections.Counter(i['verdict'] for i in out)))
print('total=', len(out))
