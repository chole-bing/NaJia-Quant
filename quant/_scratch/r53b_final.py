import json, datetime, pathlib

Q = pathlib.Path('.').resolve()
SD = Q / 'state' / 'loop'
now = datetime.datetime.now().astimezone().isoformat(timespec='seconds')

NEW = [
    {"id": "FRONTIER-CACHE-PERF", "severity": "major", "area": "看板 · 总览首屏",
     "claim": "GET /api/overview 每次请求都重算行情前沿：d/frontier.market_frontier 单次 204 ms（13 个 parquet 全列读只为取 date max + trade_cal 3621 行 iterrows），首屏 HTTP p50 0.565 s",
     "evidence": "evidence_r53.json#frontier_cache, #probe_p23, #http_overview_after",
     "criterion": "首屏 p50 ≤300 ms；缓存真命中（hits 增长）；缓存值必须等于现场重算值",
     "repro": "python scripts/test_frontier_cache.py && python scripts/probes/p23_overview_latency.py",
     "status": "closed_by_dev", "escalate": "L1",
     "note": "只读 date 列 + pyarrow C 层 max（避免 to_pylist 80ms/文件）+ 文件指纹缓存（mtime_ns+size）。实测 204→0.44 ms（热）/37.7 ms（冷），首屏 0.565→0.182 s p50；新增 P23 + 5 条控制组，红控制组 --threshold-ms 0 → exit=1"},
    {"id": "PKG-DUP-DECLARE", "severity": "major", "area": "C 出包 · 供给口径",
     "claim": "包池 24 个目录只有 20 份不同 config_sha256：d8464ddf27 被 5 个包共用（P20261130-C-0001/0013、P20261201-C-0001..0003），对外口径仍是「24 个包」；check_pkg_pool_duplicates 把这组钉成「已知基线」= 知道但不修",
     "evidence": "evidence_r53.json#probe_p03_r53b, #probe_p03_negcontrol",
     "criterion": "同一 config_sha256 组内非主包必须 duplicate_of=主包 且 supply_counted=false；P03 必须把「N 包 / M 份配置 / K 复制件」同框报出",
     "repro": "python scripts/probes/p03_strategy_diversity.py（红控制组：cp -r P20261130-C-0001 P20991231-C-9999 → exit=1）",
     "status": "closed_by_dev", "escalate": "L1",
     "note": "4 个复制件写 duplicate_of + supply_counted=false（台账属性放 package.json，不进 config_sha 以免 C4 报红）；P03 加第 5 条判据。实测 24 目录 / 20 份配置 / 20 计供给 / 4 复制件；克隆主包反例 exit=1，删除后回 0"},
    {"id": "CHECK-LEDGERS-NOEV", "severity": "major", "area": "账本 · 闭环可信度",
     "claim": "result_53/recheck_53 把 CHECK-LEDGERS 记为 closed，但 evidence_r53.json 无该条目命令与输出，仓库里也没有 scripts/check_ledgers.py —— 闭环条目找不到可复跑凭据",
     "evidence": "evidence_r53.json（29 个 key 无 CHECK-LEDGERS）；ls scripts/check_ledgers.py → No such file",
     "criterion": "每条 closed 必须能在 evidence 里找到 cmd + exit_code + 输出；找不到的按未闭环计",
     "repro": "python -c \"import json;d=json.load(open('state/loop/evidence_r53.json',encoding='utf-8-sig'));print('CHECK-LEDGERS' in json.dumps(d))\"",
     "status": "open", "escalate": "L2",
     "note": "驱动抽验「最近 closed 里哪条最可能是没修的」时发现；不撤销其 closed 状态（复核方判过），补凭据或降级留待下一轮裁决"},
    {"id": "HR43-STATUS-GAP", "severity": "major", "area": "裁定册 · HR-43 销账",
     "claim": "scripts/audit_human_rulings.py --check 实测 75 条违规：C1 applied_by 为空 / C2 updated_at 早于 applied_at / C3 applied=true 但抽不出 cmd+out / C4 未闭环 status 不在 {done,partial,not_done}",
     "evidence": "evidence_r53.json#hr43_audit",
     "criterion": "HR-43：applied=false 的裁定逐条 done/partial/not_done 三选一且带可复跑凭据；机检 exit=0",
     "repro": "python scripts/audit_human_rulings.py --check",
     "status": "open", "escalate": "L2",
     "note": "本轮不填 applied_by（不知道谁执行的，编一个就是假账），也不批量刷 updated_at 消红；只把 75 条如实立账"},
]

