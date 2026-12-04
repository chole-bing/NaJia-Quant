# -*- coding: utf-8 -*-
"""第 56 轮：给 HR-68 回填 runtime 证据（审计判 no_cmd：有 out 无 cmd）。

关键：审计的 EVIDENCE_KEYS 只认 evidence / evidence_rNN / partial_evidence，
所以 runtime 证据必须嵌在 evidence 里，写成顶层 runtime_r56 是扫描不到的。
"""
import io
import json
import shutil
from datetime import datetime

SD = "state/loop"
TS = datetime.now().strftime("%Y%m%dT%H%M%S")
rp = "%s/human_rulings.json" % SD
shutil.copy2(rp, "E:/_NAJIA_ARCHIVE/human_rulings_before_r56_hr68_%s.json" % TS)
doc = json.load(io.open(rp, encoding="utf-8-sig"))
by = {r["id"]: r for r in doc["rulings"]}
now = datetime.now().astimezone().isoformat(timespec="seconds")

ev = [
    {
        "what": "七块各有稳定 id + 每块在 sources.blocks 里声明数据源（acceptance 第 1 句）",
        "cmd": ".venv/Scripts/python.exe scripts/check_overview_blocks.py",
        "exit": 0,
        "out": ("PASS；七块 7/7 有源 / 缺 0 / missing_blocks=[]；"
                "ov-advice→health_report.json+health.freshness(fields=3) "
                "ov-events→events_<date>.parquet(4) ov-event-analysis→resolve.py today.events.escore/levels(3) "
                "ov-strategy-run→state/pipeline/<date>.json(2) ov-strategy-brief→health_report.json(3) "
                "ov-market→breadth_daily.parquet(4) ov-market-analysis→f_daily.parquet(3)"),
    },
    {
        "what": "控制组正例（判据不是恒绿）",
        "cmd": ".venv/Scripts/python.exe scripts/check_overview_blocks.py --selftest",
        "exit": 0,
        "out": "控制组通过：正例 7/7 绿 / source 缺失反例红且指名 / status 非 ok 反例红",
    },
    {
        "what": "反例：把 ov-market 数据源改名 → 必须 missing + 指名（acceptance 第 3 句）",
        "cmd": ".venv/Scripts/python.exe scripts/_r56_hr68_counter.py",
        "exit": 0,
        "out": ("[反例] ov-market.source: 'd/out/breadth_daily.parquet' → 'breadth_daily_RENAMED.parquet'；"
                "check_overview_blocks exit=1；七块 6/7 有源 / 缺 1；"
                "[MISS] ov-market: source_path 不存在 E:/nonexistent/breadth_daily_RENAMED.parquet "
                "→ 判红且点名块名+缺失源，未静默为空或 0"),
    },
    {
        "what": "1440 截图（acceptance 第 4 句）+ 页面确认真渲染 7 块",
        "cmd": ".venv/Scripts/python.exe scripts/_r56_shot_overview.py",
        "exit": 0,
        "out": ("shot ok: E:/_NAJIA_ARCHIVE/hr68_overview_1440_r56.png 340746 bytes（1440×2600，Edge headless）；"
                "总览页 7 块齐渲染（今日建议/事件/事件分析/策略运行情况/策略简述/今日市场数据/市场数据分析）。"
                "注：总览路由是 /，/overview 实测 404（第一版截错成 404 页，已修正并留痕）"),
    },
    {
        "what": "「暂无数据」必须给原因的实现核查（must_do 第 3 条）",
        "cmd": "grep -n 暂无数据 ui/static/pages/overview.html",
        "exit": 0,
        "out": ("唯一出口在第 900 行：parts.length ? parts.join('<br>') : '暂无数据（见下方来源说明）'；"
                "每张卡另渲染 ov7__src 一行列出 source→fields→updated_at，"
                "所以不存在只显示「—」而无原因的分支"),
    },
]

for rid in ("HR-68",):
    if rid in by:
        e = by[rid].setdefault("evidence", {})
        e["runtime_r56"] = ev
        e["runtime_r56_at"] = now
        by[rid]["updated_at"] = now

json.dump(doc, io.open(rp, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
print("patched HR-68 runtime 证据（5 条 cmd+exit+out，嵌在 evidence 内）")
