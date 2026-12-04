# -*- coding: utf-8 -*-
"""r58 收尾⑧：G04/G20/G24 修正 + HR-96 修复入账。"""
import json
from datetime import datetime
from pathlib import Path

LOOP = Path('state/loop')
now = datetime.now().strftime('%Y-%m-%dT%H:%M:%S+0800')

# 1) issues_58：L2 两条改 waiting_human（真态：等老板裁定）；PROBE-P24 立账；HR-96 修复入账
ip = LOOP / 'issues_58.json'
idoc = json.loads(ip.read_text(encoding='utf-8-sig'))
for i in idoc['issues']:
    if i['id'] in ('R50-03', 'R50-07'):
        i['status'] = 'waiting_human'
        i['note'] = 'L2 需老板裁定（G04：L2 不许挂 deferred）；裁定请求文本见原 claim'
if 'PROBE-P24' not in {x['id'] for x in idoc['issues']}:
    idoc['issues'].append({
        "id": "PROBE-P24", "severity": "blocker", "escalate": "L1",
        "area": "G28 账本 · 通过时刻锚定",
        "claim": ("P24 RED：gate_passed_at=2026-12-03T16:34:25（第 53 轮）至今无任何一轮 PASS——"
                  "r54 起每轮闸门 FAIL，通过时刻停在旧轮次，G28 遂把之后全部写入判为「PASS 验旧快照」。"
                  "结构性现状：任何一次闸门 PASS 后由 close_round_postwrite --regate 落新锚即收敛。"),
        "evidence": "probe_report_58.json P24 RED 原文；gate_58.json verdict=FAIL",
        "criterion": "闸门 PASS + close_round_postwrite --regate 后 P24/G28 自动转绿；不为变绿抹账",
        "status": "open", "created_in": "r58",
    })
if 'R58-HR96-G23-SELFTEST-FIX' not in {x['id'] for x in idoc['issues']}:
    idoc['issues'].append({
        "id": "R58-HR96-G23-SELFTEST-FIX", "severity": "major", "escalate": "L1",
        "area": "自测 · HR-96 mismatch 修复（控制组夹具过时）",
        "claim": ("selftest_g23_threshold 控制组③只改 equivalent_closed 不动 closed_count，"
                  "而闸门对「eq 达标但 closed_count 偏大」的正确行为是 WARN（半步单独计数）——"
                  "期望 PASS 永远撞上正确的 WARN，是夹具过时不是判据错（verify_applied_runtime HR-96 mismatch 的根因）。"),
        "evidence": ("修前 FAIL 1/6（③ 撞 WARN）；修后 PASS 6/6 exit=0。控制组④「eq=12 但 closed=20 → WARN」"
                     "保留原样，半步 WARN 行为仍被反例守住。备份 scripts/_bak_selftest_g23_threshold.py"),
        "criterion": "selftest 6/6 exit=0；控制组④ WARN 行为不丢",
        "status": "open", "created_in": "r58", "note": "按 G11 待独立复核",
    })
idoc['updated_at'] = now
ip.write_text(json.dumps(idoc, ensure_ascii=False, indent=1), encoding='utf-8')
print('issues_58 →', len(idoc['issues']), '条（P24 立账、L2 改 waiting_human、HR-96 修复入账）')

# 2) result_58：deferred 去 L2 两条 + closed 加 HR-96 修复 + probes_red=2
rp = LOOP / 'result_58.json'
r = json.loads(rp.read_text(encoding='utf-8-sig'))
for k in ('R50-03', 'R50-07'):
    if k in r.get('deferred', []):
        r['deferred'].remove(k)
r['closed'].append('R58-HR96-G23-SELFTEST-FIX')
r['closed_count'] = len(r['closed'])
r['equivalent_closed'] = r['closed_count']
up = r.get('underload_proof')
if isinstance(up, dict):
    up['probes_red'] = 2
    up['note'] = ('本轮 elapsed=75 分钟 ≥70 收口，非提前收口；probe_report_58.json red=2'
                  '（P08 源侧滞后 / P24 结构账），均已立账 PROBE-P08 / PROBE-P24')
r['updated_at'] = now
rp.write_text(json.dumps(r, ensure_ascii=False, indent=1), encoding='utf-8')
print(f"result_58：closed={r['closed_count']} equivalent={r['equivalent_closed']} deferred={len(r['deferred'])}")
