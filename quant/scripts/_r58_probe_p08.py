# -*- coding: utf-8 -*-
"""r58 收尾⑥：P08 红立账 + a/run 回执入账 + 终值回填。"""
import json
from datetime import datetime
from pathlib import Path

LOOP = Path('state/loop')
now = datetime.now().strftime('%Y-%m-%dT%H:%M:%S+0800')

# issues_58：P08 红立账（探针红必须立 PROBE 条目，G12/P30）
ip = LOOP / 'issues_58.json'
idoc = json.loads(ip.read_text(encoding='utf-8-sig'))
have = {i['id'] for i in idoc['issues']}
if 'PROBE-P08' not in have:
    idoc['issues'].append({
        "id": "PROBE-P08",
        "severity": "blocker",
        "area": "日更 · f_daily 缺最新已收盘交易日（源侧滞后，非代码故障）",
        "claim": ("16:00 实弹 a/run（job a-run-20261204-160009-af90，exit=1 回执在案）：factors 步 guard rc=4 拒绝——"
                  "请求 end=2026-12-04 但源产出末日 2026-12-03，缺 1 个交易日。guard 判据「少一行就是假成功」是正确行为；"
                  "中午 12:09 与傍晚 16:02 两次被拦，源侧 ETF 日线当日数据在收盘后仍未发布。P08 判 RED 属诚实现状。"),
        "evidence": ("作业回执：/api/job/a-run-20261204-160009-af90 status=failed exit=1（argv/log_tail 全存）；"
                     "run_trace：state/run_trace/RUN-20261204-160206.json（9 步追踪已落盘）；"
                     "state/pipeline/2026-12-04.json ok=6 failed=1 skipped=2"),
        "criterion": "源侧发布 2026-12-04 日线后重跑 a/run → P08 GREEN；若源持续当日不发布则升格给老板裁定 P08 阈值口径（T+15:30 vs 源发布时刻）",
        "status": "open", "created_in": "r58",
    })
    idoc['updated_at'] = now
ip.write_text(json.dumps(idoc, ensure_ascii=False, indent=1), encoding='utf-8')
print('issues_58：PROBE-P08 立账 → 共', len(idoc['issues']))

# result_58 终值
rp = LOOP / 'result_58.json'
r = json.loads(rp.read_text(encoding='utf-8-sig'))
card_mtime = datetime.fromtimestamp((LOOP / 'task_card_58.json').stat().st_mtime)
now_dt = datetime.now()
elapsed = round((now_dt - card_mtime).total_seconds() / 60.0, 1)
r['round_elapsed_min'] = elapsed
r['active_minutes'] = elapsed
r['min_per_close'] = round(elapsed / max(r['closed_count'], 1), 2)
r['min_per_close_note'] = f'{elapsed} 分钟 / {r["closed_count"]} 条独立闭环'
r['underload'] = elapsed < 70
r['underload_proof'] = f'卡 mtime {card_mtime.strftime("%H:%M:%S")}，现取 {now_dt.strftime("%H:%M:%S")}，实测 {elapsed} 分钟；全程命令+落盘'
r['probe'] = {"red": 1, "blocked": 0, "green": 36,
              "note": "P08 RED=源侧滞后诚实现状（PROBE-P08 已立账，a/run 实弹回执 exit=1 在案）；P12 曾红已修绿；其余 36 GREEN"}
r['updated_at'] = now
rp.write_text(json.dumps(r, ensure_ascii=False, indent=1), encoding='utf-8')
print(f'result_58 终值：elapsed={elapsed} underload={r["underload"]} probe red=1')

# loop_state
lp = LOOP / 'loop_state.json'
ls = json.loads(lp.read_text(encoding='utf-8-sig'))
co = ls['consecutive_open']
co['PROBE-P08'] = co.get('PROBE-P08', 0) + 1
ls['must_carry'].append('PROBE-P08') if 'PROBE-P08' not in ls['must_carry'] else None
ls['updated_at'] = now
lp.write_text(json.dumps(ls, ensure_ascii=False, indent=1), encoding='utf-8')
print('loop_state：PROBE-P08 入账')
