# -*- coding: utf-8 -*-
"""把老板 2026-12-06 对《未决定事项-20261206》的五项拍板落账。

原始答复（会话原文）："1A2A3https://github.com/chole-bing/- 4A5B"
解析：
  1=A 触发间隔拉长到 2 小时
  2=A 以现行版重签契约基线
  3  GitHub 私有仓地址 https://github.com/chole-bing/-
  4=A 批准参数六字段按四档写回
  5=B 授权另一路 AI 按 AGENTS.md 复跑复核

落账位置：
  state/loop/boss_decisions_20261206.json  ← 本次决策的规范记录（五项 + 落地证据 + 阻塞）
  state/loop/issues_59.json                ← R50-03 / R50-07 销账
  state/loop/human_rulings.json            ← HR-126 ②③ 进展（不整条销账，push 未完成）

不新建 HR 条目的理由：D1/D5 的判据来自平台配置回读与文档交付，写不出「shell 可重跑命令 + exit」，
硬造一条 applied=true 会立刻被 P10（裁定诚实性）判假销账。宁可记在决策账里如实标证据类型。
"""
import json
from datetime import datetime
from pathlib import Path

Q = Path(__file__).resolve().parents[1]
LOOP = Q / "state" / "loop"
now = datetime.now().astimezone().isoformat(timespec="seconds")

DECISIONS = {
    "source": "会话原文：1A2A3https://github.com/chole-bing/- 4A5B",
    "decided_at": "2026-12-06T21:02:12+08:00",
    "decided_by": "老板",
    "page": "纳佳-未决定事项-20261206.html",
    "items": [
        {
            "no": 1, "answer": "A", "issue": "R50-03",
            "question": "自动化每小时触发 vs 105 分钟时间盒，二选一",
            "action": "触发间隔拉长到 2 小时（rrule FREQ=HOURLY;INTERVAL=2），保留 105 分钟时间盒",
            "status": "done",
            "evidence_kind": "platform_readback",
            "evidence": "automation 35456e37 回读：scheduleType=recurring, rrule=FREQ=HOURLY;INTERVAL=2, status=ACTIVE, cwds=[项目根]。"
                        "该值在本轮开始时已为 INTERVAL=2（非本轮新改），本轮只做核对未重复写。"
                        "副作用：G25「距上轮收工 ≥30 分钟」自动满足，碎片化连跑的结构性诱因消除。",
            "note": "无需可执行命令：平台配置无项目内落盘副本，硬造 shell 判据等于伪证据。"
        },
        {
            "no": 2, "answer": "A", "issue": "R50-07",
            "question": "check.py sha 与登记基线不符，以哪个为准重签",
            "action": "以现行版重签 accept/_check_baseline.sha256 + 重算 _accept_manifest.sha256",
            "status": "done",
            "evidence_kind": "runtime",
            "evidence": ".venv/Scripts/python.exe accept/_baseline_assert.py → exit 0（18 个清单文件一致）；"
                        "基线 33c4ca24 → 5afbe999；清单漂移 5 条（check.py/_loop_gate.py/endpoints_selftest.py/"
                        "params.yaml/render_last_report.py），逐条核对提交来源后重签；"
                        "备份 accept/_drills/20261206_r59_resign/（5 个 .before + check_py_since_baseline.diff）",
            "note": "check.py 实际改动仅 2 处 hunk/+4−2：A8 扫描器排除 state/（快照副本误报），diff 已存档可过目。"
        },
        {
            "no": 3, "answer": "https://github.com/chole-bing/-", "issue": "HR-126③",
            "question": "GitHub 私有仓地址",
            "action": "配 remote + push + 回读验证",
            "status": "blocked",
            "evidence_kind": "runtime",
            "evidence": "git remote -v → origin https://github.com/chole-bing/-.git（已配）；"
                        "git ls-remote origin 两次超时 21s（Failed to connect github.com:443），"
                        "curl https://github.com 200 但 /chole-bing 路径超时 → 本机到 GitHub 链路不稳，非配置错误",
            "blocker": "推送需网络可达 + 凭据；本地 dev 分支领先 origin/dev 1 个提交（23abbfa）。"
                       "老板可本机执行：git push -u origin dev && git push origin main",
            "note": "仓库名是单个连字符「-」，与 remote 记录一致；若实际仓库名不同，改 remote 后重推即可。"
        },
        {
            "no": 4, "answer": "A", "issue": "HR-126② / HR-29",
            "question": "参数六字段写回明细，批不批",
            "action": "批准，按四档写回 + G19 复验",
            "status": "done",
            "evidence_kind": "runtime",
            "evidence": "三检查器全 PASS：check_param_decision_basis.py exit 0（76/76 有 decision_ref、引文可逐字搜到）；"
                        "check_param_docs_coverage.py exit 0（57/57 覆盖、meaning 空 0）；"
                        "check_param_page.py exit 0（12 条现值与区间逐条一致）。"
                        "页面出处覆盖：/api/params/six 69/69 条 basis 非空（0 空白）。",
            "note": "写回在批准前已由 HR-29 落地（69/69 有 basis），本轮是「批准 + 复验」不是「重新写」。"
                    "页面旧文案「11/8/44/2 共 54」与真源不符，真源实测：11 主表 / 9 宪法 / 49 文档 / 0 无条款，共 69。"
        },
        {
            "no": 5, "answer": "B", "issue": "G11",
            "question": "谁来复核自动化自己的闭环",
            "action": "授权另一路 AI 按 AGENTS.md 复跑复核",
            "status": "done",
            "evidence_kind": "deliverable",
            "evidence": "_AGENT-LOOP/复核清单-r59.md（16 条逐条命令 + 判定规则 + verdict 落盘格式）；"
                        "scripts/verify_r59_checklist.py 一键复跑器，本轮实跑 16/16 PASS exit 0；"
                        "AGENTS.md §6 新增第 6 步「复核任务」入口",
            "note": "复核方只读只判，不许改 issues/result/rulings/accept；结论写 state/loop/review_verdict_r59.json。"
        },
    ],
}
(LOOP / "boss_decisions_20261206.json").write_text(
    json.dumps(DECISIONS, ensure_ascii=False, indent=1), encoding="utf-8")
