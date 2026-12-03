import json, collections
d = json.load(open('state/loop/human_rulings.json', encoding='utf-8-sig'))
items = d['rulings']
c1 = [i for i in items if not (i.get('applied_by') or '').strip()]
c4 = [i for i in items if i.get('applied') is False and i.get('status') not in ('done','partial','not_done')]
print('total', len(items))
print('C1 empty applied_by', len(c1), '| 其中 applied=true', sum(1 for i in c1 if i.get('applied')), 'applied=false', sum(1 for i in c1 if i.get('applied') is False))
print('C4 bad status', len(c4))
print('C1∩C4', len({i['id'] for i in c1} & {i['id'] for i in c4}))
print()
print('C4 明细:')
for i in c4:
    print(' ', i['id'], '| applied_by=', repr(i.get('applied_by')), '| progress=', i.get('progress'), '| last_checked=', i.get('last_checked_round'), '|', (i.get('choose') or '')[:40])
