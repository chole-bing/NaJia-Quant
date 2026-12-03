import json, subprocess, sys, os, datetime, pathlib
Q = pathlib.Path('.').resolve()
PYEXE = str(Q / '.venv' / 'Scripts' / 'python.exe')

def run(cmd, cwd=Q, n=1200):
    cp = subprocess.run(cmd, cwd=str(cwd), capture_output=True, text=True,
                        encoding='utf-8', errors='replace', timeout=300)
    out = (cp.stdout or '') + (('\n[stderr]\n' + cp.stderr) if cp.stderr.strip() else '')
    return cp.returncode, out[-n:]

ev = {'round': 53, 'segment': 'r53b', 'collected_at': datetime.datetime.now().astimezone().isoformat(timespec='seconds')}

rc, out = run([PYEXE, 'scripts/test_frontier_cache.py'])
ev['frontier_cache'] = {'note': 'R53b 首屏性能：指纹缓存 5 条控制组（C1 值一致 / C2 真命中 / C3 变更即失效 / C4 污染可救 / C5 返回副本）',
                        'cmd': 'python scripts/test_frontier_cache.py', 'exit_code': rc, 'stdout_tail': out}
print('cache rc', rc)

rc, out = run([PYEXE, 'scripts/probes/p23_overview_latency.py'])
ev['probe_p23'] = {'note': 'R53b 新探针 P23：首屏 p50 ≤300ms + 缓存真命中 + 缓存值=现场重算值',
                   'cmd': 'python scripts/probes/p23_overview_latency.py', 'exit_code': rc, 'stdout_tail': out}
print('p23 rc', rc)

rc, out = run([PYEXE, 'scripts/probes/p23_overview_latency.py', '--threshold-ms', '0'])
ev['probe_p23_negcontrol'] = {'note': 'R53b P23 红控制组：阈值压到 0 必须 exit=1（证明红灯真会亮）',
                              'cmd': 'python scripts/probes/p23_overview_latency.py --threshold-ms 0',
                              'exit_code': rc, 'stdout_tail': out}
print('p23 neg rc', rc)

rc, out = run([PYEXE, 'scripts/probes/p03_strategy_diversity.py'])
ev['probe_p03_r53b'] = {'note': 'R53b P03 加第 5 条判据：复制件必须 duplicate_of + supply_counted=false',
                        'cmd': 'python scripts/probes/p03_strategy_diversity.py', 'exit_code': rc, 'stdout_tail': out}
print('p03 rc', rc)

# 反例：克隆主包 → 必须 RED；还原 → 必须 GREEN
src = Q / 'c' / 'packages' / 'P20261130-C-0001'
dst = Q / 'c' / 'packages' / 'P20991231-C-9999'
import shutil
shutil.copytree(src, dst)
rc, out = run([PYEXE, 'scripts/probes/p03_strategy_diversity.py'])
neg_rc, neg_out = rc, out
shutil.rmtree(dst)
rc2, out2 = run([PYEXE, 'scripts/probes/p03_strategy_diversity.py'])
ev['probe_p03_negcontrol'] = {
    'note': 'R53b P03 红控制组：复制主包 P20261130-C-0001 → P20991231-C-9999（不带 duplicate_of），P03 必须 exit=1；删掉后必须回 exit=0',
    'cmd': 'cp -r c/packages/P20261130-C-0001 c/packages/P20991231-C-9999 && python scripts/probes/p03_strategy_diversity.py',
    'exit_code': neg_rc, 'stdout_tail': neg_out,
    'restore_exit': rc2, 'restore_stdout_tail': out2[-400:]}
print('p03 neg', neg_rc, 'restore', rc2)

rc, out = run(['curl', '-s', '-m', '20', '-o', '/dev/null', '-w', '%{time_total}', 'http://127.0.0.1:8877/api/overview'])
times = []
for _ in range(7):
    r, o = run(['curl', '-s', '-m', '20', '-o', '/dev/null', '-w', '%{time_total}', 'http://127.0.0.1:8877/api/overview'], n=40)
    times.append(o.strip())
ev['http_overview_after'] = {'note': 'R53b 重启 8877（PID 52128）后 /api/overview 实测 7 次（改前 5 次 p50=0.5647s）',
                             'cmd': 'for i in 1..7; do curl -s -o /dev/null -w "%{time_total}\n" http://127.0.0.1:8877/api/overview; done',
                             'exit_code': rc, 'stdout_tail': '\n'.join(times)}
print('http', times)

rc, out = run([PYEXE, 'scripts/sync_backlog.py', '--check'])
ev['backlog_sync'] = {'note': 'G30 两账一致性（收尾必跑，exit 必须 0）',
                      'cmd': 'python scripts/sync_backlog.py --check', 'exit_code': rc, 'stdout_tail': out}
print('sync rc', rc)

p = Q / 'state' / 'loop' / 'evidence_r53.json'
doc = json.loads(p.read_text(encoding='utf-8-sig'))
doc.update(ev)
p.write_text(json.dumps(doc, ensure_ascii=False, indent=1), encoding='utf-8')
print('written', p.name, 'keys', len(doc))
