# -*- coding: utf-8 -*-
"""r58 终态：闸门结果入账 + sync_backlog 终检。"""
import json
import subprocess
from datetime import datetime
from pathlib import Path

LOOP = Path('state/loop')
now = datetime.now().strftime('%Y-%m-%dT%H:%M:%S+0800')

gate = json.loads((LOOP / 'gate_58.json').read_text(encoding='utf-8-sig'))

# result_58：闸门终态
rp = LOOP / 'result_58.json'
r = json.loads(rp.read_text(encoding='utf-8-sig'))
r['gate'] = {
    "verdict": gate.get('verdict'),
    "pass": gate.get('summary', {}).get('pass'),
    "warn": gate.get('summary', {}).get('warn'),
    "fail": gate.get('summary', {}).get('fail'),
    "remaining_red": ["G26（NF56-HR-56 结构性：需 ≥3 个未来交易日全 9/9）",
                      "G28（自 r53 通过时刻后无 PASS+regate 的结构账；PASS 后由 close_round_postwrite 收敛）"],
    "reruns": 5,
    "note": "首跑 FAIL 11 → 修账本体裁（枚举/escalate/幽灵 id/归宿）+ 补 Q12/Q13 进问题单 → 终跑 FAIL 2（两条均为结构性诚实红，带回下一轮）",
}
r['updated_at'] = now
rp.write_text(json.dumps(r, ensure_ascii=False, indent=1), encoding='utf-8')
print('result_58 gate 终态：', gate.get('verdict'), gate.get('summary'))

# loop_state：闸门结果 + 红条原文带回
lp = LOOP / 'loop_state.json'
ls = json.loads(lp.read_text(encoding='utf-8-sig'))
ls['status'] = 'gate_done'
ls['last_round_verdict'] = 'fail'
ls['gate_58_open_red'] = [
    "G26: 卡上 blocker NF56-HR-56 未闭环（时间已用≥70 分钟）——结构性，需连续 3 个交易日九步全 ok，原样带回",
    "G28: gate_passed_at=2026-12-03T16:34:25（第 53 轮）后 82 条写入无 regate——PASS 后 close_round_postwrite --regate 收敛，不许为变绿重跑抹账",
]
ls['updated_at'] = now
lp.write_text(json.dumps(ls, ensure_ascii=False, indent=1), encoding='utf-8')
print('loop_state：gate_58_open_red 带回 2 条')

# sync_backlog 终检（G30）
out = subprocess.run(['.venv/Scripts/python.exe', 'scripts/sync_backlog.py', '--check'],
                     capture_output=True, text=True, timeout=180, cwd='.')
print('sync_backlog --check exit =', out.returncode)
r['backlog_sync'] = {"check_exit": out.returncode, "check_out": (out.stdout or '').strip()[-150:]}
rp.write_text(json.dumps(r, ensure_ascii=False, indent=1), encoding='utf-8')
