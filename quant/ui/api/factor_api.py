# -*- coding: utf-8 -*-
"""因子分析引擎（HR-78 · A 屏「因子分析」三步闭环：选因子 → 设条件 → 出结果）
================================================================

为什么要有这个模块（2026-12-03 实测）
------------------------------------
`ui/api/stubs.py::get_a_round` 的 top5 里 IC = 0.0612 / 0.0487 / 0.0395 ... 全是
**写死在 Python 字面量里的数**，没有一行代码读过 parquet、也没算过相关。老板问
「对外展示的哪个数字最可能是假的」，这就是标准答案：一个长得像统计量的假数，
比空白更危险——空白会被追问，假数会被当真。

所以这里只做一件事：**真算**。算不出来就说算不出来。

真源与算力边界（不许越界编）
--------------------------
· 因子值：`d/out/f_daily.parquet`（市场级因子 F_*，312 个交易日）；
· 收益：`d/data/index_ext/sh000300.parquet`（沪深300 收盘价）；
· 口径：IC = Spearman(因子_t, 前向 N 日收益_t)，只用两边都非空的交易日；
· 个股级因子（amt_rank_60 / theme_mom_20 这类）**没有历史行情库**（d/data 下
  只有 12 个交易日的截面 daily_ext），因此 compute 不出来 —— 本模块不含它们的
  代码路径，也不返回它们的 IC，前端必须显示「无真源·不可计算」。
"""
from __future__ import annotations

from pathlib import Path
from typing import Any, Dict, List, Optional

ROOT = Path(__file__).resolve().parents[2]          # quant/
F_DAILY = ROOT / "d" / "out" / "f_daily.parquet"
BENCH = ROOT / "d" / "data" / "index_ext" / "sh000300.parquet"

# 个股级因子：A 屏老文案里出现过，但没有历史行情库 → 显式登记为「不可计算」，
# 免得下次又有人拿它们编一个 IC 出来。
NO_SOURCE_FACTORS = {
    "amt_rank_60": "需要个股 60 日成交额历史；d/data 下只有 12 个交易日截面，无历史库",
    "theme_mom_20": "需要主题指数 20 日动量历史；当前无该数据源",
    "breadth_5d": "需要全市场涨跌家数 5 日序列；f_daily.F_breadth 为市场级因子，非该口径",
    "zhaban_rate": "需要炸板率日频序列；当前无该数据源",
    "gap_open": "需要个股开盘跳空历史；当前无该数据源",
}


def _err(msg: str, code: str = "FACTOR_SOURCE_MISSING") -> Dict[str, Any]:
    return {"ok": False, "error_code": code, "message": msg, "rows": [], "count": 0}


def _load():
    """读真源。缺文件 → 抛 FileNotFoundError（由调用方转成显式错误，不静默空表）。"""
    import pandas as pd

    if not F_DAILY.is_file():
        raise FileNotFoundError("因子真源缺失：{0}".format(F_DAILY.relative_to(ROOT)))
    if not BENCH.is_file():
        raise FileNotFoundError("基准行情缺失：{0}".format(BENCH.relative_to(ROOT)))
    f = pd.read_parquet(F_DAILY)
    b = pd.read_parquet(BENCH)
    f["date"] = f["date"].astype(str)
    b["date"] = b["date"].astype(str)
    return f, b


def _spearman(a, c) -> Optional[float]:
    """秩相关。样本 < 20 不给数（给数就是硬凑）。"""
    import pandas as pd

    if len(a) < 20:
        return None
    v = pd.Series(a).rank().corr(pd.Series(c).rank())
    return None if v != v else round(float(v), 4)   # NaN 传成 None，不冒充 0


