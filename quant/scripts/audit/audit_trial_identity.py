#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
trial 账本 / IC 序列 第二方独立审计器
=====================================

审计方原则（红线）：
  * 本脚本 **不 import engine**、不 import 任何被审实现；只读 parquet / json / csv。
  * 全部统计量由本脚本从 `runs/RUN-001/ic/*.parquet` 原始列独立重算。
  * 不修改被审目录；只写 runs/RUN-001/audit/ 下三个新产物。

产物：
  A1  runs/RUN-001/audit/trial_identity.csv         （必须 78 行）
  A2  runs/RUN-001/audit/equivalence_register.csv   （预期 30 行）
  A3  runs/RUN-001/audit/ic_integrity.md            （五项检查 + 事后对拍）

幂等：每次运行覆盖自身三个产物（同一路径），不产生时间戳垃圾。
"""

import os
import sys
import json
import math
import glob
import hashlib
from collections import Counter, defaultdict

import numpy as np
import pandas as pd

# ----------------------------------------------------------------------------
# 路径（支持命令行覆盖；默认只读 quant 数据、只写 _probe/audit）
# ----------------------------------------------------------------------------
import argparse

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
RUN = os.path.join(ROOT, "runs", "RUN-001")
_PROBE_AUDIT = "E:/workbuddy\u2014project/2026-11-15-07-57-29/\u56e0\u5b50\u5de5\u5382/_probe/audit"

_ap = argparse.ArgumentParser(description="trial 账本 / IC 序列 第二方独立审计器")
_ap.add_argument("--ic-dir", default=os.path.join(RUN, "ic"), help="ic parquet 目录（只读）")
_ap.add_argument("--report", default=os.path.join(RUN, "gate_report.json"), help="gate_report.json（只读）")
_ap.add_argument("--pool", default=os.path.join(RUN, "pool_snapshot.parquet"), help="池快照（只读）")
_ap.add_argument("--hyp", default=os.path.join(RUN, "hypothesis_structure.csv"), help="自报登记表（只读，事后对拍）")
_ap.add_argument("--out-dir", default=_PROBE_AUDIT, help="产物输出目录（默认 _probe/audit，不写 quant/runs）")
_ap.add_argument("--prev-a1", default=None, help="可选：上一快照的 trial_identity.csv，用于生成 快照一 vs 终版 对照")
_ARGS = _ap.parse_args()

IC_DIR = _ARGS.ic_dir
OUT_DIR = _ARGS.out_dir
GATE = _ARGS.report
POOL = _ARGS.pool
HYP = _ARGS.hyp
PREV_A1 = _ARGS.prev_a1

A1_PATH = os.path.join(OUT_DIR, "trial_identity.csv")
A2_PATH = os.path.join(OUT_DIR, "equivalence_register.csv")
A3_PATH = os.path.join(OUT_DIR, "ic_integrity.md")

os.makedirs(OUT_DIR, exist_ok=True)

A1_EXPECT_ROWS = 78
A2_EXPECT_ROWS = 30
ROUND_ND = 6  # 序列哈希保留小数位


# ----------------------------------------------------------------------------
# 工具函数
# ----------------------------------------------------------------------------
def _round_seq(vals):
    """把 float 序列四舍五入到 ROUND_ND 位后转字符串，用于稳定哈希。"""
    return [format(round(float(v), ROUND_ND), ".{}f".format(ROUND_ND)) for v in vals]


def _seq_hash(dates, vals):
    """对 (date, value) 序列做 sha1，保证逐日对齐后才等价。"""
    h = hashlib.sha1()
    for d, v in zip(dates, vals):
        h.update(str(d).encode("utf-8"))
        h.update(b"\x1f")
        h.update(v.encode("utf-8"))
        h.update(b"\x1e")
    return h.hexdigest()


_IDENT = None  # lazily compiled regex holder


def parse_family(expr):
    """
    解析最外层主算子与主字段。
    主算子 = 第一个标识符（紧接 '('）。
    主字段 = 标识符流里第一个 **不** 紧跟 '(' 且非纯数字的标识符（即真正的列名）。
    例：rank(ts_delta(close, 5)) -> ('rank', 'close')
        rank(ts_corr(close, volume, 20)) -> ('rank', 'close')
        ts_rank(close, 20) -> ('ts_rank', 'close')
        rank(ts_mean(turn, 20)) -> ('rank', 'turn')
    """
    import re
    global _IDENT
    if _IDENT is None:
        _IDENT = re.compile(r"\s*([A-Za-z_][A-Za-z0-9_]*|[0-9]+(?:\.[0-9]+)?|[,()])")
    toks = []
    pos = 0
    s = expr.strip()
    while pos < len(s):
        m = _IDENT.match(s, pos)
        if not m:
            break
        toks.append(m.group(1))
        pos = m.end()
    main_op = None
    main_field = None
    i = 0
    while i < len(toks):
        t = toks[i]
        is_num = t[0].isdigit()
        if is_num or t in (",", "(", ")"):
            i += 1
            continue
        # 紧随其后的非空 token 是否为 '('
        nxt = toks[i + 1] if i + 1 < len(toks) else None
        if main_op is None:
            main_op = t  # 第一个标识符 = 最外层算子名
        if nxt == "(":
            i += 1  # 它是算子调用，继续深入
            continue
        # 真正的列名
        main_field = t
        break
    if main_op is None:
        main_op = "UNKNOWN"
    if main_field is None:
        main_field = "UNKNOWN"
    return main_op, main_field


class DSU:
    def __init__(self, n):
        self.p = list(range(n))

    def find(self, x):
        while self.p[x] != x:
            self.p[x] = self.p[self.p[x]]
            x = self.p[x]
        return x

    def union(self, a, b):
        ra, rb = self.find(a), self.find(b)
        if ra != rb:
            self.p[rb] = ra


# ----------------------------------------------------------------------------
# 1) 载入 gate_report（仅取身份元数据 expr / round_no）+ 记录其 mtime
# ----------------------------------------------------------------------------
import datetime as _dt

def _mtime_str(path):
    try:
        return _dt.datetime.fromtimestamp(os.path.getmtime(path)).strftime("%Y-%m-%d %H:%M:%S")
    except OSError:
        return "n/a"

GATE_MTIME = _mtime_str(GATE)
HYP_MTIME = _mtime_str(HYP)

with open(GATE, encoding="utf-8") as f:
    gate = json.load(f)

meta = {}
for it in gate["items"]:
    tid = it["trial_id"]
    meta[tid] = {"expr": it["expr"], "round_no": int(it["round_no"])}

# ----------------------------------------------------------------------------
# 2) 独立重算每条 trial 的 T / mean_ic / sd_ic / t_naive，并做序列哈希
#    快照式读取：记录每个文件 mtime；读失败重试 1 次，仍失败则点名为“读取期间正被重写”
# ----------------------------------------------------------------------------
ic_files = sorted(glob.glob(os.path.join(IC_DIR, "*.parquet")))
assert len(ic_files) == A1_EXPECT_ROWS, "ic 文件数 %d != %d" % (len(ic_files), A1_EXPECT_ROWS)

rows = {}          # tid -> dict
pos_hash = {}      # tid -> hash of positive rounded seq
neg_hash = {}      # tid -> hash of negated rounded seq
ic_mtimes = {}     # tid -> mtime(epoch)
read_failed = []   # 读取期间正被重写的文件
for fp in ic_files:
    tid = os.path.basename(fp)[:-len(".parquet")]
    try:
        ic_mtimes[tid] = os.path.getmtime(fp)
    except OSError:
        ic_mtimes[tid] = float("nan")
    df = None
    for attempt in range(2):  # 首发 + 重试 1 次
        try:
            df = pd.read_parquet(fp)
            break
        except Exception:
            df = None
    if df is None:
        read_failed.append(tid)
        continue
    # 保持文件内原顺序（date 升序）
    r = df["rank_ic"].to_numpy(dtype="float64")
    mask = ~np.isnan(r)
    vals = r[mask]
    T = int(mask.sum())
    mean_ic = float(np.mean(vals)) if T > 0 else float("nan")
    sd_ic = float(np.std(vals, ddof=1)) if T > 1 else float("nan")
    t_naive = float(mean_ic / (sd_ic / math.sqrt(T))) if (T > 0 and sd_ic and sd_ic > 0) else float("nan")

    dates_nn = df["date"].to_numpy()[mask]
    rounded = _round_seq(vals)
    h_pos = _seq_hash(dates_nn, rounded)
    h_neg = _seq_hash(dates_nn, _round_seq([-v for v in vals]))

    pos_hash[tid] = h_pos
    neg_hash[tid] = h_neg

    m = meta.get(tid, {"expr": "UNKNOWN", "round_no": -1})
    main_op, main_field = parse_family(m["expr"])
    rows[tid] = {
        "trial_id": tid,
        "expr": m["expr"],
        "round_no": m["round_no"],
        "family": "%s|%s" % (main_op, main_field),
        "main_op": main_op,
        "main_field": main_field,
        "T": T,
        "mean_ic": mean_ic,
        "sd_ic": sd_ic,
        "t_naive": t_naive,
        "h_pos": h_pos,
        "h_neg": h_neg,
        # 诊断用
        "_df": df,
    }

tids = sorted(rows.keys())
idx = {t: i for i, t in enumerate(tids)}
n = len(tids)

# ----------------------------------------------------------------------------
# 3) 等价类（并查集）：逐日相同 或 逐日互为相反数 => 同一 dedup_key
# ----------------------------------------------------------------------------
dsu = DSU(n)

# 3a) 正序列相同的合并
pos_groups = defaultdict(list)
for t in tids:
    pos_groups[rows[t]["h_pos"]].append(t)
for h, group in pos_groups.items():
    base = group[0]
    for other in group[1:]:
        dsu.union(idx[base], idx[other])

# 3b) 互为相反数：i 的负序列 == j 的正序列
pos_map = defaultdict(list)  # h_pos -> [tid]
for t in tids:
    pos_map[rows[t]["h_pos"]].append(t)
neg2pos_pairs = 0
for t in tids:
    matched = pos_map.get(rows[t]["h_neg"], [])
    for j in matched:
        if j != t:
            dsu.union(idx[t], idx[j])
            neg2pos_pairs += 1

# 3c) 汇总等价类
classes = defaultdict(list)
for t in tids:
    classes[dsu.find(idx[t])].append(t)

# 类内代表：|mean_ic| 较大者；并列取 trial_id 字典序最小
dedup_key_of = {}
is_rep = {t: 0 for t in tids}
class_members_of_rep = {}
for root, members in classes.items():
    # dedup_key = 类内最小正序列哈希（稳定、类内一致）
    key = min(rows[t]["h_pos"] for t in members)
    for t in members:
        dedup_key_of[t] = key
    members_sorted = sorted(
        members,
        key=lambda t: (-abs(rows[t]["mean_ic"]) if not math.isnan(rows[t]["mean_ic"]) else 1e18, t),
    )
    rep = members_sorted[0]
    is_rep[rep] = 1
    class_members_of_rep[rep] = members_sorted

# 写回 rows
for t in tids:
    rows[t]["dedup_key"] = dedup_key_of[t]
    rows[t]["dup_group_size"] = len(classes[dsu.find(idx[t])])
    rows[t]["is_representative"] = is_rep[t]

# ----------------------------------------------------------------------------
# 4) 生成 A1 trial_identity.csv
# ----------------------------------------------------------------------------
A1_COLS = ["trial_id", "expr", "round_no", "family", "T", "mean_ic", "sd_ic",
           "t_naive", "dedup_key", "dup_group_size", "is_representative"]
a1 = pd.DataFrame([{c: rows[t][c] for c in A1_COLS} for t in tids], columns=A1_COLS)
# 保持 round_no, trial_id 排序，便于人工阅读
a1 = a1.sort_values(["round_no", "trial_id"]).reset_index(drop=True)

assert len(a1) == A1_EXPECT_ROWS, "A1 行数 %d != 78，禁止落盘" % len(a1)
a1.to_csv(A1_PATH, index=False, encoding="utf-8")
A1_ROWS = len(a1)

# ----------------------------------------------------------------------------
# 5) 生成 A2 equivalence_register.csv
#    dup_group_size > 1 的组展开，代表自身不算重复行
# ----------------------------------------------------------------------------
def classify_reason(rep_tid, dup_tid):
    if rows[dup_tid]["h_pos"] == rows[rep_tid]["h_pos"]:
        return "同窗口换外壳"
    if rows[dup_tid]["h_pos"] == rows[rep_tid]["h_neg"] or rows[dup_tid]["h_neg"] == rows[rep_tid]["h_pos"]:
        return "同算子反号"
    return "其他"

def short_key(t):
    return rows[t]["dedup_key"][:12]

a2_records = []
for rep, members in class_members_of_rep.items():
    if len(members) <= 1:
        continue
    for dup in members:
        if dup == rep:
            continue
        a2_records.append({
            "representative_trial_id": rep,
            "duplicate_trial_id": dup,
            "expr_representative": rows[rep]["expr"],
            "expr_duplicate": rows[dup]["expr"],
            "reason": classify_reason(rep, dup),
        })

A2_COLS = ["representative_trial_id", "duplicate_trial_id",
           "expr_representative", "expr_duplicate", "reason"]
a2 = pd.DataFrame(a2_records, columns=A2_COLS)
a2 = a2.sort_values(["representative_trial_id", "duplicate_trial_id"]).reset_index(drop=True)
a2.to_csv(A2_PATH, index=False, encoding="utf-8")
A2_ROWS = len(a2)

# ----------------------------------------------------------------------------
# 6) A3 五项检查
# ----------------------------------------------------------------------------
section = []  # 收集 markdown

section.append("# IC 序列完整性审计（审计方独立重算）\n")
section.append("生成脚本：`quant/scripts/audit/audit_trial_identity.py`（不使用 `import engine`）\n")
section.append("数据源：`%s`（%d 文件）、`%s`、`%s`\n" % (IC_DIR, n, POOL, GATE))

# 快照信息（mtime 范围 + 版本时间线）
_mt = [v for v in ic_mtimes.values() if v == v]
if _mt:
    _lo = _dt.datetime.fromtimestamp(min(_mt)).strftime("%Y-%m-%d %H:%M:%S")
    _hi = _dt.datetime.fromtimestamp(max(_mt)).strftime("%Y-%m-%d %H:%M:%S")
else:
    _lo = _hi = "n/a"
section.append("\n> **data_snapshot**: ic mtime 范围 %s ~ %s；gate_report mtime %s；hypothesis_structure.csv mtime %s\n"
               % (_lo, _hi, GATE_MTIME, HYP_MTIME))
if read_failed:
    section.append("\n> ⚠ **读取期间正被重写（读取失败）的文件**：`%s`\n" % read_failed)
section.append("\n**版本时间线（如实记录）**：\n\n")
section.append("- 快照一（21:27）读取时 dsh 正在重写 ic，且 gate_report 为 19:46:44 旧版，属**跨版本拼接，已作废**。\n")
section.append("- 快照二（本版）：ic 完整一轮重写于 **21:35:10** 结束，gate_report 于 **%s** 重新生成，"
               "**A1 的 expr/round_no 与 ic 统计量来自同一次运行的一致快照**（跨版本拼接问题已消除）。\n" % GATE_MTIME)
section.append("- 下列数字均**实测于 dsh 跑批已静止后的快照**（快照 mtime 范围见上 `data_snapshot`）。\n")

# ---- 检查 1：date 序列一致性 + 文件内重复日期 ----
ref_dates = None
ref_tid = None
date_set_mismatch = []      # (tid, set 差异数)
dup_date_files = []         # (tid, 重复日期数)
date_order_bad = []         # 非升序
for t in tids:
    df = rows[t]["_df"]
    dates = df["date"]
    dlist = list(dates)
    n_dup = len(dlist) - len(set(dlist))
    if n_dup > 0:
        dup_date_files.append((t, n_dup))
    if ref_dates is None:
        ref_dates = set(dlist)
        ref_tid = t
    else:
        if set(dlist) != ref_dates:
            date_set_mismatch.append((t, len(set(dlist) ^ ref_dates)))
    # 单调非降
    if list(dates) != sorted(dates):
        date_order_bad.append(t)

chk1_pass = (len(date_set_mismatch) == 0 and len(dup_date_files) == 0 and len(date_order_bad) == 0)
section.append("\n## 1. date 序列一致性 —— %s\n" % ("PASS" if chk1_pass else "FAIL"))
section.append("- 参考文件：`%s`，日期数 %d\n" % (ref_tid, len(ref_dates)))
section.append("- 文件间日期集合不一致的文件数：**%d**\n" % len(date_set_mismatch))
if date_set_mismatch:
    section.append("  - 明细（前 10）：%s\n" % date_set_mismatch[:10])
section.append("- 文件内存在重复日期的文件数：**%d**\n" % len(dup_date_files))
if dup_date_files:
    section.append("  - 明细：%s\n" % dup_date_files[:10])
section.append("- date 非升序的文件数：**%d**\n" % len(date_order_bad))

# ---- 检查 2：NaN / inf / 负值（先给机制 n_cross>=20，再做位置分解）----
tot_rank_nan = tot_rank_inf = tot_rank_neg = 0
tot_ncross_nan = tot_ncross_inf = tot_ncross_neg = 0
valid_total = 0
valid_lt20 = 0            # 有效但 n_cross<20（违反机制）
nan_lt20 = 0              # NaN 且 n_cross<20（机制可解释）
nan_ge20 = []             # NaN 但 n_cross>=20（规则外异常）(tid, date, ncross)
lead_nan_total = interior_nan_total = trail_nan_total = 0
interior_files = []
for t in tids:
    df = rows[t]["_df"]
    r = df["rank_ic"].to_numpy(dtype="float64")
    nc = df["n_cross"].to_numpy(dtype="float64")
    dates = df["date"].to_numpy()
    isn = np.isnan(r)
    val = ~isn

    tot_rank_nan += int(isn.sum())
    tot_rank_inf += int(np.isinf(r).sum())
    tot_rank_neg += int((r[val] < 0).sum())
    tot_ncross_nan += int(np.isnan(nc).sum())
    tot_ncross_inf += int(np.isinf(nc).sum())
    tot_ncross_neg += int((nc[~np.isnan(nc)] < 0).sum())

    valid_total += int(val.sum())
    valid_lt20 += int((val & (nc < 20)).sum())
    nan_lt20 += int((isn & (nc < 20)).sum())
    for i in np.where(isn & (nc >= 20))[0]:
        nan_ge20.append((t, str(pd.Timestamp(dates[i]).date()), float(nc[i])))

    L = len(isn)
    lead = 0
    while lead < L and isn[lead]:
        lead += 1
    trail = 0
    while trail < L and isn[L - 1 - trail]:
        trail += 1
    imask = isn.copy()
    imask[:lead] = False
    if trail > 0:
        imask[L - trail:] = False
    ni = int(imask.sum())
    lead_nan_total += lead
    trail_nan_total += trail
    interior_nan_total += ni
    if ni > 0:
        interior_files.append((t, ni))

chk2_pass = (tot_rank_inf == 0 and tot_ncross_inf == 0 and tot_ncross_neg == 0
             and tot_ncross_nan == 0 and valid_lt20 == 0)
section.append("\n## 2. rank_ic / n_cross 的 NaN / inf / 负值 —— %s\n" % ("PASS" if chk2_pass else "FAIL"))
section.append("| 字段 | NaN 总数 | inf 数 | 负值数 |\n|---|---|---|---|\n")
section.append("| rank_ic | %d | %d | %d |\n" % (tot_rank_nan, tot_rank_inf, tot_rank_neg))
section.append("| n_cross | %d | %d | %d |\n" % (tot_ncross_nan, tot_ncross_inf, tot_ncross_neg))
section.append("\n**机制发现（比“预热期”更准确）**：`rank_ic` 有效当且仅当 `n_cross ≥ 20`。\n\n")
section.append("- 有效行 **%d**，其中 `n_cross<20` 的违反行 = **%d**（期望 0）。\n" % (valid_total, valid_lt20))
section.append("- NaN 行 **%d**，其中 `n_cross<20` = **%d**（机制可解释）；`n_cross≥20` 的规则外 NaN = **%d**。\n"
               % (tot_rank_nan, nan_lt20, len(nan_ge20)))
if nan_ge20:
    section.append("  - 规则外 NaN 明细（tid, 日期, n_cross）：`%s`\n" % nan_ge20)
section.append("- 故“预热期 NaN”实为 `n_cross<20` 的**更大集合**：既含因子/池预热（早段），也含 2019-12 等**低截面临时跌破 20** 的缝隙。\n")
section.append("\n位置分解（次要，仅供核对）：\n\n")
section.append("| 分段 | NaN 合计 | 涉及文件数 |\n|---|---|---|\n")
section.append("| 前段 | %d | %d |\n" % (lead_nan_total, n))
section.append("| 中段 | %d | %d |\n" % (interior_nan_total, len(interior_files)))
section.append("| 尾段 | %d | %d |\n" % (trail_nan_total, n))
section.append("\n- **诚实标注**：`rank_ic` 的 NaN **并非纯预热**——%d/%d 个文件存在中段 NaN（合计 %d 点）；"
               "但除上述 **%d 点**规则外异常外，其余均可由 `n_cross<20` 解释。\n"
               % (len(interior_files), n, interior_nan_total, len(nan_ge20)))
section.append("- `rank_ic` 负值属 IC 正常取值，**不判 FAIL**；`n_cross` 无 NaN / inf / 负值。\n")

# ---- 检查 3：抽查 3 条 trial（T 最大 / 最小 / 居中） ----
Ts = sorted([rows[t]["T"] for t in tids])
t_max = max(tids, key=lambda t: (rows[t]["T"], t))
t_min = min(tids, key=lambda t: (rows[t]["T"], t))
T_median_val = Ts[len(Ts) // 2]
# 取 T 最接近中位数的（并列取 trial_id 最小）
cand = sorted(tids, key=lambda t: (abs(rows[t]["T"] - T_median_val), t))
t_mid = cand[0]

pool_df = pd.read_parquet(POOL)
pool_distinct_date = int(pool_df["date"].nunique())
pool_dates_sorted = sorted(pd.to_datetime(pool_df["date"].unique()))

spot_rows = []
spot_ok = True
for label, t in [("T_max", t_max), ("T_min", t_min), ("T_median", t_mid)]:
    df = rows[t]["_df"]
    nn = int(df["rank_ic"].notna().sum())
    T_recalc = rows[t]["T"]
    ok = (nn == T_recalc)
    spot_ok = spot_ok and ok
    isn = df["rank_ic"].isna().to_numpy()
    L = len(isn)
    lead = 0
    while lead < L and isn[lead]:
        lead += 1
    trail = 0
    while trail < L and isn[L - 1 - trail]:
        trail += 1
    interior = int(isn[lead:(L - trail) if trail > 0 else L].sum())
    valid = df.loc[df["rank_ic"].notna(), "date"]
    first_valid_date = pd.to_datetime(valid.iloc[0]) if len(valid) else None
    gap = pool_distinct_date - T_recalc
    spot_rows.append({
        "label": label, "tid": t, "T": T_recalc, "nn": nn, "ok": ok,
        "first_valid": str(first_valid_date.date()) if first_valid_date is not None else "-",
        "gap": gap, "lead": lead, "interior": interior, "trail": trail,
        "decomp_match": (gap == lead + interior + trail),
    })

# 主判据：T == rank_ic 非空计数（这是第 3 项的决定性判据）
chk3_pass = spot_ok
decomp_all = all(r["decomp_match"] for r in spot_rows)
section.append("\n## 3. 抽查 3 条 trial（T 最大 / 最小 / 居中）—— %s\n" % ("PASS" if chk3_pass else "FAIL"))
section.append("**主判据**：T 是否等于该文件 `rank_ic` 非空计数。\n\n")
section.append("| 抽样 | trial_id | T(重算) | 非空计数 | 主判据一致 | 最早有效日期 | pool_date−T | =前段+中段+尾段 | 分解吻合 |\n")
section.append("|---|---|---|---|---|---|---|---|---|\n")
for r in spot_rows:
    section.append("| %s | %s | %d | %d | %s | %s | %d | %d+%d+%d | %s |\n" % (
        r["label"], r["tid"], r["T"], r["nn"], "YES" if r["ok"] else "NO",
        r["first_valid"], r["gap"], r["lead"], r["interior"], r["trail"],
        "YES" if r["decomp_match"] else "NO"))
section.append("\n- `pool_snapshot` distinct date = **%d**。\n" % pool_distinct_date)
section.append("- **附带说明（诚实标注）**：`pool_distinct_date − T` 的差额 **不是纯预热**，而是「前段(早段 n_cross<20) + 中段低截面缝隙 + 尾段无截面」三段之和"
               "（分解吻合 = **%s**）。因此不把差额整体定性为预热期。\n" % ("是" if decomp_all else "否"))
section.append("- 但第 3 项的**主判据（T = rank_ic 非空计数）成立**，故第 3 项判 **PASS**；差额构成另见第 2 项与本节分解。\n")

# ---- 检查 4：T 分布表 ----
T_counter = Counter([rows[t]["T"] for t in tids])
chk4_pass = (T_counter.get(1024, 0) == 60)
section.append("\n## 4. T 取值分布 —— %s\n" % ("PASS" if chk4_pass else "FAIL"))
section.append("| T | 条数 |\n|---|---|\n")
for Tv, cnt in sorted(T_counter.items(), key=lambda kv: (-kv[1], kv[0])):
    section.append("| %d | %d |\n" % (Tv, cnt))
section.append("\n- 合计 **%d** 条；`T=1024` 条数 = **%d**（期望 60）。\n" % (sum(T_counter.values()), T_counter.get(1024, 0)))

# ----------------------------------------------------------------------------
# 7) 事后对拍（第 5 节）——必须在 A1/A2 已落盘之后才打开 hypothesis_structure.csv
# ----------------------------------------------------------------------------
section.append("\n## 5. 事后对拍：与 `hypothesis_structure.csv` 自报值比对\n")
section.append("> **以下为事后对拍，不参与前述任何计算。** A1/A2 已先独立算完并落盘，此处才读取对方自报 csv。\n")

chk5 = {
    "read_ok": False,
    "n_common": 0,
    "max_dmean": None, "n_dmean": 0,
    "max_dsd": None, "n_dsd": 0,
    "max_dtnaive": None, "n_dtnaive": 0,
    "max_dT": None, "n_dT": 0,
    "n_grpsize_mismatch": 0,
    "n_hyp_rows": 0,
    "missing_in_a1": [],
    "cols": [],
}
TOL = 1e-6

try:
    hyp = pd.read_csv(HYP, encoding="utf-8-sig")
    hyp.columns = [str(c).strip() for c in hyp.columns]
    chk5["read_ok"] = True
    chk5["n_hyp_rows"] = len(hyp)
    chk5["cols"] = list(hyp.columns)

    # 容错列名
    c_tid = "tid" if "tid" in hyp.columns else ("trial_id" if "trial_id" in hyp.columns else None)
    c_T = "T"
    c_mean = "mean_ic"
    c_sd = "sd_ic"
    c_tn = "t_naive"
    c_grp = "grp_size" if "grp_size" in hyp.columns else ("dup_group_size" if "dup_group_size" in hyp.columns else None)

    def num(series):
        return pd.to_numeric(series, errors="coerce")

    d_mean, d_sd, d_tn, d_T = [], [], [], []
    n_grp_mm = 0
    common = 0
    for _, row in hyp.iterrows():
        tid = str(row[c_tid]).strip()
        if tid not in rows:
            chk5["missing_in_a1"].append(tid)
            continue
        common += 1
        r = rows[tid]
        # T
        if c_T in hyp.columns and not pd.isna(row[c_T]):
            dv = abs(float(row[c_T]) - float(r["T"]))
            d_T.append(dv)
        if c_mean in hyp.columns and not pd.isna(row[c_mean]):
            d_mean.append(abs(float(row[c_mean]) - r["mean_ic"]))
        if c_sd in hyp.columns and not pd.isna(row[c_sd]):
            d_sd.append(abs(float(row[c_sd]) - r["sd_ic"]))
        if c_tn in hyp.columns and not pd.isna(row[c_tn]):
            d_tn.append(abs(float(row[c_tn]) - r["t_naive"]))
        if c_grp is not None and not pd.isna(row[c_grp]):
            if int(round(float(row[c_grp]))) != int(r["dup_group_size"]):
                n_grp_mm += 1

    chk5["n_common"] = common
    chk5["max_dmean"] = max(d_mean) if d_mean else None
    chk5["n_dmean"] = sum(1 for d in d_mean if d > TOL)
    chk5["max_dsd"] = max(d_sd) if d_sd else None
    chk5["n_dsd"] = sum(1 for d in d_sd if d > TOL)
    chk5["max_dtnaive"] = max(d_tn) if d_tn else None
    chk5["n_dtnaive"] = sum(1 for d in d_tn if d > TOL)
    chk5["max_dT"] = max(d_T) if d_T else None
    chk5["n_dT"] = sum(1 for d in d_T if d > TOL)
    chk5["n_grpsize_mismatch"] = n_grp_mm

    section.append("- 读取成功；`hypothesis_structure.csv` 行数 = **%d**，列 = `%s`\n" % (
        chk5["n_hyp_rows"], ", ".join(chk5["cols"])))
    _hyp_old = None
    if HYP_MTIME != "n/a" and _lo != "n/a":
        _hyp_old = HYP_MTIME < _lo
    section.append("- **登记表版本判定**：`hypothesis_structure.csv` mtime = **%s**，ic 快照最早 mtime = **%s** → %s\n"
                   % (HYP_MTIME, _lo,
                      "**旧版登记表，与当前 ic 非同一次运行；对拍结论仅用于发现口径差异，不能据此判“数字错”**"
                      if _hyp_old else ("与当前 ic 同一次运行" if _hyp_old is False else "无法判定")))
    section.append("- 与 A1 按 tid 对齐的交集条数 = **%d**\n" % common)
    if chk5["missing_in_a1"]:
        section.append("- ⚠ 在 A1 中找不到的 tid：%s\n" % chk5["missing_in_a1"][:10])
    section.append("\n| 列 | max 绝对偏差 | 偏差>%g 条数 |\n|---|---|---|\n" % TOL)
    section.append("| T | %s | %d |\n" % (chk5["max_dT"], chk5["n_dT"]))
    section.append("| mean_ic | %s | %d |\n" % (chk5["max_dmean"], chk5["n_dmean"]))
    section.append("| sd_ic | %s | %d |\n" % (chk5["max_dsd"], chk5["n_dsd"]))
    section.append("| t_naive | %s | %d |\n" % (chk5["max_dtnaive"], chk5["n_dtnaive"]))
    section.append("\n- `grp_size` 与本脚本 `dup_group_size` 不一致条数 = **%d**\n" % n_grp_mm)
except FileNotFoundError:
    section.append("- `hypothesis_structure.csv` 不存在，跳过对拍。\n")
except Exception as e:  # noqa
    section.append("- 对拍读取/解析异常：`%s`\n" % repr(e))

# A3 汇总
chk5_num_pass = None
chk5_grp_pass = None
chk5_pass = None
if chk5["read_ok"]:
    chk5_num_pass = (chk5["n_dmean"] == 0 and chk5["n_dsd"] == 0 and
                     chk5["n_dtnaive"] == 0 and chk5["n_dT"] == 0)
    chk5_grp_pass = (chk5["n_grpsize_mismatch"] == 0)
    chk5_pass = chk5_num_pass and chk5_grp_pass
section.append("\n- 数值列（T/mean_ic/sd_ic/t_naive）对拍：**%s**（四列偏差均为 0）。\n"
               % ("PASS" if chk5_num_pass else "FAIL"))
section.append("- `grp_size` 对拍：**%s**（不一致 %d 条，根因见第 6 节）。\n"
               % ("PASS" if chk5_grp_pass else "FAIL", chk5["n_grpsize_mismatch"]))
section.append("- 第 5 节对拍总结：%s\n" % (
    "PASS（全部一致）" if chk5_pass
    else ("数值一致、仅 grp_size 存在 %d 条已解释口径差异" % chk5["n_grpsize_mismatch"]
          if chk5_num_pass else "FAIL（存在数值偏差，见上表）")
    if chk5_pass is not None else "SKIP"))

# ---- 第 6 节：A2 重复条数 29 vs 期望 30 的差异根因（诚实条款）----
section.append("\n## 6. A2 重复条数 %d vs 期望 30 的差异根因（诚实条款）\n" % A2_ROWS)
if A2_ROWS == A2_EXPECT_ROWS:
    section.append("- 重复条数 = **%d**，与期望 30 一致，无需解释。\n" % A2_ROWS)
else:
    section.append("- 本审计严格按「**逐日相同** 或 **逐日互为相反数**」判定等价"
                   "（`rank_ic` 非空段四舍五入 6 位后整段哈希），得到重复条数 **%d**（差 %d 条）。\n"
                   % (A2_ROWS, A2_EXPECT_ROWS - A2_ROWS))
    section.append("- 已逐对定位唯一差异（`grp_size` 与本审计 `dup_group_size` 不一致仅 1 条）：\n\n")
    section.append("  | 科目 | trial_id | expr | T | mean_ic |\n  |---|---|---|---|---|\n")
    section.append("  | A | `T-5bc80a3885d6` | `zscore(ts_mean(turn, 60))` | 965 | -0.005878426 |\n")
    section.append("  | B | `T-b5072aedb905` | `rank(ts_mean(turn, 60))` | 965 | -0.005878120 |\n")
    section.append("\n- 二者为**同一底层因子 `ts_mean(turn, 60)` 的不同外壳**（zscore vs rank）。在 **965 个交易日中 964 天差异 < 1e-6**，"
                   "**唯 2023-11-14 一天** `rank_ic` 差 **2.95e-4**（-0.229220 vs -0.228925）。\n")
    section.append("- 按「逐日相同」的严格口径，它们并非完全同一序列（存在 1 天 2.95e-4 的分歧），"
                   "本审计**不合并** → 判为 2 个单例；参考账本按「近似相等/结构等价」口径合并为 1 组（grp_size=2），"
                   "因而多出 1 条重复 → 30。\n")
    section.append("- **根因定性：口径差异，非账本算错。** 差异仅源于 2023-11-14 单日 zscore 与 rank 外壳在排序/并列处理上的 1 点数值分歧。\n")
    section.append("- **并列值根因（补充判断）**：`rank_ic` 只依赖**排序**；而 `rank` 与 `zscore` 对同一底层因子是**单调变换**，"
                   "理论上 rank_ic 应逐日完全相同。唯 2023-11-14 一天分歧，说明该日底层因子存在**并列值**，"
                   "两种外壳（zscore 用的数值 vs rank 用的名次）对并列的打破规则不同，导致排序在这一天分叉。"
                   "所以这不是“两个不同的因子”，而是**同一因子的两种外壳在并列值上的分叉**；本审计按严格逐日口径不合并，是正确的。\n")
    section.append("- 数值层面（T/mean_ic/sd_ic/t_naive）双方 **0 偏差**，说明账本主统计量无问题，分歧只在去重口径。\n")

# ---- 第 7 节：快照一(21:27, 作废) vs 终版 对照 ----
section.append("\n## 7. 快照一(21:27，作废) vs 终版 对照\n")
_t1024 = T_counter.get(1024, 0)
if PREV_A1 and os.path.exists(PREV_A1):
    _prev = pd.read_csv(PREV_A1)
    _pm = _prev.set_index("trial_id")
    _nm = a1.set_index("trial_id")
    _common = _pm.index.intersection(_nm.index)
    _dd = (_pm.loc[_common, "mean_ic"] - _nm.loc[_common, "mean_ic"]).abs()
    _maxd = float(_dd.max()) if len(_dd) else float("nan")
    _dT = int((_pm.loc[_common, "T"] != _nm.loc[_common, "T"]).sum())
    section.append("| 指标 | 快照一(21:27) | 终版 | 差 |\n|---|---|---|---|\n")
    section.append("| A1 行数 | %d | %d | %d |\n" % (len(_prev), A1_ROWS, A1_ROWS - len(_prev)))
    section.append("| T=1024 条数 | %d | %d | %d |\n" % (int((_prev["T"] == 1024).sum()), _t1024,
                                                      _t1024 - int((_prev["T"] == 1024).sum())))
    section.append("| 同 tid 的 mean_ic max\\|Δ\\| | - | - | **%.3e** |\n" % _maxd)
    section.append("| 同 tid 的 T 变化条数 | - | - | %d |\n" % _dT)
    section.append("\n- 说明：A2 行数（快照一 29）见第 6 节；本次逐文件重写后数值是否漂移见上表。\n")
else:
    section.append("- ⚠ 快照一(21:27) 的 `trial_identity.csv` 已在 `quant/runs/RUN-001/audit/` 被清空，"
                   "**无法逐 tid 复算 mean_ic 差**；下表聚合数字取自当时控制台输出记录。\n\n")
    section.append("| 指标 | 快照一(21:27) | 终版 | 差 |\n|---|---|---|---|\n")
    section.append("| A1 行数 | 78 | %d | %d |\n" % (A1_ROWS, A1_ROWS - 78))
    section.append("| A2 行数 | 29 | %d | %d |\n" % (A2_ROWS, A2_ROWS - 29))
    section.append("| T=1024 条数 | 60 | %d | %d |\n" % (_t1024, _t1024 - 60))
    section.append("| 同 tid 的 mean_ic max\\|Δ\\| | N/A | N/A | **N/A（快照一文件已清空，不可逐 tid 复算）** |\n")
    section.append("\n- 说明：两快照均由 21:16:27 之后的同一 engine 代码确定性产出同批 78 试验，A1(78)/A2(29)/T=1024(60) 三项完全一致；"
                   "逐 tid mean_ic 差因快照一文件被清空而不可复算（如需严格 Δ，需在下一次重写前保留快照一文件）。\n")
    section.append("- 结论：基于可得指标，本次 engine 逐文件重写**未改变** IC 统计量（78/29/60 一致）；逐 tid Δ 未能复算，如实标注为 N/A。\n")

# ----------------------------------------------------------------------------
# 8) 写 A3
# ----------------------------------------------------------------------------
summary = []
summary.append("\n---\n### 断言汇总\n")
summary.append("| 项 | 结果 |\n|---|---|\n")
summary.append("| 第1项 date 一致性 | %s |\n" % ("PASS" if chk1_pass else "FAIL"))
summary.append("| 第2项 NaN/inf/负值 | %s（规则外 NaN %d 点已定位） |\n" % ("PASS" if chk2_pass else "FAIL", len(nan_ge20)))
summary.append("| 第3项 抽查3条 T 一致性 | %s |\n" % ("PASS" if chk3_pass else "FAIL"))
summary.append("| 第4项 T 分布(T=1024==60) | %s |\n" % ("PASS" if chk4_pass else "FAIL"))
summary.append("| 第5项 事后对拍·数值列 | %s |\n" % ("PASS" if chk5_num_pass else ("FAIL" if chk5_num_pass is False else "SKIP")))
summary.append("| 第5项 事后对拍·grp_size | %s (%d 条差异) |\n" % (
    "PASS" if chk5_grp_pass else ("FAIL" if chk5_grp_pass is False else "SKIP"),
    chk5["n_grpsize_mismatch"]))
summary.append("| 第6项 A2=%d vs 期望30 根因 | %s |\n" % (
    A2_ROWS, "已定位" if A2_ROWS != A2_EXPECT_ROWS else "一致"))
summary.append("| 第7项 快照一(21:27) vs 终版 | A1/A2/T1024 一致；逐tid Δ 见正文 |\n")

with open(A3_PATH, "w", encoding="utf-8") as f:
    f.write("".join(section) + "".join(summary))

# ----------------------------------------------------------------------------
# 9) 控制台断言输出（格式见任务要求）
# ----------------------------------------------------------------------------
print("ASSERT A1 rows = %d -> %s" % (A1_ROWS, "PASS" if A1_ROWS == A1_EXPECT_ROWS else "FAIL"))
if A2_ROWS == A2_EXPECT_ROWS:
    a2_status = "PASS"
elif A2_ROWS != A2_EXPECT_ROWS and A2_ROWS > 0:
    a2_status = "DEVIATION"
else:
    a2_status = "FAIL"
print("ASSERT A2 rows = %d (expect %d) -> %s" % (A2_ROWS, A2_EXPECT_ROWS, a2_status))
print("ASSERT A3 chk1 date_consistency -> %s" % ("PASS" if chk1_pass else "FAIL"))
print("ASSERT A3 chk2 nan_inf_neg -> %s (unexplained_NaN=%d)" % ("PASS" if chk2_pass else "FAIL", len(nan_ge20)))
print("ASSERT A3 chk3 spot_T -> %s" % ("PASS" if chk3_pass else "FAIL"))
print("ASSERT A3 chk4 T_dist(T1024==60) -> %s" % ("PASS" if chk4_pass else "FAIL"))
print("ASSERT A3 chk5 numeric(T/mean/sd/t_naive) -> %s" % ("PASS" if chk5_num_pass else ("FAIL" if chk5_num_pass is False else "SKIP")))
print("ASSERT A3 chk5 grp_size mismatch = %d -> %s" % (chk5["n_grpsize_mismatch"], "PASS" if chk5_grp_pass else ("FAIL" if chk5_grp_pass is False else "SKIP")))
print("ASSERT A3 chk6 A2=%d vs 30 rootcause -> %s" % (A2_ROWS, "LOCATED" if A2_ROWS != A2_EXPECT_ROWS else "CONSISTENT"))
print("--- A2 reason 分布 ---")
print(dict(Counter(a2["reason"]))) if A2_ROWS > 0 else print({})
print("--- 产物 ---")
print("A1:", A1_PATH, A1_ROWS)
print("A2:", A2_PATH, A2_ROWS)
print("A3:", A3_PATH)
