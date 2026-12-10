# -*- coding: utf-8 -*-
"""F 因子计算（P-D §四）—— 16 列，默认开 3 个，dry 强制 f_total = 1.0

硬规则（不许在别处重算）：
  - `F_total = min(所有启用的 F_i)`，不连乘、不按顺序截断、不设下限
  - dry 模式：`f_total` 强制 1.0（在写入 S_final 前覆盖），但 `f_raw` 必须保留真实值
  - 关闭 / 无数据源的因子写 **NULL 不写 0**（写 0 会污染 250 日分位窗口）
  - 两市成交额锚 `sh000001 + sz399106`（全市场），禁用成分指数（registry.anchors）

数据窗口：输出 N 个交易日 + 260 个交易日预热（250 日分位需要）
  - 量能：baostock `sh.000001` / `sz.399106`，420+ 自然日
  - 广度/涨停：d/out/breadth_daily.parquet（backfill_tdx 产出）

用法：
  python -m d.f.compute --days 300
  python -m d.f.compute --days 300 --dry false
"""
from __future__ import annotations

import argparse
import datetime
import json
import os
from pathlib import Path

import numpy as np
import pandas as pd
import yaml

from ..sources import base, s_akshare_index, s_baostock
from .backfill_tdx import OUT as BREADTH_PATH
from .backfill_tdx import last_n_trading_days

F_REG = Path(__file__).resolve().parent / "registry.yaml"
OUT = base.D_DIR / "out" / "f_daily.parquet"

FACTOR_COLS = [
    "F_volume", "F_breadth", "F_limit", "F_oil", "F_fx", "F_rate", "F_credit",
    "F_vix", "F_commodity", "F_north", "F_margin", "F_news", "F_liquid",
    "F_share", "F_valuation", "F_basis",
]
DEFAULT_ENABLED = ["F_volume", "F_breadth", "F_limit"]
WARMUP = 260          # 250 日分位 + 10 天缓冲


# ---------------------------------------------------------------- 配置
def load_cfg() -> dict:
    with open(F_REG, encoding="utf-8") as f:
        return yaml.safe_load(f)


def factors(cfg: dict) -> list[dict]:
    return cfg["factors"]


def enabled_ids(cfg: dict) -> list[str]:
    return [f["id"] for f in factors(cfg) if f.get("enabled")]


def params(cfg: dict, fid: str) -> dict:
    for f in factors(cfg):
        if f["id"] == fid:
            return {k: v["value"] for k, v in (f.get("params") or {}).items()}
    raise KeyError(f"registry 里没有因子 {fid}")


# ---------------------------------------------------------------- 数据
def _dates_of(obj) -> set[str]:
    """取一个帧的日期集合。帧有的按 date 列、有的按 date 索引，两种都要吃。"""
    try:
        if hasattr(obj, "columns") and "date" in obj.columns:
            return {str(x)[:10] for x in obj["date"]}
    except Exception:                                      # noqa: BLE001
        pass
    try:
        return {str(x)[:10] for x in obj.index}
    except Exception:                                      # noqa: BLE001
        return set()


def _covers_end(dates, end: str) -> bool:
    """供数方的帧是否**真的覆盖到 end**（而不是「非空就算成功」）。

    内部编号 实测教训：baostock / akshare 都会正常返回一个非空帧，但末日停在上一交易日，
    旧代码只看「帧非空」就 return，于是当天因子少一行，报错文案还把责任推给上游
    「源数据未发布」。判据改成：end 是交易日就必须有 end 那一行；判不了（日历读不到、
    帧为空）一律返回 False，交给调用方继续找下一源 —— 宁可变慢，不许假成功。
    """
    if not end:
        return True
    try:
        from .. import trade_cal as _tc
        cal, _ = _tc.ensure_fresh()
        d = datetime.date.fromisoformat(str(end)[:10])
        if not cal.is_trade_day(d):
            return True                                    # 明确非交易日，不要求该行
    except Exception:                                      # noqa: BLE001
        return False                                       # 判不了 = 不许当通过
    have = {str(x)[:10] for x in dates}
    return str(end)[:10] in have


