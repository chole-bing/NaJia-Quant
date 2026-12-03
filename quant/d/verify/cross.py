# -*- coding: utf-8 -*-
"""双源交叉校验（2026-11-18 实装 · 决策 1·A）

背景
----
`d/sources/registry.yaml` 从设计阶段就写好了 cross_check 容差（tol_rel / tol_abs /
method / index_policy / suspect_action），但**全项目没有任何代码读取它**：
`tol_rel`、`tol_abs` 在 .py 里出现 0 次，`d/gate` 的 `alerts.suspect` 一直是硬编码
`[]`。所以「两源超差就不入库」这道闸门**实际不存在**，单源错误会直接进库。

适用范围（用户 2026-11-18 裁定 A：只对必选源的 close / amount 实装）
--------------------------------------------------------------
必选 7 源里只有 tdx / tencent / baostock 出 OHLCV，其中
  - tdx      = 当日补行的**主源**（`_ensure_day` 唯一数据来源）
  - tencent  = **第二源**（qt 批量快照给价+额；日K只给 OHLCV，无成交额）
  - baostock = 单会话 10-15 次查询即卡死（registry `batch_only`），
               全池逐只对拍不可行，故**不作为对拍源**（要开只能小样本，默认关）
且**只在「当日补行」触发**：历史 archive 已冻结 sha256，重比对既无意义也不可改，
真正会把脏价带进整条链的入口只有 `_ensure_day()`。

两条取数路由（按快照时效自动选择，不是降级成假的）
------------------------------------------------
route = qt_snapshot
    腾讯 qt 批量快照，60 只/请求（全池约 8 次），close 与 amount 都能对。
    前置条件：快照日期 == as_of **且** 快照时间 >= 15:00（收盘后）。
route = kline_close_only
    快照过期（隔日补算 / 盘中 / 源不可用）时退到腾讯日K，**只对 close**；
    amount 明确记 `skipped`，并在 note 里写清原因——不假 PASS。

容差（按字段分开，这是关键）
--------------------------
  close : max(tol_rel * |ref|, tol_abs_price)   tol_abs_price = 0.001 元（1 tick）
  amount: max(tol_rel * |ref|, tol_abs)         tol_abs      = 5000 元

**不能对 close 直接套 tol_abs=5000**：5000 元的绝对容差会让价格检查永远通过
（4 元的 ETF 差 1 元也「合格」），等于白装。价格必须用 tick 级绝对容差。

处置
----
两边不一致时**整行丢弃**（不是取平均）：两个源不一致时无法判断谁对，
取平均等于自己造第三个错数。被丢的 code 写入 `alerts.suspect`，可追溯。
"""
from __future__ import annotations

import datetime
import random
from typing import Any

import pandas as pd

from ..sources import base

SID = "tencent"
QT_BATCH = 60                 # 腾讯 qt 单次最多约 60 只
QT_URL = "https://qt.gtimg.cn/q="
KL_URL = ("https://web.ifzq.gtimg.cn/appstock/app/fqkline/get"
          "?param={sym},day,{start},{end},640,")
CLOSE_AFTER = 150000          # HHMMSS，收盘后快照才可信

DEFAULTS: dict[str, Any] = {
    "enabled": True,
    "tol_rel": 0.0001,
    "tol_abs": 5000.0,
    "tol_abs_price": 0.001,
    "sample_n": 20,            # kline 路由下的抽样只数（快照路由全量覆盖，不用它）
    "seed": 20261118,
}


# --------------------------------------------------------------- 配置 ----
def load_cfg() -> dict[str, Any]:
    """读 registry.yaml 的 cross_check 段，缺项用 DEFAULTS 补。"""
    cfg = dict(DEFAULTS)
    try:
        _, reg = base.load_registry()
        cc = (reg or {}).get("cross_check") or {}
        for k, v in cc.items():
            if k in DEFAULTS or k in ("applies_to", "index_policy", "suspect_action",
                                      "sources", "fields"):
                cfg[k] = v
        # 字段级容差（可选覆盖）
        fields = cc.get("fields") or {}
        for f, spec in fields.items():
            if isinstance(spec, dict):
                for kk in ("tol_rel", "tol_abs", "tol_abs_price"):
                    if kk in spec:
                        cfg[f"{f}.{kk}"] = float(spec[kk])
    except Exception:  # noqa: BLE001 —— registry 读不到就用默认值，不能因此阻断主流程
        pass
    return cfg


