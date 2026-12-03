import json, datetime, pathlib, subprocess

Q = pathlib.Path('.').resolve()
SD = Q / 'state' / 'loop'
PYE = str(Q / '.venv' / 'Scripts' / 'python.exe')
now = datetime.datetime.now().astimezone().isoformat(timespec='seconds')

# ---- evidence: HR-43 机检（真跑，真红，不洗） ----
cp = subprocess.run([PYE, 'scripts/audit_human_rulings.py', '--check'], cwd=str(Q),
                    capture_output=True, text=True, encoding='utf-8', errors='replace')
out = (cp.stdout or '') + (cp.stderr or '')
evp = SD / 'evidence_r53.json'
ev = json.loads(evp.read_text(encoding='utf-8-sig'))
ev['hr43_audit'] = {
    'note': 'HR-43 机检：applied 裁定的凭据与三态销账（本轮真跑，exit=1，红条如实带回，不改账消红）',
    'cmd': 'python scripts/audit_human_rulings.py --check',
    'exit_code': cp.returncode, 'stdout_tail': out[-1500:],
}
ev['collected_at'] = now
evp.write_text(json.dumps(ev, ensure_ascii=False, indent=1), encoding='utf-8')
print('hr43 exit', cp.returncode)

# ---- issues: 加一条 open ----
ip = SD / 'issues_53.json'
iss = json.loads(ip.read_text(encoding='utf-8-sig'))
ids = {i['id'] for i in iss['issues']}
if 'HR43-STATUS-GAP' not in ids:
    iss['issues'].append({
        "id": "HR43-STATUS-GAP", "severity": "major", "area": "裁定册 · HR-43 销账",
        "claim": "scripts/audit_human_rulings.py --check 实测 75 条违规：C1 applied_by 为空 / C2 updated_at 早于 applied_at / C3 applied=true 但抽不出 cmd+out / C4 未闭环 status 不在 {done,partial,not_done}",
        "evidence": "evidence_r53.json#hr43_audit",
        "criterion": "HR-43：applied=false 的裁定逐条 done/partial/not_done 三选一，且每条带可复跑凭据；机检 exit=0",
        "repro": "python scripts/audit_human_rulings.py --check",
        "status": "open", "escalate": "L2",
        "note": "本轮不填 applied_by（不知道是谁执行的，编一个就是假账），也不批量刷 updated_at 消红；只把 75 条如实立账，下一轮按 C1–C4 分组处理"})
    iss['new_findings_count'] = iss.get('new_findings_count', 0) + 1
iss['updated_at'] = now
ip.write_text(json.dumps(iss, ensure_ascii=False, indent=1), encoding='utf-8')

# ---- recheck ----
rp = SD / 'recheck_53.json'
rc = json.loads(rp.read_text(encoding='utf-8-sig'))
if 'HR43-STATUS-GAP' not in {i['id'] for i in rc['items']}:
    rc['items'].append({"id": "HR43-STATUS-GAP", "verdict": "still_open",
                        "note": "机检 75 条违规，本轮只立账未销；不许当已修"})
rc['checked_at'] = now
rp.write_text(json.dumps(rc, ensure_ascii=False, indent=1), encoding='utf-8')

# ---- result: 刷新 elapsed / probe / 备注 ----
resp = SD / 'result_53.json'
res = json.loads(resp.read_text(encoding='utf-8-sig'))
start = datetime.datetime.fromisoformat("2026-12-03T15:23:48+08:00")
elapsed = round((datetime.datetime.fromisoformat(now) - start).total_seconds() / 60, 1)
res['generated_at'] = now
res['round_elapsed_min'] = elapsed
res['active_minutes'] = elapsed
res['time_box_overrun_min'] = round(max(0.0, elapsed - 105), 1)
res['min_per_close'] = round(elapsed / res['closed_count'], 2)
res['probe'] = {"total": 23, "green": 23, "red": [], "blocked": 0,
                "note": "全量重跑 23/23 GREEN（含段二新增 P23），exit=0"}
res['elapsed_windows'][-1]['to'] = now
res['elapsed_windows'][-1]['min'] = round(elapsed - 58.5, 1)
res['not_reached'] = [
    "HR43-STATUS-GAP：75 条裁定凭据/三态缺口，本轮只立账（不编 applied_by、不刷 updated_at 消红）",
    "CHECK-LEDGERS-NOEV：抽验发现 closed 无凭据，待裁",
]
resp.write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding='utf-8')
print('elapsed', elapsed, 'closed', res['closed_count'], 'eq', res['equivalent_closed'],
      'min_per_close', res['min_per_close'])
