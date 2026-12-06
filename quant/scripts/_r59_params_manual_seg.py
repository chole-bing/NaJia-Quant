# -*- coding: utf-8 -*-
"""r59 · HR-119 打样补段（v2 · 修复 v1 丢块 bug）。

v1 事故：命中目标 path 后只把 path 行写进 out，把条目其余字段（source/value/…）
收进 block 变量却忘了 out.extend(block) —— 8+2 条条目被削成只剩新增段，153 行蒸发。
v2 正确做法：先把整块原样抄进 out，再在块尾插入缺的段；已有同名字段一律跳过。
"""
import re
from pathlib import Path

P = Path("accept/params.yaml")
text = P.read_text(encoding="utf-8")

MANUAL = {
    "f_factors.total_rule": {
        "outputs": "F_total 聚合硬锁 min：d/f/compute.py:335 df[enabled_cols].min(axis=1)（禁连乘，W-1 定夺）；"
                   "gate selftest G1.6 校验镜像一致（本参数与代码写死口径不许分叉）",
    },
    "f.F_breadth.breadth_ratio": {
        "runtime": "d/f/compute.py:278-280：5 日涨跌家数比均值 ma5 与本阈值比较，ma5 < breadth_ratio → F_breadth=0.85，"
                   "且该日 alerts 计 1；广度底座缺列时整列 NULL 不编造（compute.py:327）",
        "outputs": "F_breadth 列（0.85/1.0/NaN）与 alerts 的 breadth 位写进 f_daily.parquet，经 f_raw min 聚合进 f_total",
    },
    "f.F_limit.limit_up_cnt": {
        "runtime": "d/f/compute.py:289：当日涨停家数 lu < limit_up_cnt → 条件 m1 参与 F_limit 判定；"
                   "源头列 limit_up 来自 breadth 底座（compute.py:316-318 merge）",
        "outputs": "F_limit 列（0.85/1.0/NaN）与 alerts 的 limit 位写进 f_daily.parquet，经 f_raw min 聚合进 f_total",
    },
    "f.F_limit.zhaban_rate": {
        "runtime": "d/f/compute.py:290：炸板率 zb_rate > zhaban_rate → 条件 m2 参与 F_limit 判定；"
                   "zb_rate=炸板/(涨停+炸板)，由 breadth 底座提供",
        "outputs": "同 F_limit 输出（F_limit 列 + alerts limit 位 → f_raw → f_total）",
    },
    "f.F_liquid.L1_pct": {
        "runtime": "当前未接线：F_liquid 在 d/f/registry.yaml:151 有定义（pct_self < L1_pct → 0.70），"
                   "但 compute.run() 只算 F_volume/F_breadth/F_limit 三源，F_liquid 走 compute.py:326 「无源 → NULL」分支。"
                   "参数为预留档位，标 untested（元规则 46），不许拿设计值当验证值陈述",
        "outputs": "当前无输出（列强制 NaN）；接线后应产出 F_liquid 列并经 f_raw min 聚合",
    },
    "f.F_liquid.L2_ratio": {
        "runtime": "当前未接线：同 L1_pct——registry.yaml:152 定义 cond amount / ma20_amount < L2_ratio → 0.50，"
                   "run() 未消费，列强制 NaN（compute.py:326）。标 untested",
        "outputs": "当前无输出（列强制 NaN）；接线后同 F_liquid 输出路径",
    },
    "f.F_liquid.L3_vs_median": {
        "runtime": "当前未接线：同 L1_pct——registry.yaml:153 定义 cond amount / pool_median < L3_vs_median → 0.60，"
                   "run() 未消费，列强制 NaN（compute.py:326）。标 untested",
        "outputs": "当前无输出（列强制 NaN）；接线后同 F_liquid 输出路径",
    },
    "f.__enabled__": {
        "runtime": "聚合开关镜像：d/f/compute.py:56 enabled_ids(cfg) 读 registry factors[].enabled，run():302 据此取启用列做 min 聚合；"
                   "ui/api/config_bridge.py:178 把启用集合镜像成本参数（值为逗号分隔因子名），关掉的因子列写 NULL 不写 0（compute.py:330）",
        "outputs": "决定 f_raw/f_total 的聚合列集合（间接输出到 f_daily.parquet）；不单独落列",
    },
    "cost.MIN_COMMISSION": {
        "outputs": "成交回报里的 fee 字段（e/ingest/paper.py:458 max(amount*rate, MIN_COMMISSION) 与 e/run_daily.py:85 同口径），"
                   "落 trades parquet 的每笔成本列",
    },
    "cost.INIT_CAPITAL": {
        "outputs": "模拟账户初始权益（c/kh_plan.py:215 init_capital 兜底；回测与绩效复盘的权益曲线起点）",
    },
}

lines = text.splitlines()
out = []
i = 0
patched = []
while i < len(lines):
    line = lines[i]
    out.append(line)
    m = re.match(r"^-\s*path:\s*(\S+)\s*$", line)
    if m and m.group(1) in MANUAL:
        path = m.group(1)
        j = i + 1
        block = []
        while j < len(lines) and not re.match(r"^-\s*path:", lines[j]):
            block.append(lines[j])
            j += 1
        # v2 关键：原块原样保留
        out.extend(block)
        have = {b.split(":", 1)[0].strip() for b in block if ":" in b}
        add = []
        seg = MANUAL[path]
        if "runtime" in seg and "runtime" not in have:
            add.append("  runtime: >-")
            add.append("    " + seg["runtime"])
        if "outputs" in seg and "outputs" not in have:
            add.append("  outputs: >-")
            add.append("    " + seg["outputs"])
        out.extend(add)
        patched.append(path + " 保留" + str(len(block)) + "行原字段 +" + str(len(add)))
        i = j
        continue
    i += 1

P.write_text("\n".join(out) + "\n", encoding="utf-8")
print("patched:", len(patched))
for p in patched:
    print(" ", p)
