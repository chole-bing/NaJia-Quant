# -*- coding: utf-8 -*-
"""P-B.4 信号对拍（P-B §八 + Q9）。

**唯一判据是一致率，不是收益率。** 收益一样可能是巧合（两边都空仓）。

================================ D46 ================================
P-B §八 原文有两处不自洽，本文件按裁决实现（详见 03 号 D46）：

缺陷 1：`一致性 = match / len(signal_days)`，但 `match` 的定义含"两边都没触发"
        的天数（≈ 全样本天数），分母却是并集（≈ 十几天）。分子分母不同集合，
        算出来会 > 1。而它紧接着的解释"2500 天错 5 天 → 99.8%"用的是**全样本**
        分母。故裁决：判定用全样本分母，并集只用于 recall/false_pos。

缺陷 2：Q9 的三档（≥90 / 80–90 / <80）与 recall≥0.90 + false_pos≤0.10 两条硬
        约束在数学上基本互斥——双硬约束都过时，全样本一致率必然 ≥ 90%。也就是
        说 80–90% 那一档在"三条判据同时用"的前提下几乎不可能触发。
        故裁决：保留三档（不删契约条文），但**判定以双硬约束为先**；另外新增
        `consistency_on_union`（触发日上的命中率）作为实质质量指标，双硬约束都过
        而它 < 0.85 时判 WARN 并强制人工看 diff。
======================================================================
"""
from __future__ import annotations

import numpy as np
import pandas as pd

MIN_ORIG_DAYS = 30
THRESH_OFFICIAL = 0.90
THRESH_DRAFT = 0.80
RECALL_MIN = 0.90
FALSE_POS_MAX = 0.10
UNION_WARN = 0.85


def _as_bool(x, idx: pd.Index) -> pd.Series:
    """任何输入 → 对齐 idx 的 bool。**NaN 一律当 False**。

    两个坑，都属"静默给出错数"：

    1. `pd.Series([np.nan]) != 0` 结果是 True（NaN 不等于 0），直接拿它当"触发"
       会让所有缺失值变成假信号。所以先 fillna(0) 再比。

    2. **绝不能用 reindex 对齐**。入参 Series 常带自己的 index（比如 int RangeIndex），
       而 idx 是日期索引；`reindex` 按标签匹配不到就全变 NaN，40 个信号日会被静默
       算成 0，一致率直接是 1.0。所以这里一律**按位置**重排，长度不等直接抛。
    """
    if isinstance(x, pd.Series):
        if len(x) != len(idx):
            raise ValueError(f"信号长度 {len(x)} 与时间轴长度 {len(idx)} 不一致")
        s = x if x.index.equals(idx) else pd.Series(x.to_numpy(), index=idx)
    else:
        arr = np.asarray(x)
        if arr.ndim == 0:
            s = pd.Series(np.full(len(idx), bool(arr)), index=idx)
        else:
            if len(arr) != len(idx):
                raise ValueError(f"信号长度 {len(arr)} 与时间轴长度 {len(idx)} 不一致")
            s = pd.Series(arr, index=idx)
    if s.dtype == bool:
        return s.fillna(False).astype(bool)
    return pd.to_numeric(s, errors="coerce").fillna(0) != 0