def _market_frame_local(sh_sym: str, sz_sym: str, regime: str,
                        start: str, end: str) -> tuple[pd.DataFrame | None, str]:
    """本地兜底：从已落盘的日包（d/data/daily_ext/*.parquet）拼两市指数。

    为什么要这条（内部编号 实测）
    -----------------------
    `build_market_frame` 原先**只有 baostock 一个源**。2026-12-01 实测 baostock
    `login()` 连续 3 次返回 `error_code=10002007 网络接收错误`，于是整个 `factors`
    步 RuntimeError、`f_daily` 停更、`chain`/`accept` 跟着 skipped —— 对外表现是
    「今日因子没出」，而账本里写的却是「等 15:30 盘后数据」。

    但指数根本不必走 baostock：盘后包与本地日包里**本来就带 sh000001/sz399106/
    sh000300 的行**（实测 2026-11-30.parquet 52,832 行里三只指数齐全）。
    所以这里加一条本地兜底：按日期区间扫 daily_ext，取三只指数的 close/amount，
    拼成与 baostock 分支同名的列。主路径不动，只在主路径取不到时启用。

    返回 (frame|None, 说明)。frame 为 None 表示本地也没有，交给调用方报双因错。
    """
    root = Path(__file__).resolve().parents[1] / "data" / "daily_ext"
    if not root.is_dir():
        return None, f"本地日包目录不存在：{root}"
    want = {f"{sh_sym}", f"{sz_sym}", f"{regime}"}
    frames, used = [], []
    for p in sorted(root.glob("*.parquet")):
        ymd = p.stem
        if not (start <= ymd <= end):
            continue
        try:
            df = pd.read_parquet(p, columns=["date", "code", "close", "amount"])
        except Exception:
            continue
        sub = df[df["code"].astype(str).isin(want)]
        if sub.empty:
            continue
        used.append(ymd)
        frames.append(sub)
    if not frames:
        return None, f"本地日包在 {start}~{end} 无指数行"
    # 区间的末日若还没落进 daily_ext（当天刚收盘），从盘后包现取一次——
    # 盘后包同样带三只指数（实测 2026-12-01 包 52,855 行含 sh000001/sz399106/sh000300）。
    if end not in used:
        try:
            from ..sources import s_tdx as _tdx
            pkg = _tdx.fetch_day(end.replace("-", ""))
            sub = pkg[pkg["code"].astype(str).isin(want)]
            if not sub.empty:
                sub = sub.assign(date=end)[["date", "code", "close", "amount"]]
                frames.append(sub)
                used.append(end)
        except Exception:
            pass                      # 盘后包也没发布：保持本地口径，不编数
    allrows = pd.concat(frames, ignore_index=True)
    # 一天一行：frames 是按「每只指数多行」拼的，直接拿 date 列建骨架会得到
    # 「一天 3 行」（内部编号 实测 8 天 → 24 行）。这里先取唯一日期再逐个指数 merge。
    out = pd.DataFrame({"date": sorted({str(d)[:10] for d in allrows["date"]})})
    for sym in want:
        s = allrows[allrows["code"].astype(str) == sym]
        if s.empty:
            continue
        keyed = pd.DataFrame({
            "date": [str(x)[:10] for x in s["date"].values],
            f"{sym}_close": pd.to_numeric(s["close"], errors="coerce").values,
            f"{sym}_amount": pd.to_numeric(s["amount"], errors="coerce").values,
        }).drop_duplicates("date").set_index("date")
        out = out.merge(keyed, left_on="date", right_index=True, how="left")
    return out, f"本地日包 {len(used)} 天（{used[0]}~{used[-1]}）"