def _tol(cfg: dict, field: str, ref: float) -> float:
    """容差 = max(相对容差 × |基准|, 绝对下限)。method 与 registry 一致。"""
    tol_rel = float(cfg.get(f"{field}.tol_rel", cfg["tol_rel"]))
    if field == "close":
        tol_abs = float(cfg.get("close.tol_abs_price", cfg["tol_abs_price"]))
    else:
        tol_abs = float(cfg.get(f"{field}.tol_abs", cfg["tol_abs"]))
    return max(abs(tol_rel * float(ref)), tol_abs)


# --------------------------------------------------------------- 工具 ----
def symbol_of(code: str) -> str:
    """6 位代码 → 带市场前缀的 symbol（ETF：5/6 开头沪、1 开头深、4/8 北）。"""
    code = str(code).strip()
    if len(code) == 8 and code[:2] in ("sh", "sz", "bj"):
        return code
    if code.startswith(("5", "6", "9")):
        return "sh" + code
    if code.startswith(("4", "8")):
        return "bj" + code
    return "sz" + code


def _f(x) -> float | None:
    try:
        return float(x)
    except (TypeError, ValueError):
        return None


def _snapshot_stamp(parts: list[str]) -> tuple[str, int]:
    """腾讯 qt 第 31 位 = `yyyyMMddHHmmss` → (日期, HHMMSS)。取不到返回 ("", 0)。"""
    raw = str(parts[30]) if len(parts) > 30 else ""
    if len(raw) < 14 or not raw[:14].isdigit():
        return "", 0
    return f"{raw[0:4]}-{raw[4:6]}-{raw[6:8]}", int(raw[8:14])


def _qt_batch(symbols: list[str]) -> dict[str, dict]:
    """批量取腾讯 qt 快照 → {symbol: 归一记录 + 快照日期/时间}。"""
    from ..sources.s_tencent import _norm_qt, _parse_qt

    out: dict[str, dict] = {}
    for i in range(0, len(symbols), QT_BATCH):
        chunk = symbols[i:i + QT_BATCH]
        rq = base.http_get(SID, QT_URL + ",".join(chunk),
                           referer="https://gu.qq.com/", parse="text", encoding="gbk")
        for sym, parts in _parse_qt(rq.payload):
            rec = _norm_qt(sym, parts)
            rec["snap_date"], rec["snap_hhmmss"] = _snapshot_stamp(parts)
            out[sym] = rec
    return out


def _kline_close(sym: str, day: str) -> float | None:
    """腾讯日K取单日收盘价（无成交额字段，这是硬约束）。"""
    rq = base.http_get(SID, KL_URL.format(sym=sym, start=day, end=day),
                       referer="https://gu.qq.com/", parse="json")
    try:
        rows = rq.payload["data"][sym]["day"]
    except Exception:  # noqa: BLE001 —— 停牌/新上市可能没有该日行
        return None
    for r in rows:
        if str(r[0]) == day:
            return _f(r[2])
    return None


def _sample(codes: list[str], n: int, seed: int) -> list[str]:
    if len(codes) <= n:
        return list(codes)
    rng = random.Random(seed)
    return sorted(rng.sample(sorted(codes), n))


