"""
P-A.1 时点池 · 第二方独立复核器（审计侧，不复用 dsh 的 engine/pool.py 代码）

设计原则
--------
1. **独立重算**：从原始 etf_daily / etf_list 自己实现一遍池规则，不读、不 import dsh 的 pool.py。
2. **口径枚举**：契约文字存在实现歧义（rolling 窗口是否含当日、min_periods、上市满 250 日的判定基准），
   枚举 8 种组合全部算一遍，报「哪种口径与 dsh 产物 100% 吻合」——吻合唯一 → 把该口径写回 P-A 卡消歧；
   无一吻合 → dsh 实现与契约不符，FAIL。
3. **只看差异计数，不看错误日志**：与 42 号数据链路的方法论一致。

用法
----
  python scripts/check_pool.py --quant "E:/Deepseek Harness Project/纳佳量化工作台/quant" [--run RUN-001]
"""
from __future__ import annotations

import argparse
import itertools
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

# R47（2026-12-01）：原写死 2023-12-31，与切分点真源 2023-12-29 差 2 天。
# 审计脚本自己写死上限，等于用「审计方的尺」量「被审计方的数据」—— 尺子必须同源。
try:
    from d import data_root as _dr

    TRAIN_END = pd.Timestamp(_dr.cutover_date())
    TRAIN_END_SRC = f"data_root({_dr.cutover_source().get('source')})"
except Exception as _exc:                               # noqa: BLE001
    raise SystemExit(
        f"切分点不可读，审计无法进行（不许用兜底常量 2023-12-31 冒充）：{_exc}")
OUT_START = pd.Timestamp("2019-01-01")
AMOUNT_MIN_YUAN = 5e7      # 5000 万元（合同口径，单位：元）
LIST_DAYS = 250
WINDOW = 250

RESULTS: list[tuple[str, bool, str]] = []


def rec(name: str, ok: bool, detail: str = "") -> None:
    RESULTS.append((name, ok, detail))
    print(f"{'PASS' if ok else 'FAIL'} | {name}" + (f" | {detail}" if detail else ""), flush=True)


