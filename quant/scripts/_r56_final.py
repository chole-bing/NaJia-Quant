# -*- coding: utf-8 -*-
"""第 56 轮第二段收尾：把新交付并入 issues / result / recheck。"""
import io
import json
from datetime import datetime

SD = "state/loop"
now = datetime.now().astimezone()

ip = f"{SD}/issues_56.json"
iss = json.load(io.open(ip, encoding="utf-8-sig"))
by = {i["id"]: i for i in iss["issues"]}

by["PROBE-P28-CLOSED-LOOP"].update({
    "claim": ("「日历谁负责重建」从人肉改成管线义务：d/pipeline.py 新增 `_ensure_calendar()` 作日更"
              "第 0 步 —— 读 meta.generated_at，不是今天就 `load(rebuild=True)` 现场重建；"
              "重建后仍不是今天 → RuntimeError，管线 exit=3，**不许拿旧日历继续跑**。"
              "不用「末日<今天」当判据（周末末日永远小于今天，会每天白重建）"),
    "evidence": "正例 skip（日历今天已构建，末日 2026-12-04）；反例 RuntimeError: 重建后 generated_at 仍是 2026-12-04，不是 2026-12-05 → 拒绝继续；接线实测 [0/9] calendar 行出现在 pipeline 输出首行",
    "criterion": "日更跑到第二天时日历自动重建；重建失败必须非零退出",
    "repro": ".venv/Scripts/python.exe -m d.pipeline --as-of 2026-12-04 --only config   # 首行应为 [0/9] calendar",
    "status": "closed_by_dev", "cmd_exit": 0, "severity": "major",
})

by["R56-MUSTCARRY-STALE"].update({
    "claim": ("卡片 blocker 与探针实测脱钩：build_task_card 之前对 probe_report_<NN>.json 的**新鲜度"
              "不做任何校验**，报告过旧就把早已转绿的探针继续挂成 blocker。已加新鲜度闸："
              "报告 >6 小时 → 拒绝出卡（exit=3）并点名该跑哪条命令；NAJIA_ALLOW_STALE_PROBES=1 才豁免且留 WARN"),
    "evidence": "新鲜报告 exit=0 且 blocker 9→5；把 mtime 伪装成 8 小时前 → exit=3 并打印 [FAIL] …先跑 run_probes --write",
    "criterion": "旧报告不许铺新卡；新鲜报告正常出卡且 blocker 数与 probe_report 一致",
    "repro": ".venv/Scripts/python.exe scripts/build_task_card.py --round 56",
    "status": "closed_by_dev", "cmd_exit": 0,
})

if "R56-PARTIAL-LEDGER" not in by:
    iss["issues"].append({
        "id": "R56-PARTIAL-LEDGER",
        "severity": "major",
        "area": "日更九步 · 账本污染",
        "claim": ("`--only` 子集运行会写当日正式账 `<date>.json`：验证第 0 步时跑了一次 "
                  "`--only config`，`state/pipeline/2026-12-04.json` 被写成「ok=1」，P06 立刻判"
                  "「今日 9 步只 1 步 ok」。已改：全量跑才写 `<date>.json`；子集跑在正式账不存在时"
                  "落 `<date>.partial.json`，正式账已存在时**一个字节都不动**"),
        "evidence": "md5 e2c23eaebbbc99bbdb51bf6e0d90ab4f 前后一致（子集跑未动 12-03 正式账）；无正式账时落 2026-12-04.partial.json；测试残片已归档 E:/_NAJIA_ARCHIVE/pipeline_2026-12-04_partial_test_artifact.json",
        "criterion": "子集运行不得改变当日正式账；P06 不得因测试性运行转红",
        "repro": "md5sum state/pipeline/2026-12-03.json; .venv/Scripts/python.exe -m d.pipeline --as-of 2026-12-03 --only config --resume; md5sum state/pipeline/2026-12-03.json",
        "status": "closed_by_dev", "escalate": "L1", "cmd_exit": 0,
        "note": "残片删除前已归档并在此点名——删的是我自己 5 分钟前造的测试产物，不是历史账。",
    })

iss["carryover"] = [x for x in iss["carryover"] if x not in
                    ("PROBE-P28-CLOSED-LOOP", "R56-MUSTCARRY-STALE")]
if "R56-DAILY-HIST-CAP" not in iss["carryover"]:
    iss["carryover"].append("R56-DAILY-HIST-CAP")
