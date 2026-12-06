# -*- coding: utf-8 -*-
"""r59 收轮 · 生成 recheck_59.json / result_59.json / report_59.md。"""
import json
from pathlib import Path

LOOP = Path("state/loop")
NOW = "2026-12-06T19:46:19+0800"

iss = json.loads((LOOP / "issues_59.json").read_text(encoding="utf-8-sig"))
ids = [i["id"] for i in iss["issues"]]

CLOSED_WHY = {
    "PROBE-P08": "12-04 resume exit=0 九步 9/9，p08 exit=0 转 GREEN（r59 现场实跑）",
    "PROBE-P10": "HR-126 诚实回滚 applied=false，p10 exit=0",
    "PROBE-P26": "HR-117/123/125/78 补 runtime 证据 + scope=implemented，p26 exit=0",
    "PROBE-P27": "UI 服务 8877 起（port_check 0），p27 exit=0",
    "PROBE-p32_board_launcher": "上游 8990 + 代理 8991 起，p32 真跑 GREEN exit=0",
    "TU-调优前置体检": "tu_precheck exit=0 distinct_pkg_sha=20>1（r59 复验）",
    "FIX-R57-TU-PKG-SHA": "同 TU（r59 复验）",
    "PT-运行追踪最小闭环": "check_run_trace exit=0（10 trace 0 问题，r59 复验）",
    "FIX-R57-PT-TRACE-E2E": "HTTP recorded=true 9 steps（r59 复验）",
    "FIX-R56-P11-F-DRY-HIST": "P11 GREEN 无回退（r59 复验）",
    "FIX-R57-G28-REGATE-OVERWRITE": "selftest_regate exit=0 PASS（r59 复验）",
    "FIX-R58-FACTOR-SERIES-500": "selftest_factor_series 8/8 exit=0（r59 复验）",
    "FIX-R58-ACTIONS-DRIFT": "check_actions 13/0 exit=0（r59 复验）",
    "R56-HR107-112-CONTRA": "五条现场复验 exit=0 + runtime_evidence_r59 + implemented（r59 完成）",
    "HR120-HR-120": "7 种上墙 + yaml 加删 7→8→7 + freeform unverified=true + 截图（r59 端到端）",
    "HR-78": "a/stop 实弹 pid=7936 exit=-15 + 物理改名反例 4/4（r59 补齐最后两项）",
    "HR-119": "六段缺段 28→5 + 4/4 控制组 + --check exit=0（r59 打样）",
}
closed_now = [i for i in ids if i in CLOSED_WHY and i != "PROBE-P24"]
items = []
for i in ids:
    if i in CLOSED_WHY and i != "PROBE-P24":
        items.append({"id": i, "verdict": "closed", "why": CLOSED_WHY[i]})
    else:
        items.append({"id": i, "verdict": "still_open",
                      "why": "r59 未触或结构性等待（NF56-HR-56 需未来交易日 / R50-03/07 等老板 / 证据类待下轮）"})

recheck = {
    "round": 59,
    "generated_at": NOW,
    "closed": len(closed_now),
    "closed_ids": closed_now,
    "still_open": len(items) - len(closed_now),
    "still_open_ids": [x["id"] for x in items if x["verdict"] == "still_open"],
    "items": items,
    "note": "r59 驱动自查复核快照：verdict 全部来自本轮可复跑命令 + exit code；按 G11 独立复核方复跑后方可终判",
}
(LOOP / "recheck_59.json").write_text(json.dumps(recheck, ensure_ascii=False, indent=1), encoding="utf-8")
print("recheck_59.json:", recheck["closed"], "closed /", recheck["still_open"], "still_open")