def consistency_one(orig, strat, idx: pd.Index) -> dict:
    """单条信号的对拍。返回两种口径的一致率 + 三项硬约束 + 不一致日列表。"""
    o = _as_bool(orig, idx)
    s = _as_bool(strat, idx)

    n = len(idx)
    o_days, s_days = o.to_numpy(), s.to_numpy()
    union = int((o_days | s_days).sum())
    both = int((o_days & s_days).sum())
    neither = int((~o_days & ~s_days).sum())
    orig_n = int(o_days.sum())
    strat_n = int(s_days.sum())
    miss = int((o_days & ~s_days).sum())          # 原公式触发、策略漏
    extra = int((s_days & ~o_days).sum())         # 策略多触发

    # 口径 A（判定用）：全样本分母。与 P-B "2500 天错 5 天 = 99.8%" 的解释一致
    cons_full = (both + neither) / n if n else 1.0
    # 口径 B（质检查询用）：并集内命中率。稀疏信号下这才是"翻译质量"
    cons_union = both / union if union else 1.0

    recall = both / orig_n if orig_n else 0.0
    false_pos = extra / strat_n if strat_n else 0.0

    diff_idx = np.where(o_days != s_days)[0][:40]
    diffs = [{"date": str(idx[i]), "orig": bool(o_days[i]), "strat": bool(s_days[i])}
             for i in diff_idx]

    gates = {
        "orig_days_ok": orig_n >= MIN_ORIG_DAYS,
        "recall_ok": round(recall, 6) >= RECALL_MIN,
        "false_pos_ok": round(false_pos, 6) <= FALSE_POS_MAX,
    }
    warn = False
    if orig_n < MIN_ORIG_DAYS:
        verdict = "FAIL"
        reason = f"原公式仅触发 {orig_n} 天（< {MIN_ORIG_DAYS}），一致率无意义"
    elif not all(gates.values()):
        failed = [k for k, v in gates.items() if not v]
        verdict = "FAIL"
        reason = f"硬约束未过：{failed}"
    elif cons_full >= THRESH_OFFICIAL:
        verdict = "OFFICIAL"
        reason = "双硬约束通过且全样本一致率 ≥ 0.90"
        if cons_union < UNION_WARN:
            warn = True
            reason += f"（WARN：并集内命中率仅 {cons_union:.4f} < {UNION_WARN}，须人工看 diff）"
    elif cons_full >= THRESH_DRAFT:
        verdict = "OFFICIAL_WITH_OVERRIDE"
        reason = "0.80 ≤ 一致率 < 0.90，需 consistency_override 三项"
    else:
        verdict = "DRAFT_ONLY"
        reason = "一致率 < 0.80，永久禁入 D"

    # ---- FUNC-05 字段级偏差修复（内部编号 B，2026-12-01）--------------------
    # 偏差：口径 A（全样本分母）在稀疏信号下被「双空仓日」撑高（0.992 = (1+247)/250），
    # 但 consistency 这个数字字段本身不带分解，读 06_compare.json 的人会把 0.992
    # 当「接近满分」读。修复 = 把分解做成一等字段（neither_days_share /
    # consistency_excl_neither / sparse_sample），并在 reason 里写明真 FAIL 字段。
    # **判定口径零改动**：gates 三个布尔、MIN_ORIG_DAYS/RECALL_MIN/FALSE_POS_MAX/
    # THRESH_* 、verdict 分支全部原样 —— 不触碰 D内部编号 1「修=改判定口径须人裁」裁定。
    neither_share = neither / n if n else 0.0
    excl_neither_den = both + miss + extra          # = n - neither
    cons_excl_neither = (both / excl_neither_den
                         if excl_neither_den else 1.0)
    sparse = bool(n and union < MIN_ORIG_DAYS and neither / n >= 0.5)
    if sparse:
        fail_fields = []
        if not gates["orig_days_ok"]:
            fail_fields.append(f"gates.orig_days_ok=False（{orig_n}<{MIN_ORIG_DAYS}，缺 {MIN_ORIG_DAYS - orig_n} 天）")
        if not gates["recall_ok"]:
            fail_fields.append(f"gates.recall_ok=False（{recall:.6f}<{RECALL_MIN}）")
        if not gates["false_pos_ok"]:
            fail_fields.append(f"gates.false_pos_ok=False（{false_pos:.6f}>{FALSE_POS_MAX}）")
        reason += (f"；字段级分解：consistency={cons_full:.6f} 由双空仓撑高"
                   f"（neither={neither}/{n}={neither_share:.3f}），"
                   f"剔除双空仓后仅 {cons_excl_neither:.6f}；"
                   + ("真 FAIL 字段=" + "、".join(fail_fields) if fail_fields
                      else "（判定字段全过，双空仓占比仅提示样本稀疏）"))

    return {
        "n_bars": n, "union_days": union,
        "orig_signal_days": orig_n, "strat_signal_days": strat_n,
        "both": both, "neither": neither,
        "missed_by_strategy": miss, "extra_by_strategy": extra,
        "consistency": round(cons_full, 6),            # P-B 字段名，= 口径 A
        "consistency_on_union": round(cons_union, 6),  # 口径 B，D46 新增
        "neither_days_share": round(neither_share, 6),          # FUNC-05 新增
        "consistency_excl_neither": round(cons_excl_neither, 6),  # FUNC-05 新增
        "sparse_sample": sparse,                                  # FUNC-05 新增
        "recall": round(recall, 6),
        "false_pos": round(false_pos, 6),
        "gates": gates,
        "warn": warn,
        "verdict": verdict,
        "reason": reason,
        "diffs": diffs,
        "diff_count": int((o_days != s_days).sum()),
    }


