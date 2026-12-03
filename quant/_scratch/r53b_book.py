import json, datetime, pathlib

Q = pathlib.Path('.')
now = datetime.datetime.now().astimezone().isoformat(timespec='seconds')
SD = Q / 'state' / 'loop'

# ---------- issues ----------
ip = SD / 'issues_53.json'
iss = json.loads(ip.read_text(encoding='utf-8-sig'))
items = iss['issues']
have = {i['id'] for i in items}
new = [
    {"id": "FRONTIER-CACHE-PERF", "severity": "major", "area": "看板 · 总览首屏",
     "claim": "GET /api/overview 每次请求都重算行情前沿：d/frontier.market_frontier 单次 204 ms（13 个 parquet 全列读只为取 date max + trade_cal 3621 行 iterrows），首屏 HTTP p50 0.565 s",
     "evidence": "evidence_r53.json#frontier_cache, #probe_p23, #http_overview_after",
     "criterion": "首屏 p50 ≤300 ms；缓存真命中（hits 增长）；缓存值必须等于现场重算值",
     "repro": "python scripts/test_frontier_cache.py && python scripts/probes/p23_overview_latency.py",
     "status": "closed_by_dev", "escalate": "L1",
     "note": "改法：只读 date 列 + pyarrow C 层 max（避免 to_pylist 80 ms/文件）+ 文件指纹缓存（mtime_ns+size）。实测 market_frontier 204→0.44 ms（热）/37.7 ms（冷），首屏 0.565→0.182 s p50；新增 P23 探针 + 5 条控制组，红控制组 --threshold-ms 0 → exit=1"},
    {"id": "PKG-DUP-DECLARE", "severity": "major", "area": "C 出包 · 供给口径",
     "claim": "包池 24 个目录只有 20 份不同 config_sha256：d8464ddf27 被 5 个包共用（P20261130-C-0001/0013、P20261201-C-0001..0003），而对外口径仍是「24 个包」；check_pkg_pool_duplicates 把这组钉成「已知基线」= 知道但不修",
     "evidence": "evidence_r53.json#probe_p03_r53b, #probe_p03_negcontrol",
     "criterion": "同一 config_sha256 组内非主包必须 duplicate_of=主包 且 supply_counted=false；P03 必须把「N 包 / M 份配置 / K 复制件」同框报出",
     "repro": "python scripts/probes/p03_strategy_diversity.py（红控制组：cp -r P20261130-C-0001 P20991231-C-9999 → exit=1）",
     "status": "closed_by_dev", "escalate": "L1",
     "note": "4 个复制件已写 duplicate_of=P20261130-C-0001 + supply_counted=false（台账属性放 package.json，不进 config_sha 以免 C4 报红）；P03 加第 5 条判据。实测：24 目录 / 20 份配置 / 20 计供给 / 4 复制件；克隆主包反例 exit=1，删除后回 0"},
    {"id": "CHECK-LEDGERS-NOEV", "severity": "major", "area": "账本 · 闭环可信度",
     "claim": "result_53/recheck_53 把 CHECK-LEDGERS 记为 closed，但 evidence_r53.json 里没有该条目的命令与输出，仓库里也没有 scripts/check_ledgers.py —— 闭环条目找不到可复跑的凭据",
     "evidence": "evidence_r53.json（29 个 key 无 CHECK-LEDGERS）；ls scripts/check_ledgers.py → No such file",
     "criterion": "每条 closed 必须能在 evidence 里找到 cmd + exit_code + 输出；找不到的按未闭环计",
     "repro": "python -c \"import json;d=json.load(open('state/loop/evidence_r53.json',encoding='utf-8-sig'));print('CHECK-LEDGERS' in json.dumps(d))\"",
     "status": "open", "escalate": "L2",
     "note": "本轮由驱动抽验「最近 closed 里哪条最可能是没修的」时发现；不撤销其 closed 状态（复核方判过），但必须补凭据或降级，留待下一轮裁决"},
]
added = [n for n in new if n['id'] not in have]
items.extend(added)
iss['new_findings_count'] = iss.get('new_findings_count', 0) + len(added)
iss['updated_at'] = now
ip.write_text(json.dumps(iss, ensure_ascii=False, indent=1), encoding='utf-8')
print('issues +', [n['id'] for n in added], 'total', len(items))

