# -*- coding: utf-8 -*-
"""第 56 轮收口：把本段（09:0x 之后继续跑的部分）的真实产出写进三本账。

口径纪律：
  · equivalent_closed 只放「独立可复跑闭环」，半步单列 half_step，不许混。
  · round_elapsed 从 preflight --write 落盘的指纹文件算到本脚本执行时刻 ——
    起点用文件、终点用文件，不用我脑子里的时钟。
  · 红的东西原样进 issues（P11 探针 RED、107–112 自述未实现），不写 PASS。
"""
import io
import json
import shutil
from datetime import datetime
from pathlib import Path

SD = Path("state/loop")
TS = datetime.now().strftime("%Y%m%dT%H%M%S")
now = datetime.now().astimezone()
now_s = now.isoformat(timespec="seconds")

for n in ("issues_56.json", "result_56.json", "recheck_56.json"):
    shutil.copy2(SD / n, f"E:/_NAJIA_ARCHIVE/{n[:-5]}_bak_{TS}.json")

# ---------------- 工时（文件到文件） ----------------
start_p = SD / "automation_fingerprint.json"
start = datetime.fromtimestamp(start_p.stat().st_mtime).astimezone()
elapsed = round((now - start).total_seconds() / 60.0, 1)
src = (f"start={start_p.as_posix()} 的 mtime "
       f"{start.strftime('%H:%M:%S')}（preflight --write 落盘时刻）"
       f" → end=result_56.generated_at {now.strftime('%H:%M:%S')}")
print(f"工时 {elapsed} 分钟 | {src}")

# ---------------- issues ----------------
iss = json.load(io.open(SD / "issues_56.json", encoding="utf-8-sig"))
items = {x["id"]: x for x in iss["issues"]}


def add(rec):
    if rec["id"] in items:
        items[rec["id"]].update(rec)
    else:
        iss["issues"].append(rec)
    items[rec["id"]] = rec if rec["id"] not in items else items[rec["id"]]


add({
    "id": "R56-HR68-OVERVIEW-PROOF",
    "severity": "major", "area": "验收 · 老板亲提 HR-68",
    "claim": "HR-68 的 acceptance 是「check_overview_blocks.py exit=0 且 7/7 有源 + 反例 cmd+out + 1440 截图」，"
             "此前 applied=true 但审计判 no_cmd。本轮实跑：正文 exit=0（7/7）、--selftest exit=0（3 组）、"
             "新固化反例脚本 _r56_hr68_counter.py（改名 ov-market.source → exit=1 且点名块+缺失源），"
             "并补 1440 截图 hr68_overview_1440_r56.png（340KB，7 块齐渲染）",
    "evidence": "human_rulings.json HR-68.evidence.runtime_r56（5 条 cmd+exit+out）+ E:/_NAJIA_ARCHIVE/hr68_overview_1440_r56.png",
    "criterion": "P26：applied=true 必须有 cmd+数字 exit；反例必须能判红并指名",
    "repro": ".venv/Scripts/python.exe scripts/check_overview_blocks.py; .venv/Scripts/python.exe scripts/_r56_hr68_counter.py",
    "cmd_exit": 0, "status": "closed_by_dev", "escalate": "L0",
    "note": "截图第一版截错路由（/overview 实测 404，总览在 /），已改 _r56_shot_overview.py 并留痕。"
            "另发现今日 state/pipeline/2026-12-04.json 当时缺失（上一段删污染文件后没补跑），页面报「后端未就绪」，已由补跑修复。",
})

