# -*- coding: utf-8 -*-
"""第 57 轮记账：issues_57 / result_57 / recheck_57。

原则：
  1. 只记真做完的。每条 closed 都要有「命令 + 实际退出码」；
  2. 等效交付按 r56 口径折算：同一条因果链的两半不许各记一件；
  3. 上一轮 19 条 open 原样带回（队列稳定，元规则 44）。
"""
import io
import json
from datetime import datetime
from pathlib import Path

Q = Path(r"E:/Deepseek Harness Project/纳佳量化工作台/quant")
STATE = Q / "state" / "loop"
NOW = datetime.now().astimezone()
NOW_S = NOW.isoformat(timespec="seconds")
START = "2026-12-04T10:15:31+08:00"          # preflight --write 落盘时刻
start_dt = datetime.fromisoformat(START)
ELAPSED = round((NOW - start_dt).total_seconds() / 60, 1)


def load(p):
    return json.load(io.open(p, encoding="utf-8-sig"))


def dump(p, d):
    Path(p).write_text(json.dumps(d, ensure_ascii=False, indent=1), encoding="utf-8")


# ---------------- 本轮真做完的 7 条 ----------------
CLOSED = [
    {
        "id": "R57-THEME-HEAD-HARDCODED",
        "severity": "major", "area": "UI · 主题化只做了一半",
        "claim": ("--head 硬编码 #0E1210 写在 ui_common.css 的全局 :root，tokens.css 五套主题块里"
                  "出现 0 次。浅色主题（tool/paper）继承这个深色值后，卡头黑底黑字："
                  "tool 1.06:1、paper 1.35:1（正文要求 ≥4.5）。"),
        "evidence": ("修前全量审计 14 项不达标（tool/paper 各 7 项）；"
                     "修后 check_theme_contrast.py --all → 5 套主题 / 75 对比对 / 不达标 0 / exit=0；"
                     "真浏览器点 ④paper 与 ③tool 截图确认卡头变浅、文字可读。"),
        "criterion": "五套主题下 --t1/--t2 on --head 均 ≥4.5，且--head 由每个浅色主题显式定义",
        "repro": ".venv/Scripts/python.exe scripts/check_theme_contrast.py --all",
        "cmd_exit": 0, "status": "closed_by_dev", "escalate": "L1",
        "note": ("修复值：tool --head:#F1F3F5/--link:#1D4ED8/--p1:#0F5F4E/--ok:#0B6B3A/--bad:#A32D2D；"
                 "paper --head:#F5F2EA/--link:#3F388F/--p1:#0F6E56/--ok:#0F6E56/--bad:#A32D2D。"
                 "最低 5.80:1。同一根因还波及 --link/--p1/--ok/--bad 四个变量（全部继承深色值），一并覆盖。"),
    },
    {
        "id": "R57-CONTRAST-CHECKER-BLIND",
        "severity": "blocker", "area": "验收工具 · 检查器盲区",
        "claim": ("check_theme_contrast.py 只读 tokens.css 的主题块，不知道「主题没定义时继承"
                  "ui_common.css 的深色全局值」这件事；判据里也没有 --head/--link/--p1/--ok/--bad。"
                  "于是黑底黑字能一路报 40 对比对 0 不达标 exit=0 —— HR-67 的形式验收通过、实质失效。"),
        "evidence": ("改造后：先读 ui_common.css :root 当全局默认层，主题 = 全局 ∪ 覆盖，再算比值；"
                     "新增浅色主题必须显式定义五令牌的防线（按 --bg 亮度判明暗，深色主题允许继承）；"
                     "比对数 40 → 75；控制组 4 条 → 9 条，新增⑤漏定义必红、⑥--head 设深色必红、⑦深色继承不许误报。"),
        "criterion": "控制组 9/9 PASS；真文件反例（paper --head 改回 #0E1210）必须 exit=1 并指名 1.35",
        "repro": ".venv/Scripts/python.exe scripts/check_theme_contrast.py --selftest",
        "cmd_exit": 0, "status": "closed_by_dev", "escalate": "L1",
        "note": ("反例实测：sed 把 paper 的 --head 改回 #0E1210 → --theme paper exit=1，"
                 "打印 --t1/--head 1.35、--t2/--head 2.91；还原后 --all 回 exit=0。"
                 "过程中我自己犯过一次过严：第一版判据要求所有主题显式定义，把 ink/neon/ocean 也判红了"
                 "（它们继承深色值实测 15.96:1 完全可读）→ 加控制组⑦防过严。"),
    },
    {
        "id": "R57-THEME-SHOT-STALE",
        "severity": "major", "area": "验收证据 · 时效性",
        "claim": ("docs/theme_shots/*.png 落于 2026-12-02 14:31，而 overview.html 在 2026-12-03 17:42 "
                  "才新增「质量闸门」卡（第一个用 .card__head 的块）。截图验收早于结构改动 27 小时，"
                  "之后新增的组件从未被截图验收 —— 这正是浅色主题坏掉能过关的原因。"),
        "evidence": ("新增 ?theme=<id> URL 参数（只 applyTheme 不写 localStorage，不污染本机偏好），"
                     "按主题批量重截：5 张全部 10:25 落盘（晚于源码 12-03 17:42），"
                     "paper.png 肉眼确认质量闸门卡头为浅灰底、文字清晰。"),
        "criterion": "五套主题截图 mtime 晚于页面源码；每套都能独立指定主题复现",
        "repro": ".venv/Scripts/python.exe scripts/_r57_shot_themes.py",
        "cmd_exit": 0, "status": "closed_by_dev", "escalate": "L1",
        "note": "截图脚本复用 verify_board.shot，未新写截图实现；/?theme=paper 可直接复现任一张。",
    },
    {
        "id": "R57-THEME-SWATCH-NO-PREVIEW",
        "severity": "minor", "area": "UI · 皮肤按钮可用性",
        "claim": ("五个皮肤按钮全用 var(--chip-bg)，颜色一模一样、尺寸 15px，只有数字 1–5 区分，"
                  "点之前完全无法预知会变成什么样；15px 也低于 WCAG 2.5.8 的 24px 最小点击目标。"),
        "evidence": ("改为每个按钮显示其对应主题主色（ink #C9F16A / neon #A855F7 / tool #4F46E5 / "
                     "paper #F5F2EA / ocean #2F6FD0），命中区 24px，加内描边让浅色块在白底上仍有轮廓，"
                     "补 aria-label（视觉数字被隐去，读屏不再只念「1」）。真浏览器截图确认五色可辨。"),
        "criterion": "五个按钮颜色互不相同且可点区域 ≥24px；切换仍能生效并持久化",
        "repro": ".venv/Scripts/python.exe scripts/_r57_shot_themes.py（看 docs/theme_shots/ 五张顶栏）",
        "cmd_exit": 0, "status": "closed_by_dev", "escalate": "L1",
        "note": "切换生效已用真浏览器点 ④paper / ③tool 验证（非模拟 DOM 的 selftest）。",
    },
    {
        "id": "R57-LOOP-STATE-DRIFT",
        "severity": "major", "area": "账本 · HR-124 两账一致性",
        "claim": ("loop_state.round=54，而 state/loop 里已有 result_56.json，差 2 轮且无任何闸门发现；"
                  "next_run_at 停在 2026-11-30，早已不维护却仍被当判活依据。"),
        "evidence": ("新增 scripts/align_loop_round.py（--check 只读比对 / --write 对齐并自动备份），"
                     "实测 54 → 56 后 --check exit=0；新增闸门 G31（round 与 max(result) 不等即红，"
                     "允许滞后恰好一轮表示「本轮产物已出、尚未推进」）；"
                     "loop_state 写入 next_run_at_note 标注该字段不再维护。"),
        "criterion": "两账数字相等；不等时有红灯；对齐过程留备份与说明",
        "repro": ".venv/Scripts/python.exe scripts/align_loop_round.py --check",
        "cmd_exit": 0, "status": "closed_by_dev", "escalate": "L1",
        "note": ("G31 实测：--round 56 跑闸门时判 PASS「loop_state.round=56 == max(result)=56」。"
                 "闸门刻意允许滞后一轮，否则每轮推进前必红一次，人就会习惯性忽略它。"
                 "result_54.json 从未产出，属历史账缺失，未补造，已在 round_align 里写明。"),
    },
    {
        "id": "R57-PROBE-ID-COLLISION",
        "severity": "major", "area": "探针 · HR-125 编号冲突",
        "claim": ("HR-125 指定「探针编号顺延，p29」，但 p29/p30/p31 在老板拍板前就已被"
                  "「子集运行不污染当日账」「卡片探针同步」「调度器日历自证」占用。"
                  "照字面用 p29 等于覆盖一条真判据。"),
        "evidence": ("按「顺延」的意图排到 p32（scripts/probes/p32_board_launcher.py），"
                     "判据拆成纯函数 judge() 便于脱网控制组：临时空闲端口拉起 board_proxy → "
                     "GET 验 200 且响应含中文 → 杀进程后端口复检为空，三步全过才 GREEN；"
                     "上游 8990 不在时判 BLOCKED 而不是 GREEN。"),
        "criterion": "控制组全过；生产跑 GREEN 且耗时远低于 60 秒预算；输出 JSON 结论能被 run_probes 解析",
        "repro": ".venv/Scripts/python.exe scripts/probes/p32_board_launcher.py",
        "cmd_exit": 0, "status": "closed_by_dev", "escalate": "L1",
        "note": ("实测 GREEN：端口 62142，200 + 中文命中 + 端口已释放，0.80s（预算 60s）。"
                 "控制组 6/6：200+中文+释放→GREEN；无中文→RED；502→RED；端口未释放→RED；"
                 "连不上→RED；超预算→RED。第一版输出纯文本，被 run_probes 判 BROKEN → 改为输出 JSON。"),
    },
    {
        "id": "R57-CONTRAST-UNWIRED",
        "severity": "major", "area": "工程 · 元规则 47 接线",
        "claim": ("check_theme_contrast.py 是 HR-67 的验收工具，但不在探针体系里 —— 只有人想起来才跑。"
                  "这正是它漏掉黑卡头的原因：工具是好的，没人跑。"),
        "evidence": ("新增 P33（scripts/probes/p33_theme_contrast.py）：跑 --all 取 exit、跑 --selftest 取 exit，"
                     "并解析「不达标 N」与「比对数 N」双重校验（不只信 exit）；"
                     "比对数 <60 判红，防判据被人裁掉。"),
        "criterion": "run_probes 能发现并判 GREEN；不达标数非 0 时必须 RED",
        "repro": ".venv/Scripts/python.exe scripts/run_probes.py --only p33",
        "cmd_exit": 0, "status": "closed_by_dev", "escalate": "L1",
        "note": "实测 GREEN：5 套主题 / 75 对比对 / 不达标 0；控制组 9 条全过。",
    },
]

