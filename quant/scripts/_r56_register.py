# -*- coding: utf-8 -*-
"""第 56 轮：① 12-03 的两步缺口按 HR-56 口径登记；② issues 状态与 recheck 对齐。"""
import io
import json
import shutil
from datetime import datetime

TS = datetime.now().strftime("%Y%m%dT%H%M%S")

# ---------- ① _integrity.json 登记 12-03（HR-56 明文要求的处置方式）----------
ip = "state/pipeline/_integrity.json"
shutil.copy2(ip, f"state/pipeline/_bak_integrity_{TS}.json")
doc = json.load(io.open(ip, encoding="utf-8-sig"))
doc["accepted"]["2026-12-03"] = {
    "reason": (
        "flow（资金流）/ ingest（财联社快讯）两步是实时采集步，管线 SkipStep 按设计拒绝补历史日"
        "（强行跑会把今日快讯记到 12-03 名下，等于造数据）；与已登记的 2026-11-27 同型：accept 步本身 ok。"
        "本日其余 7 步全部 ok，chain 出 434 行 / 发单 2 只 / E=1.0000 / F_total=0.9。"
        "根因在日更断链：12-03 当天没有跑管线（state/pipeline 最新为 12-02），不是补跑能力问题。"
    ),
    "evidence": {
        "cmd": "cd quant && .venv/Scripts/python.exe -m d.pipeline --as-of 2026-12-03",
        "out": ("合计 ok=7 failed=0 skipped=2 耗时 132.7s → state/pipeline/2026-12-03.json；"
                "flow/ingest 的 SkipStep 原文：采集步只服务当日：as_of=2026-12-03 ≠ 今天 2026-12-04"),
    },
    "accepted_by": "自动化 r56（HR-56 授权口径：不可回填的实时步登记在此，不许静默跳过）",
}
doc.setdefault("note", "")
json.dump(doc, io.open(ip, "w", encoding="utf-8"), ensure_ascii=False, indent=1)

# ---------- ② issues 状态对齐 ----------
xp = "state/loop/issues_56.json"
iss = json.load(io.open(xp, encoding="utf-8-sig"))
by = {i["id"]: i for i in iss["issues"]}
by["R56-DAILY-7OF9"]["status"] = "closed_by_dev"
by["R56-DAILY-7OF9"]["note"] = (
    "交付面完成：12-03 九步补跑落 state/pipeline/2026-12-03.json（ok=7/skipped=2），"
    "chain 出 434 行 / 2 单。缺口面另立 R56-DAILY-HIST-CAP。"
)
if "R56-DAILY-HIST-CAP" not in by:
    iss["issues"].append({
        "id": "R56-DAILY-HIST-CAP",
        "severity": "major",
        "area": "日更九步 · 结构性上限",
        "claim": ("flow/ingest 两步的 SkipStep 写死「采集步只服务当日」，因此**任何历史日最多 7/9**；"
                  "P06 的判据是「最近 9 个交易日每步 9/9」，对历史日在结构上不可满足。"
                  "真正该判的不是「补跑能不能凑满 9」，而是「当天有没有跑」——"
                  "12-03 当天没跑（state/pipeline 停在 12-02），这才是本轮 P06 RED 的根因"),
        "evidence": ("state/pipeline/2026-12-03.json（ok=7/skipped=2）；"
                     "state/pipeline 目录 12-02 之后无文件直到 12-03 补跑"),
        "criterion": "P06 必须区分「当日 9/9」与「历史日 7/7」，并单独判「当天是否跑过」",
        "repro": "ls -1 state/pipeline/*.json | tail -5 ; .venv/Scripts/python.exe -m d.pipeline --as-of 2026-12-03 --dry-run",
        "status": "open",
        "escalate": "L1",
        "note": "改 P06 判据需老板在确认牌上单列（HR-56 明文），本轮只登记不擅改。",
    })
iss["updated_at"] = datetime.now().astimezone().isoformat(timespec="seconds")
json.dump(iss, io.open(xp, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
print("integrity.accepted=%d  issues=%d" % (len(doc["accepted"]), len(iss["issues"])))