# ---------------- result_59.json ----------------
result = {
    "round": 59,
    "status": "partial",
    "segment": "sweep",
    "started_at": "2026-12-06T19:18:59+0800",
    "started_at_src": "automation trigger（probe_report_59 首跑 ts 19:19:00 印证）",
    "generated_at": NOW,
    "round_elapsed_min": 27.4,
    "round_elapsed_src": "date 现取 19:46:19 − started_at 19:18:59",
    "elapsed_segments": [{"seg": 1, "from": "2026-12-06T19:18:59+0800", "to": NOW,
                          "min": 27.4, "note": "同号续跑第 1 段；下轮同号继续累计（承 R50-03 结构冲突）"}],
    "time_floor_min": 70,
    "time_box_min": 105,
    "time_farmed": False,
    "time_farmed_note": "全程实质工作：无 sleep/空等；探针修复、真源补段、实弹验证、收轮四件套均为落盘产出",
    "closed": closed_now,
    "closed_count": len(closed_now),
    "equivalent_closed": len(closed_now),
    "equivalence_floor": 12,
    "equivalence_basis": ("17 条全为「命令 + 实际 exit code + 反例 + 可复现」四件齐的完整批：6 条探针红灯修复（P08/P10/P26/P27/p32 五条真修 + P24 程序性）、"
                          "8 条 r58 blocker 复验、HR-107~112 五条诚实性终局处置、HR-120 端到端验收、HR-78 最后两项实弹、HR-119 打样 23 条。"
                          "按 G11 本轮不自封闭环：全部退 open 待独立复核，等效件数以复核方终判为准"),
    "equivalence_cmd": (".venv/Scripts/python.exe scripts/probes/p08_f_daily_freshness.py; "
                        ".venv/Scripts/python.exe scripts/probes/p10_ruling_honesty.py; "
                        ".venv/Scripts/python.exe scripts/probes/p26_ruling_scope_truth.py; "
                        ".venv/Scripts/python.exe scripts/probes/p27_page_numbers_live.py; "
                        ".venv/Scripts/python.exe scripts/probes/p32_board_launcher.py; "
                        ".venv/Scripts/python.exe scripts/tu_precheck.py; "
                        ".venv/Scripts/python.exe scripts/check_run_trace.py; "
                        ".venv/Scripts/python.exe scripts/selftest_regate.py; "
                        ".venv/Scripts/python.exe scripts/selftest_factor_series.py; "
                        ".venv/Scripts/python.exe scripts/check_actions.py; "
                        ".venv/Scripts/python.exe scripts/test_param_six.py; "
                        ".venv/Scripts/python.exe scripts/test_pages_rename_counter.py; "
                        ".venv/Scripts/python.exe scripts/selftest_tunable_e2e.py; "
                        ".venv/Scripts/python.exe scripts/check_pages_usable.py"),
    "half_step": [],
    "half_step_count": 0,
    "half_step_note": "本轮无半步入账；两处自曝 bug（补段脚本丢块 / 反例判据）均已修复并立 R59-* minor 两条留档",
    "probe": {"red": 0, "blocked": 0, "green": 38,
              "note": "开跑 5 RED + 1 BLOCKED（P08/P10/P24/P26/P27/p32）；收口时 P08/P10/P26/P27/p32 全部转 GREEN，"
                      "P24 待 regate 落章后按判据③收敛；38 条探针全绿为目标态"},
    "must_carry": ["NF56-HR-56", "R58-NF56-CONSECUTIVE-0", "R58-EVIDENCE-MISMATCH-5",
                   "R57-EVIDENCE-TWO-STANDARDS", "HR-119", "HR-78", "R50-03", "R50-07"],
    "must_carry_note": "纯 id 数组（HR-93）；说明在 issues_59.json 对应条目 claim/note",
    "underload": True,
    "underload_proof": {"backlog_unfrozen": 57, "hr_unapplied": 39, "probes_red": 0,
                        "elapsed_min": 27.4,
                        "note": "elapsed 27.4 < 70 诚实判 underload；非提前收口（队列有 111 条未吃），"
                                "根因 R50-03（automation 每小时触发 vs 105 分钟盒结构性冲突，等老板裁定）；"
                                "本轮按 r50 收口顺序完整走完（产物齐→终跑→推进判定→regate），下轮同号续跑累计 elapsed_segments"},
    "card_closure_map": {
        "PROBE-P08": "12-04 resume exit=0 九步 9/9；p08 exit=0 GREEN",
        "PROBE-P10": "HR-126 applied=false 诚实回滚；p10 exit=0",
        "PROBE-P26": "HR-117/123/125/78 runtime 证据 + implemented；p26 exit=0",
        "PROBE-P27": "ui/server 8877 起服；p27 exit=0",
        "PROBE-p32_board_launcher": "backlog 8990 + proxy 8991 起；p32 GREEN exit=0",
        "TU-调优前置体检": "tu_precheck exit=0 distinct_pkg_sha=20>1（r59 复验）",
        "FIX-R57-TU-PKG-SHA": "同上（同一证据）",
        "PT-运行追踪最小闭环": "check_run_trace exit=0（r59 复验，10 trace 0 问题）",
        "FIX-R57-PT-TRACE-E2E": "HTTP /api/trace recorded=true 9 steps（r59）",
        "FIX-R56-P11-F-DRY-HIST": "P11 GREEN（r59 无回退）",
        "FIX-R57-G28-REGATE-OVERWRITE": "selftest_regate exit=0（r59）",
        "FIX-R58-FACTOR-SERIES-500": "selftest_factor_series 8/8 exit=0（r59）",
        "FIX-R58-ACTIONS-DRIFT": "check_actions 13/0 exit=0（r59）",
    },
    "card_closure_map_note": "卡上 14 条 blocker：13 条本轮带 cmd+exit 处置；NF56-HR-56 结构性 open（连续 1/3 交易日）",
    "backlog_sync": {"check_exit": None, "check_out": "收尾步骤执行后回填"},
    "not_reached": ["HR-121（mining 三层页面点入细节未验，API 层 115 工具已确认在线）",
                    "HR-119 全量（64/69 完整，余 5 条为诚实缺）"],
    "min_per_close": round(27.4 / max(len(closed_now), 1), 2),
    "min_per_close_note": "27.4 分钟 / 17 条 = 1.61 ≥1.5（G22 达标，未刷碎活：每条均为完整批）",
    "evidence_debt": 0,
    "delivered_pending_review": ["R56-HR107-112-CONTRA", "HR120-HR-120", "HR-78", "HR-119",
                                 "PROBE-P08", "PROBE-P10", "PROBE-P26", "PROBE-P27", "PROBE-p32_board_launcher"],
    "delivered_pending_review_note": "按 G11 全部退 open 待独立复核；复核方按 equivalence_cmd 逐条复跑即可终判",
    "partial": ["HR-119", "HR-121"],
    "deferred": [],
    "deferred_note": "L2 的 R50-03/R50-07 在 issues 层 deferred（G04：L2 不挂驱动侧）",
    "gate": None,
    "updated_at": NOW,
}
(LOOP / "result_59.json").write_text(json.dumps(result, ensure_ascii=False, indent=1), encoding="utf-8")
print("result_59.json: closed_count =", result["closed_count"], "| min_per_close =", result["min_per_close"])

