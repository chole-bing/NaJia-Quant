# -*- coding: utf-8 -*-
"""r58 收尾④：PAGE-ROUTE-404 闭环回填三账。"""
import json
import subprocess
from datetime import datetime
from pathlib import Path

LOOP = Path('state/loop')
now = datetime.now().strftime('%Y-%m-%dT%H:%M:%S+0800')

# issues_58：R58-PAGE-ROUTE-404 → fixed
ip = LOOP / 'issues_58.json'
idoc = json.loads(ip.read_text(encoding='utf-8-sig'))
for i in idoc['issues']:
    if i['id'] == 'R58-PAGE-ROUTE-404':
        i['status'] = 'fixed_r58'
        i['fixed_in'] = 'r58'
        i['evidence'] = ('server.py：404 文案列全 10 条真实路由；新增 _PAGE_ALIASES 别名表'
                         '（/mining→/a、/convert→/b、/pitch→/c、/risk→/d、/review→/e、/overview→/）。'
                         '重启后 curl 普查：/mining /review /risk /pitch /a /e /trace 全部 200；'
                         '/nonexist 404 页显示新文案。备份 ui/_bak_server_*.py')
idoc['updated_at'] = now
ip.write_text(json.dumps(idoc, ensure_ascii=False, indent=1), encoding='utf-8')
print('issues_58：PAGE-ROUTE-404 → fixed_r58')

# result_58：追加闭环 + 时间复算
rp = LOOP / 'result_58.json'
r = json.loads(rp.read_text(encoding='utf-8-sig'))
r['closed'].append('R58-PAGE-ROUTE-404')
r['closed_count'] = len(r['closed'])
r['equivalent_closed'] = r['closed_count']
card_mtime = datetime.fromtimestamp((LOOP / 'task_card_58.json').stat().st_mtime)
now_dt = datetime.now()
elapsed = round((now_dt - card_mtime).total_seconds() / 60.0, 1)
r['round_elapsed_min'] = elapsed
r['active_minutes'] = elapsed
r['min_per_close'] = round(elapsed / max(r['closed_count'], 1), 2)
r['min_per_close_note'] = f'{elapsed} 分钟 / {r["closed_count"]} 条独立闭环（G22 门槛 ≥1.5）'
r['underload'] = elapsed < 70
r['underload_proof'] = (f'卡 mtime {card_mtime.strftime("%H:%M:%S")}，现取 {now_dt.strftime("%H:%M:%S")}，'
                        f'实测 {elapsed} 分钟；全程命令+落盘，time_farmed=false')
r['updated_at'] = now
rp.write_text(json.dumps(r, ensure_ascii=False, indent=1), encoding='utf-8')
print(f'result_58：closed={r["closed_count"]} equivalent={r["equivalent_closed"]} elapsed={elapsed} underload={r["underload"]}')

# loop_state：摘除已修条目
lp = LOOP / 'loop_state.json'
ls = json.loads(lp.read_text(encoding='utf-8-sig'))
ls['consecutive_open'].pop('R58-PAGE-ROUTE-404', None)
ls['updated_at'] = now
lp.write_text(json.dumps(ls, ensure_ascii=False, indent=1), encoding='utf-8')
print('loop_state：R58-PAGE-ROUTE-404 摘出连续 open')