def hdr(t: str) -> None:
    print(f"\n=== {t} ===", flush=True)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--quant", required=True)
    ap.add_argument("--run", default="RUN-001")
    a = ap.parse_args()
    q = Path(a.quant)
    data = q / "data"
    snap_path = q / "runs" / a.run / "pool_snapshot.parquet"
    stats_path = q / "runs" / a.run / "pool_stats.json"

    hdr("P1 结构（P-A:68 契约列）")
    if not snap_path.exists():
        rec("快照文件存在", False, str(snap_path))
        return summary()
    snap = pd.read_parquet(snap_path)
    rec("快照文件存在", True, f"{len(snap):,} 行")
    want_cols = ["date", "code", "amount_ma250", "in_pool"]
    rec("列名与 P-A:68 完全一致", list(snap.columns) == want_cols, str(list(snap.columns)))
    rec("in_pool 为布尔", snap["in_pool"].dtype == bool, str(snap["in_pool"].dtype))
    rec("amount_ma250 为浮点", np.issubdtype(snap["amount_ma250"].dtype, np.floating),
        str(snap["amount_ma250"].dtype))
    rec("(date,code) 无重复", not snap.duplicated(["date", "code"]).any(),
        f"重复 {int(snap.duplicated(['date','code']).sum())} 行")

    hdr("P2 测试集隔离（硬红线）")
    dmin, dmax = snap["date"].min(), snap["date"].max()
    rec("无 2024+ 行（无测试集泄漏）", dmax <= TRAIN_END, f"max={dmax.date()}")
    rec("起点 = 2019-01-01 之后首个交易日", dmin >= OUT_START, f"min={dmin.date()}")

    # ---------- 独立重算 ----------
    hdr("P3 上游读取（只到 2023-12-31）")
    etf = pd.read_parquet(data / "etf_list.parquet")
    dly = pd.read_parquet(data / "etf_daily.parquet",
                          columns=["date", "code", "volume", "amount"])
    dly["date"] = pd.to_datetime(dly["date"])
    rec("训练段文件不含 2024+ 行（物理隔离）", dly["date"].max() <= TRAIN_END,
        f"max={dly['date'].max().date()}")

    cb = etf["is_cross_border"].fillna(False).astype(bool)
    meta = etf[(etf["category"] == "股票") & (~cb)].copy()
    rec("universe = 股票 且 非跨境", True, f"{len(meta)} 只")

    # 交易日历：**必须用完整历史**（2012 起），否则 2019 年前上市的老票
    # 在「上市满 250 交易日」判定时位置映射成 NaN，会被误判为未满 250 日。
    full_cal = np.sort(dly["date"].unique())
    pos_of = {v: i for i, v in enumerate(full_cal)}
    cal_out = full_cal[(full_cal >= OUT_START.to_datetime64()) & (full_cal <= TRAIN_END.to_datetime64())]
    rec("交易日历（完整历史 / 输出窗口）", True,
        f"完整 {len(full_cal)} 天（{pd.Timestamp(full_cal[0]).date()} 起）"
        f"；输出窗口 {len(cal_out)} 天")

    # 目标集合：只用 universe 的票
    codes = set(meta["code"])
    d = dly[dly["code"].isin(codes)].copy()

    # 量纲自证：**逐点**对拍 amount_ma250 与本地重算的滚动均值（不能用"全历史均值比窗口均值"，
    # 那是两个不同窗口，会得到 0.93 这类无意义的比）
    hdr("P4 量纲自证（逐点对拍，不用全期均值）")
    d_amt = d.sort_values(["code", "date"]).copy()
    d_amt["_ma250"] = d_amt.groupby("code", sort=False)["amount"].transform(
        lambda s: s.rolling(WINDOW, min_periods=WINDOW).mean())
    d_amt["_key"] = d_amt["date"].astype("datetime64[ns]").astype(str) + "|" + d_amt["code"]
    snap_k = snap.set_index(snap["date"].astype("datetime64[ns]").astype(str) + "|" + snap["code"])
    jj = pd.DataFrame({"mine": d_amt.set_index("_key")["_ma250"], "theirs": snap_k["amount_ma250"]}).dropna()
    rel = ((jj["theirs"] - jj["mine"]).abs() / jj["mine"].replace(0, np.nan)).dropna()
    scale = 1.0
    if len(rel):
        rel_med = float(rel.median())
        ratio_med = float((jj["theirs"] / jj["mine"].replace(0, np.nan)).median())
        unit, scale = classify_ratio(ratio_med)
        rec("amount_ma250 与本地重算滚动均值量纲一致（比值≈1）",
            unit is not None and abs(ratio_med - 1.0) < 0.01,
            f"中位比值={ratio_med:.6f} → {unit}；中位相对差={rel_med:.3e}（n={len(rel):,}）")
    else:
        rec("量纲自证可比较", False, "无可比对行")
    amt_yuan = snap["amount_ma250"] * scale
    inpool = snap["in_pool"]
    rec("所有入池行 amount_ma250 ≥ 5000 万元（统一到元后）",
        bool((amt_yuan[inpool] >= AMOUNT_MIN_YUAN).all()),
        f"入池 {int(inpool.sum()):,} 行，最小值 {amt_yuan[inpool].min():,.0f} 元" if inpool.any() else "无入池行")

    # ---------- 8 种口径枚举 ----------
    hdr("P5 独立重算 in_pool · 口径枚举（找出与 dsh 吻合的唯一口径）")
    d = d.sort_values(["code", "date"])
    g = d.groupby("code", sort=False)
    d["vol_pos"] = d["volume"].fillna(0) > 0
    d["_pos"] = d["date"].map(pos_of)                       # 当日序号（完整日历）
    d["_first"] = g["date"].transform("min").map(pos_of)    # 该票首次出现序号
    d["_list"] = d["code"].map(meta.set_index("code")["list_date"]).map(
        lambda v: pos_of.get(pd.Timestamp(v), np.nan) if pd.notna(v) else np.nan)

    combos = []
    for inc_window, minp, listing in itertools.product([True, False], ["full", "one"], ["first", "list"]):
        amt_src = d["amount"] if inc_window else d.groupby("code", sort=False)["amount"].shift(1)
        roll = amt_src.groupby(d["code"], sort=False).transform(
            lambda s: s.rolling(WINDOW, min_periods=1 if minp == "one" else WINDOW).mean())
        base = d["_first"] if listing == "first" else d["_list"]
        ok_list = (d["_pos"] - base) >= LIST_DAYS
        pred = (roll > AMOUNT_MIN_YUAN) & ok_list & d["vol_pos"]
        label = f"窗口含当日={inc_window}, min_periods={minp}, 上市基准={listing}"
        combos.append((label, pred.fillna(False)))

    d["_pred_key"] = d["date"].astype("datetime64[ns]").astype(str) + "|" + d["code"]
    snap["_pred_key"] = snap["date"].astype("datetime64[ns]").astype(str) + "|" + snap["code"]
    truth = snap.set_index("_pred_key")["in_pool"]

    best = None
    for label, pred in combos:
        s = pd.Series(pred.values, index=d["_pred_key"].values)
        s = ~s.duplicated()  # 占位，保证 index 唯一
        s = pd.Series(pred.values, index=d["_pred_key"].values)
        s = s[~s.index.duplicated()]
        j = pd.DataFrame({"pred": s, "act": truth}).dropna()
        agree = int((j["pred"] == j["act"]).sum())
        total = len(j)
        diff = total - agree
        print(f"  · {label:52s} 吻合 {agree:,}/{total:,}  差异 {diff:,}", flush=True)
        if best is None or diff < best[2]:
            best = (label, j, diff)
    assert best is not None
    label, j, diff = best
    rec("存在与 dsh 产物 100% 吻合的契约口径", diff == 0,
        f"最佳口径：{label}，差异 {diff} 行")
    if diff:
        bad = j[j["pred"] != j["act"]]
        print(f"  差异样例（前 8 行）：\n{bad.head(8).to_string()}", flush=True)
        print(f"  差异分解：pred=True&act=False {int(((bad['pred']) & (~bad['act'])).sum()):,}"
              f" / pred=False&act=True {int(((~bad['pred']) & (bad['act'])).sum()):,}", flush=True)

    hdr("P6 与 dsh 自报统计对撞（pool_stats.json）")
    if stats_path.exists():
        st = json.loads(stats_path.read_text(encoding="utf-8"))
        rec("days 与快照 distinct date 一致", int(st.get("days", -1)) == snap["date"].nunique(),
            f"自报 {st.get('days')} / 实测 {snap['date'].nunique()}")
        rec("snapshot_rows 一致", int(st.get("snapshot_rows", -1)) == len(snap),
            f"自报 {st.get('snapshot_rows')} / 实测 {len(snap)}")
        rec("calendar_days 语义可解释（≠ 输出窗口天数时须显式区分）",
            int(st.get("calendar_days", -1)) in (len(full_cal), len(cal_out)),
            f"自报 {st.get('calendar_days')}；完整日历 {len(full_cal)}；输出窗口 {len(cal_out)}"
            + ("　⚠ 若被当作 G2 分母会算出永不可达的门槛，须在文档中写明" if int(st.get("calendar_days", -1)) == len(full_cal) else ""))
        rec("first_day / last_day 一致",
            str(st.get("first_day")) == str(snap["date"].min().date())
            and str(st.get("last_day")) == str(snap["date"].max().date()),
            f"{st.get('first_day')}~{st.get('last_day')}")
        w = snap.groupby("date")["in_pool"].sum()
        rec("池宽中位数一致", float(st.get("q50", -1)) == float(w.median()),
            f"自报 q50={st.get('q50')} / 实测 {w.median()}")
        rec("池宽 mean 一致（1e-9）", abs(float(st.get("mean", 0)) - float(w.mean())) < 1e-9,
            f"自报 {st.get('mean')} / 实测 {w.mean():.6f}")
        # G2 的样本充分门要用的分母
        rec("G2 分母可用（2019–2023 交易日数）", len(cal_out) > 0,
            f"{len(cal_out)} 天 → G2 门槛 = ceil({len(cal_out)}×0.85) = {int(-(-len(cal_out)*0.85//1))}")
    else:
        rec("pool_stats.json 存在", False, str(stats_path))

    hdr("P7 池宽红线（截面统计意义）")
    w = snap.groupby("date")["in_pool"].sum()
    rec("无空池日（每日 ≥1 只）", bool((w >= 1).all()), f"最小池宽 {int(w.min())}")
    rec("每日池宽 ≥ 5（Top-5 等权最低要求）", bool((w >= 5).all()),
        f"最小 {int(w.min())} 天={w.idxmin().date()}")
    return summary()


def classify_ratio(r: float):
    """把 快照/原始 的中位比归到可解释的量纲换算上。"""
    if r != r:
        return None, 1.0
    for name, sc in [("元（同量纲）", 1.0), ("万元（原始/1e4）", 1e4), ("亿元（原始/1e8）", 1e8),
                     ("元→万元（原始×1e4）", 1e-4), ("元→亿元（原始×1e8）", 1e-8)]:
        if abs(r - 1.0 / sc) / (1.0 / sc) < 0.05:
            return name, sc
    return None, 1.0


def summary() -> int:
    hdr("汇总结论")
    bad = [x for x in RESULTS if not x[1]]
    print(f"共 {len(RESULTS)} 项，PASS {len(RESULTS) - len(bad)}，FAIL {len(bad)}", flush=True)
    for n, _, d in bad:
        print(f"  ✗ {n} | {d}", flush=True)
    print("PASS" if not bad else "FAIL", flush=True)
    return 0 if not bad else 1


if __name__ == "__main__":
    sys.exit(main())