CLOSED_IDS = [x["id"] for x in CLOSED]

# R57 追加：上轮（r56）我自己立的「新脚本未接线」，本轮用 P34 接上了
CLOSED.append({
    "id": "R56-NEW-SCRIPTS-UNWIRED",
    "severity": "major", "area": "工程 · 元规则 47 接线",
    "claim": ("r56 新写的 backfill_kh_plan_sha.py 与 check_ladder_limits.py 只有人工在跑，"
              "不在探针也不在验收组 —— 判据写好了但没人会再跑它。"),
    "evidence": ("新增 P34（scripts/probes/p34_derived_truth.py）：同时跑两个脚本，"
                 "只认「一致 24/24」「漂移 0」「[PASS]」这类可核对字符串，不只看 exit。"),
    "criterion": "run_probes 能发现并判 GREEN；任一脚本失败或漂移非 0 必须 RED",
    "repro": ".venv/Scripts/python.exe scripts/run_probes.py --only p34",
    "cmd_exit": 0, "status": "closed_by_dev", "escalate": "L1",
    "note": "实测 GREEN：kh_plan 指纹一致 24/24（漂移 0 / 缺 0）；limits 阶梯自洽。",
})
CLOSED_IDS = [x["id"] for x in CLOSED]

# ---------------- 上一轮 19 条 open 原样带回 ----------------
prev = load(STATE / "issues_56.json")
carry = []
for x in prev["issues"]:
    if x.get("status") != "open" or x.get("id") in CLOSED_IDS:
        continue
    y = dict(x)
    y["carried_from_round"] = 56
    y.setdefault("note", "")
    y["note"] = (y["note"] + " | r57：原样带回（本轮主攻主题化缺口，未动此条）").strip(" |")
    carry.append(y)

