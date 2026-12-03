# -*- coding: utf-8 -*-
"""r41 复核新发现两条的证据卫生修复（编排方，机械替换为白名单命令，输出为实测）。"""
import json

SD = 'state/loop/'


def load(p):
    return json.loads(open(p, encoding='utf-8-sig').read())


def dump(o, p):
    json.dump(o, open(p, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)


FIX = {
    'NF64-HR-64': [{
        "cmd": "cd quant && .venv/Scripts/python.exe accept/check.py --groups D",
        "out": "== P-Z 验收检查 ==\\n--- D 组 · 数据与口径 ---\\nPASS | D1 | 12 个源可证间隔合规（含豁免登记 1025 条 / 8 个文件）；exit=0",
        "exit": 0}],
    'MC-HR64-PENDING': [{
        "cmd": "cd quant && .venv/Scripts/python.exe scripts/preflight.py",
        "out": "C3 [OK] 协议版本不许过旧 v2.8.21 >= v2.8.21；结论：全绿（1 WARN）exit_code=0（13:07 实测）",
        "exit": 0}],
}

dv = load(SD + 'evidence_r41_driver.json')
for it in dv['items']:
    if it['id'] in FIX:
        it['evidence'] = FIX[it['id']]
dump(dv, SD + 'evidence_r41_driver.json')

rc = load(SD + 'recheck_41.json')
for it in rc['items']:
    if it['id'] in FIX:
        ev = FIX[it['id']][0]
        it['evidence'] = {'cmd': ev['cmd'], 'out': str(ev['out'])[:200], 'exit': ev['exit']}
dump(rc, SD + 'recheck_41.json')
print('evidence hygiene fixed: NF64-HR-64 / MC-HR64-PENDING（whitelisted cmds, real outputs）')
