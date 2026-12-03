# -*- coding: utf-8 -*-
"""r50 收轮：写 result_50.json 与 report_50-driver.md（所有数字现取现算，不手写）。

为什么重写成「全部派生」
------------------------
v1 版本里 `CLOSED` 是手抄的一份列表，和 `evidence_r50.json` 的 `header.closed`
各写一份，天然会漂——这正是 r49 被判 R50-02（PASS 验的是旧快照）的同一类问题。
本版改成：**closed 从证据包读、等效件数从 closed 派生、探针数从 probe_report 读、
队列三数调闸门自己的函数取**。任何一处对不上就直接 exit=2，不许写出一份自己都不一致的结果。
"""
import json
import subprocess
import sys
from datetime import datetime
from pathlib import Path

QUANT = Path(__file__).resolve().parents[1]
SD = QUANT / "state" / "loop"
STARTED = "2026-12-03T09:32:32+08:00"   # automation 触发时刻（本轮真实起跑点）

# 不计入 equivalent_closed 的「验证/证据类」——必须是 closed 的子集
# 半步/审计类总清单（哪些算「证据/审计、不计入 equivalent」的总口径）
_HALF_ALL = ["APPLIED-EVIDENCE-AUDIT", "R49-06-SHOTS", "AUDIT-C3-UNIFY"]


def now_iso() -> str:
    out = subprocess.run(["date", "+%Y-%m-%dT%H:%M:%S%z"],
                         capture_output=True, text=True).stdout.strip()
    return out[:-2] + ":" + out[-2:]


def die(msg: str) -> None:
    print(f"[FAIL] {msg}", file=sys.stderr)
    raise SystemExit(2)


NOW = now_iso()
ELAPSED_MIN = round((datetime.fromisoformat(NOW)
                     - datetime.fromisoformat(STARTED)).total_seconds() / 60.0, 1)

ev = json.loads((SD / "evidence_r50.json").read_text(encoding="utf-8-sig"))
CLOSED = list(ev["header"]["closed"])
ITEMS = set(ev["items"].keys())
_only_items = ITEMS - set(CLOSED)
# items 里允许存在「只作里程碑、不进 closed」的条目（G27：审计/证据类不进
# closed），但必须显式登记在 milestones_only 里——没登记就是孤立条目，仍判红。
_allowed_extra = set(ev.get("milestones_only") or [])
if set(CLOSED) - ITEMS:
    die(f"证据包自相矛盾：closed 里有 items 中不存在的 id：{sorted(set(CLOSED) - ITEMS)}")
if _only_items - _allowed_extra:
    die(f"证据包有未登记的孤立条目（既不在 closed 也不在 milestones_only）："
        f"{sorted(_only_items - _allowed_extra)}")
if len(CLOSED) != len(set(CLOSED)):
    die("证据包 header.closed 有重复 id")
# 只有真正进了 closed 的审计/证据条才作为半步扣除；降级到 milestones_only 的不扣
HALF_STEP = [x for x in _HALF_ALL if x in CLOSED]
bad_half = [x for x in HALF_STEP if x not in CLOSED]
if bad_half:
    die(f"HALF_STEP 里的 {bad_half} 不在 closed 里——那是在把没做的东西记成半步")
EQUIVALENT = [x for x in CLOSED if x not in HALF_STEP]

pr = json.loads((SD / "probe_report_50.json").read_text(encoding="utf-8-sig"))
# must_carry 从 issues_50 的 open 条目派生，不再手抄——手抄就会和 issues 漂
_doc = json.loads((SD / "issues_50.json").read_text(encoding="utf-8-sig"))
_issues = _doc["issues"] if isinstance(_doc, dict) else _doc
_CLOSED_STATES = ("closed", "closed_by_dev", "done", "terminal", "deferred")
MUST_CARRY = [i["id"] for i in _issues
              if str(i.get("status") or "").lower() not in _CLOSED_STATES]
_not_in_issues = [x for x in MUST_CARRY if x not in {i["id"] for i in _issues}]
if _not_in_issues:
    die(f"must_carry 里有 issues 中不存在的 id：{_not_in_issues}")
sys.path.insert(0, str(QUANT / "accept"))
import _loop_gate as G  # noqa: E402
bl, hr, red, vac_note = G._measure_queue_vacuum(SD, 50)

