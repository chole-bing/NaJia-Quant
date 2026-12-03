# -*- coding: utf-8 -*-
"""D5 / D6 对账产物生成器（2026-11-19 · 对账与注入组）

产出 `runs/<RUN>/audit/parity_<date>.json`，供 accept D5/D6 判定消费。

口径（必须如实，不许冒名）
--------------------------
设计口径本来是「baostock × khQuant」。**baostock 本轮不通**：
`bs.login()` 报 10002007 网络接收错误（服务器连不上，非凭据问题），
拿不到第二源日历/行情；khQuant 引擎本机也没有可跑的 run 结果。
所以这里退化为**两个真实可得的源**，并在产物里逐字写清：

  source_a = 本地 archive 实际交易日 / 收盘价
             data/etf_daily_full_archive.parquet（列 date, code, close）
  source_b = 腾讯日K（web.ifzq.gtimg.cn fqkline，不复权 day 线）
             + 面板侧全市场广度面板 d/out/breadth_daily.parquet 的日期轴

D5 交易日数：同窗口内 a 的 distinct date 数 vs b 的 distinct date 数（严格相等才算 match）。
D6 收益/MDD：同窗口、同一批标的、同一套日期，两边各自从**收盘价**重建等权指数
（每日截面等权收益 → NAV），比累计收益差（pp）与最大回撤差（pp）。
阈值按 P-Z：累计收益差 < 2pp、MDD 差 < 1pp。

为什么用等权 30 只而不是单只 510300
------------------------------------
单只 ETF 的收益差只能证明「一只票没抄错」；等权组合把 30 只的日收益聚合成一条净值，
任一只抄错都会在净值上体现，更接近「初筛 vs 复核」要对的东西。样本用固定 seed 抽样，
可复现（同 seed 同窗口 → 同名单）。

用法
----
  .venv/Scripts/python.exe scripts/parity_d56.py                # 生成产物
  .venv/Scripts/python.exe scripts/parity_d56.py --check        # 按 D5/D6 阈值判一遍（补丁预览）
"""
from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import json
import random
import sys
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

ARCHIVE = ROOT / "data" / "etf_daily_full_archive.parquet"
BREADTH = ROOT / "d" / "out" / "breadth_daily.parquet"
CAL = ROOT / "data" / "trade_cal.parquet"

KL_URL = ("https://web.ifzq.gtimg.cn/appstock/app/fqkline/get"
          "?param={sym},day,{start},{end},640,")

SAMPLE_N = 30
SEED = 20261118
TOL_RET_PP = 2.0      # D6：累计收益差 < 2pp
TOL_MDD_PP = 1.0      # D6：MDD 差 < 1pp