def compare(orig_map: dict[str, object], strat_map: dict[str, object],
            idx: pd.Index) -> dict:
    """多条信号一起对拍。**总体结论取最差的一条**（不许用平均掩盖坏信号）。"""
    per = {}
    for name in orig_map:
        if name not in strat_map:
            per[name] = {"verdict": "FAIL", "reason": f"策略侧缺同名信号 {name}"}
            continue
        per[name] = consistency_one(orig_map[name], strat_map[name], idx)

    order = {"FAIL": 0, "DRAFT_ONLY": 1, "OFFICIAL_WITH_OVERRIDE": 2, "OFFICIAL": 3}
    graded = [v for v in per.values() if "verdict" in v]
    worst = min(graded, key=lambda v: order.get(v["verdict"], -1)) if graded else None

    cons = [v["consistency"] for v in graded if "consistency" in v]
    conu = [v["consistency_on_union"] for v in graded if "consistency_on_union" in v]
    rec = [v["recall"] for v in graded if "recall" in v]
    fp = [v["false_pos"] for v in graded if "false_pos" in v]

    return {
        "per_signal": per,
        "worst_verdict": worst["verdict"] if worst else "FAIL",
        "worst_reason": worst["reason"] if worst else "无可用信号",
        "min_consistency": min(cons) if cons else 0.0,
        "min_consistency_on_union": min(conu) if conu else 0.0,
        "min_recall": min(rec) if rec else 0.0,
        "max_false_pos": max(fp) if fp else 1.0,
        "any_warn": any(v.get("warn") for v in graded),
        "n_signals": len(orig_map),
    }


def diff_report(orig_dates: list, strat_dates: list, unaligned: int = 0) -> str:
    """四项口径差异报告骨架（P-B §七：复权 / 停牌 / 涨跌停 / 序列偏移）。

    数值部分由 run_kh 侧填；这里只保证**四项都在**，缺一项 check_pkg C6 判 FAIL。
    """
    return (
        "# 口径差异报告（P-B §七，四项缺一即 FAIL）\n\n"
        f"## 1. 复权\n- 差异样本数：{unaligned}\n- 首个差异日：待填\n"
        "- 结论：待填（`dividend_type: front` 与公式所在行情软件是否同口径）\n\n"
        "## 2. 停牌\n- 差异日列表：待填\n\n"
        "## 3. 涨跌停\n- 被拦笔数：待填\n- 日期：待填\n\n"
        "## 4. 序列偏移\n- 生效时点：待填（t 还是 t+1）\n"
        f"- 原公式触发天数：{len(orig_dates)}\n- 策略触发天数：{len(strat_dates)}\n"
    )


