import json, re, glob
d = json.load(open('state/loop/human_rulings.json', encoding='utf-8-sig'))
bad=[]
for r in d['rulings']:
    if not r.get('applied'): continue
    ev = r.get('evidence')
    if ev is None: bad.append((r['id'],'evidence=None'))
    elif isinstance(ev, list):
        if not ev: bad.append((r['id'],'evidence=[]'))
        else:
            for e in ev:
                if isinstance(e,dict) and not (e.get('cmd') and e.get('out')):
                    bad.append((r['id'],'dict missing cmd/out'))
    elif isinstance(ev,str):
        bad.append((r['id'],'str only'))
    elif isinstance(ev,dict):
        if not (ev.get('cmd') and ev.get('out')): bad.append((r['id'],'dict form missing'))
print('C3 candidates', len(bad))
for b in bad: print(' ', b[0], '|', b[1])
print()
# 是否有证据在 evidence_r*.json 里
files=sorted(glob.glob('state/loop/evidence_r*.json'))
print('evidence files', len(files))
txt={f:open(f,encoding='utf-8-sig',errors='ignore').read() for f in files}
for rid,_ in bad:
    hit=[f.split('/')[-1] for f,t in txt.items() if rid in t]
    print(' ', rid, '-> found in', hit[-3:] if hit else 'NONE')