def compute_one(factor: str, window: int = 120, horizon: int = 1) -> Dict[str, Any]:
    """单个因子的真实 IC。window=回看交易日数，horizon=前向收益天数。"""
    import pandas as pd

    f, b = _load()
    if factor not in f.columns:
        return {"factor": factor, "computable": False,
                "reason": "f_daily 无此列（市场级因子只有 F_* 与 f_total/f_raw）"}
    f = f[["date", factor]].copy()
    f[factor] = pd.to_numeric(f[factor], errors="coerce")
    b = b[["date", "close"]].copy()
    b["close"] = pd.to_numeric(b["close"], errors="coerce")
    m = f.merge(b, on="date", how="inner").sort_values("date").reset_index(drop=True)
    m["fwd"] = m["close"].shift(-horizon) / m["close"] - 1.0
    m = m.dropna(subset=[factor, "fwd"])
    if window and window > 0:
        m = m.tail(int(window))
    ic = _spearman(m[factor].tolist(), m["fwd"].tolist())
    # 有效天数 + 集中度：IC 全靠少数几天撑起来的，要标 suspect（A 屏老文案就提过这点）
    day_hits = int((m[factor].notna() & m["fwd"].notna()).sum())
    verdict = "insufficient"
    if ic is not None:
        if day_hits >= 120 and abs(ic) >= 0.03:
            verdict = "pass"
        elif day_hits >= 60 and abs(ic) >= 0.02:
            verdict = "suspect"
        else:
            verdict = "weak"
    return {
        "factor": factor, "computable": True, "ic": ic, "samples": day_hits,
        "window": window, "horizon": horizon,
        "from": m["date"].iloc[0] if len(m) else None,
        "to": m["date"].iloc[-1] if len(m) else None,
        "verdict": verdict,
        "provenance": {
            "factor_src": str(F_DAILY.relative_to(ROOT)),
            "return_src": str(BENCH.relative_to(ROOT)),
            "method": "spearman(factor_t, close[t+{0}]/close[t]-1)".format(horizon),
            "note": "只用两边都非空的交易日；样本 <20 不给 IC",
        },
    }


def list_factors() -> List[Dict[str, Any]]:
    f, _ = _load()
    cols = [c for c in f.columns if c.startswith("F_") or c in ("f_total", "f_raw")]
    return [{"key": c, "non_null": int(f[c].notna().sum())} for c in cols]


