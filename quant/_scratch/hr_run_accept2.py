import subprocess, os
PY = os.path.abspath('.venv/Scripts/python.exe')
def run(args, timeout=120):
    try:
        cp = subprocess.run(args, capture_output=True, text=True,
                            encoding='utf-8', errors='replace', timeout=timeout)
        out = ((cp.stdout or '') + (cp.stderr or '')).strip().splitlines()
        return cp.returncode, (out[-1][:120] if out else '')
    except subprocess.TimeoutExpired:
        return 124, 'TIMEOUT'
cases = [
 ('HR-66',  [PY,'ui/api/ask.py','--selftest']),
 ('HR-69',  [PY,'scripts/gen_param_docs.py','--check']),
 ('HR-72',  [PY,'scripts/check_actions.py']),
 ('HR-74',  [PY,'scripts/probes/p10_ruling_honesty.py']),
 ('HR-81',  [PY,'scripts/check_param_docs_coverage.py','--check']),
 ('HR-103', [PY,'scripts/probes/p21_exposure_ladder.py']),
 ('HR-95',  [PY,'scripts/build_task_card.py','--help']),
]
for rid, args in cases:
    rc, last = run(args)
    print(f'{rid}\texit={rc}\t{last}')