def _sha(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def symbol_of(code: str) -> str:
    code = str(code).strip().lower()
    if len(code) == 8 and code[:2] in ("sh", "sz", "bj"):
        return code
    if code.startswith(("5", "6", "9")):
        return "sh" + code
    if code.startswith(("4", "8")):
        return "bj" + code
    return "sz" + code


def _mdd(nav: pd.Series) -> float:
    """最大回撤（正数，单位：比例）。"""
    peak = nav.cummax()
    return float((nav / peak - 1.0).min())


def _kline(sym: str, start: str, end: str) -> dict[str, float]:
    """腾讯日K → {date: close}（不复权）。源不可用如实抛错，不造数。"""
    from d.sources import base

    rq = base.http_get("tencent", KL_URL.format(sym=sym, start=start, end=end),
                       referer="https://gu.qq.com/", parse="json")
    try:
        rows = rq.payload["data"][sym]["day"]
    except Exception as e:  # noqa: BLE001
        raise RuntimeError(f"腾讯日K 解析失败 {sym}: {type(e).__name__}") from e
    out = {}
    for r in rows:
        try:
            out[str(r[0])] = float(r[2])
        except (TypeError, ValueError, IndexError):
            continue
    return out


def build_window() -> tuple[str, str]:
    """窗口取「两边都有数」的重叠段：面板广度起点 ~ 最新共同交易日。

    不用 archive 的完整跨度（2012 起）会有两个问题：一是腾讯日K单次最多 640 根，
    二是 2025-07 之前面板侧根本没有日期轴，交易日数一比就必然不等（那是窗口错，不是数据错）。
    """
    b = pd.read_parquet(BREADTH, columns=["date"])
    a = pd.read_parquet(ARCHIVE, columns=["date"])
    bd = pd.to_datetime(b["date"]).dt.normalize()
    ad = pd.to_datetime(a["date"]).dt.normalize()
    start = max(bd.min(), ad.min())
    end = min(bd.max(), ad.max())
    return start.strftime("%Y-%m-%d"), end.strftime("%Y-%m-%d")


def weekday_note(start: str, end: str) -> dict:
    """窗口内的参考信息：自然日 / 工作日（仅作旁证，不参与判定）。"""
    rng = pd.date_range(start, end, freq="D")
    return {"calendar_days": int(len(rng)),
            "weekdays": int(sum(1 for d in rng if d.weekday() < 5))}


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--run", default="RUN-001")
    ap.add_argument("--date", default=None, help="产物日戳，默认今天")
    ap.add_argument("--check", action="store_true", help="只按阈值判定，不写文件")
    ap.add_argument("--out", default=None)
    a = ap.parse_args(argv)

    start, end = build_window()
    stamp = a.date or dt.date.today().strftime("%Y%m%d")
    out_path = Path(a.out) if a.out else ROOT / "runs" / a.run / "audit" / f"parity_{stamp}.json"

    # ---------------------------------------------------------------- D5
    arc = pd.read_parquet(ARCHIVE, columns=["date", "code", "close"])
    arc["date"] = pd.to_datetime(arc["date"]).dt.normalize()
    arc = arc[(arc["date"] >= start) & (arc["date"] <= end)]
    dates_a = sorted({d.strftime("%Y-%m-%d") for d in arc["date"].unique()})

    br = pd.read_parquet(BREADTH, columns=["date"])
    br["date"] = pd.to_datetime(br["date"]).dt.normalize()
    br = br[(br["date"] >= start) & (br["date"] <= end)]
    dates_b = sorted({d.strftime("%Y-%m-%d") for d in br["date"].unique()})

    # 第三源（旁证，不参与 D5 判定）：本地交易日历 trade_cal
    dates_cal = []
    if CAL.exists():
        cal = pd.read_parquet(CAL)
        cal["date"] = pd.to_datetime(cal["date"]).dt.normalize()
        cal = cal[(cal["date"] >= start) & (cal["date"] <= end) & (cal["is_trade"] == True)]  # noqa: E712
        dates_cal = sorted({d.strftime("%Y-%m-%d") for d in cal["date"].unique()})

    set_a, set_b = set(dates_a), set(dates_b)
    only_a = sorted(set_a - set_b)
    only_b = sorted(set_b - set_a)

    # ---------------------------------------------------------------- D6
    # 抽样：窗口内覆盖率 ≥95% 的 archive 标的，固定 seed 抽 30 只（可复现）
    n_days = len(dates_a)
    cover = (arc.groupby("code")["date"].nunique() / max(n_days, 1))
    cand = sorted(cover[cover >= 0.95].index.astype(str))
    rng = random.Random(SEED)
    picks = sorted(rng.sample(cand, min(SAMPLE_N, len(cand)))) if cand else []

    px_a: dict[str, dict[str, float]] = {}
    for code, g in arc[arc["code"].astype(str).isin(picks)].groupby("code"):
        px_a[str(code)] = {d.strftime("%Y-%m-%d"): float(c)
                           for d, c in zip(g["date"], g["close"]) if pd.notna(c) and float(c) > 0}

    px_b: dict[str, dict[str, float]] = {}
    errs: list[str] = []
    for code in picks:
        try:
            px_b[code] = _kline(symbol_of(code), start, end)
        except Exception as e:  # noqa: BLE001 —— 单只取不到就剔掉并记账，不补假数
            errs.append(f"{code}: {type(e).__name__} {str(e)[:80]}")

    used, skipped = [], []
    for code in picks:
        common = set(px_a.get(code, {})) & set(px_b.get(code, {}))
        if len(common) >= n_days * 0.95:
            used.append(code)
        else:
            skipped.append({"code": code, "common_days": len(common)})

    def _index(px: dict[str, dict[str, float]], grid: list[str]) -> pd.Series:
        """等权指数：每日对「两边都有的标的」取收益均值，NAV 连乘。"""
        rets: dict[str, list[float]] = {d: [] for d in grid}
        for code in used:
            series = px.get(code, {})
            prev = None
            for d in grid:
                cur = series.get(d)
                if cur is None:
                    continue
                if prev is not None and prev > 0:
                    rets[d].append(cur / prev - 1.0)
                prev = cur
        nav, vals = 100.0, []
        for d in grid:
            r = (sum(rets[d]) / len(rets[d])) if rets[d] else 0.0
            nav *= (1.0 + r)
            vals.append(nav)
        return pd.Series(vals, index=grid)

    grid = [d for d in dates_a if d in set_b]      # 只比两边都认的交易日
    nav_a = _index(px_a, grid)
    nav_b = _index(px_b, grid)
    ret_a = float(nav_a.iloc[-1] / nav_a.iloc[0] - 1.0) if len(nav_a) else float("nan")
    ret_b = float(nav_b.iloc[-1] / nav_b.iloc[0] - 1.0) if len(nav_b) else float("nan")
    mdd_a = _mdd(nav_a) if len(nav_a) else float("nan")
    mdd_b = _mdd(nav_b) if len(nav_b) else float("nan")
    d_ret_pp = abs(ret_a - ret_b) * 100.0
    d_mdd_pp = abs(mdd_a - mdd_b) * 100.0

    payload = {
        "generated_at": dt.datetime.now().isoformat(timespec="seconds"),
        "rule": {"D5": "同窗口交易日数一致", "D6": "累计收益差<2pp 且 MDD 差<1pp"},
        "window": {"start": start, "end": end, **weekday_note(start, end)},
        "source_a": {
            "id": "archive",
            "what": "本地 archive 实际交易日",
            "file": "data/etf_daily_full_archive.parquet",
            "sha256": _sha(ARCHIVE),
            "note": "ETF 池日线归档（列 date/code/close），交易日由表内 date 反推，无独立日历",
        },
        "source_b": {
            "id": "tencent_kline+breadth_panel",
            "what": "腾讯日K（不复权 day 线）+ 广度面板日期轴",
            "file": "d/out/breadth_daily.parquet",
            "sha256": _sha(BREADTH),
            "endpoint": KL_URL.format(sym="<sym>", start=start, end=end),
            "note": "交易日取自全市场广度面板 date 列；价格取自腾讯 web.ifzq.gtimg.cn",
        },
        "degraded_from": {
            "intended_a": "baostock",
            "intended_b": "khQuant",
            "why": "baostock 不可用：bs.login() 返回 10002007 网络接收错误（服务器连不上）；"
                   "khQuant 引擎本机无可跑的 run 结果。禁止冒名，故改用上面两个真实可得的源。",
            "login_error": "10002007 网络接收错误 / WinError 10057",
        },
        "trade_days": {
            "a": len(dates_a),
            "b": len(dates_b),
            "match": bool(set_a == set_b),
            "diff": sorted(set_a ^ set_b)[:20],
            "a_only": only_a[:20],
            "b_only": only_b[:20],
            "n_a_only": len(only_a),
            "n_b_only": len(only_b),
            "cross_ref_trade_cal": {"n": len(dates_cal),
                                    "equal_to_a": bool(set(dates_cal) == set_a),
                                    "equal_to_b": bool(set(dates_cal) == set_b)},
        },
        "return_diff_pp": round(d_ret_pp, 4),
        "mdd_diff_pp": round(d_mdd_pp, 4),
        "detail": {
            "instrument": f"equal_weight_{len(used)}_etf（seed={SEED}，窗口内覆盖率≥95%）",
            "codes_used": used,
            "codes_skipped": skipped,
            "fetch_errors": errs,
            "grid_days": len(grid),
            "a": {"cum_return": round(ret_a, 6), "mdd": round(mdd_a, 6),
                  "nav_start": round(float(nav_a.iloc[0]), 4) if len(nav_a) else None,
                  "nav_end": round(float(nav_a.iloc[-1]), 4) if len(nav_a) else None},
            "b": {"cum_return": round(ret_b, 6), "mdd": round(mdd_b, 6),
                  "nav_start": round(float(nav_b.iloc[0]), 4) if len(nav_b) else None,
                  "nav_end": round(float(nav_b.iloc[-1]), 4) if len(nav_b) else None},
        },
        "verdict": {
            "D5": "PASS" if set_a == set_b else "FAIL",
            "D6": ("PASS" if (d_ret_pp < TOL_RET_PP and d_mdd_pp < TOL_MDD_PP) else "FAIL"),
            "tol_ret_pp": TOL_RET_PP,
            "tol_mdd_pp": TOL_MDD_PP,
        },
        "note": (f"D5：a={len(dates_a)} / b={len(dates_b)} 个交易日，"
                 f"{'完全一致' if set_a == set_b else f'差集 a独有{len(only_a)}/b独有{len(only_b)}'}；"
                 f"旁证 trade_cal={len(dates_cal)}。"
                 f"D6：等权 {len(used)} 只，网格 {len(grid)} 日，"
                 f"累计收益 {ret_a:.4%} vs {ret_b:.4%}（差 {d_ret_pp:.4f}pp），"
                 f"MDD {mdd_a:.4%} vs {mdd_b:.4%}（差 {d_mdd_pp:.4f}pp）。"
                 f"源已退化（baostock 不通），见 degraded_from。"),
    }

    if a.check:
        print(json.dumps({"file": str(out_path) if out_path.exists() else None,
                          "trade_days": payload["trade_days"],
                          "return_diff_pp": payload["return_diff_pp"],
                          "mdd_diff_pp": payload["mdd_diff_pp"],
                          "verdict": payload["verdict"]}, ensure_ascii=False, indent=2))
        return 0

    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps({k: payload[k] for k in
                      ("generated_at", "window", "trade_days", "return_diff_pp",
                       "mdd_diff_pp", "verdict")}, ensure_ascii=False, indent=2))
    print("→", out_path, _sha(out_path)[:16])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