# ---------------------------------------------------------------------------
# 自检
# ---------------------------------------------------------------------------
def _selftest() -> list[tuple[str, bool, str]]:
    res: list[tuple[str, bool, str]] = []

    def check(name: str, cond: bool, detail: str = "") -> None:
        res.append((name, bool(cond), detail))

    idx = pd.RangeIndex(250)

    o = pd.Series(False, index=idx)
    o.iloc[list(range(10, 250, 6))] = True           # 40 天触发，过 30 天门槛
    r = consistency_one(o, o.copy(), idx)
    check("C1 完全一致 → 两种口径都是 1.0 / OFFICIAL",
          r["consistency"] == 1.0 and r["consistency_on_union"] == 1.0
          and r["verdict"] == "OFFICIAL", str(r["verdict"]))
    check("C1b 触发日数 = 40", r["orig_signal_days"] == 40, str(r["orig_signal_days"]))

    empty = pd.Series(False, index=idx)
    r2 = consistency_one(o, empty, idx)
    check("C2 空仓：最该看的是 recall=0，不是一致率",
          r2["recall"] == 0.0 and r2["verdict"] == "FAIL",
          f"cons={r2['consistency']} recall={r2['recall']}")
    # 稀疏信号 + 空仓：这才是 P-B 原文"2500 天错 5 天 = 99.8%"的情形
    sparse = pd.Series(False, index=idx)
    sparse.iloc[[7, 88, 166, 233]] = True              # 4 天，但 <30 会被样本门槛拦
    r2b = consistency_one(sparse, empty, idx)
    check("C2b 稀疏空仓：一致率 0.98 但样本不足 30 → FAIL",
          r2b["consistency"] == 0.984 and r2b["verdict"] == "FAIL",
          f"cons={r2b['consistency']} verdict={r2b['verdict']}")

    # C3 这条是 D46 缺陷 1 的活证：分子含"都没触发"，分母若取并集会 > 1
    o3 = pd.Series(False, index=idx)
    o3.iloc[:100] = True
    s3 = pd.Series(False, index=idx)
    s3.iloc[:50] = True
    r3 = consistency_one(o3, s3, idx)
    naive = (r3["both"] + r3["neither"]) / max(r3["union_days"], 1)
    check("C3 若按 P-B 字面（match/并集）会得出 >1 的荒谬值", naive > 1.0,
          f"naive={naive:.4f}")
    check("C3b recall=0.5 → FAIL", r3["recall"] == 0.5 and r3["verdict"] == "FAIL")

    o4 = pd.Series(False, index=idx)
    o4.iloc[:50] = True
    s4 = pd.Series(False, index=idx)
    s4.iloc[:50] = True
    s4.iloc[100:150] = True
    r4 = consistency_one(o4, s4, idx)
    check("C4 false_pos=0.5 → FAIL", r4["false_pos"] == 0.5 and r4["verdict"] == "FAIL")

    # C5 完全不重叠：全样本口径 0.96 看起来很好，并集口径 0.0 才是真相
    o5 = pd.Series(False, index=idx)
    o5.iloc[[0, 1, 2, 3, 4]] = True
    s5 = pd.Series(False, index=idx)
    s5.iloc[[5, 6, 7, 8, 9]] = True
    r5 = consistency_one(o5, s5, idx)
    check("C5 完全不重叠：全样本 0.96 / 并集 0.0 / 判 FAIL",
          abs(r5["consistency"] - 0.96) < 1e-9
          and r5["consistency_on_union"] == 0.0 and r5["verdict"] == "FAIL",
          f"full={r5['consistency']} union={r5['consistency_on_union']}")

    o6 = pd.Series(False, index=idx)
    o6.iloc[:10] = True
    r6 = consistency_one(o6, o6.copy(), idx)
    check("C6 原公式仅 10 天 → FAIL（哪怕一致率 1.0）",
          r6["verdict"] == "FAIL" and r6["consistency"] == 1.0, str(r6["reason"]))

    o7 = pd.Series([np.nan] * 50 + [True] * 50, index=idx[:100])
    s7 = pd.Series([np.nan] * 50 + [True] * 50, index=idx[:100])
    r7 = consistency_one(o7, s7, idx[:100])
    check("C7 NaN 当 False（不产生假触发）", r7["orig_signal_days"] == 50,
          str(r7["orig_signal_days"]))

    # C8 D46 缺陷 2 的活证：双硬约束过时，全样本一致率必然 ≥ 0.90
    o9 = pd.Series(False, index=idx)
    o9.iloc[list(range(0, 240, 6))] = True           # 40 天
    s9 = o9.copy()
    s9.iloc[[0, 6, 12, 18]] = False                   # 漏 4 → recall 36/40 = 0.9
    s9.iloc[[241, 242, 243, 244]] = True              # 多 4 → false_pos 4/40 = 0.1
    r9 = consistency_one(o9, s9, idx)
    check("C8 recall=0.9 / false_pos=0.1 边界值通过双硬约束",
          r9["gates"]["recall_ok"] and r9["gates"]["false_pos_ok"], str(r9["gates"]))
    check("C8b 双硬约束过 → 一致率必然 ≥0.90（证明 80–90 档冗余，D46 缺陷 2）",
          r9["consistency"] >= 0.90, f"cons={r9['consistency']}")
    check("C8c 并集命中率 36/44=0.818 < 0.85 → 打 WARN 并入 reason",
          r9["warn"] is True and "WARN" in r9["reason"],
          f"union={r9['consistency_on_union']} warn={r9['warn']} verdict={r9['verdict']}")

    m = compare({"a": o, "b": o}, {"a": o.copy(), "b": empty}, idx)
    check("C10 总体结论取最差信号（不许平均掩盖）", m["worst_verdict"] == "FAIL",
          str(m["worst_verdict"]))

    r11 = consistency_one(o, s9, idx)
    check("C11 不一致日明细非空且含 date 字段",
          bool(r11["diffs"]) and "date" in r11["diffs"][0], str(r11["diffs"][:1]))

    rep = diff_report([], [])
    check("C12 差异报告四项齐（复权/停牌/涨跌停/序列偏移）",
          all(k in rep for k in ("复权", "停牌", "涨跌停", "序列偏移")))

    # C13 回归：入参 index 与时间轴不同型（int vs 日期）时必须按位置对齐，
    #     不许 reindex 静默变 NaN —— 这是真踩过的 bug
    int_idx = pd.Series(False, index=pd.RangeIndex(250))
    int_idx.iloc[list(range(5, 245, 6))] = True
    date_idx = pd.Index([f"2024-{i:04d}" for i in range(250)])
    r13 = consistency_one(int_idx, int_idx.copy(), date_idx)
    check("C13 int 索引 + 日期时间轴 → 按位置对齐（信号日 40，不许变 0）",
          r13["orig_signal_days"] == 40 and r13["recall"] == 1.0,
          f"orig_days={r13['orig_signal_days']} recall={r13['recall']}")
    try:
        consistency_one(pd.Series([True] * 10, index=pd.RangeIndex(10)),
                        pd.Series([True] * 10, index=pd.RangeIndex(10)), date_idx)
        check("C14 长度不等必须抛错（不许静默裁剪）", False)
    except ValueError:
        check("C14 长度不等必须抛错（不许静默裁剪）", True)

    # C15 FUNC-05 反例（内部编号 B）：复现 terminal_reason.json 的 0.992 案例
    #     （orig 3 天 / strat 1 天 / both 1 / neither 247 / n=250），断言字段级分解
    #     与手算对齐：0.992=(1+247)/250、剔除双空仓=1/3、真 FAIL 字段进 reason。
    o15 = pd.Series(False, index=idx)
    o15.iloc[[10, 60, 200]] = True                    # 原公式 3 天（<30）
    s15 = pd.Series(False, index=idx)
    s15.iloc[[10]] = True                             # 策略 1 天，both=1
    r15 = consistency_one(o15, s15, idx)
    check("C15a 0.992 反例：consistency=(1+247)/250=0.992、recall=1/3",
          r15["consistency"] == 0.992 and r15["recall"] == round(1 / 3, 6),
          f"cons={r15['consistency']} recall={r15['recall']}")
    check("C15b 0.992 反例：neither_days_share=247/250=0.988（双空仓占比字段对齐）",
          r15["neither_days_share"] == 0.988, str(r15["neither_days_share"]))
    check("C15c 0.992 反例：consistency_excl_neither=1/3=0.333333（剔除双空仓后字段对齐）",
          r15["consistency_excl_neither"] == round(1 / 3, 6),
          str(r15["consistency_excl_neither"]))
    check("C15d 0.992 反例：sparse_sample=True 且 reason 含真 FAIL 字段明细",
          r15["sparse_sample"] is True and "gates.orig_days_ok=False（3<30，缺 27 天）" in r15["reason"]
          and "gates.recall_ok=False" in r15["reason"],
          r15["reason"])
    check("C15e 0.992 反例：判定口径不变——gates/verdict 与修复前逐字一致",
          r15["gates"] == {"orig_days_ok": False, "recall_ok": False, "false_pos_ok": True}
          and r15["verdict"] == "FAIL", str(r15["gates"]))

    # C15f 对照：非稀疏样本（双空仓 <50%）不得打 sparse 标记、reason 不变体
    o16 = pd.Series(False, index=idx)
    o16.iloc[:100] = True
    r16 = consistency_one(o16, o16.copy(), idx)
    check("C15f 非稀疏样本：sparse_sample=False、reason 无字段级分解尾注",
          r16["sparse_sample"] is False and "字段级分解" not in r16["reason"],
          r16["reason"])
    return res


if __name__ == "__main__":
    rows = _selftest()
    bad = [r for r in rows if not r[1]]
    for name, ok, detail in rows:
        print(("PASS " if ok else "FAIL ") + name + (("  | " + detail) if detail and not ok else ""))
    print(f"\n{len(rows) - len(bad)}/{len(rows)} PASS")
    raise SystemExit(1 if bad else 0)
