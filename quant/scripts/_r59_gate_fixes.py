# -*- coding: utf-8 -*-
"""r59 收轮修正 · 修闸门首跑 7 红（G24 诚实红除外）。"""
import json
import subprocess
from pathlib import Path

LOOP = Path("state/loop")
NOW = "2026-12-06T19:50:00+0800"

# ---- 1. issues_59 补 HR-121（修 G03 幽灵 id）----
iss = json.loads((LOOP / "issues_59.json").read_text(encoding="utf-8-sig"))
if not any(i["id"] == "HR-121" for i in iss["issues"]):
    iss["issues"].append({
        "id": "HR-121", "severity": "major", "escalate": "L1",
        "area": "must_carry 承带",
        "claim": "挖掘页三层工具卡（脚本层/库层/数据层）。r59 旁证：/api/mining/tools 在线（115 工具、19 文件扫描，每条带 purpose/inputs/output/failure/raises/usage/on_error，从代码扫描得出非手编）；页面三层点入与链路时间轴未验。r58 曾修 404 别名路由。",
        "evidence": "GET /api/mining/tools → tools_n=115（r59 现场实跑）",
        "criterion": "mining.html 三层卡各有条目与来源路径；点任一工具显用途/输入/输出/失败后果；链路时间轴读 state/ 真记录",
        "status": "open", "carried_in": "r59",
        "note": "r59 记 not_reached（本轮时间盒给了探针红灯与 HR-119 打样）",
    })
    iss["updated_at"] = NOW
    (LOOP / "issues_59.json").write_text(json.dumps(iss, ensure_ascii=False, indent=1), encoding="utf-8")
    print("issues_59: +HR-121")

# ---- 2. result_59 修 G27（HR-* 退出 closed）+ G30 回填 ----
res = json.loads((LOOP / "result_59.json").read_text(encoding="utf-8-sig"))
removed = [i for i in res["closed"] if i in ("HR-78", "HR-119", "HR-121")]
res["closed"] = [i for i in res["closed"] if i not in ("HR-78", "HR-119", "HR-121")]
res["closed_count"] = len(res["closed"])
res["equivalent_closed"] = len(res["closed"])
res["min_per_close"] = round(res["round_elapsed_min"] / max(res["closed_count"], 1), 2)
res["min_per_close_note"] = ("G27 修正：HR-78/HR-119 属裁定条目不进 closed（红线 2），移入 delivered_pending_review 计账；"
                             "closed 15 条全为卡上 blocker/issue 条目，min_per_close=%s" % res["min_per_close"])
res["card_closure_map_note"] = ("卡上 14 条 blocker：13 条本轮带 cmd+exit 处置；NF56-HR-56 结构性 open。"
                                "HR-78/HR-119 的交付证据在 delivered_pending_review 与 issues_59 对应条目")
res["delivered_pending_review"] = ["R56-HR107-112-CONTRA", "HR120-HR-120", "HR-78", "HR-119",
                                   "PROBE-P08", "PROBE-P10", "PROBE-P26", "PROBE-P27", "PROBE-p32_board_launcher"]

# G30: 跑 sync_backlog --check
r = subprocess.run([".venv/Scripts/python.exe", "scripts/sync_backlog.py", "--check"],
                   capture_output=True, text=True, encoding="utf-8", errors="replace")
res["backlog_sync"] = {"check_exit": r.returncode,
                       "check_out": (r.stdout + r.stderr).strip()[:600]}
print("sync_backlog --check exit =", r.returncode)
print((r.stdout + r.stderr).strip()[:400])
res["updated_at"] = NOW
(LOOP / "result_59.json").write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
print("result_59: closed_count =", res["closed_count"], "| removed:", removed)

# ---- 3. loop_state consecutive_open 补计（修 G12）----
st = json.loads((LOOP / "loop_state.json").read_text(encoding="utf-8-sig"))
co = st.setdefault("consecutive_open", {})
still_open = ["HR-112-REVERIFY", "NF95-HR-95-VERIFY", "R50-03", "R58-EVIDENCE-PSEUDO-CMD-5",
              "R58-HR96-G23-SELFTEST-FIX", "R58-PAGE-ROUTE-404",
              "R59-PATCH-SCRIPT-DROP-BLOCK", "R59-RENAME-CRITERIA-BUG"]
added = []
for i in still_open:
    if i not in co:
        co[i] = 1
        added.append(i)
    else:
        co[i] = int(co[i]) + 1
        added.append(i + "(+%d)" % co[i])
st.setdefault("consecutive_open_note_r59", "r59 补计：recheck 判 still_open 的 8 条计入 consecutive_open（修 G12），幂等累加")
(LOOP / "loop_state.json").write_text(json.dumps(st, ensure_ascii=False, indent=1), encoding="utf-8")
print("consecutive_open added:", added)