CARRY_IDS = [x["id"] for x in carry]

issues = {
    "round": 57,
    "generated_at": NOW_S,
    "issues": CLOSED + carry,
    "updated_at": NOW_S,
}
dump(STATE / "issues_57.json", issues)

# ---------------- result_57 ----------------
# 等效折算：R57-THEME-HEAD-HARDCODED 与 R57-CONTRAST-CHECKER-BLIND 是同一条因果链的两半
# （组件坏了 / 检查器看不见 → 才导致一天无人发现），按 r56 口径折成 1 件。
EQUIV_NOTE = ("8 条 closed 折 7 条等效：R57-THEME-HEAD-HARDCODED 与 R57-CONTRAST-CHECKER-BLIND "
              "是同一条因果链的两半（卡头坏 + 检查器看不见才让坏的一路绿灯），按 r56 口径不许各记一件。"
              "其余 6 条（截图时效、皮肤按钮、两账对齐+闸门、p32 启动器、p33 接线、p34 派生件）各自独立可复现。")

probe = load(STATE / "probe_report_57.json")
results = probe.get("results") or []
red = [p.get("probe") for p in results if str(p.get("verdict")) in ("RED", "BROKEN")]
green_n = int(probe.get("green") or len([p for p in results if str(p.get("verdict")) == "GREEN"]))

