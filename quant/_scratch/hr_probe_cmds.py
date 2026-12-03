import json, re, os, shlex
d = json.load(open('state/loop/human_rulings.json', encoding='utf-8-sig'))
ids = ['HR-66','HR-69','HR-72','HR-74','HR-75','HR-76','HR-78','HR-79','HR-81','HR-82','HR-83','HR-84','HR-85','HR-86','HR-87','HR-88','HR-89','HR-91','HR-92','HR-95','HR-103','HR-117','HR-119','HR-120','HR-121']
by = {r['id']: r for r in d['rulings']}
for rid in ids:
    r = by[rid]
    acc = (r.get('acceptance') or '') + ' ' + ' '.join(r.get('must_do') or [])
    cmds = re.findall(r'((?:python|\.venv[^\s]*python|pytest|grep|curl)[^；;｜|、\n]{0,110})', acc)
    print('='*70)
    print(rid, '| applied=', r.get('applied'), '| status=', r.get('status'))
    for c in cmds[:4]:
        c = c.strip().rstrip('。，,')
        # 只留脚本路径
        m = re.search(r'([\w./-]+\.py)', c)
        exists = os.path.exists(m.group(1)) if m else None
        print('   CMD:', c[:100])
        if m: print('        script=', m.group(1), 'exists=', exists)
