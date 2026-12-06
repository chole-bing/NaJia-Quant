# -*- coding: utf-8 -*-
"""r59-seg4 修正③：G12 熔断计数 + G24 超时登记 skip_log + loop_state seg4 终值。"""
import csv
import json
from datetime import datetime, timedelta, timezone
from pathlib import Path

Q = Path(__file__).resolve().parents[1]
TZ = timezone(timedelta(hours=8))
NOW = datetime.now(TZ).isoformat(timespec="seconds")

# ---- 1. loop_state.consecutive_open 补 2 条（G12） ----
ST = Q / "state" / "loop" / "loop_state.json"
ls = json.load(open(ST, encoding="utf-8-sig"))
co = ls.setdefault("consecutive_open", {})
for k in ("R59-TRIM-DEAD-PATH", "R59-PREEXISTING-REDS-2"):
    co[k] = int(co.get(k, 0)) + 1
ls["consecutive_open_src"] = "recheck_59.json still_open_ids（seg4 gatefix3 现算）"
ls["consecutive_open_note_r59seg4"] = (
    "seg4 新增计数：R59-TRIM-DEAD-PATH（结构性事实，不修产品，挂账防遗忘）+ "
    "R59-PREEXISTING-REDS-2（seg4 实现待复核，G11 退 open）；计数从 1 起算（承 seg3 账本）")
json.dump(ls, open(ST, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
print("consecutive_open +2 →", len(co), "条")

# ---- 2. skip_log.csv 登记 seg4 超时收尾（G24 WARN 义务） ----
LOG = Q / "state" / "loop" / "skip_log.csv"
new = not LOG.exists()
with open(LOG, "a", encoding="utf-8", newline="") as f:
    w = csv.writer(f)
    if new:
        w.writerow(["ts", "round", "kind", "reason", "note"])
    w.writerow([NOW, "59", "overtime_close",
                "round_elapsed_min=108.6 > time_box=105（seg1-4 同号续跑累计，G24 WARN 义务登记）",
                "r59 同号续跑第 4 段收尾超时：结构性 G26（NF56-HR-56 等交易日）导致 round 不推进，"
                "四段累计工时跨自动化触发窗口。下轮（12-07 收盘九步后）先吃 blocker 再收尾"])
print("skip_log 登记完成")

# ---- 3. loop_state seg4 终值（gate_59_open_red 更新） ----
ls = json.load(open(ST, encoding="utf-8-sig"))
ls["gate_59_open_red"] = {
    "gate_result": "FAIL (PASS=27 WARN=3 FAIL=1) exit=1（seg4 终跑；唯一 FAIL=G26 结构性）",
    "red_lines": [
        "G26 卡上 blocker NF56-HR-56 未闭环：连续 3 交易日 9/9 结构性未到"
        "（12-05/12-06 周末无交易日，计数 1/3）——下轮（12-07 交易日收盘九步后）原样带回，优先级最高",
    ],
    "warn_lines": [
        "G22 min_per_close=4.72 >2.7（效率偏低：closed 21 条含大量跨段对账条目，非造假）",
        "G24 累计 108.6 分钟 > 时间盒 105（同号续跑四段跨自动化触发窗口；已登记 skip_log）",
        "G31 loop_state.round=58 < max(result)=59 差 1（正常时序；闸门 PASS 才允许 align --write）",
    ],
    "regate": "见 gate_59.json（seg4 收口后 postwrite 复跑）",
    "note": ("r59 同号续跑第 4 段收尾。seg4 真交付 2 条（按 G11 退 open 待复核）："
             "① R59-PREEXISTING-REDS-2——verify_throttle_wiring 夹具化重写（根因=HR-117 判据过期："
             "总敞口门已移交 base×λ+max_total_pos，旧脚本硬编码 0.40；固定夹具+门现算+反例三态直调 "
             "exit=0，A/B 旧码 exit=1）；d/test_guard「缺测试集」系误诊（parquet 自 11-16 即在，"
             "exit=2 是设计内负控制；登记制 unlock u-20261206T221542→read 819295 行 exit=0→lock）。"
             "② HR-121 三层补齐（老板亲提）：库层 scan_libs 11 库 + 数据层 scan_data "
             "kh/复权 docstring 原文 + 36 parquet 元数据 + /a 两卡，check_mining_three_layers.py "
             "exit=0 含 404/标缺反例。新立 R59-TRIM-DEAD-PATH（minor/L1 结构性事实不修产品）。"
             "equivalent_closed=21 / closed=21 / 累计工时 108.6 分钟 / underload=False / "
             "探针 38/38 GREEN / G30 sync --check exit=0 / HR 未 applied 37/126。"),
    "written_at": NOW,
}
ls["gate_last_exit"] = 1
ls["gate_last_verdict"] = "FAIL"
ls["gate_last_round"] = 59
ls["gate_last_at"] = NOW
json.dump(ls, open(ST, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
print("loop_state seg4 终值落账", NOW)