def analyze(params: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    """`GET /api/factor/analyze`：选一个因子 → 设条件 → 出结果。

    条件：
      factor     必填；省略则返回候选清单 + 每个因子的真实 IC（便于下拉预览）
      window     回看交易日数，默认 120，上限 312（f_daily 全量）
      horizon    前向收益天数，默认 1
      min_ic     绝对 IC 下限（筛太严会空，空必须说清是筛严还是缺数）
    """
    q = params or {}
    raw_window = q.get("window")
    try:
        window = int(raw_window) if raw_window not in (None, "") else 120
    except (TypeError, ValueError):
        return _err("window 必须是整数，收到 {0!r}".format(raw_window), "BAD_WINDOW")
    try:
        horizon = int(q.get("horizon") or 1)
    except (TypeError, ValueError):
        return _err("horizon 必须是整数", "BAD_HORIZON")
    try:
        min_ic = float(q.get("min_ic") or 0.0)
    except (TypeError, ValueError):
        return _err("min_ic 必须是数字", "BAD_MIN_IC")

    try:
        factors = list_factors()
    except FileNotFoundError as e:
        return _err(str(e))

    factor = str(q.get("factor") or "").strip()
    if factor in NO_SOURCE_FACTORS:
        return {
            "ok": True, "count": 0, "rows": [], "requested": factor,
            "computable": False,
            "reason": NO_SOURCE_FACTORS[factor],
            "message": "「{0}」不可计算：{1}。不返回编造的 IC。".format(
                factor, NO_SOURCE_FACTORS[factor]),
        }

    targets = [factor] if factor else [x["key"] for x in factors]
    rows: List[Dict[str, Any]] = []
    try:
        for k in targets:
            r = compute_one(k, window=window, horizon=horizon)
            if r.get("computable") and r.get("ic") is not None:
                if abs(r["ic"]) >= min_ic:
                    rows.append(r)
    except FileNotFoundError as e:
        return _err(str(e))

    rows.sort(key=lambda r: abs(r.get("ic") or 0), reverse=True)
    out: Dict[str, Any] = {
        "ok": True, "count": len(rows), "rows": rows,
        "requested": factor or None, "window": window, "horizon": horizon,
        "min_ic": min_ic,
        "available_factors": len(factors),
        "dataset_days": int(len(_load()[0])) if rows or not factor else None,
    }
    if not rows:
        # 空结果必须分清「筛太严」与「数据缺」——这两种情况该做的事完全不同。
        if factor and factor not in [x["key"] for x in factors]:
            out["message"] = "因子 {0!r} 不存在于 f_daily；不是筛太严，是没有这个因子。".format(factor)
            out["empty_kind"] = "no_such_factor"
        else:
            out["message"] = ("筛太严：{0} 个候选因子在 window={1} / min_ic={2} 下无一条达标。"
                              "放宽 min_ic 或加大 window 再试。").format(
                                  len(targets), window, min_ic)
            out["empty_kind"] = "filtered_out"
    return out


def coverage() -> Dict[str, Any]:
    """真源覆盖体检：给探针/自检用，返回 f_daily 与基准的日期交集。"""
    f, b = _load()
    fd = set(f["date"].astype(str))
    bd = set(b["date"].astype(str))
    inter = sorted(fd & bd)
    return {
        "f_daily_rows": len(f), "bench_rows": len(b),
        "overlap_days": len(inter),
        "overlap_from": inter[0] if inter else None,
        "overlap_to": inter[-1] if inter else None,
    }

def series(params: Optional[Dict[str, Any]] = None,
           payload: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    """单因子逐日明细（HR-78「结果必须能追到哪份 parquet 哪一天」）。

    r58 修复：server 对所有路由统一 `fn(params, payload)` 调用约定
    （server._handle_api），本函数原签名 `series(factor, window, horizon, tail)`
    会把 params dict 当 factor 收下 → `factor not in f.columns` 抛
    TypeError: unhashable type: 'dict'（实测 500，上线以来从未成功过一次）。
    现按 analyze() 同款约定拆 query 参数。

    返回最后 tail 个交易日的：因子值 / 次日收益 / 是否计入 IC。
    只给真实行，不给插值；某天因子为空就照实写 None，不补 0。
    """
    q = params or {}
    factor = str(q.get("factor") or "").strip()
    if not factor:
        return _err("缺必填参数 factor（例：/api/factor/series?factor=f_total）",
                    "NO_FACTOR")
    try:
        window = int(q.get("window")) if q.get("window") not in (None, "") else 120
        horizon = int(q.get("horizon") or 1)
        tail = int(q.get("tail") or 10)
    except (TypeError, ValueError):
        return _err("window/horizon/tail 必须是整数", "BAD_INT")

    import pandas as pd

    try:
        f, b = _load()
    except FileNotFoundError as e:
        return _err(str(e))
    if factor not in f.columns:
        return _err("f_daily 无列 {0!r}".format(factor), "NO_SUCH_FACTOR")
    f = f[["date", factor]].copy()
    f[factor] = pd.to_numeric(f[factor], errors="coerce")
    b = b[["date", "close"]].copy()
    b["close"] = pd.to_numeric(b["close"], errors="coerce")
    m = f.merge(b, on="date", how="inner").sort_values("date").reset_index(drop=True)
    m["fwd"] = m["close"].shift(-horizon) / m["close"] - 1.0
    if window and window > 0:
        m = m.tail(int(window))
    rows = []
    for r in m.tail(int(tail)).itertuples(index=False):
        fv = getattr(r, factor)
        fwd = r.fwd
        rows.append({
            "date": r.date,
            "factor_value": None if pd.isna(fv) else round(float(fv), 6),
            "fwd_return": None if pd.isna(fwd) else round(float(fwd), 6),
            "counted": (not pd.isna(fv)) and (not pd.isna(fwd)),
        })
    return {
        "ok": True, "factor": factor, "rows": rows, "count": len(rows),
        "window": window, "horizon": horizon,
        "src": {"factor": str(F_DAILY.relative_to(ROOT)),
                "return": str(BENCH.relative_to(ROOT))},
        "note": "counted=false 的行表示该日缺因子值或缺次日收益，未计入 IC。",
    }