def build_market_frame(start: str, end: str) -> pd.DataFrame:
    """两市成交额 + 择时指数收盘。锚点来自 registry.anchors。

    market_amount: sh000001 + sz399106（全市场，禁用成分指数）
    index_for_regime: M3/M4 的「指数 20/5 日收益」用哪只指数（任务卡 RAISE-10 默认沪深300）

    取数顺序：baostock（主）→ 本地日包（兜底）。两条都失败才抛，且错误里带**两个原因**，
    免得下一轮又把「通道故障」记成「数据未发布」（探针 P15 看的就是这个归因）。
    """
    cfg = load_cfg()
    anchor = cfg["anchors"]["market_amount"]
    sh_sym, sz_sym = anchor["sh"], anchor["sz"]
    regime = cfg["anchors"].get("index_for_regime", "sh000300")

    symbols = [f"{sh_sym[:2]}.{sh_sym[2:]}", f"{sz_sym[:2]}.{sz_sym[2:]}"]
    if regime and regime not in (sh_sym, sz_sym):
        symbols.append(f"{regime[:2]}.{regime[2:]}")

    bs_err = ""
    bs_hist: pd.DataFrame | None = None        # 内部编号：主源「有历史、缺当日」时留底，供本地拼接
    try:
        res = s_baostock.fetch_many(symbols, start, end, fields="date,close,amount")
        frames = []
        for code, rows in res["rows"].items():
            key = code.replace(".", "")        # sh.000001 → sh000001，避免两只沪市指数撞列名
            df = pd.DataFrame(rows, columns=["date", f"{key}_close", f"{key}_amount"])
            df[f"{key}_close"] = pd.to_numeric(df[f"{key}_close"], errors="coerce")
            df[f"{key}_amount"] = pd.to_numeric(df[f"{key}_amount"], errors="coerce")
            frames.append(df.set_index("date"))
        if frames:
            out = pd.concat(frames, axis=1).sort_index()
            missing = [k for k in (f"{sh_sym}_amount", f"{sz_sym}_amount") if k not in out.columns]
            if not missing:
                out["amount"] = (out[f"{sh_sym}_amount"].fillna(0)
                                 + out[f"{sz_sym}_amount"].fillna(0))
                regime_key = f"{regime}_close"
                out["index_close"] = (out[regime_key] if regime_key in out.columns
                                      else out[f"{sh_sym}_close"])
                # 内部编号：主源也要自证「覆盖到 end」。baostock 2026-12-07 实测返回非空，
                # 但末日只到 12-04 → 旧代码直接 return，f 步只算到 12-04，
                # 最后被 _end_date_gap 判 rc=4，而文案说「源数据未发布」（归因错）。
                if _covers_end(_dates_of(out), end):
                    return out.reset_index()
                bs_err = (f"baostock 只到 {str(max(out.index))[:10]}，缺 {end}"
                          f"（当日行未到，不是源数据没发布）")
                # 内部编号 修复（2026-12-08 实测）：主源历史留底。此前缺当日行就把整帧扔掉，
                # 若 akshare 同样缺当日行，最后只剩本地日包 17 天 → F_volume 250 日
                # 窗口全 NULL → fail-closed 拒写 → f_daily 停更（P08 红）。
                # 正确行为是「主源历史 + 本地缺的尾部」拼接，不是替换。
                bs_hist = out.reset_index()
            else:
                bs_err = f"baostock 成交额列缺失 {missing}"
        else:
            bs_err = f"baostock 返回 0 帧：{res.get('errors')} {res.get('empty')}"
    except Exception as exc:                                   # noqa: BLE001
        bs_err = f"baostock 取数异常：{type(exc).__name__}: {exc}"

    # 二级兜底：akshare（腾讯通道）。**它是唯一自带 250 日以上历史的兜底源**，
    # 也是 内部编号 事故的正面教训——本地日包只有最近 7 天，凑不满 F_volume 的 250 日窗口，
    # 只能证明「这天有过数」，不能用来算分位。所以顺序是 baostock → akshare → 本地日包。
    ak_err = ""
    ak_hist: pd.DataFrame | None = None        # 内部编号：akshare「有历史、缺当日」时留底，优先级高于 bs_hist
    try:
        plain = [s.replace(".", "") for s in symbols]
        ak_df, prov = s_akshare_index.market_frame(plain, start, end)
        need = [c for c in (f"{sh_sym}_amount", f"{sz_sym}_amount") if c not in ak_df.columns]
        if not need:
            ak_df["amount"] = (ak_df[f"{sh_sym}_amount"].fillna(0)
                               + ak_df[f"{sz_sym}_amount"].fillna(0))
            regime_key = f"{regime}_close"
            ak_df["index_close"] = (ak_df[regime_key] if regime_key in ak_df.columns
                                    else ak_df[f"{sh_sym}_close"])
            # 供数凭证落盘：谁供的、什么时候供的、覆盖到哪天，事后能查（防「静默换源」）
            prov["baostock_error"] = bs_err
            prov["used_for"] = "F_volume / 择时"

            # 内部编号 修（2026-12-07 实测）：**「有数」不等于「覆盖到 end」**。
            # 当天 akshare 腾讯通道正常返回，但最后一根 K 线是 2026-12-04，缺当日；
            # 旧代码拿到非空 frame 就直接 return，factors 只算到 12-04，最后被
            # `_end_date_gap` 判 rc=4 —— 而报错文案写的是「源数据未发布？」，把
            # 「通道没给当日行」错记成「上游没发布」，归因指错了地方（P15 同型）。
            # 所以这里先自证 end 那天有没有行：没有就**继续往下走**本地日包/盘后包，
            # 并把这个事实写进凭证（end_present=false / fell_back=local）。
            _end_present = True
            try:
                _end_present = _covers_end(_dates_of(ak_df), end)
            except Exception:                              # noqa: BLE001
                _end_present = True                        # 判不了不拦，交给 _end_date_gap
            if not _end_present:
                ak_err = (f"akshare 通道只到 {str(prov.get('last'))[:10]}，缺 {end}"
                          f"（当日行未到，不是源数据没发布）")
                prov["end_present"] = False
                prov["fell_back"] = "local"
                ak_hist = ak_df                   # 内部编号：历史留底，供本地尾部拼接
                print(f"[market_frame] {ak_err} → 继续找本地日包/盘后包（历史已留底 {len(ak_df)} 行）")
            try:
                (OUT.parent / "market_frame_src.json").write_text(
                    json.dumps(prov, ensure_ascii=False, indent=1), encoding="utf-8")
            except Exception:                              # noqa: BLE001
                pass                                        # 凭证写不了不阻塞算因子，但下面会打印
            print(f"[market_frame] baostock 不可用（{bs_err[:70]}），改用 akshare："
                  f"{prov['first']}~{prov['last']} {prov['rows']} 行")
            if _end_present:
                return ak_df
        else:
            ak_err = f"akshare 缺成交额列 {need}"
    except Exception as exc:                               # noqa: BLE001
        ak_err = f"akshare 取数异常：{type(exc).__name__}: {exc}"

    local, why = _market_frame_local(sh_sym, sz_sym, regime, start, end)
    if local is not None and not local.empty:
        need = [c for c in (f"{sh_sym}_amount", f"{sz_sym}_amount") if c not in local.columns]
        if not need:
            local["amount"] = (local[f"{sh_sym}_amount"].fillna(0)
                               + local[f"{sz_sym}_amount"].fillna(0))
            regime_key = f"{regime}_close"
            local["index_close"] = (local[regime_key] if regime_key in local.columns
                                    else local[f"{sh_sym}_close"])
            # 内部编号 修复（2026-12-08 实测）：主源「有历史、缺当日行」时，本地帧不再**替换**
            # 主源，而是**拼接**在主源历史尾部（重叠日期以本地为准）。内部编号 教训的完整版：
            # 本地日包只有最近十几天，凑不满 F_volume 的 250 日窗口；内部编号 修了「缺当日
            # 行不许假成功」，但把 akshare 整帧扔掉继续走本地，等于用 17 天换 559 行——
            # 当天实测 f 步因此 rc=3 全 NULL 拒写，f_daily 停更（P08 红）。
            hist = ak_hist if ak_hist is not None else bs_hist
            local, mwhy = merge_hist_tail(hist, local)
            if mwhy:
                why = mwhy
            print(f"[market_frame] 主源不可用（{bs_err[:80]}），已用本地兜底：{why}")
            try:                                   # 供数凭证同步改写，防「静默换源」
                src_doc = json.loads((OUT.parent / "market_frame_src.json").read_text(
                    encoding="utf-8")) if (OUT.parent / "market_frame_src.json").exists() else {}
                src_doc["fell_back"] = "local_merge"
                src_doc["local_why"] = why
                src_doc["hist_rows"] = int(len(hist)) if hist is not None else 0
                (OUT.parent / "market_frame_src.json").write_text(
                    json.dumps(src_doc, ensure_ascii=False, indent=1), encoding="utf-8")
            except Exception:                      # noqa: BLE001
                pass
            return local
        why = f"本地缺成交额列 {need}"

    raise RuntimeError(f"两市指数取不到：主源 {bs_err}；akshare {ak_err}；本地兜底 {why}")


