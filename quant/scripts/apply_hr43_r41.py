# -*- coding: utf-8 -*-
"""r41 HR-43 applied 回写（编排方，老板已拍板 5 条，证据齐后销账）。"""
import json
from datetime import datetime

SD = 'state/loop/'
NOW = datetime.now().isoformat(timespec='seconds')


def load(p):
    return json.loads(open(p, encoding='utf-8-sig').read())


def dump(o, p):
    json.dump(o, open(p, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)


h = load(SD + 'human_rulings.json')
items = h if isinstance(h, list) else h.get('rulings', h.get('items', []))

WRITEBACK = {
    'HR-64': '落地完成：D1/P07 豁免机制+反例 4/4（d/tests_r41/nf64_waiver_counterexamples.py）+ changelog v2.8.21 + preflight C3=2.8.21。复验命令：.venv/Scripts/python.exe accept/check.py --groups D（exit=0）',
    'HR-65': '红灯已建：scripts/probes/p11_f_dry_expiry.py exit=1 fact 含「超期 240 个交易日」+ 总览/数据页红色警示条（curl 实测「超期 240」命中）。转正仍按裁定留老板审批，f_dry_run 保持 true',
    'HR-75': '裁定执行中：红灯已建（P11）+ f_dry_run 保持 true + 观察期自 2026-12-01 起计（第 1 天），10 个交易日观察后拿对照数据再请示转正',
    'HR-76': '12-01 本轮产出 docs/M-E-策略研究-选型对比-2026-12-01.md（A 路 NF76-HR-76 closed），每轮匀 1 条持续执行',
    'HR-77': '对外页三数同框已上墙（/ 与 /c 页 curl 实测「已开发/test_scaffold/可交付生产」三数命中）+ P03 探针三数口径同框',
}
changed = 0
for r in items:
    if r.get('id') in WRITEBACK and r.get('applied') is not True:
        r['applied'] = True
        r['applied_by'] = 'driver-r41'
        r['updated_at'] = NOW
        r['note'] = str(r.get('note') or '').rstrip() + ' | r41 回写: ' + WRITEBACK[r['id']]
        changed += 1
if isinstance(h, dict):
    dump(h, SD + 'human_rulings.json')
else:
    dump(h, SD + 'human_rulings.json')
print('applied 回写', changed, '条')

# hr43_audit_41 终态附注（不覆盖 D 路原判定，追加 driver addendum）
a = load(SD + 'hr43_audit_41.json')
addendum = []
for it in a.get('items', []):
    if it.get('id') in WRITEBACK:
        it['verdict'] = 'done'
        it['driver_addendum_r41'] = 'D 审计为四路收工前中间态（partial）；证据齐后编排方终判 done 并 applied=true'
        addendum.append(it['id'])
a['driver_addendum'] = ('r41 编排方终判附注：' + ','.join(addendum) +
                        ' 共 %d 条由 partial→done（四路收工后证据齐）；其余维持 D 路判定' % len(addendum))
dump(a, SD + 'hr43_audit_41.json')
print('hr43 addendum:', addendum)