iss["updated_at"] = now.isoformat(timespec="seconds")
json.dump(iss, io.open(ip, "w", encoding="utf-8"), ensure_ascii=False, indent=1)

NEW_CLOSED = ["PROBE-P28-CLOSED-LOOP", "R56-MUSTCARRY-STALE", "R56-PARTIAL-LEDGER"]

rp = f"{SD}/result_56.json"
res = json.load(io.open(rp, encoding="utf-8-sig"))
for x in NEW_CLOSED:
    if x not in res["closed"]:
        res["closed"].append(x)
res["closed_count"] = len(res["closed"])
res["equivalent_closed"] = 10
res["half_step_count"] = 3
res["equivalence_basis"] = (
    "13 条 closed 折 10 条等效：① 扣 1 条包线拆件 R56-DAILY-7OF9（与 PROBE-P08-TODAY 是同一条"
    "因果链的两半：数据缺→因子缺→探针红，不能各记一件）；② 扣 2 条半步 R56-TU-PRECHECK / "
    "R56-HR72-VERIFIED（只验证未写新代码、只证可建网格未真建）。半步留在 closed 里单列"
    "（closed 13 − 等效 10 = 半步 3），不混进 equivalent_closed。"
)
res["closed_breakdown"] = {
    "真交付": ["PROBE-P08-TODAY", "PROBE-P24-G28", "R56-DAILY-7OF9",
             "PROBE28-CAL-VS-OUT", "LEDGER-P04-PROBE-SCHEMA", "PT-运行追踪最小闭环",
             "BOARD-SVC-8877-R56", "PROBE-P28-CLOSED-LOOP", "R56-MUSTCARRY-STALE",
             "R56-PARTIAL-LEDGER"],
    "半步": ["R56-HR72-VERIFIED", "R56-TU-PRECHECK"],
    "数据修复": ["CAL-REBUILD-R56"],
}
res["probe"] = {"red": [], "blocked": [], "green": 28,
                "src": "state/loop/probe_report_56.json",
                "open_note": "开跑 2 RED（P08 缺 12-03 行 / P24 跨轮混账）；收轮待复核"}
res["must_carry"] = ["R56-DAILY-HIST-CAP", "NF87-HR-87", "NF89-HR-89", "NF56-HR-56",
                     "RULING-EVIDENCE-22", "HR43-C3-NOEVID", "HR109-SELL-SIDE",
                     "LEDGER-C2-INVERSION", "MC-P11-OBS", "R50-06", "R50-07",
                     "BOARD-B-PACKAGE-FAILED"]
res["updated_at"] = now.isoformat(timespec="seconds")
json.dump(res, io.open(rp, "w", encoding="utf-8"), ensure_ascii=False, indent=1)

cp = f"{SD}/recheck_56.json"
rec = json.load(io.open(cp, encoding="utf-8-sig"))
have = {i["id"] for i in rec["items"]}
for x in NEW_CLOSED:
    if x not in have:
        rec["items"].append({"id": x, "verdict": "closed",
                             "note": "本轮实跑修改 + 正反例，见 issues_56 对应条目"})
for it in rec["items"]:
    if it["id"] == "R56-MUSTCARRY-STALE":
        it["verdict"] = "closed"
        it["note"] = "新鲜度闸已加：旧报告 exit=3、新鲜报告 exit=0 且 blocker 9→5"
    if it["id"] == "PROBE-P28-CLOSED-LOOP":
        it["verdict"] = "closed"
        it["note"] = "第 0 步 _ensure_calendar 已接线；正例 skip / 反例 exit=3"
rec["summary"] = {
    "closed": sum(1 for i in rec["items"] if i["verdict"] == "closed"),
    "still_open": sum(1 for i in rec["items"] if i["verdict"] == "still_open"),
    "unverifiable": sum(1 for i in rec["items"] if i["verdict"] == "unverifiable"),
}
rec["checked_at"] = now.isoformat(timespec="seconds")
json.dump(rec, io.open(cp, "w", encoding="utf-8"), ensure_ascii=False, indent=1)

print("closed=%d equivalent=%d half=%d | recheck closed=%d open=%d"
      % (res["closed_count"], res["equivalent_closed"], res["half_step_count"],
         rec["summary"]["closed"], rec["summary"]["still_open"]))
print("still_open ids:", [i["id"] for i in rec["items"] if i["verdict"] == "still_open"])