def merge_hist_tail(hist: pd.DataFrame | None, local: pd.DataFrame) -> tuple[pd.DataFrame, str]:
    """内部编号 修复的核心动作：主源历史 + 本地尾部拼接（重叠日以本地为准）。

    hist 为 None / 缺 date 列 → 原样返回 local（保持旧行为，不编数）。
    返回 (merged_frame, 说明文案)。纯函数，便于控制组直接测。
    """
    if hist is None or "date" not in hist.columns or "date" not in local.columns:
        return local, ""
    first_local = str(local["date"].iloc[0])[:10]
    hist_dates = [str(x)[:10] for x in hist["date"]]
    tail = hist.loc[[d < first_local for d in hist_dates]].copy()
    tail["date"] = [str(x)[:10] for x in tail["date"]]
    if tail.empty:
        return local, ""
    merged = pd.concat([tail, local], ignore_index=True)
    why = (f"主源历史 {len(tail)} 行（{tail['date'].iloc[0]}~"
           f"{tail['date'].iloc[-1]}）+ 本地日包 {len(local)} 天拼接"
           f"（重叠日以本地为准）")
    return merged, why


def load_breadth() -> pd.DataFrame:
    if not BREADTH_PATH.exists():
        return pd.DataFrame(columns=["date", "up_cnt", "down_cnt", "flat_cnt",
                                     "limit_up", "zhaban", "total_stock"])
    return pd.read_parquet(BREADTH_PATH)


