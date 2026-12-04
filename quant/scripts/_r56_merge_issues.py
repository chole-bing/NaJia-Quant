# -*- coding: utf-8 -*-
"""第 56 轮：把本轮实测结果并进 issues_56（不换号覆盖旧条目，不制造同缺陷新号）。"""
import io
import json
from datetime import datetime

P = "state/loop/issues_56.json"
d = json.load(io.open(P, encoding="utf-8-sig"))
by = {i["id"]: i for i in d["issues"]}

by["PROBE-P08-TODAY"].update({
    "claim": "日历修真后 P08 RED：T=2026-12-03 而 f_daily 止于 12-02。本轮两步：① tdx 补 breadth 12-03（up=3534/down=1868/lu=105/zb=59）后重算 factors，f_daily 312→313 行、12-03 三因子全值（F_volume=0.9/F_breadth=1.0/F_limit=1.0）；② 把「静默少行」改成硬失败：d/f/compute.py 新增 _end_date_gap()，--end 是交易日却缺行 → 不写盘 + 返回 4",
    "evidence": "f_daily 313 行 / 末日 2026-12-03；三控制组 exit=4/0/4（report_56-driver.md 第 3 节）",
    "repro": ".venv/Scripts/python.exe -m d.f.compute --end 2026-12-04; echo $?   # 期望 4",
    "status": "closed_by_dev", "cmd_exit": 0,
    "note": "第一版判据直接问 cal.is_trade_day(end)，日历末日只到 12-03 → 「日历里没有」被当成「非交易日」静默放行，反例 exit=0。护栏第一次跑就抓到自己漏判，已改成「无法证明 ≠ 不需要」。",
})

by["PROBE-P24-G28"].update({
    "claim": "gate_passed_at=2026-12-03T16:34:25 早于 result_55.started_at 17:35:52，且 r55 闸门 FAIL 没有通过时刻 → 原判据①对 FAIL 轮结构性不可满足。本轮新增 scripts/g28_bookkeeping.py（轮次无关，写盘走 write_json_safe）落 gate_last_round/gate_last_verdict；P24 判据①改两态（PASS 需在窗口内且 gate_passed_round==NN；FAIL 需留痕且通过时刻只能来自更早轮次）",
    "evidence": "三红控制组：记上一轮→红 / 声称 PASS 但时刻早→红 / 写入晚于 regate→判据③独立红；P24 复跑 GREEN",
    "repro": ".venv/Scripts/python.exe scripts/g28_bookkeeping.py --round 55 && .venv/Scripts/python.exe scripts/probes/p24_g28_bookkeeping.py",
    "status": "closed_by_dev", "cmd_exit": 0, "severity": "blocker",
    "note": "改判据留痕：改后仍抓跨轮混账，并新增「FAIL 必须留痕」这条更强要求。gate_passed_round 历史值没人记过，账本显示 None，不猜。",
})

by["CAL-REBUILD-R56"].update({
    "claim": "trade_cal 停在 2026-12-01（12-02/12-03 缺）→ 本轮先重建到 12-03（3622 行），随即发现仍落后今天 1 天：is_trade_day('2026-12-04')=False 而 12-04 是交易日。再次 load(rebuild=True) 到 12-04：3623 行 / source=baostock",
    "evidence": "重建前后 rows 3622→3623，max 2026-12-03→2026-12-04；备份 data/_bak_trade_cal_*.parquet",
    "repro": ".venv/Scripts/python.exe -c \"from d import trade_cal;c=trade_cal.load();print(len(c.days),max(c.days))\"",
    "status": "closed_by_dev", "cmd_exit": 0,
})

by["PROBE-P28-CLOSED-LOOP"].update({
    "claim": "P28 绿了，但「日历谁负责重建」仍无定时义务：日更九步与 ingest/scheduler 只调 trade_cal.load()，全项目 0 处 rebuild=True。日历落后 1 天时，所有基于日历的判断（新鲜度、expect_as_of、本轮新增的 f 步硬失败）都会把「日历没覆盖」当成「非交易日」→ 静默放行或全线误红",
    "evidence": "grep -rn trade_cal.load / rebuild=True 于 d/ scripts/ accept/ → 只有 load()，无 rebuild",
    "repro": "grep -rn \"rebuild=True\" quant/d quant/scripts quant/accept | grep -v _bak",
    "status": "open", "severity": "major",
    "note": "本轮未修：改日更步骤顺序风险高于剩余时间盒，只登记 + 留 repro。",
})

