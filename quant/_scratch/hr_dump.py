import json
d = json.load(open('state/loop/human_rulings.json', encoding='utf-8-sig'))
ids = {'HR-66','HR-69','HR-72','HR-74','HR-75','HR-76','HR-78','HR-79','HR-81','HR-82','HR-83','HR-84','HR-85','HR-86','HR-87','HR-88','HR-89','HR-91','HR-92','HR-95','HR-103','HR-117','HR-119','HR-120','HR-121'}
for r in d['rulings']:
    if r['id'] not in ids: continue
    md = r.get('must_do') or []
    print('='*70)
    print(r['id'], '|', r.get('q_ref'), '| choose=', str(r.get('choose'))[:30])
    print('BOSS:', (r.get('boss_words') or '')[:120])
    print('MEANS:', (r.get('means') or '')[:200])
    print('ACCEPT:', (r.get('acceptance') or '')[:200])
    print('MUST_DO:', len(md), '项')