# ---------------------------------------------------------------- 三个启用因子
def compute_volume(df: pd.DataFrame, p: dict) -> tuple[pd.Series, pd.Series]:
    """F_volume：M1 地量 / M2 缩量 / M3 背离 / M4 极端，取 min。"""
    amt = df["amount"].astype(float)
    idx = df["index_close"].astype(float)

    # 250 日分位（含当日）：过去 250 天里有多少天成交额不高于今天
    pct = amt.rolling(250, min_periods=250).apply(
        lambda w: float((w <= w[-1]).sum()) / len(w), raw=True)
    ma5 = amt.rolling(5, min_periods=5).mean()
    ma20 = amt.rolling(20, min_periods=20).mean()
    amount_chg = ma5 / ma20 - 1
    ret20 = idx.pct_change(20)
    ret5 = idx.pct_change(5)

    m1 = pct < p["vol_pct"]
    m2 = amount_chg < p["vol_drop"]
    m3 = (amount_chg > p["vol_diverge"]) & (ret20 < 0)
    m4 = (pct > p["vol_panic_pct"]) & (ret5 < p["vol_panic_drop"])

    cand = pd.DataFrame({
        "m1": np.where(m1, 0.90, np.nan),
        "m2": np.where(m2, 0.85, np.nan),
        "m3": np.where(m3, 0.85, np.nan),
        "m4": np.where(m4, 0.80, np.nan),
    }, index=df.index)
    value = cand.min(axis=1)                    # 无触发 → NaN
    value = value.fillna(1.0)
    value[pct.isna()] = np.nan                  # 窗口不足 → NULL
    alerts = (m1.fillna(False).astype(int) + m2.fillna(False).astype(int)
              + m3.fillna(False).astype(int) + m4.fillna(False).astype(int))
    return value, alerts


def compute_breadth(df: pd.DataFrame, p: dict) -> tuple[pd.Series, pd.Series]:
    """F_breadth：5 日「涨跌家数比」均值 < breadth_ratio → 0.85。

    口径是 **涨家数 ÷ 跌家数**（任务卡字面），不是涨家数占比：
      0.5 = 跌家数是涨家数的 2 倍，是恐慌日特征；
      用占比（up/(up+down)）会变成"59% 时间打 0.85"的常数折价器，不携带信息。
    跌家数为 0 时比值取 +inf（全涨 → 永不触发）。
    """
    up = df["up_cnt"].astype(float)
    down = df["down_cnt"].astype(float)
    ratio = pd.Series(np.where(down > 0, up / down.replace(0, 1), np.inf), index=df.index)
    ma5 = ratio.rolling(5, min_periods=5).mean()
    value = pd.Series(np.where(ma5 < p["breadth_ratio"], 0.85, 1.0), index=df.index)
    value[ma5.isna()] = np.nan
    alerts = (ma5 < p["breadth_ratio"]).fillna(False).astype(int)
    return value, alerts


def compute_limit(df: pd.DataFrame, p: dict) -> tuple[pd.Series, pd.Series]:
    """F_limit：涨停家数 < N → 0.90；炸板率 > R → 0.90；取 min。"""
    lu = df["limit_up"].astype(float)
    zb = df["zhaban"].astype(float)
    zb_rate = zb / (lu + zb).replace(0, np.nan)
    m1 = lu < p["limit_up_cnt"]
    m2 = zb_rate > p["zhaban_rate"]
    cand = pd.DataFrame({"m1": np.where(m1, 0.90, np.nan),
                         "m2": np.where(m2, 0.90, np.nan)}, index=df.index)
    value = cand.min(axis=1).fillna(1.0)
    value[lu.isna()] = np.nan
    alerts = (m1.fillna(False).astype(int) + m2.fillna(False).astype(int))
    return value, alerts