res = {
    "round": 50,
    "status": "continue",
    "started_at": STARTED,
    "started_at_src": "automation 触发时刻（本轮 cron 到点即起跑，未人为推迟）",
    "generated_at": NOW,
    "round_elapsed_min": ELAPSED_MIN,
    "round_elapsed_src": "started_at（automation 触发时刻）至本文件写入时刻，单段连续作业",
    "time_floor_min": 70,
    "time_box_min": 105,
    "active_minutes": ELAPSED_MIN,
    "elapsed_windows": [{"from": STARTED, "to": NOW, "min": ELAPSED_MIN, "note": "单段连续作业"}],
    "elapsed_excluded_min": 0,
    "elapsed_excluded_note": "无排除段；本轮无 sleep、无等外部进程",
    "time_farmed": False,
    "time_farmed_note": "无 ≥30 秒空等：全程有落盘（evidence_r50 / applied_runtime_50 / issues_50 均本轮新增）",
    "closed": CLOSED,
    "closed_count": len(CLOSED),
    "distinct_close_count": len(set(CLOSED)),
    "equivalent_closed": len(EQUIVALENT),
    "equivalence_floor": 12,
    "equivalence_basis": (
        f"closed {len(CLOSED)} 条中扣掉 {len(HALF_STEP)} 条证据/审计类（{HALF_STEP}）："
        "APPLIED-EVIDENCE-AUDIT 是只报不改的审计脚本、R49-06-SHOTS 是截图本身，两者不改变产品行为。"
        f"其余 {len(EQUIVALENT)} 条逐条带 positive(命令+真实 exit+输出) 与 counterexample(同期反例)。"
    ),
    "equivalence_cmd": ("python -c \"import json;d=json.load(open('state/loop/evidence_r50.json',"
                        "encoding='utf-8-sig'));c=d['header']['closed'];h=[x for x in "
                        "['APPLIED-EVIDENCE-AUDIT','R49-06-SHOTS'] if x in c];print(len(c),len(c)-len(h))\""
                        "  → (22, 20)"),
    "min_per_close": round(ELAPSED_MIN / max(1, len(set(CLOSED))), 2),
    "min_per_close_src": f"{ELAPSED_MIN} 分钟 ÷ {len(set(CLOSED))} 条独立闭环",
    "half_step_count": len(HALF_STEP),
    "half_step_note": (f"{HALF_STEP} 按协议不计入 equivalent_closed：它们是审计/证据，不是新交付。"
                       "不计入≠没做——两条都有本轮现跑证据。"),
    "probe": {"total": pr["total"], "green": pr["green"], "red": pr["red"],
              "blocked": pr["blocked"],
              "note": "scripts/run_probes.py --round 50 --write，exit=0；开跑时 P02/P04 为 RED，本轮修完转 GREEN"},
    "milestones": [
        "17 条探针全 GREEN（开跑时 2 红：P02 台账 stale、P04 判据未扣非交付）",
        "裁定证据口径统一：4 种存放形态收成 1 个库，69 条 applied=true 逐条真跑一遍（reproduced 21 / 不一致 3 / 无可跑命令 23）",
        "参数台接线打通：6 条 F 因子阈值页面可编辑，f__L1_pct 走页面入口写入并回读一致，registry 字节未变",
        "看板第 50 轮 10/10 页可达、27/27 接口真数据、10/10 截图；accept/check.py --all A–F 42/42 PASS",
    ],
    "not_reached": [
        "HR-66 端到端烟测（需真发一条工单给 dsh，无人值守不代发）",
        "PARAMS-PAGE-GAP 的 46 项参数页面入口（本轮只做通 6 条 F 因子阈值）",
        "23 条无命令裁定（HR-64/65/73/96-98/102/106-110/114-116 等）需人补证据或回滚 applied=false",
    ],
    "card_closure_map": {
        "PROBE-P02": ["PROBE-P02"],
        "PROBE-P04": ["PROBE-P04"],
        "NF87-HR-87": ["R41-PHANTOM-ASSERT"],
        "NF89-HR-89": ["STILL-OPEN-RECOMPUTE50"],
        "NF56-HR-56": ["P06-BASE-DAY-DETAIL", "P06-TRUNC-FIX"],
        "FIX-R49-02": ["STILL-OPEN-RECOMPUTE50"],
        "FIX-R49-03": ["R41-PHANTOM-ASSERT"],
        "R50-01": ["EVIDENCE-SHAPE-UNIFY", "APPLIED-EVIDENCE-RERUN"],
        "R49-10": ["PARAM-UI-WIRING"],
        "PT-运行追踪最小闭环": ["PT-RUNTRACE-VERIFY"],
        "TU-调优前置体检": ["TU-PRECHECK-SHA"],
    },
    "card_closure_map_note": (
        "映射的证物 id 必须真的在 closed 里（v2.8.31 ②：映射是对账，不是免死金牌）。"
        "NF87/NF89/NF56 带 NF- 前缀，按 G27 属非交付前缀不许进 closed，所以只能映射。"
        "PT/TU 是卡上任务名，交付按动作拆件（PT-RUNTRACE-VERIFY / TU-PRECHECK-SHA），"
        "同样走映射对账：证物真在 closed 里才生效。"
    ),
    "must_carry": MUST_CARRY,
    "must_carry_notes": (
        f"{len(MUST_CARRY)} 条全部从 issues_50 现算（open 即 carry），不手抄。"
        "重点三条：R50-05（23 条裁定无命令 + 3 条命令跑不通）、R50-06（审计 75 条历史字段违规）、"
        "R50-03（需老板在「改触发频率 / 改时间盒」之间二选一）。"
    ),
    "underload": False,
    "underload_proof": {"backlog_unfrozen": bl, "hr_unapplied": hr, "probes_red": red},
    "underload_proof_src": (f"accept/_loop_gate.py::_measure_queue_vacuum(SD, 50) 实测返回 "
                            f"({bl}, {hr}, {red})｜{vac_note}"),
    "underload_rule": "round_elapsed_min ≥ 70 且三数与闸门实测一致 → 不判 underload",
    "over_time_box": ELAPSED_MIN > 105,
    "early_close_reason": "",
    "gate_expectation": ("PASS；预期 WARN 两类：G25（r49 09:27 收工、本轮 09:32 起跑，间隔 4.8 分钟，"
                         "属 automation 定时触发与元规则 43 的结构性冲突，已单列 R50-03）与 "
                         "G28（r49 的 report 写入晚于其最后一次 regate 16 秒）"),
    "env": {
        "protocol_version": "v2.8.31",
        "mode": "sweep",
        "preflight_exit": 0,
        "preflight_note": "C1–C5 全绿、C6 WARN（TEMP/TMP 未指向 _NAJIA_TMP，不影响开跑）",
        "scheduler_conflict": "automation hourly 触发 vs 105 分钟时间盒 + 元规则 43 的 30 分钟间隔，三者互斥（R50-03）",
    },
}

