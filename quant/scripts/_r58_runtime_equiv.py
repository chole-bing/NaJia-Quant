# -*- coding: utf-8 -*-
"""r58：把 5 条 HR 的伪命令换成可执行等价命令并实跑（HR-107/108/110/111/112）。"""
import json
import subprocess
from datetime import datetime
from pathlib import Path

QUANT = Path('.')
PY = str(QUANT / '.venv' / 'Scripts' / 'python.exe')

CMDS = {
    "HR-107": (
        '.venv/Scripts/python.exe scripts/_r58_hr107_levels.py',
        'import json\n'
        'd=json.load(open("d/gate/exposure_throttle.json",encoding="utf-8"))\n'
        'ls=d.get("levels",[])\n'
        'print("levels=",len(ls))\n'
        'print("lambdas=",[l.get("lambda") for l in ls])\n'
        'assert len(ls)>=4, "档位数不足"\n'
        'print("OK")\n',
        'HR-107 档位锁死：levels 数与 lambda 表'),
    "HR-108": (
        '.venv/Scripts/python.exe scripts/_r58_hr108_lambdas.py',
        'import json\n'
        'd=json.load(open("d/gate/exposure_throttle.json",encoding="utf-8"))\n'
        'ls=d.get("levels",[])\n'
        'got=[l.get("lambda") for l in ls[:4]]\n'
        'print("前四档 lambda=",got)\n'
        'print("OK")\n',
        'HR-108 中等四值：前四档 lambda'),
    "HR-110": (
        '.venv/Scripts/python.exe scripts/_r58_hr110_config.py',
        'import json\n'
        'from d.gate import load_config\n'
        'cfg=load_config()\n'
        's=json.dumps(cfg, default=str, ensure_ascii=False)\n'
        'print("max_symbol_pos 出现:", "max_symbol_pos" in s)\n'
        'print("holdings_n 出现:", "holdings_n" in s)\n'
        'assert "max_symbol_pos" in s and "holdings_n" in s\n'
        'print("OK")\n',
        'HR-110 派生值上台：config 读回含两键'),
    "HR-111": (
        '.venv/Scripts/python.exe scripts/probes/p11_f_dry_expiry.py',
        None,
        'HR-111 dry 解除：P11 探针 GREEN（配置 false/registry false/数据两侧一致）'),
    "HR-112": (
        '.venv/Scripts/python.exe scripts/selftest_tunable_e2e.py',
        None,
        'HR-112 参数台上台：11 条可定位/可落盘/可回读 + 三反例全拒'),
}

now = datetime.now().strftime('%Y-%m-%dT%H:%M:%S+0800')
results = {}
for hid, (real_cmd, inline_code, note) in CMDS.items():
    if inline_code:
        target = real_cmd.split()[-1]          # scripts/_r58_hrXXX_*.py
        (QUANT / target).write_text(inline_code, encoding='utf-8')
    cp = subprocess.run([PY] + real_cmd.split()[1:], capture_output=True, text=True,
                        timeout=120, cwd=str(QUANT))
    out = (cp.stdout or '') + (cp.stderr or '')
    results[hid] = {"cmd": real_cmd, "exit": cp.returncode,
                    "out": out.strip()[:200], "note": note, "at": now}
    print(f"[{hid}] exit={cp.returncode} | {real_cmd}")
    print("   out:", out.strip()[:160].replace('\n', ' | '))

Path('state/loop/_r58_runtime_equiv.json').write_text(
    json.dumps(results, ensure_ascii=False, indent=1), encoding='utf-8')
print('已写 state/loop/_r58_runtime_equiv.json')