# ---------------------------------------------------------------- 主流程
def run(days: int = 300, dry: bool | None = None, end: str | None = None) -> pd.DataFrame:
    cfg = load_cfg()
    on = enabled_ids(cfg)
    dry = cfg.get("f_dry_run", True) if dry is None else bool(dry)
    end = end or datetime.date.today().isoformat()

    window = last_n_trading_days(days + WARMUP, end)
    if not window:
        raise RuntimeError("交易日历为空，无法确定窗口")
    start = window[0]

    market = build_market_frame(start, end)
    breadth = load_breadth()
    if len(breadth):
        breadth = breadth[breadth["date"].between(start, end)].copy()
    market = market.merge(breadth[["date", "up_cnt", "down_cnt", "flat_cnt",
                                   "limit_up", "zhaban", "total_stock"]],
                          on="date", how="left")

    df = market.copy()
    df["F_volume"], a_vol = compute_volume(df, params(cfg, "F_volume"))
    if "up_cnt" in df.columns and df["up_cnt"].notna().any():
        df["F_breadth"], a_br = compute_breadth(df, params(cfg, "F_breadth"))
        df["F_limit"], a_lm = compute_limit(df, params(cfg, "F_limit"))
    else:
        df["F_breadth"] = np.nan      # 广度底座没回溯出来 → NULL，不编造
        df["F_limit"] = np.nan
        a_br = pd.Series(0, index=df.index)
        a_lm = pd.Series(0, index=df.index)

    for col in FACTOR_COLS:
        if col not in df.columns:
            df[col] = np.nan            # 关闭/无源 → NULL（不写 0）

    enabled_cols = [c for c in FACTOR_COLS if c in on]
    df["f_raw"] = df[enabled_cols].min(axis=1, skipna=True)
    df["f_total"] = np.where(dry, 1.0, df["f_raw"])
    df["f_dry_run"] = dry
    df["alerts_count"] = (a_vol + a_br + a_lm).astype(int)
    df["alerts"] = [
        ",".join([n for n, flag in (("vol", a), ("breadth", b), ("limit", c)) if flag])
        for a, b, c in zip(a_vol, a_br, a_lm)
    ]

    out = df.tail(days).reset_index(drop=True)
    keep = (["date"] + FACTOR_COLS + ["f_total", "f_raw", "f_dry_run",
                                      "alerts_count", "alerts"])
    return out[keep]


def _default_days() -> int:
    """f_daily 输出行数：读 d/config.yaml 的 f_factors.daily_days（temporary: 300）。"""
    cfg_path = Path(__file__).resolve().parents[1] / "config.yaml"
    try:
        with open(cfg_path, encoding="utf-8") as f:
            return int(yaml.safe_load(f)["f_factors"]["daily_days"]["default"])
    except Exception:  # noqa: BLE001 —— 读不到就用 300，不阻断计算
        return 300


def _merge_with_old(old: pd.DataFrame, new: pd.DataFrame) -> pd.DataFrame:
    """并集合并：同一天以**新算的**为准（回补/修订都是这个语义），旧日期永不删除。"""
    return (pd.concat([old, new], ignore_index=True)
            .drop_duplicates("date", keep="last")
            .sort_values("date").reset_index(drop=True))


def _verify_written(path: Path, n_old: int, old: pd.DataFrame | None,
                    old_fvol: int) -> list[str]:
    """回读写出的文件，返回问题清单（空 = 通过）。校验三条，每条都能真红。

    内部编号 加的：内部编号 的「拒缩水」判据是死代码（并集不可能缩），真正的风险是**写坏了**。
    所以校验发生在「临时文件已生成、尚未替换」的时刻，失败就丢掉临时文件。
    """
    try:
        chk = pd.read_parquet(path)
    except Exception as exc:                                    # noqa: BLE001
        return [f"回读失败 {type(exc).__name__}: {exc}"]
    probs: list[str] = []
    if chk.empty:
        return ["写出 0 行"]
    if len(chk) < n_old:
        probs.append(f"行数 {len(chk)} < 旧 {n_old}")
    if old is not None and not old.empty and "date" in old.columns:
        if str(chk["date"].max()) < str(old["date"].max()):
            probs.append(f"末日 {chk['date'].max()} 倒退（旧 {old['date'].max()}）")
    if "F_volume" in chk.columns and int(chk["F_volume"].notna().sum()) < old_fvol:
        probs.append(f"F_volume 有效行 {int(chk['F_volume'].notna().sum())} < 旧 {old_fvol}")
    return probs


