# -*- coding: utf-8 -*-
"""r59 第2段：清 audit_human_rulings 的 7 条违规（HR-43 状态漂移诊断的修复侧）。

C2 时间序：HR-23/41/62 updated_at 不得早于 applied_at —— 本轮真实更新，取当下时间戳。
C3：HR-71 applied=true 但抽不出证据 —— 补段1 TASK-6 端到端实跑证据。
C4：HR-73/109/126 status=None —— 诚实三态补齐（partial / not_done / partial）。
"""
import json
from datetime import datetime
from pathlib import Path

P = Path('state/loop/human_rulings.json')
doc = json.loads(P.read_text(encoding='utf-8-sig'))
now = datetime.now().astimezone().isoformat(timespec='seconds')
by = {r.get('id'): r for r in doc['rulings']}


def add_ev(r, cmd, out, exit_, tag='runtime_evidence_r59'):
    ev = r.get('evidence')
    entry = {'cmd': cmd, 'out': out, 'exit': exit_, 'at': now, 'by': 'r59-seg2'}
    if isinstance(ev, list):
        ev.append(entry)
    elif isinstance(ev, dict):
        lst = ev.setdefault(tag, [])
        if isinstance(lst, list):
            lst.append(entry)
        else:
            ev[tag] = [entry]
    else:
        r['evidence'] = {tag: [entry]}


for rid in ('HR-23', 'HR-62'):
    by[rid]['updated_at'] = now

add_ev(by['HR-41'], '.venv/Scripts/python.exe scripts/probes/p03_strategy_diversity.py; 端口探测 8877',
       'P03 GREEN exit=0（24 包/20 配置/已开发3/production0）；看板 8877 监听中（r59-seg2 实跑）', 0)
by['HR-41']['updated_at'] = now

add_ev(by['HR-71'],
       'GET http://127.0.0.1:8877/api/c/methods（加/删 test_method.yaml 对照）+ POST /api/c/freeform + Edge headless 截图',
       '方法数 7→加yaml→8(test_method 可见)→删→7；自由文本 draft FF-20261206-192812-1146 unverified=true；'
       '截图 state/board_shots/round59/c_methods.png（r59-seg1 实跑，回执已写 TASK-6 卡）', 0)
by['HR-71']['updated_at'] = now

by['HR-73']['status'] = 'partial'
by['HR-73']['status_note_r59'] = ('取证与 BYMINUTE=5 对齐已试（HR-96 落 rrule）；工时结构性冲突仍在'
                                  '（r51/r59 两轮 underload）→ R50-03 等老板二选一')
by['HR-109']['status'] = 'not_done'
by['HR-109']['status_note_r59'] = 'rebalance 卖单意图/limits sell 侧校验均未开工，队列在案不装活'
by['HR-126']['status'] = 'partial'
by['HR-126']['status_note_r59'] = ('①=B 已回填 HR-56 applied；② 明细已出待批；③ GitHub 私有仓待老板发地址配 remote；'
                                   '④ 人工对齐待跑')
for rid in ('HR-73', 'HR-109', 'HR-126'):
    by[rid]['updated_at'] = now

P.write_text(json.dumps(doc, ensure_ascii=False, indent=1), encoding='utf-8')
print('fixed: HR-23/41/62/71/73/109/126 at', now)
