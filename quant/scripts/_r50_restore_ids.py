# -*- coding: utf-8 -*-
"""把 issues_50.json 的编号口径改成「稳定 id」：旧条目不换号，新发现才用 R50-*。

为什么单独写个一次性脚本：直接在 heredoc 里跑会被 Windows 路径里的 \\U 转义炸掉
（'C:\\Users\\...' 会被当成 unicode 转义），文件写盘再跑最稳。
"""
import json
from pathlib import Path

p = Path("state/loop/issues_50.json")
d = json.loads(p.read_text(encoding="utf-8-sig"))


def mk(iid, sev, area, claim, ev, crit, repro, exp, obs, hint, ask,
       esc="L1", why="", q="T3", status="open"):
    return {"id": iid, "severity": sev, "area": area, "claim": claim, "evidence": ev,
            "criterion": crit, "repro": repro, "expected": exp, "observed": obs,
            "fix_hint": hint, "ask": ask, "escalate": esc, "escalate_why": why,
            "queue_item": q, "status": status}


DROP = {"R50-05", "R50-06", "R49-08", "R49-09", "R49-10"}
d["issues"] = [i for i in d["issues"] if i["id"] not in DROP]

d["issues"].append(mk(
    "PARAMS-PAGE-GAP", "major", "看板参数台",
    "参数台 67 项页面能改仅 18 项，真缺口 46 项（29 structural / 5 locked / 12 普通可调缺入口）",
    "承 issues_49 同 id 原样带入；本轮 P02 修的是台账与真源一致性，不是页面入口",
    "老板 2026-12-02 口述「参数要能在页面上改」",
    ".venv/Scripts/python.exe scripts/check_param_ui_coverage.py",
    "可调参数都有页面入口或有明确「不可改」理由",
    "18/67 可改，46 项缺口未动",
    "元规则 47 的正面案例：模块存在 ≠ 已接线。下一轮做成「入口→落盘→回读一致」端到端，不要只加 API 文件",
    "无岔路口"))

C_PATH = "C:" + chr(92) + "Users" + chr(92) + "14997" + chr(92) + "AppData"
d["issues"].append(mk(
    "R49-08", "major", "c/ 与 accept/",
    "分母口径检查为红：统计口径与实际样本分母不一致（该检查此前从未被批量跑过）",
    "承 issues_49 同 id；本轮未推进",
    "见 issues_49.json 同 id 的 criterion",
    ".venv/Scripts/python.exe scripts/check_denominators.py",
    "口径与实际样本分母一致", "仍红",
    "先定口径唯一真源，再改检查器；不许两边各写一套分母", "无岔路口"))

d["issues"].append(mk(
    "R49-09", "major", "c/ 与 accept/",
    "M1 验收红：c/w4/_ledger/runs.csv 的回测结果路径指向 " + C_PATH + r"\Local\khQuant\backtest_results\…，不在仓库内",
    "承 issues_49 同 id；本轮未推进",
    "见 issues_49.json 同 id 的 criterion",
    "grep -c 'C:" + chr(92) + "Users' c/w4/_ledger/runs.csv",
    "路径全部相对化或落在仓库内", "仍红",
    "这条与「迁移到另一台电脑」直接冲突：换机后这些路径全断。下轮优先", "无岔路口"))

d["issues"].append(mk(
    "R49-10", "major", "c/ 与 accept/",
    "裁定账本与事实脱节：台账声称的状态与真源不一致",
    "承 issues_49 同 id；本轮把它的规模量化了：69 条 applied=true 里 56 条证据不合格",
    "见 issues_49.json 同 id 的 criterion",
    ".venv/Scripts/python.exe scripts/check_applied_evidence.py --limit 20",
    "台账状态与事实一致", "仍脱节（量化见 R50-01）",
    "与 R50-01 同源；R50-01 是它的量化版，按 R50-01 的整批方案做", "无岔路口"))

CLOSED_NOW = {
    "R49-12": ("P02 红：台账 dry.f_apply_mode 记 score，真源是 post_cap", "PROBE-P02",
               ".venv/Scripts/python.exe scripts/probes/p02_params_vs_source.py",
               "台账已重生成：不一致 0/68，exit=0 GREEN"),
    "R49-13": ("P04 红：recheck 判 closed 17 条 vs result.closed_count 16", "PROBE-P04",
               ".venv/Scripts/python.exe scripts/probes/p04_ledger_reconcile.py",
               "剔除 AUDIT-MIRROR-OUT（G27 同一非交付口径）后两侧同为 16，exit=0 GREEN，7 控制组"),
    "R49-11": ("23 条参数血缘锚点失效（config.yaml 行号漂移后指不到原键）", "R49-11-LINEAGE",
               ".venv/Scripts/python.exe scripts/check_lineage_anchors.py",
               "重建后 TOTAL=76 OK=76 FAIL=0"),
    "R49-04": ("P06 只给聚合数，缺连续 3 天逐日 9 步明细", "P06-BASE-DAY-DETAIL",
               ".venv/Scripts/python.exe scripts/probes/p06_pipeline_state_integrity.py",
               "facts.consecutive_window 已含 3 天×9 步逐步 status；本轮再把基准日 9 步印进 fact"),
    "R49-06": ("round49 截图仅 4/9 页，缺 risk/review/params/admin/help/trace", "R49-06-SHOTS",
               ".venv/Scripts/python.exe scripts/verify_board.py --round 50",
               "round50 截图 10/10，无硬失败"),
    "R49-01": ("/trace 不在 verify_board PAGES，截图验收永远覆盖不到", "R49-01-TRACE-PAGE",
               ".venv/Scripts/python.exe scripts/verify_board.py --round 50",
               "pages_total=10、shot_coverage=PASS、shot_missing=[]，含 trace.png 162650B"),
    "R49-02": ("HR-89 ④ still_open_count=79>73、basis 未写算法", "STILL-OPEN-RECOMPUTE50",
               ".venv/Scripts/python.exe scripts/verify_hr89_ledger.py",
               "独立复算 93−20=73 / 95−22=73；basis 含算式；equivalence_cmd 幂等 10/6"),
    "R49-03": ("HR-87：result_41.closed 里顺延说明被计入闭环", "R41-PHANTOM-ASSERT",
               ".venv/Scripts/python.exe scripts/verify_hr87_r41.py",
               "closed 15 条无非交付字符；顺延 id 在 milestones；G27 双向红绿"),
}
for iid, (claim, evid, repro, obs) in CLOSED_NOW.items():
    d["issues"].append(mk(iid, "major", "承 issues_49", claim,
                          "本轮闭环，证据见 evidence_r50.items." + evid,
                          "见 issues_49.json 同 id 的 criterion", repro,
                          "该条转绿", obs, "已闭环，无需再排", "无岔路口", q="—", status="closed"))

d["issues"].sort(key=lambda x: (x["status"] != "open", x["id"]))
d["coverage"]["closed_this_round"] = sorted(CLOSED_NOW)
d["coverage"]["note"] = ("r49 有 36 条 issues，其中 16 条是该轮交付项的回填登记，不构成新问题。"
                         "本轮闭环 8 条旧 id，**编号一律保持原样**——换号会让 consecutive_open 每轮归 1，"
                         "跨轮熔断在结构上永远达不到（r15 的教训）。")
p.write_text(json.dumps(d, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
print("issues:", len(d["issues"]),
      "open:", sum(1 for i in d["issues"] if i["status"] == "open"),
      "closed:", sum(1 for i in d["issues"] if i["status"] == "closed"))