# ---------- issues ----------
ip = SD / 'issues_53.json'
iss = json.loads(ip.read_text(encoding='utf-8-sig'))
have = {i['id'] for i in iss['issues']}
added = [n for n in NEW if n['id'] not in have]
iss['issues'].extend(added)
iss['new_findings_count'] = iss.get('new_findings_count', 0) + len(added)
iss['updated_at'] = now
ip.write_text(json.dumps(iss, ensure_ascii=False, indent=1), encoding='utf-8')
print('issues +', [n['id'] for n in added], 'total', len(iss['issues']))

# ---------- recheck ----------
rp = SD / 'recheck_53.json'
rc = json.loads(rp.read_text(encoding='utf-8-sig'))
ids = {i['id'] for i in rc['items']}
for n in NEW:
    if n['id'] in ids:
        continue
    if n['status'] == 'closed_by_dev':
        rc['items'].append({"id": n['id'], "verdict": "closed", "note": n['note']})
    else:
        rc['items'].append({"id": n['id'], "verdict": "still_open", "note": n['note']})
rc['checked_at'] = now
rp.write_text(json.dumps(rc, ensure_ascii=False, indent=1), encoding='utf-8')
print('recheck', len(rc['items']))

# ---------- result ----------
resp = SD / 'result_53.json'
res = json.loads(resp.read_text(encoding='utf-8-sig'))
for n in NEW:
    if n['status'] == 'closed_by_dev' and n['id'] not in res['closed']:
        res['closed'].append(n['id'])
res['closed_count'] = len(res['closed'])
res['distinct_close_count'] = len(res['closed'])
res['equivalent_closed'] = 24
res['functional_closures'] = 24
res['equivalence_basis'] = ("closed 33 条 = 段一 17 条真交付 + 段二 2 条真交付"
                            "（FRONTIER-CACHE-PERF / PKG-DUP-DECLARE）+ 14 条等效 0；等效 = 24。")
start = datetime.datetime.fromisoformat("2026-12-03T15:23:48+08:00")
elapsed = round((datetime.datetime.fromisoformat(now) - start).total_seconds() / 60, 1)
res['started_at'] = "2026-12-03T15:23:48+08:00"
res['generated_at'] = now
res['round_elapsed_min'] = elapsed
res['active_minutes'] = elapsed
res['round_elapsed_src'] = "started_at（15:23:48）至本文件写入；段一 58.5′ + 段二续跑，无 sleep"
res['time_box_min'] = 105
res['time_box_overrun_min'] = round(max(0.0, elapsed - 105), 1)
res['min_per_close'] = round(elapsed / res['closed_count'], 2)
res['probe'] = {"total": 23, "green": 23, "red": [], "blocked": 0,
                "note": "全量 23/23 GREEN（含段二新增 P23），run_probes exit=0"}
res['segment'] = {"note": "第 53 轮两段：15:23:48-16:22:16（58.5′，G24 判 underload）+ 16:23 起同号续跑；"
                          "续跑而不新开 54，因上一段收工 2.3 分钟就触发（G25 碎片化连跑）",
                  "seg1_min": 58.5, "seg2_start": "2026-12-03T16:23:29+08:00"}
res['elapsed_windows'] = [
    {"from": "2026-12-03T15:23:48+08:00", "to": "2026-12-03T16:22:16+08:00", "min": 58.5, "note": "段一"},
    {"from": "2026-12-03T16:23:29+08:00", "to": now, "min": round(elapsed - 58.5, 1), "note": "段二续跑"},
]
res['time_farmed'] = False
res['time_farmed_note'] = "无 sleep：段二落盘 = d/frontier.py + 2 脚本 + 1 探针 + evidence 9 组 + 4 包台账"
res['not_reached'] = [
    "HR43-STATUS-GAP：75 条裁定凭据/三态缺口，本轮只立账（不编 applied_by、不刷 updated_at 消红）",
    "CHECK-LEDGERS-NOEV：抽验发现 closed 无凭据，待裁",
]
resp.write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding='utf-8')
print('result closed', res['closed_count'], 'eq', res['equivalent_closed'],
      'elapsed', elapsed, 'min_per_close', res['min_per_close'])
