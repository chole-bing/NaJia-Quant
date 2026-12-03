import json, glob, collections, os
ps = sorted(glob.glob('c/packages/P*/package.json'))
by = collections.defaultdict(list)
for p in ps:
    d = json.load(open(p, encoding='utf-8-sig'))
    name = os.path.basename(os.path.dirname(p))
    by[d['config_sha256']].append((name, d.get('strategy_type'), d.get('logic_class') or d.get('purpose')))
print('packages', len(ps), 'distinct', len(by))
for sha, v in by.items():
    if len(v) > 1:
        print('DUP', sha[:10], v)
for sha, v in list(by.items())[:4]:
    print('ONE', sha[:10], v)