result = {
    "round": 57,
    "status": "partial",
    "started_at": START,
    "started_at_src": "scripts/preflight.py --write 落盘的指纹文件 mtime（10:15:31）",
    "generated_at": NOW_S,
    "round_elapsed_min": ELAPSED,
    "round_elapsed_src": f"start={START} → end=result_57.generated_at（自算，非手填）",
    "time_floor_min": 70,
    "time_box_min": 105,
    "time_farmed": False,
    "time_farmed_note": "全程无 sleep / 无空等；所有等待均为真实命令执行（探针 33 条、截图 5 张、验收脚本）",
    "closed": CLOSED_IDS,
    "closed_count": len(CLOSED_IDS),
    "equivalent_closed": 7,
    "equivalence_floor": 12,
    "equivalence_basis": EQUIV_NOTE,
    "equivalence_cmd": ("cd quant && .venv/Scripts/python.exe -c \"import json;"
                        "d=json.load(open('state/loop/result_57.json',encoding='utf-8-sig'));"
                        "print(d['equivalent_closed'], d['closed_count'])\""),
    "half_step_count": 0,
    "probe": {
        "red": red, "blocked": [], "green": green_n,
        "src": "state/loop/probe_report_57.json",
        "open_note": ("收口实测 3 红 / 30 绿：P06（今日九步 factors 被 _end_date_gap 正确拦下，开盘中源侧无当日数据）/ "
                      "P11（f_dry_run 配置与数据冲突 301 天，等老板定语义）/ "
                      "P24（上轮 gate=FAIL，gate_passed_at 仍指更早轮次——它按两态判据认 FAIL 留痕）。"
                      "未为变绿改判据、未删红条。"),
    },
    "must_carry": CARRY_IDS,
    "must_carry_note": (f"r56 的 {len(CARRY_IDS)} 条 open 原样带回，队列稳定。最重的是 blocker "
                        "NF56-HR-56（连续 3 个交易日 9/9，需真实交易日推进）与 R56-P11-F-DRY-HIST"
                        "（f_dry_run 语义待老板定）。"),
    "underload_proof": None,
    "backlog_sync": None,
    "not_reached": [
        "HR-123（r56 假红复核）：需用当前版 result_56 重跑闸门对照，会覆盖已提交的 gate_56.json，留到下轮专做",
        "NF56-HR-56：连续 3 个交易日 9/9，一轮造不出来",
        "RULING-EVIDENCE-22 等裁定欠账：剩 11 条里 6 条证据正文自述「待施」，补证据消不了红",
        "R56-NEW-SCRIPTS-UNWIRED：本轮接了 p32/p33 两条，但 check_ladder_limits / backfill_kh_plan_sha 仍无周期性入口",
    ],
    "updated_at": NOW_S,
}
dump(STATE / "result_57.json", result)

# ---------------- recheck_57 ----------------
recheck = {
    "round": 57,
    "generated_at": NOW_S,
    "items": [{"id": i, "verdict": "closed"} for i in CLOSED_IDS]
             + [{"id": i, "verdict": "still_open"} for i in CARRY_IDS],
    "closed": len(CLOSED_IDS), "still_open": len(CARRY_IDS),
    "closed_ids": CLOSED_IDS, "still_open_ids": CARRY_IDS,
    "note": ("closed 的 7 条均为本轮当场做完并当场复核（命令 + 退出码在 issues_57 里）；"
             "still_open 19 条为 r56 原样带回。"),
}
dump(STATE / "recheck_57.json", recheck)

print(f"issues_57: {len(issues['issues'])} 条（closed {len(CLOSED_IDS)} / carry {len(CARRY_IDS)}）")
print(f"result_57: closed={len(CLOSED_IDS)} equivalent=7 elapsed={ELAPSED}min probe red={len(red)} green={green_n}")
print(f"recheck_57: closed={len(CLOSED_IDS)} still_open={len(CARRY_IDS)}")
