# -*- coding: utf-8 -*-
"""r59-seg3 终值落账 loop_state。"""
import json
from datetime import datetime, timedelta, timezone
from pathlib import Path

ST = Path(__file__).resolve().parents[1] / "state" / "loop" / "loop_state.json"
TZ = timezone(timedelta(hours=8))
NOW = datetime.now(TZ).isoformat(timespec="seconds")
ls = json.load(open(ST, encoding="utf-8-sig"))
ls["gate_59_open_red"] = {
    "gate_result": "FAIL (PASS=28 WARN=2 FAIL=1) exit=1（seg3 终跑，regate=4 条在册）",
    "red_lines": [
        "G26 卡上 blocker NF56-HR-56 未闭环：连续 3 交易日 9/9 结构性未到"
        "（12-05/12-06 周末无交易日，计数 1/3）——下轮（12-07 交易日收盘九步后）原样带回，优先级最高",
    ],
    "warn_lines": [
        "G22 min_per_close=3.66 >2.7（效率偏低，非造假）",
        "G31 loop_state.round=58 < max(result)=59 差 1（正常时序；闸门 PASS 才允许 align --write）",
    ],
    "regate": 4,
    "note": ("r59 同号续跑第 3 段收尾；round 不推进（G26 结构性红）。seg3 真闭环 3 条："
             "R59-F4-POSTCAP-RATIO（post_cap 门记账改乘 F 前权重：T4 0.9885→0.8991，"
             "12-04 泛化 0.8997；accept 42/42 回归；守卫内根因勘误——真机制是敞口门记账被重新填满，"
             "非旧注释所称现金约束补满）+ R59-8991-DUP-LISTEN（8991 四进程 SO_REUSEADDR 重复监听："
             "board_proxy 防重入 + p32 探针固化 RED→GREEN + 单例重启）+ R59-P12-GLOB-BAK"
             "（p12 glob 把 bak 备份当最新 issues 的探针 bug）。"
             "新立 LOST-ISSUES-SWEEP-175（失联 175 条专项，进 must_carry）与 "
             "R59-PREEXISTING-REDS-2（verify_throttle_wiring 既有红 A/B 对拍 + test_guard BLOCKED）。"
             "equivalent_closed=21 / closed=21 / 工时 76.8 分钟 / underload=False / "
             "探针 38/38 GREEN / G30 sync --check exit=0。"),
    "written_at": NOW,
}
ls["gate_last_exit"] = 1
ls["gate_last_verdict"] = "FAIL"
ls["gate_last_round"] = 59
ls["gate_last_at"] = NOW
json.dump(ls, open(ST, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
print("loop_state 终值落账", NOW)
