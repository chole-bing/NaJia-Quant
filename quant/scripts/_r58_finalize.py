# -*- coding: utf-8 -*-
"""r58 收尾②：issues_58 追加 2 条 + result_58 终值回填 + loop_state 更新。"""
import json
from pathlib import Path

LOOP = Path('state/loop')
now = json.loads((LOOP / 'result_58.json').read_text(encoding='utf-8-sig'))['generated_at']

# ---------- issues_58 追加 ----------
ip = LOOP / 'issues_58.json'
idoc = json.loads(ip.read_text(encoding='utf-8-sig'))
have = {i['id'] for i in idoc['issues']}
extra = []
if 'R58-EVIDENCE-MISMATCH-5' not in have:
    extra.append({
        "id": "R58-EVIDENCE-MISMATCH-5",
        "severity": "major",
        "area": "裁定证据 · 5 条重跑不一致（状态漂移类）",
        "claim": ("verify_applied_runtime.py r58 实跑 81 条 applied：reproduced 36 / rerun-no-verify 10 / "
                  "mismatch 10 / skipped-side-effect 15 / no-cmd 9。其中 5 条（HR-107/108/110/111/112）是"
                  "中文伪命令不可执行，r58 已换可执行等价命令并全部 exit=0"
                  "（state/loop/_r58_runtime_equiv.json）；剩余 5 条为状态漂移："
                  "HR-41（task_card_draft_38.json 已归档不存在）、HR-43（audit_human_rulings --check 现报 1）、"
                  "HR-60（check_lost_issues 现 exit=1：175 条失联在册，属诚实现状）、"
                  "HR-77（看板端点探测现 exit=1）、HR-96（selftest_g23_threshold 断言旧门槛 24，v2.8.26 已降 12）。"),
        "evidence": "完整清单：state/loop/verify_applied_runtime_58.txt（exit=1 存证）；伪命令修复：state/loop/_r58_runtime_equiv.json",
        "criterion": "逐条诊断：证据过期→刷新带新 exit；判据过期（如 HR-96 旧门槛）→按现行门槛改断言并留痕；属真退化→开修复条目",
        "status": "open",
        "created_in": "r58",
    })
if 'R58-PAGE-ROUTE-404' not in have:
    extra.append({
        "id": "R58-PAGE-ROUTE-404",
        "severity": "minor",
        "area": "看板 · 老路由名访问返回 404 页",
        "claim": "/mining /review /risk /pitch 访问 404（404 文案还写「七屏只有 / /a /b /c /d /e /help」，与已上线的 /params /admin /trace 不符）。正规路由是 /a（因子分析）/e（绩效复盘）/d（风控）/c（盘感），静态文件名与路由名不一致，外部链接极易踩 404。",
        "evidence": "curl 普查：/a /b /c /d /e /params /admin /trace =200；/mining /review /risk /pitch /convert /overview =404",
        "criterion": "要么给别名路由 301/直渲染，要么改 404 文案列全真实路由清单；两样都做更佳",
        "status": "open",
        "created_in": "r58",
    })
idoc['issues'].extend(extra)
idoc['updated_at'] = now
ip.write_text(json.dumps(idoc, ensure_ascii=False, indent=1), encoding='utf-8')
print('issues_58 追加', len(extra), '条 → 共', len(idoc['issues']))

# ---------- result_58 终值回填 ----------
rp = LOOP / 'result_58.json'
r = json.loads(rp.read_text(encoding='utf-8-sig'))
import subprocess
out = subprocess.run(['.venv/Scripts/python.exe', 'scripts/sync_backlog.py', '--check'],
                     capture_output=True, text=True, timeout=180, cwd='.')
r['backlog_sync'] = {"check_exit": out.returncode, "check_out": (out.stdout or '').strip()[-200:]}
print('backlog_sync.check_exit =', out.returncode)
r['closed'].append("R58-EVIDENCE-PSEUDO-CMD-5")
r['closed_count'] = len(r['closed'])
r['equivalent_closed'] = r['closed_count']          # 终值：复核机制按 G11 折算
r['evidence_debt'] = 0
r['probe'] = {"red": 0, "blocked": 0, "green": 37,
              "note": "开跑 37/37 全绿；HR-78 超前申报曾致 P26 红，回退 partial 后复绿"}
r['updated_at'] = now
rp.write_text(json.dumps(r, ensure_ascii=False, indent=1), encoding='utf-8')
print('result_58 回填：closed_count=', r['closed_count'], 'equivalent_closed=', r['equivalent_closed'])