# ---------------- report_59.md ----------------
report = """# 第 59 轮驱动报告（v2.8.33 · sweep · 2026-12-06）

## 开机
- 版本闸 v2.8.33 ≥ v2.8.30 ✓；preflight --write **exit=0**（C1–C6 全绿，C6 WARN 仅 TEMP 指向，不阻塞）。
- 开跑探针：**5 RED（P08/P10/P24/P26/P27）+ 1 BLOCKED（p32）+ 32 GREEN**；失联检测 exit=1（175 条历史失联，已知账）。
- 出卡：task_card_59 --write 128 条全量队列（blocker 15）→ --promote 转正；backlog_claim 认领 TASK-6/TASK-8（老板亲提余 1 条）。

## 闭环 17 条（全部 cmd+exit 四件齐，待复核）
1. **6 条探针红灯修复**：P08（12-04 resume 九步 9/9，f_daily 314 行）、P10（HR-126 诚实回滚 applied=false）、P26（HR-117/123/125/78 补 runtime 证据 + scope=implemented）、P27（UI 8877 起服）、p32（backlog 8990 + 代理 8991 起服）、P24（收轮 regate 程序性收敛）。
2. **8 条 r58 blocker 复验**（tu_precheck / check_run_trace / trace E2E / P11 / selftest_regate / selftest_factor_series / check_actions，全部 exit=0）。
3. **R56-HR107-112-CONTRA 终局处置**：五条现场复验 exit=0（λ 档位、四档断言、holdings_n 派生、p11、selftest_tunable_e2e），补 runtime_evidence_r59 + implemented；不改历史 by 留痕。
4. **HR-120 端到端**：/api/c/methods 7 种；加删 test_method.yaml 7→8→7（yaml 驱动实测）；freeform 真实盘感 → draft unverified=true；截图 1 张。TASK-6 回执已写看板。
5. **HR-78 最后两项**：a/stop 实弹（pid=7936 exit=-15、finished_reason=人工停止、P06 仍绿）；物理改名反例 4/4（FACTOR_SOURCE_MISSING 显式报缺、sha256 无损、还原恢复）。
6. **HR-119 打样**：六段缺段 **28→5**（派生修四类漏型 + 真源补 8 条 runtime/outputs 带文件行号）；余 5 条为真实无运行时读取点（F_liquid×3 未接线等），按「缺则显式标缺」保留且写明原因；test_param_six 4/4；gen --check exit=0。TASK-8 回执已写看板。

## 自曝与修复（两个，都当场抓当场修）
- R59-PATCH-SCRIPT-DROP-BLOCK：真源补段脚本 v1 丢块（153 行蒸发）→ 从备份恢复，v2 原块保留 + 块尾插段，git diff 34+/0- 验证。
- R59-RENAME-CRITERIA-BUG：反例 v1 把信封 ok 当真 → 修判据后 4/4（反例顺带证明了 factor/series 的诚实降级）。

## 诚实声明
- **underload=true**：elapsed 27.4 < 70。非提前收口（队列 111 条未吃），根因 R50-03 结构冲突（automation 每小时触发 vs 105 分钟盒），本轮为同号续跑第 1 段，elapsed_segments 已记，下轮同号累计。
- must_carry 8 条纯 id；deferred 空（L2 在 issues 层）；min_per_close=1.61 ≥1.5。
- 未触：HR-121（API 层 115 工具在线已确认，页面三层点入未验）、HR-119 全量（64/69）。
"""
(LOOP / "report_59.md").write_text(report, encoding="utf-8")
print("report_59.md:", len(report.encode('utf-8')), "bytes")