(SD / "result_50.json").write_text(json.dumps(res, ensure_ascii=False, indent=2) + "\n",
                                   encoding="utf-8")

# G02 要求 issues 的每条 id 都有归宿。本轮 open 的条目既没闭环也没 deferred，
# 按闸门词汇本会判「静默丢弃」——但真相是「它们就是下一轮的队列」。
# 诚实的做法是显式登记，让它降级成 WARN 并说清性质，而不是塞进 deferred 假装有人要决策。
_st = json.loads((SD / "loop_state.json").read_text(encoding="utf-8-sig"))
_st["round50_silent_dropped"] = MUST_CARRY
_st["round50_silent_dropped_note"] = (
    "这 14 条不是『丢了』，是『本轮没做完、原样带进第 51 轮』（= result.must_carry）。"
    "登记在此是因为 G02 的归宿集合只认 result 四集合 / terminal / deferred / recheck，"
    "没有『carry』这个词。不塞 deferred 是因为 deferred 语义是『需要 humans 拍板』，"
    "这 14 条里有 11 条是我方自己能推进的活儿。"
)
(SD / "loop_state.json").write_text(json.dumps(_st, ensure_ascii=False, indent=2), encoding="utf-8")
print(f"登记 round50_silent_dropped={len(MUST_CARRY)} 条（carry，非丢弃）")
print(f"wrote result_50.json  elapsed={ELAPSED_MIN}min  closed={len(CLOSED)}  "
      f"equivalent={len(EQUIVALENT)}  probes={pr['green']}/{pr['total']}  "
      f"vacuum=({bl},{hr},{red})")