def _end_date_gap(df: pd.DataFrame, end: str) -> str:
    """`--end` 指定的是交易日却没算出该日行 → 返回问题描述（空串 = 没问题）。

    为什么要有这条（P08 同款缺陷，2026-11-30 与 2026-12-03 两次实测）
    --------------------------------------------------------------
    源数据源当日未发布时，`run()` 只会算到前一天，`main()` 照常写盘并 `return 0`。
    对外看 f 步「成功」，实际少了一整天的因子行，f_total / 择时继续用旧信号跑。
    旧护栏只防「行数变少 / 末日倒退 / F_volume 缩水」，一条都抓不到「只少一天」。
    所以把「被要求的日子缺行」从事后自检改成本步骤的硬失败（退出码 4）：
    没有「静默通过」这个选项，要么有那行，要么红。
    """
    if not end:
        return ""
    end = str(end)[:10]
    try:
        from .. import trade_cal
        # 不许裸 load()：日历停更时 cal_max 会停在旧日期，然后「end 晚于末日」这条分支
        # 把「日历没重建」伪装成「源数据未发布」，报错指向错的地方。先自证今天的日历。
        cal, _cal_note = trade_cal.ensure_fresh()
        cal_max = max(cal.days) if cal.days else None
    except Exception as exc:                                    # noqa: BLE001
        return (f"无法读交易日历判定 {end} 是否交易日"
                f"（{type(exc).__name__}: {exc}）→ 不许当作通过")

    # 2026-12-04 实测踩到的坑：第一版直接问 `cal.is_trade_day(end)`，而日历末日只到
    # 12-03 —— 「日历里没有」被当成「非交易日」静默放行，反例 exit=0，护栏形同虚设。
    # 「无法证明」和「不需要」必须分开：日历没覆盖到就判缺，不许拿缺失当否定。
    end_d = datetime.date.fromisoformat(end)
    if cal_max is None or end_d > cal_max:
        return (f"请求 end={end} 晚于交易日历末日 {cal_max}（日历未重建到该日）"
                f" → 无法证明当日已有因子行，判缺，不许静默通过")
    if not cal.is_trade_day(end_d):
        return ""                                               # 明确是非交易日，不要求该行

    have = {str(x)[:10] for x in df["date"]} if "date" in df.columns else set()
    if end in have:
        return ""
    prod_max = max(have) if have else "无"
    missed: list[str] = []
    try:
        start = prod_max if have else end
        missed = [str(d)[:10] for d in cal.range(start, end)
                  if cal.is_trade_day(d) and str(d)[:10] not in have]
    except Exception:                                           # noqa: BLE001
        missed = []
    detail = f"缺 {len(missed)} 个交易日：{missed[:5]}" if missed else "末日即缺"
    return (f"请求 end={end}（交易日），但产出末日 {prod_max}，{detail}"
            f" —— 源数据未发布？少一行就是假成功")


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="计算 F 因子 → f_daily.parquet")
    ap.add_argument("--days", type=int, default=0,
                    help="输出多少个交易日（0 = 读 d/config.yaml 的 f_factors.daily_days）")
    ap.add_argument("--dry", default="", help="true/false（默认读 registry.f_dry_run）")
    ap.add_argument("--end", default="", help="结束日 YYYY-MM-DD")
    ap.add_argument("--allow-partial", action="store_true",
                    help="允许写入「主因子窗口不足、值为 NULL」的行（默认拒绝）")
    args = ap.parse_args(argv)

    dry = None if not args.dry else args.dry.lower() in ("1", "true", "yes")
    days = args.days or _default_days()
    df = run(days, dry=dry, end=args.end or None)

    # ---- 写盘三条硬规矩（内部编号 事故后加的）--------------------------------
    # 2026-12-01 17:06 实测事故：baostock 挂了之后，指数只能从本地 8 天日包拼，
    # F_volume 需要 250 日窗口 → 全部 NULL；而旧 `df.to_parquet(OUT)` 直接**覆盖**，
    # 把 300 行历史（2025-08-19~2026-11-30）压成 24 行、且行行因子为空。
    # 于是加三条：① 默认拒绝写主因子全空的行；② 与旧文件**并集合并**，绝不删历史日期；
    #            ③ 合并后行数少于旧文件就中止（除非显式 --allow-partial 且说明原因）。
    skipped: list[str] = []
    if not args.allow_partial:
        lack = df["F_volume"].isna()
        if lack.any():
            skipped = [str(d)[:10] for d in df.loc[lack, "date"]]
            df = df.loc[~lack].reset_index(drop=True)
            print(f"[guard] 跳过 {len(skipped)} 行：F_volume 窗口不足（250 日），"
                  f"值会全是 NULL —— {skipped[:6]}{'…' if len(skipped) > 6 else ''}")
        if df.empty:
            print("[guard] 没有一行满足窗口要求，不写盘（保留原文件不动）")
            return 3

    # ---- 静默少行 → 硬失败（退出码 4）-----------------------------------
    # 位置很关键：放在「写盘前」。缺行时不是「写一半再报错」，而是**根本不写、
    # 直接非零退出**，这样调度侧一定看到红，不会被「文件更新了」骗成成功。
    gap = _end_date_gap(df, args.end)
    if gap:
        print(f"[guard] {gap}")
        print("[guard] 不写盘、不返回 0：f 步不许在被要求的日子上静默少行")
        return 4

    old = None
    if OUT.exists():
        try:
            old = pd.read_parquet(OUT)
        except Exception as exc:                                # noqa: BLE001
            print(f"[guard] 旧文件读不了（{exc}），按新建处理")
    n_old = 0 if old is None else len(old)
    old_dates: set[str] = set() if old is None else {str(x)[:10] for x in old["date"]}
    old_fvol = 0 if old is None else int(old["F_volume"].notna().sum())
    if old is not None and not old.empty:
        merged = _merge_with_old(old, df)
        # 内部编号 实测：原来那条「len(merged) < n_old 就中止」是**死代码**——concat 取并集，
        # 行数只会增加，永远不可能少于 n_old（`scripts/selftest_market_frame.py` T3 第一次
        # 跑出来 exit=0 就是这个原因）。写不出反例的护栏等于没有，所以换成能真红的两条：
        #   ① 旧日期一个都不许丢（并集下本该恒成立，成立才敢继续）；
        #   ② 写盘改成「临时文件 → 回读校验 → 原子替换」，校验失败旧文件原封不动。
        lost = old_dates - {str(x)[:10] for x in merged["date"]}
        if lost:
            print(f"[guard] 合并后丢了 {len(lost)} 个旧日期 → 中止：{sorted(lost)[:5]}")
            return 3
        added = len(merged) - n_old
        df = merged
        print(f"[merge] 旧 {n_old} 行 + 新增 {added} 行 = {len(df)} 行")

    OUT.parent.mkdir(parents=True, exist_ok=True)
    tmp = OUT.with_name(OUT.name + ".tmp")
    df.to_parquet(tmp, index=False)
    probs = _verify_written(tmp, n_old, old, old_fvol)
    if probs:
        tmp.unlink(missing_ok=True)                     # 旧文件一个字节都没动
        print(f"[guard] 写后校验失败，已丢弃临时文件、保留旧文件：{'; '.join(probs)}")
        return 3
    os.replace(tmp, OUT)                                # 同盘 rename，原子

    print(f"输出 {len(df)} 行 → {OUT}")
    print(f"日期范围 {df['date'].iloc[0]} ~ {df['date'].iloc[-1]}")
    print(f"dry={df['f_dry_run'].iloc[0]} | f_total 唯一值 {sorted(df['f_total'].dropna().unique())}")
    print(f"f_raw 分布: min={df['f_raw'].min()} max={df['f_raw'].max()} "
          f"非 1.0 行数={int((df['f_raw'] < 1.0).sum())}")
    for c in FACTOR_COLS:
        n_null = int(df[c].isna().sum())
        n_val = int(df[c].notna().sum())
        if n_val or c in DEFAULT_ENABLED:
            print(f"  {c:12s} 有值 {n_val:4d} / NULL {n_null:4d}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
