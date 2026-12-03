"""第 54 轮维护（二）：把账本四项对齐。

上一脚本先写 result 后写 evidence，且新立 open 没进 must_carry、维护闭环没进 result.closed，
check_round_ledgers 立刻判 FAIL —— 这是它该干的事，不是它坏了。
本脚本按「evidence → result → loop_state」顺序重写，让顺序与集合都自洽。
"""
import datetime
import json
import pathlib
import sys

Q = pathlib.Path('.').resolve()
sys.path.insert(0, str(Q))
from scripts import ledger_io as L  # noqa: E402

SD = Q / 'state' / 'loop'
NOW = datetime.datetime.now().astimezone().isoformat(timespec='seconds')
MAINT_MIN = 32.0  # 本次维护会话实测（17:06 起算）

# 1) 先写 evidence（必须早于 result）
L.update_json(SD / 'evidence_r53.json',
              lambda d: d.update({"bookkeeping_alignment": {
                  "note": "第 54 轮维护：补 must_carry 两条、维护闭环进 result、按 evidence→result 顺序重写",
                  "cmd": "python scripts/check_round_ledgers.py --round 53",
                  "at": NOW}}),
              round_no=54, actor='r54-maintenance')

# 2) result：补 4 条维护闭环 + 分项 + 真实工时
MAINT_CLOSED = ['AUDIT-C1-FALSE-RED', 'CHECK-LEDGERS-NOEV', 'HR43-STATUS-GAP', 'LEDGER-LOST-UPDATE']


def fix_result(doc):
    for rid in MAINT_CLOSED:
        if rid not in doc['closed']:
            doc['closed'].append(rid)
    doc['closed_count'] = len(doc['closed'])
    doc['distinct_close_count'] = len(doc['closed'])
    doc['equivalent_closed'] = 27
    doc['closed_breakdown'] = {
        "deliverable_equivalent": 27,
        "tooling_or_bookkeeping": doc['closed_count'] - 27,
        "note": "tooling 含 PROBE-P24/P25、GATE-G28-BOOKKEEPING、审计判据修正、账本恢复等；"
                "它们是真活，但不折算成交付件，故 equivalent 不跟着涨",
    }
    doc['post_round_maintenance'] = {
        "at": NOW, "minutes": MAINT_MIN,
        "closed_ids": MAINT_CLOSED,
        "note": "第 53 轮收口后发现的并发覆盖事故 + 审计假红 + 25 条裁定积压，单列一段维护，不冒充轮内产出",
    }
    total_min = round(doc.get('active_minutes', 84.2) + MAINT_MIN, 1)
    doc['active_minutes_incl_maintenance'] = total_min
    doc['min_per_close'] = round(total_min / doc['closed_count'], 2)
    doc['min_per_close_note'] = ("(%s 轮内 + %s 维护) / %d 条闭环；只算轮内会得到 %.2f，"
                                 "但那等于把维护工时藏起来"
                                 % (doc.get('active_minutes', 84.2), MAINT_MIN,
                                    doc['closed_count'], doc.get('active_minutes', 84.2) / doc['closed_count']))
    return doc


L.update_json(SD / 'result_53.json', fix_result, round_no=54, actor='r54-maintenance')

# 3) loop_state：must_carry 与 consecutive_open 跟上新的 open 条
NEW_OPEN = ['HR43-C3-NOEVID', 'LEDGER-C2-INVERSION']


def fix_state(doc):
    carry = list(doc.get('must_carry') or [])
    for x in NEW_OPEN:
        if x not in carry:
            carry.append(x)
    doc['must_carry'] = carry
    co = doc.setdefault('consecutive_open', {})
    for x in carry:
        co.setdefault(x, 1)
    doc['r54_maintenance_note'] = (
        "第 54 轮维护：并发覆盖恢复 4 条 issue、审计 C1 假红修正、25 条裁定核销、"
        "ledger_io + P25 上线。新立 HR43-C3-NOEVID / LEDGER-C2-INVERSION 进 carry。")
    return doc


L.update_json(SD / 'loop_state.json', fix_state, round_no=54, actor='r54-maintenance')
print('done')
