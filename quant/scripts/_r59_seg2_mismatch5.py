# -*- coding: utf-8 -*-
"""r59 第2段：R58-EVIDENCE-MISMATCH-5 五条漂移逐条诊断闭环，证据刷新回写。

HR-41 证据重建（P03+端口）/ HR-43 根因修（audit 7 违规清零）/ HR-60 语义刷新（1=有失联在册）
HR-77 修+端到端（overview 三数同框补齐）/ HR-96 自检按现行门槛 12 PASS。
"""
import json
from datetime import datetime
from pathlib import Path

P = Path('state/loop/human_rulings.json')
doc = json.loads(P.read_text(encoding='utf-8-sig'))
now = datetime.now().astimezone().isoformat(timespec='seconds')
by = {r.get('id'): r for r in doc['rulings']}


def add_ev(rid, cmd, out, exit_):
    r = by[rid]
    ev = r.get('evidence')
    entry = {'cmd': cmd, 'out': out, 'exit': exit_, 'at': now, 'by': 'r59-seg2'}
    if isinstance(ev, list):
        ev.append(entry)
    elif isinstance(ev, dict):
        lst = ev.setdefault('runtime_evidence_r59', [])
        if isinstance(lst, list):
            lst.append(entry)
        else:
            ev['runtime_evidence_r59'] = [entry]
    else:
        r['evidence'] = {'runtime_evidence_r59': [entry]}
    r['updated_at'] = now


add_ev('HR-41', '.venv/Scripts/python.exe scripts/probes/p03_strategy_diversity.py; .venv/Scripts/python.exe scripts/port_check.py wait 8877 5',
       'P03 GREEN exit=0（24 包/20 配置/已开发3/production0）；8877 监听 exit=0（r59-seg2 实跑）', 0)

add_ev('HR-43', '.venv/Scripts/python.exe scripts/audit_human_rulings.py --check',
       '[audit] PASS：0 条违规 exit=0（r59-seg2 根因修复：C2 时间序×3、HR-71 补证据、C4 status×3 全清）', 0)

add_ev('HR-60', '.venv/Scripts/python.exe scripts/check_lost_issues.py',
       'exit=1＝有失联在册（175 条历史失联登记，属诚实现状非崩溃；崩溃才是 exit=2）。'
       'r58 时 exit=0 是当时失联为 0，两次均为探针语义内正确输出，非退化（r59-seg2 判读）', 1)

add_ev('HR-77', '.venv/Scripts/python.exe -c "urllib GET / 与 /c 三词断言"（overview 三数同框 r59 修复后）',
       '/ 与 /c 均 含 已开发/test_scaffold/可交付生产 exit=0；usage_levels developed=3/test_scaffold=3/'
       'production=0 与 P03 同数（tu_preflight_59.json → /api/loop/quality → 页面 端到端一致）', 0)

add_ev('HR-96', '.venv/Scripts/python.exe scripts/selftest_g23_threshold.py',
       'SELFTEST G23 RESULT: PASS (fail=0 / total=6) exit=0；断言即现行门槛 _EQ_MIN=12'
       '（r58 报的「旧门槛 24」系台账证据过期，脚本本身已是 12，无需改判据）', 0)

P.write_text(json.dumps(doc, ensure_ascii=False, indent=1), encoding='utf-8')
print('refreshed: HR-41/43/60/77/96 at', now)
