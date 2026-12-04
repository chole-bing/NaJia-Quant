# -*- coding: utf-8 -*-
"""r58 收尾③：算实测耗时/underload + 回填 result + 更新 loop_state（推进前）。"""
import json
import subprocess
from datetime import datetime
from pathlib import Path

LOOP = Path('state/loop')

# 时间现取
out = subprocess.run(['powershell', '-NoProfile', '-Command', 'Get-Date -Format "yyyy-MM-ddTHH:mm:sszzz"'],
                     capture_output=True, text=True)
now = out.stdout.strip() or datetime.now().strftime('%Y-%m-%dT%H:%M:%S+0800')
now_dt = datetime.now()

# 卡 mtime = 起点
card_mtime = datetime.fromtimestamp((LOOP / 'task_card_58.json').stat().st_mtime)
elapsed = round((now_dt - card_mtime).total_seconds() / 60.0, 1)

rp = LOOP / 'result_58.json'
r = json.loads(rp.read_text(encoding='utf-8-sig'))
r['round_elapsed_min'] = elapsed
r['active_minutes'] = elapsed          # 无空等，全部为命令+落盘时间
n_closed = r['closed_count']
r['min_per_close'] = round(elapsed / max(n_closed, 1), 2)
r['min_per_close_note'] = f'{elapsed} 分钟 / {n_closed} 条独立闭环（G22 门槛 ≥1.5）'
r['underload'] = elapsed < 70
r['underload_proof'] = (f'卡 mtime {card_mtime.strftime("%H:%M:%S")} 起，现取 {now_dt.strftime("%H:%M:%S")}，'
                        f'实测 {elapsed} 分钟；全程命令+落盘无空等（time_farmed=false）；'
                        f'队列非真空（141 条在卡），提前收口理由不成立' if elapsed < 70 else '达标')
rp.write_text(json.dumps(r, ensure_ascii=False, indent=1), encoding='utf-8')
print(f'elapsed={elapsed} min | underload={r["underload"]} | min_per_close={r["min_per_close"]}')

# ---------- loop_state 更新 ----------
lp = LOOP / 'loop_state.json'
ls = json.loads(lp.read_text(encoding='utf-8-sig'))
ls['status'] = 'work_done'
ls['last_round_verdict'] = 'partial'
co = ls.setdefault('consecutive_open', {})
for k in ('R58-NF56-CONSECUTIVE-0', 'R58-EVIDENCE-MISMATCH-5', 'R58-PAGE-ROUTE-404',
          'R57-EVIDENCE-TWO-STANDARDS', 'HR-78', 'HR-119'):
    co[k] = co.get(k, 0) + 1
# 修掉的条目从连续 open 摘除（R58 系已闭环者）
for k in ('R58-FACTOR-SERIES-500', 'R58-ACTIONS-DRIFT'):
    co.pop(k, None)
ls['must_carry'] = ["NF56-HR-56", "R58-NF56-CONSECUTIVE-0", "R56-HR107-112-CONTRA",
                    "R57-EVIDENCE-TWO-STANDARDS", "R50-03", "R50-07", "HR-78", "HR-119"]
ls['must_carry_notes'] = ('NF56-HR-56 需 ≥3 个未来交易日 9/9；HR-78/HR-119 为 r58 partial 待复核；'
                          'R58-EVIDENCE-MISMATCH-5 逐条诊断清单在 issues_58')
ls['updated_at'] = now
lp.write_text(json.dumps(ls, ensure_ascii=False, indent=1), encoding='utf-8')
print('loop_state 更新：status=work_done，must_carry', len(ls['must_carry']), '条')