print("decisions ledger written:", len(DECISIONS["items"]), "items")

# ---------------------------------------------------------------- issues 销账
iss = json.loads((LOOP / "issues_59.json").read_text(encoding="utf-8-sig"))
n = 0
for i in iss["issues"]:
    if i["id"] == "R50-03":
        i["status"] = "closed_by_dev"
        i["fixed_in"] = "r59"
        i["boss_answer"] = "2026-12-06 决策1=A：触发间隔拉长到 2 小时"
        i["evidence"] = ("automation 35456e37 回读 rrule=FREQ=HOURLY;INTERVAL=2 / status=ACTIVE；"
                         "G25 30 分钟间隔自动满足（平台配置回读，非 shell 判据）")
        i["close_note"] = "时间盒 105 分钟不变，触发 60→120 分钟；两轮 underload 的结构性根因解除。待观察下一轮工时是否真能跑满。"
        n += 1
    elif i["id"] == "R50-07":
        i["status"] = "closed_by_dev"
        i["fixed_in"] = "r59"
        i["boss_answer"] = "2026-12-06 决策2=A：以现行版重签基线"
        i["evidence"] = (".venv/Scripts/python.exe accept/_baseline_assert.py → exit 0（18 文件一致）；"
                         "基线 33c4ca24→5afbe999，清单重算 5 条；备份 accept/_drills/20261206_r59_resign/")
        i["close_note"] = "重签前逐条核对 5 个漂移文件的提交来源（均合法演进，无未提交改动），非洗白。"
        n += 1
iss["updated_at"] = now
(LOOP / "issues_59.json").write_text(json.dumps(iss, ensure_ascii=False, indent=1), encoding="utf-8")
print("issues closed:", n)

# ---------------------------------------------------------------- HR-126 进展
P = LOOP / "human_rulings.json"
doc = json.loads(P.read_text(encoding="utf-8-sig"))
r = [x for x in doc["rulings"] if x.get("id") == "HR-126"][0]
r["boss_answer"] = ("①=B（近3日连续9/9，已回填 HR-56）；②=A 2026-12-06 批准按四档写回（已复验）；"
                    "③=A GitHub 私有仓，地址 https://github.com/chole-bing/- 已给、remote 已配，push 待网络；"
                    "④=A 人工跑一次对齐（align_loop_round --check 已验）")
r["status_note_1206"] = ("② 已批准并复验（三检查器 exit 0 / basis 69/69）；③ 地址到位、remote 已配、"
                         "push 因本机到 github.com:443 超时未完成（本地领先 origin/dev 1 个提交）；"
                         "整条仍 applied=false，只差 push 落地")
ev = r.get("evidence")
if not isinstance(ev, list):
    ev = []
    r["evidence"] = ev
ev.append({
    "cmd": ".venv/Scripts/python.exe scripts/check_param_decision_basis.py && "
           ".venv/Scripts/python.exe scripts/check_param_docs_coverage.py && "
           ".venv/Scripts/python.exe scripts/check_param_page.py",
    "out": "② 批准复验：三检查器 exit 0（76/76 decision_ref、57/57 覆盖、12 条页面现值一致）；"
           "页面 basis 69/69 非空",
    "exit": 0,
    "at": now,
    "by": "r59-decision",
})
r["updated_at"] = now
P.write_text(json.dumps(doc, ensure_ascii=False, indent=1), encoding="utf-8")
print("HR-126 updated (still applied=false, push pending)")