NEW = [
    {
        "id": "R56-DAILY-7OF9", "severity": "major", "area": "日更九步 · 历史日结构性缺口",
        "claim": "补跑 2026-12-03 九步：ok=7 / failed=0 / skipped=2 / 132.7s，state/pipeline/2026-12-03.json 已落。跳过的是 flow 与 ingest，SkipStep 理由写死「采集步只服务当日：as_of=2026-12-03 ≠ 今天 2026-12-04」→ 历史日结构上永远最多 7/9；而 P06「9/9」判据不分当日/历史日",
        "evidence": "state/pipeline/2026-12-03.json 的 step 表；chain 输出 2026-12-03 池内 434 只 / 发单 2 只 / E=1.0000 / F_total=0.9",
        "criterion": "P06 必须区分「当日 9/9」与「历史日 7/7」，否则历史日永远判不达标或永远假绿",
        "repro": ".venv/Scripts/python.exe -m d.pipeline --as-of 2026-12-03",
        "status": "open", "escalate": "L1", "cmd_exit": 0,
        "note": "改 P06 判据属「改判据」，HR-56 要求老板在确认牌上单列 → 本轮不动，只登记。",
    },
    {
        "id": "R56-HR72-VERIFIED", "severity": "blocker", "area": "老板亲提 · HR-72（TASK-7）",
        "claim": "HR-72 三条验收串起来实跑全通：check_actions.py 13 动作 exit=0（12 可执行 + 1 前置不满足且写明原因）；test_job_lock_matrix.py PASS 38/FAIL 0（陈旧锁自动释放 / pid 存活必须 409 / 生产 state/jobs 零污染）；check_pages_usable.py 三页 3/3 通并打印可复制 curl。结论：r53 已实现，缺的是「有人把三条命令跑一遍并回执」",
        "evidence": "三条命令输出原文见 report_56-driver.md 第 4 节；看板回执 state/loop/backlog_receipt_56.json",
        "criterion": "13 行表格 exit=0；锁矩阵两反例；三页各一条最小路径命令",
        "repro": ".venv/Scripts/python.exe scripts/check_actions.py && .venv/Scripts/python.exe scripts/test_job_lock_matrix.py && .venv/Scripts/python.exe scripts/check_pages_usable.py",
        "status": "closed_by_dev", "escalate": "L0", "cmd_exit": 0,
        "note": "未写新代码，只做验证+回执；HR 条目不进 closed，由 human_rulings.applied 记。",
    },
    {
        "id": "R56-TU-PRECHECK", "severity": "major", "area": "调优前置体检 · TU",
        "claim": "distinct_pkg_sha 实测 20 > 1（20 份不同配置的包）→ 按 TU 判据允许建参数网格，不需 TU_BLOCKED。数值取自 build_task_card.py 同源计算，非手填",
        "evidence": "build_task_card --round 56 输出：distinct_pkg_sha = 20（P2 出 20 条，1 包 1 条批任务）",
        "criterion": "报告出现 TU_BLOCKED 或 distinct_pkg_sha>1 的实测输出，二者必居其一",
        "repro": ".venv/Scripts/python.exe scripts/build_task_card.py --round 56 | grep distinct_pkg_sha",
        "status": "closed_by_dev", "escalate": "L0", "cmd_exit": 0,
        "note": "半步级：只证明「可以建网格」，没真建。不算等效闭环。",
    },
    {
        "id": "R56-MUSTCARRY-STALE", "severity": "minor", "area": "账本 · 卡片新鲜度",
        "claim": "task_card_56 的 blocker 里 PROBE-P12 标 RED，但当场跑 p12_must_carry_wiring.py 是 GREEN（6 条必须项全兑现、消费者兼容 2/2）。卡片 blocker 来自上一轮快照，不是当场探针状态 → G26「挑软柿子」可能读假名单",
        "evidence": "p12 单跑 verdict=GREEN；run_probes 28/28 GREEN",
        "criterion": "卡片 PROBE-* 条目必须与最新 probe_report 同源",
        "repro": ".venv/Scripts/python.exe scripts/probes/p12_must_carry_wiring.py",
        "status": "open", "escalate": "L1",
        "note": "本轮未改 build_task_card（风险高、时间不够），只登记。",
    },
]
have = {i["id"] for i in d["issues"]}
d["issues"] += [x for x in NEW if x["id"] not in have]

d["coverage"] = {
    "card_items": 91, "card_blockers": 9, "blockers_touched": 5, "blockers_closed": 4,
    "blockers_open": [
        "PT-运行追踪最小闭环（trace 7/7 通过含反例标红，缺看板截图）",
        "NF87-HR-87（G22 判据缺口，未动）",
        "NF89-HR-89（r42/r43 等效回填，未动）",
        "NF56-HR-56（日更连续 3 天，本轮只有 1 天）",
    ],
    "probes": "28/28 GREEN（开跑 2 RED：P08/P24）",
}
d["new_findings_count"] = len(d["issues"])
d["carryover"] = [
    "PROBE-P28-CLOSED-LOOP", "R56-DAILY-7OF9", "R56-MUSTCARRY-STALE",
    "NF87-HR-87", "NF89-HR-89", "NF56-HR-56", "PT-运行追踪最小闭环", "BOARD-B-PACKAGE-FAILED",
    "RULING-EVIDENCE-22", "HR43-C3-NOEVID", "HR109-SELL-SIDE", "LEDGER-C2-INVERSION",
    "MC-P11-OBS", "R50-06", "R50-07",
]
d["updated_at"] = datetime.now().astimezone().isoformat(timespec="seconds")
json.dump(d, io.open(P, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
print("issues=%d open=%d closed=%d" % (
    len(d["issues"]),
    sum(1 for i in d["issues"] if i["status"] == "open"),
    sum(1 for i in d["issues"] if i["status"] != "open")))