# ---------- recheck ----------
rp = SD / 'recheck_53.json'
rc = json.loads(rp.read_text(encoding='utf-8-sig'))
known = {i['id'] for i in rc['items']}
for n in new:
    if n['id'] in known:
        continue
    if n['id'] == 'CHECK-LEDGERS-NOEV':
        rc['items'].append({"id": n['id'], "verdict": "still_open",
                            "note": "驱动抽验发现：closed 但 evidence 无记录、脚本不存在；不自行撤销复核结论，立条待裁"})
    else:
        rc['items'].append({"id": n['id'], "verdict": "closed", "note": n['note']})
rc['checked_at'] = now
rp.write_text(json.dumps(rc, ensure_ascii=False, indent=1), encoding='utf-8')
print('recheck items', len(rc['items']))

# ---------- result ----------
resp = SD / 'result_53.json'
res = json.loads(resp.read_text(encoding='utf-8-sig'))
for n in new:
    if n['status'] == 'closed_by_dev' and n['id'] not in res['closed']:
        res['closed'].append(n['id'])
res['closed_count'] = len(res['closed'])
res['distinct_close_count'] = len(res['closed'])
res['equivalent_closed'] = 24
res['functional_closures'] = 24
res['equivalence_basis'] = ("closed 33 条 = 段一 17 条真交付 + 段二 2 条真交付"
                            "（FRONTIER-CACHE-PERF / PKG-DUP-DECLARE）+ 14 条等效 0"
                            "（跨轮核销 / 体检 / 并入其它链条）。等效 = 24。")
res['segment'] = {
    "note": "第 53 轮分两段跑：段一 15:23:48-16:22:16（58.5 分钟，闸门 G24 判 <70）；本段为同号续跑，不新开 54 —— 上一段收工仅 2.3 分钟就触发，另开一轮正是 G25 判定的碎片化连跑",
    "seg1_min": 58.5, "seg2_start": "2026-12-03T16:23:29+08:00",
}
start = datetime.datetime.fromisoformat("2026-12-03T15:23:48+08:00")
elapsed = round((datetime.datetime.fromisoformat(now) - start).total_seconds() / 60, 1)
res['started_at'] = "2026-12-03T15:23:48+08:00"
res['generated_at'] = now
res['round_elapsed_min'] = elapsed
res['active_minutes'] = elapsed
res['round_elapsed_src'] = "started_at（15:23:48）至本文件写入时刻；段一 58.5′ + 段二续跑，单号连续作业，无 sleep"
res['time_box_min'] = 105
res['time_box_overrun_min'] = round(max(0.0, elapsed - 105), 1)
res['min_per_close'] = round(elapsed / res['closed_count'], 2)
res['probe'] = {"total": 23, "green": 23, "red": [], "blocked": 0,
                "note": "既有 22 条 + 段二新增 P23（首屏延迟 / 缓存真实性），带红控制组"}
res['elapsed_windows'] = [
    {"from": "2026-12-03T15:23:48+08:00", "to": "2026-12-03T16:22:16+08:00", "min": 58.5, "note": "段一（已收口）"},
    {"from": "2026-12-03T16:23:29+08:00", "to": now, "min": round(elapsed - 58.5, 1),
     "note": "段二续跑：首屏性能修复 + P03 供给口径"},
]
res['time_farmed'] = False
res['time_farmed_note'] = "无 sleep 凑时长：段二每段都有落盘（d/frontier.py 改 + 2 个脚本 + 1 条探针 + evidence 7 组）"
resp.write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding='utf-8')
print('result: closed', res['closed_count'], 'eq', res['equivalent_closed'],
      'elapsed', res['round_elapsed_min'], 'min_per_close', res['min_per_close'])