add({
    "id": "R56-HR32-KHPLAN-SHA",
    "severity": "major", "area": "C 组 · 手抄副本真源校验",
    "claim": "HR-32 acceptance 第 2 条「c/packages 下每个 kh_plan.json 带 source_sha256 且与真源一致」实测 0/24 —— "
             "24 份 kh_plan 里根本没有这个字段，裁定却标了 applied=true。本轮补代码：c/kh_plan.py 新增 "
             "source_digests/verify_sources（含 SourceDriftError），from_slots 落证，c/build.py C12 接线"
             "（漂移 → C12 红 → 拒绝出包）；新增 scripts/backfill_kh_plan_sha.py（--check/--write/--counter-drift）"
             "把存量 24 份补证；acceptance 第 3 条原案（把 commission_rate 改成 0.00025 闸门必须红）此前无实现，"
             "本轮改为「从 config 复算逐键比」并固化成自测 B14b",
    "evidence": "backfill_kh_plan_sha.py --check exit=0（24/24 一致）；--counter-drift exit=0（24 条 DRIFT、exit=1、自动还原）；"
                "python -m c.build --selftest exit=0（27/27，B14b PASS）",
    "criterion": "accept/check.py --groups C 仍 5/5 PASS（新判据不许把旧结论打坏）",
    "repro": ".venv/Scripts/python.exe scripts/backfill_kh_plan_sha.py --check; .venv/Scripts/python.exe -m c.build --selftest",
    "cmd_exit": 0, "status": "closed_by_dev", "escalate": "L0",
    "note": "第一版 verify_sources 用不带 strategy_type 的 source_digests() 去比，骨架文件被误判「真源不存在」，"
            "B7 当场判红抓到；已改为按登记相对路径逐个复算。备份 c/_bak_kh_plan_094209.py / c/_bak_build_094209.py / "
            "E:/_NAJIA_ARCHIVE/kh_plan_before_sha_20261204T094353。",
})

add({
    "id": "R56-HR37-FRESH-BYPASS",
    "severity": "major", "area": "验收 · 报告新鲜度判据",
    "claim": "HR-37 acceptance 是「md 与 json 的 mtime 差 < 60 秒」，但 accept/render_last_report.py 的实现是"
             "「md 不早于 json 就 PASS」，并在这条路径上打印「同一批产物」。实测 237 秒的差也判 PASS —— "
             "拿放宽后的判据冒充验收原文，且文案把「不是同批」说成「同批」。本轮收紧为 ≥60s 判红并给可执行指引"
             "（先 check 再 render，不许分开跑）",
    "evidence": "收紧后当场 FAIL：『md 与 json mtime 差 237s ≥ 60s … 报告不是这批检查的产物』；"
                "连跑 check.py --all && render_last_report.py 后 PASS：『差 0.0s（< 60s，同批产物）』",
    "criterion": "判据文字必须与 acceptance 原文一致；放宽必须留痕并说明为何不改验收",
    "repro": "bash -c \"rm -f accept/last_report.md && .venv/Scripts/python.exe accept/check.py --all >/dev/null && .venv/Scripts/python.exe accept/render_last_report.py\"",
    "cmd_exit": 0, "status": "closed_by_dev", "escalate": "L0",
    "note": "备份 accept/_bak_render_last_report_094513.py。check_fresh 只被本文件两处调用，无外部依赖，收紧不影响其它检查器。",
})

add({
    "id": "R56-P11-F-DRY-HIST",
    "severity": "blocker", "area": "探针 · F 折减",
    "claim": "P11 本轮转 RED：d/out/f_daily.parquet 313 行里 f_dry_run=False 有 301 行、f_total≠1.0 有 94 行，"
             "而 HR-102 明令 f_dry_run 恒 true 且 f_total 恒 1.0。P11 自己判 branch=behavior_changed、"
             "impact=『有人在没有新裁定下切了 dry』。必须查清是历史遗留还是本轮 09:15 重算 12-03 因子时改写了历史 dry 标记",
    "evidence": "python scripts/probes/p11_f_dry_expiry.py fact=『f_daily 313 行；dry 持续 12 日；校准期 60；超期 -48 日；"
                "已压低未生效 4 日』actual=『f_dry_run=False 的交易日 301 天；f_total≠1.0 的交易日 94 天』",
    "criterion": "两个假设必须二选一并给出证据：(a) 301 天是 dry 期之前的历史实盘，属正常历史 → P11 判据要区分「dry 期起点前」；"
                 "(b) 重算改写了历史标记 → 必须回滚并给回归探针。不许两边都说「大概是 A」了事",
    "repro": ".venv/Scripts/python.exe scripts/probes/p11_f_dry_expiry.py",
    "cmd_exit": 1, "status": "open", "escalate": "L1",
    "note": "本轮未擅自改探针判据、也未改 f_daily。开跑时（上一段）P11 报 GREEN，收口时 RED —— 时序差必须查，"
            "红灯突然出现比一直红更可疑（宪法第 7 条）。",
})