# --------------------------------------------------------------- 主入口 ----
def verify_day(as_of: str, rows: pd.DataFrame, cfg: dict | None = None) -> dict:
    """对「当日补行」的一批标做双源交叉校验。

    参数
    ----
    as_of : 'YYYY-MM-DD'，补行对应的交易日
    rows  : 至少含 code / close / amount 列（tdx 盘后包补行结果）
    cfg   : 可注入配置（默认读 registry.cross_check）

    返回
    ----
    dict(
      status        : 'ok' | 'partial' | 'skipped' | 'disabled'
      route         : 'qt_snapshot' | 'kline_close_only' | None
      checked       : 实际参与比对的标的数
      fields        : 实际对上的字段列表
      suspects      : 逐条超差明细
      suspect_codes : 需整行丢弃的代码
      note          : 人话说明（含跳过的理由）
    )
    """
    cfg = cfg or load_cfg()
    base_out = {"status": "skipped", "route": None, "checked": 0, "fields": [],
                "suspects": [], "suspect_codes": [], "note": ""}

    if not bool(cfg.get("enabled", True)):
        return {**base_out, "status": "disabled",
                "note": "registry.cross_check.enabled=false，闸门未启用"}

    if rows is None or not len(rows):
        return {**base_out, "note": "补行结果为空，无标可对"}

    df = rows.copy()
    # 代码格式两套并存：archive/etf_daily 用 'sh510300'，tdx 盘后包也是 'sh510300'，
    # 但也有只给 6 位的调用方。统一剥前缀 + 只认 6 位数字，其余（指数伪码 sh999999
    # 之类）不进对拍。
    df["code"] = df["code"].astype(str).str.strip().str.lower()
    df["_code6"] = df["code"].str.replace(r"^(sh|sz|bj)", "", regex=True)
    df = df[df["_code6"].str.fullmatch(r"\d{6}", na=False)].copy()
    if not len(df):
        return {**base_out, "note": "无可识别的 6 位代码"}
    df["_sym"] = df["_code6"].map(symbol_of)
    if "close" not in df.columns or "amount" not in df.columns:
        return {**base_out, "note": "补行结果缺 close/amount 列，无法对拍"}

    suspects: list[dict] = []
    fields: list[str] = []
    route = None
    note = ""

    # ---- 路由 1：qt 批量快照（价+额都能对，全池覆盖）
    # 先用**一只**探快照时效：隔日补算时快照必然过期，全量批取等于白花 7 次请求。
    probe = df["_sym"].iloc[0]
    snap: dict[str, dict] = {}
    try:
        one = _qt_batch([probe])
        rec0 = one.get(probe) or {}
        if rec0.get("snap_date") == as_of and int(rec0.get("snap_hhmmss") or 0) >= CLOSE_AFTER:
            snap = _qt_batch(df["_sym"].tolist())
        else:
            note = (f"qt 快照为 {rec0.get('snap_date') or '未知'} "
                    f"{rec0.get('snap_hhmmss') or '?'}，非 {as_of} 收盘后 → 退日K只对 close；")
    except Exception as e:  # noqa: BLE001 —— 源不可用要如实降级，不能假装对过
        snap = {}
        note = f"qt 快照失败（{type(e).__name__}），"
    if snap:
        route = "qt_snapshot"
        fields = ["close", "amount"]
        checked = 0
        # 不用 itertuples：列名带下划线开头会被 pandas 改名成位置名，取不到 r._sym
        for code6, sym, prim_c, prim_a in zip(
                df["_code6"], df["_sym"],
                pd.to_numeric(df["close"], errors="coerce"),
                pd.to_numeric(df["amount"], errors="coerce")):
            rec = snap.get(sym)
            if not rec or rec.get("price") is None:
                continue
            checked += 1
            for field, prim, sec in (
                ("close", prim_c, _f(rec.get("price"))),
                ("amount", prim_a, _f(rec.get("amount_yuan"))),
            ):
                if prim is None or sec is None or prim <= 0:
                    continue
                tol = _tol(cfg, field, prim)
                if abs(prim - sec) > tol:
                    suspects.append({
                        "code": code6, "field": field, "primary": prim,
                        "secondary": sec, "abs_diff": abs(prim - sec),
                        "tol": round(tol, 6),
                        "source_primary": "tdx", "source_secondary": "tencent",
                    })
        note = (note or "") + f"qt 快照 {as_of} 收盘后取数，close+amount 全池对拍"

    # ---- 路由 2：日K 抽样，只对 close；amount 明确跳过
    if route is None:
        route = "kline_close_only"
        fields = ["close"]
        all_codes = df["_code6"].tolist()
        codes = _sample(all_codes, int(cfg.get("sample_n", 20)),
                        int(cfg.get("seed", 20261118)))
        pick = df[df["_code6"].isin(codes)]
        checked = 0
        for code6, sym, prim in zip(pick["_code6"], pick["_sym"],
                                    pd.to_numeric(pick["close"], errors="coerce")):
            sec = _kline_close(sym, as_of)
            if sec is None or prim is None or prim <= 0:
                continue
            checked += 1
            tol = _tol(cfg, "close", prim)
            if abs(prim - sec) > tol:
                suspects.append({
                    "code": code6, "field": "close", "primary": float(prim),
                    "secondary": sec, "abs_diff": abs(float(prim) - sec),
                    "tol": round(tol, 6),
                    "source_primary": "tdx", "source_secondary": "tencent",
                })
        note = (note or "") + (
            f"日K抽样 {checked}/{len(all_codes)} 只对 close；"
            "amount **未对拍**（腾讯日K不给成交额，快照已过期）")

    if checked == 0:
        return {**base_out, "route": route, "fields": fields,
                "status": "skipped",
                "note": (note or "") + "｜实际比对 0 只，视为未校验（不记为通过）"}

    return {
        "status": "ok" if not suspects else "partial",
        "route": route,
        "checked": int(checked),
        "fields": fields,
        "suspects": suspects,
        "suspect_codes": sorted({s["code"] for s in suspects}),
        "note": note,
        "as_of": as_of,
        "generated_at": datetime.datetime.now().isoformat(timespec="seconds"),
        "tol_policy": {
            "close": f"max({cfg['tol_rel']}×|ref|, {cfg['tol_abs_price']} 元=1tick)",
            "amount": f"max({cfg['tol_rel']}×|ref|, {cfg['tol_abs']} 元)",
        },
    }
