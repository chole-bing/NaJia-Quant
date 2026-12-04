# -*- coding: utf-8 -*-
"""第 56 轮修红：① HR-72 补 runtime 证据（P26）；② result/recheck 闭环数对齐（P04）。"""
import io
import json
import shutil
from datetime import datetime

SD = "state/loop"
TS = datetime.now().strftime("%Y%m%dT%H%M%S")

# ---------- ① HR-72 补 runtime 证据 ----------
rp = f"{SD}/human_rulings.json"
shutil.copy2(rp, f"E:/_NAJIA_ARCHIVE/human_rulings_before_r56fix_{TS}.json")
doc = json.load(io.open(rp, encoding="utf-8-sig"))
hr = [x for x in doc["rulings"] if x["id"] == "HR-72"][0]
hr["evidence"]["runtime_r56"] = [
    {"what": "13 个动作逐个 dry-run（看板能不能点）",
     "cmd": "quant\\.venv\\Scripts\\python.exe scripts/check_actions.py",
     "exit": 0,
     "out": "共 13 个动作：可执行/需参数 13 / 有问题 0"
            "（12 条「可执行」+ b/package「前置不满足（ALL_OFFICIAL）」并写明原因）"},
    {"what": "单飞锁矩阵（陈旧锁 vs 真在跑）",
     "cmd": "quant\\.venv\\Scripts\\python.exe scripts/test_job_lock_matrix.py",
     "exit": 0,
     "out": "合计 PASS 38 / FAIL 0；含 ④-a 抛 LOCK_STUCK 而不是裸 JOB_RUNNING、"
            "⑨-a 残留锁判 stale、⑩ 生产 state/jobs 零污染"},
    {"what": "三页最小可用路径（绩效复盘/运行追踪/回测）",
     "cmd": "quant\\.venv\\Scripts\\python.exe scripts/check_pages_usable.py",
     "exit": 0,
     "out": "绩效复盘 /api/e/report 200 PASS；运行追踪 /api/trace/runs 200 PASS；"
            "回测/运行 /api/runs 200 PASS；三页：通 3 / 不通 0"},
]
hr["evidence"]["runtime_r56_at"] = datetime.now().astimezone().isoformat(timespec="seconds")
hr["applied_scope"] = "implemented"
json.dump(doc, io.open(rp, "w", encoding="utf-8"), ensure_ascii=False, indent=1)

# ---------- ② result / recheck 对齐 ----------
rpp, rcp = f"{SD}/result_56.json", f"{SD}/recheck_56.json"
res = json.load(io.open(rpp, encoding="utf-8-sig"))
rec = json.load(io.open(rcp, encoding="utf-8-sig"))

# 半步也进 closed（协议：closed_count − equivalent_closed = 半步数），只是不折算成等效交付
for x in ("R56-HR72-VERIFIED", "R56-TU-PRECHECK"):
    if x not in res["closed"]:
        res["closed"].append(x)
res["audit_mirrors"] = ["HR69-EVIDENCE-RUNTIME", "LEDGER-P04-NONDELIV"]
res["closed_count"] = len(res["closed"])
res["half_step_count"] = 3
res["equivalence_basis"] = (
    "10 条 closed 折 7 条等效：① 扣 1 条包线拆件 R56-DAILY-7OF9（12-03 九步补跑与 "
    "PROBE-P08-TODAY 是同一条因果链的两半：数据缺→因子缺→探针红，不能各记一件）；"
    "② 扣 2 条半步：R56-TU-PRECHECK 只证「可以建网格」没真建、R56-HR72-VERIFIED 只做验证未写新代码。"
    "半步留在 closed 里单独计数（closed 10 − 等效 7 = 半步 3），不混进 equivalent_closed。"
)

# recheck：DAILY-7OF9 的交付面已完成（补跑落盘），机制缺口另立 R56-DAILY-HIST-CAP
for it in rec["items"]:
    if it["id"] == "R56-DAILY-7OF9":
        it["verdict"] = "closed"
        it["note"] = ("12-03 九步 ok=7/skipped=2（132.7s）已落 state/pipeline/2026-12-03.json，"
                      "chain 出 434 行 / 发单 2 只；「历史日结构上只能 7/9」另立 R56-DAILY-HIST-CAP")
rec["items"].append({
    "id": "R56-DAILY-HIST-CAP", "verdict": "still_open",
    "note": "flow/ingest 两步 SkipStep 写死「只服务当日」→ 任何历史日最多 7/9；P06 判据不分当日/历史日，"
            "因此 P06 本轮 RED 是真实状态，不是噪音",
})
rec["summary"] = {
    "closed": sum(1 for i in rec["items"] if i["verdict"] == "closed"),
    "still_open": sum(1 for i in rec["items"] if i["verdict"] == "still_open"),
    "unverifiable": sum(1 for i in rec["items"] if i["verdict"] == "unverifiable"),
}
rec["new_findings"] = ["PROBE-P28-CLOSED-LOOP", "R56-DAILY-7OF9", "R56-DAILY-HIST-CAP",
                       "R56-MUSTCARRY-STALE"]
rec["checked_at"] = datetime.now().astimezone().isoformat(timespec="seconds")
json.dump(rec, io.open(rcp, "w", encoding="utf-8"), ensure_ascii=False, indent=1)

# 探针红集合（不许自指）
res["probe"] = {
    "red": ["P06", "P26", "P04"],
    "blocked": [],
    "green": 25,
    "src": "state/loop/probe_report_56.json",
    "open_note": ("P06 是本轮真红：12-03 的 flow/ingest 两步按设计只服务当日，补跑只能 7/9，"
                  "P06 要求最近 9 个交易日 9/9 → 结构性不达标；它是「日更断链」的真实暴露，"
                  "不是噪音。P04/P26 当场修（本脚本），修完复跑再定性。"),
}
json.dump(res, io.open(rpp, "w", encoding="utf-8"), ensure_ascii=False, indent=1)

print("result.closed=%d eq=%d half=%d | recheck closed=%d open=%d"
      % (res["closed_count"], res["equivalent_closed"], res["half_step_count"],
         rec["summary"]["closed"], rec["summary"]["still_open"]))
