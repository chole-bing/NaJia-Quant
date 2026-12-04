# -*- coding: utf-8 -*-
"""r58 收尾⑤：must_carry 承带条目补进 issues_58（P12/G17 端到端兑现）。"""
import json
from datetime import datetime
from pathlib import Path

LOOP = Path('state/loop')
now = datetime.now().strftime('%Y-%m-%dT%H:%M:%S+0800')

CARRY = {
    "NF56-HR-56": ("blocker", "承 HR-95 停轮线系 / r56 立卡：日更九步连续 3 个交易日 status==ok。P06 机判 consecutive_ok_days=0（12-03 诚实 skip 2 步、12-04 factors rc=4 源侧无当日数据），结构上需 ≥3 个未来交易日，一轮造不出来。验收原文见 human_rulings HR-56/卡 NF56-HR-56。"),
    "R56-HR107-112-CONTRA": ("major", "承 r56：HR-107~112 六条 applied=true 但 evidence by_status=not_implemented_yet 自相矛盾。r58 已回写 HR-111/112 为 implemented（带 runtime 证据）并把 5 条中文伪命令换成可执行等价命令 exit=0（HR-107/108/110/111/112，见 _r58_runtime_equiv.json）；HR-109 本就 applied=false（诚实）。待复核后本条可收敛。"),
    "R57-EVIDENCE-TWO-STANDARDS": ("major", "承 r57：严口径 28 条 declared（有 cmd 文本未实跑 exit）。r58 实跑 verify_applied_runtime：reproduced 36 / mismatch 10（5 条伪命令已修，5 条状态漂移 → R58-EVIDENCE-MISMATCH-5 承接）。"),
    "R50-03": ("major", "承 r50：调度互斥（automation 每小时触发 vs 105 分钟时间盒结构性冲突 / G25 WARN 根因）。等老板二选一裁定。"),
    "R50-07": ("major", "承 r50：L2 check.py sha ≠ 人工基线，基线重签等老板裁定。"),
    "HR-78": ("major", "承 r57/TASK-8：四页最小可用路径。r58 交付四页自检+反例+截图+区间真重算+启动实弹回执（check_pages_usable exit=0），记 partial_progress 待独立复核；未验：a/stop 实弹、物理改名级反例。"),
    "HR-119": ("major", "承 r52 PARAMS-PAGE-GAP：参数六段说明书。r58 实测页面级六段+箭头全通（含运行证据）、gen --check 真红复绿；文档层 51 条 name_cn/runtime 待人工撰写，记 partial_progress 待复核。"),
}
ip = LOOP / 'issues_58.json'
idoc = json.loads(ip.read_text(encoding='utf-8-sig'))
have = {i['id'] for i in idoc['issues']}
added = 0
for k, (sev, claim) in CARRY.items():
    if k in have:
        continue
    idoc['issues'].append({
        "id": k, "severity": sev, "area": "must_carry 承带",
        "claim": claim, "evidence": "见各轮 issues 与 human_rulings 原文；r58 的处置进度已写进 claim",
        "criterion": "各自裁定/issue 原验收", "status": "open", "carried_in": "r58",
    })
    added += 1
idoc['updated_at'] = now
ip.write_text(json.dumps(idoc, ensure_ascii=False, indent=1), encoding='utf-8')
print('issues_58 补承带', added, '条 → 共', len(idoc['issues']))