add({
    "id": "R56-HR107-112-CONTRA",
    "severity": "major", "area": "账本 · 裁定证据",
    "claim": "HR-107/108/109/110/111/112 六条 applied=true，但证据正文自述「待施」——"
             "ruling_evidence_audit 判 contradicted（比 no_cmd 更重：作者自己写了没做还标了 applied）",
    "evidence": "ruling_evidence_audit.py --check exit=1，6 条归类 contradicted（命中标记「待施」，HR-109 另命中「完全没有」）",
    "criterion": "补证据消不了这类红：要么真做掉并给 cmd+exit，要么把 applied 改回 false 并进不采信清单",
    "repro": ".venv/Scripts/python.exe scripts/ruling_evidence_audit.py --check",
    "cmd_exit": 1, "status": "open", "escalate": "L1",
    "note": "本轮不批量改 applied —— 那是拿账本消红。留给人拍板：这 6 条要么排期做，要么正式撤回。",
})

# RULING-EVIDENCE-22 进度更新（欠账 22 → 13）
if "RULING-EVIDENCE-22" in items:
    it = items["RULING-EVIDENCE-22"]
    it["claim"] = ("applied=true 仍拿不出可复跑证据的裁定：本轮从 22 条压到 13 条"
                   "（补 HR-68/32/37/102/114/115/116 + 前段 HR-71/118，全部实跑 cmd+exit 非手抄）。"
                   "剩 13 条 = contradicted 6（HR-107..112 自述待施，补证据无效）+ no_cmd 7（HR-64/65/70/73/96/97/98）")
    it["evidence"] = ("ruling_evidence_audit.py --check exit=1：['HR-64','HR-65','HR-70','HR-73','HR-96','HR-97','HR-98',"
                      "'HR-107','HR-108','HR-109','HR-110','HR-111','HR-112']")
    it["note"] = "本轮欠账 22→13。剩余 7 条 no_cmd 里有 3 条依赖当轮一次性控制组脚本（G23/G25 ctl 已不在仓库），需重建。"

iss["updated_at"] = now_s
json.dump(iss, io.open(SD / "issues_56.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)

closed_ids = sorted({x["id"] for x in iss["issues"] if x.get("status") == "closed_by_dev"})
open_ids = sorted({x["id"] for x in iss["issues"] if x.get("status") == "open"})
print(f"issues 共 {len(iss['issues'])}：closed {len(closed_ids)} / open {len(open_ids)}")

# ---------------- result ----------------
res = json.load(io.open(SD / "result_56.json", encoding="utf-8-sig"))
prev_eq = int(res.get("equivalent_closed") or 0)
new_eq = ["R56-HR68-OVERVIEW-PROOF", "R56-HR32-KHPLAN-SHA", "R56-HR37-FRESH-BYPASS"]
res["round_elapsed_min"] = elapsed
res["round_elapsed_src"] = src
res["underload"] = bool(elapsed < 70)
res["closed_count"] = len(closed_ids)
res["closed"] = closed_ids
res["equivalent_closed"] = prev_eq + len(new_eq)
res["equivalent_closed_ids"] = sorted(set(res.get("equivalent_closed_ids") or []) | set(new_eq))
half = {k: v for k, v in (res.get("closed_breakdown") or {}).items()}
res.setdefault("closed_breakdown", {})
res["closed_breakdown"]["本轮新增等效"] = new_eq
res["closed_breakdown"]["半步"] = (res["closed_breakdown"].get("半步") or []) + [
    "EVIDENCE-22→13：9 条欠账压缩（欠账减少不是交付，单列）"
]
res["half_step"] = len(res["closed_breakdown"]["半步"])
res["generated_at"] = now_s
res["must_carry"] = [i for i in (res.get("must_carry") or [])] + \
                   [i for i in ("R56-P11-F-DRY-HIST", "R56-HR107-112-CONTRA") if i not in (res.get("must_carry") or [])]
json.dump(res, io.open(SD / "result_56.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
print(f"result: closed={res['closed_count']} equivalent={res['equivalent_closed']} half={res['half_step']} "
      f"elapsed={elapsed} underload={res['underload']}")

# ---------------- recheck（与 issues 同口径） ----------------
rc = json.load(io.open(SD / "recheck_56.json", encoding="utf-8-sig"))
rc["closed"] = len(closed_ids)
rc["closed_ids"] = closed_ids
rc["still_open"] = len(open_ids)
rc["still_open_ids"] = open_ids
rc["generated_at"] = now_s
rc["note"] = (rc.get("note") or "") + \
             " | 收口对齐：closed 与 issues.closed_by_dev 同集合（P04 只认这一口径）"
json.dump(rc, io.open(SD / "recheck_56.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
print(f"recheck: closed={rc['closed']} still_open={rc['still_open']}（与 issues 同集合）")
