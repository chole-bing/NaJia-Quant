# -*- coding: utf-8 -*-
"""r58 收尾：写 issues_58.json（本立本修三条）。"""
import json
from pathlib import Path

now = '2026-12-04T15:42:00+0800'
issues = [
    {
        "id": "R58-FACTOR-SERIES-500",
        "severity": "blocker",
        "area": "UI · 因子分析明细接口上线即坏",
        "claim": ("/api/factor/series 自上线以来从未成功过一次：server 对路由统一 fn(params,payload) 约定，"
                  "series 原签名 series(factor,window,horizon,tail) 把 params dict 当 factor 收下 → "
                  "'factor not in f.columns' 抛 TypeError: unhashable type: 'dict'（HTTP 500）。模块存在≠已接线，且接线即坏。"),
        "evidence": ("修复后实测：?factor=f_total&tail=5 → ok=true 5 行真实值+双真源 provenance；"
                     "?factor=NOT_EXIST → ok=false 'f_daily 无列'；缺参 → ok=false 带示例 URL。"
                     "固化 scripts/selftest_factor_series.py 8/8 PASS exit=0；check_pages_usable.py 五页自检 exit=0。"),
        "criterion": "series 正常/反例/缺参三态全部诚实；selftest 8/8；可复跑命令 exit=0",
        "status": "fixed_r58",
        "fixed_in": "r58",
        "created_in": "r58",
    },
    {
        "id": "R58-ACTIONS-DRIFT",
        "severity": "blocker",
        "area": "控制台 · API 与 CLI 两套判据打架",
        "claim": ("HR-72 的 13 动作「能不能点」存在两张表：scripts/check_actions.py 判 b/package 前置不满足（ALL_OFFICIAL），"
                  "ui/api/jobs.preflight 只查锁判 free —— 控制台显示可点、点下去 409。与 preflight_all docstring 承诺的"
                  "「同一张表」不符（HR-78 控制台 must_do 的直接违反）。"),
        "evidence": ("修复：jobs.preflight_all 复用 check_actions.probe（lazy import，导入失败显式 ok=false 不静默降级）。"
                     "HTTP /api/actions/preflight 实测 b/package 行 blocked_reason='前置不满足（ALL_OFFICIAL）：b/packages 下 1 个包全部已是 official…'，"
                     "与 CLI 逐字一致；控制台页截图 r58_admin.png 该行可见。备份 ui/api/_bak_jobs_*.py。"),
        "criterion": "API 与 CLI 同源同判据；HTTP 返回含前置原因行；页面渲染可见",
        "status": "fixed_r58",
        "fixed_in": "r58",
        "created_in": "r58",
    },
    {
        "id": "R58-NF56-CONSECUTIVE-0",
        "severity": "major",
        "area": "日更 · 连续全 ok 天数为 0",
        "claim": ("P06 机判 consecutive_ok_days=0：12-03 有 2 步诚实 skip（采集步只服务当日）、12-04 factors rc=4"
                  "（源侧无当日数据，诚实拦截）。NF56-HR-56 要求连续 3 个交易日 9/9，结构上需 ≥3 个未来交易日，一轮造不出来。"),
        "evidence": ("P06 GREEN（缺口已登记）但 consecutive=0；12-04 factors failed 是数据源侧无当日数据的正确拒绝，不是故障。"
                     "f_daily 最新=2026-12-03。"),
        "criterion": "等连续 3 个交易日 status 全 ok（P06 consecutive_ok_days≥3）后按 NF56-HR-56 原验收闭环",
        "status": "open",
        "created_in": "r58",
    },
]
doc = {"round": 58, "generated_at": now, "updated_at": now, "issues": issues}
Path('state/loop/issues_58.json').write_text(json.dumps(doc, ensure_ascii=False, indent=1), encoding='utf-8')
print('issues_58.json 写入', len(issues), '条')
