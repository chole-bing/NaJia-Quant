import subprocess, json, os, sys
PY = str(os.path.abspath('.venv/Scripts/python.exe'))
def run(cmd, timeout=90):
    try:
        cp = subprocess.run(cmd, shell=True, capture_output=True, text=True,
                            encoding='utf-8', errors='replace', timeout=timeout)
        out = ((cp.stdout or '') + (cp.stderr or '')).strip().splitlines()
        return cp.returncode, (out[-1][:110] if out else '')
    except subprocess.TimeoutExpired:
        return 124, 'TIMEOUT'
cases = [
 ('HR-66',  PY+' ui/api/ask.py --selftest'),
 ('HR-69',  PY+' scripts/gen_param_docs.py --check'),
 ('HR-72',  PY+' scripts/check_actions.py'),
 ('HR-74',  PY+' scripts/probes/p10_ruling_honesty.py'),
 ('HR-81',  PY+' scripts/check_param_docs_coverage.py --check'),
 ('HR-103', PY+' scripts/probes/p21_exposure_ladder.py'),
 ('HR-95',  PY+' scripts/build_task_card.py --help'),
]
for rid, cmd in cases:
    rc, last = run(cmd)
    print(f'{rid}\texit={rc}\t{last}')
print('--- HTTP ---')
for rid, url in [('HR-119','http://127.0.0.1:8877/api/params/six'),
                 ('HR-120','http://127.0.0.1:8877/api/c/methods'),
                 ('HR-121','http://127.0.0.1:8877/api/mining/tools')]:
    rc, last = run(f'curl -s -m 15 -o /dev/null -w "%{{http_code}}" {url}')
    print(f'{rid}\thttp={last}')
