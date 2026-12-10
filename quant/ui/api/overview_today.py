# -*- coding: utf-8 -*-
"""总览屏「今日」端口契约壳（15 号任务书 P0-2 的预留件，2026-11-17）

这个模块存在的唯一目的：**让页面先能跑起来、接口先定型**，
好让美术/前端在真数据接进来之前就能调布局、调空态、调失败态 ——
真数据到位后只改本文件，`overview.html` 一行都不用动。

它做的三件事
------------
1. 把 `today` 对象的结构**冻结**（字段名 / 类型 / 状态枚举，见 15 号 §5 契约）
2. `pending` 态：如实说「这块为什么还没有数据」，不填 0、不放示例值
3. `demo` 态（`?demo=1`）：给出 2026-11-17 本机实测过的真值，供调视觉；
   页面必须显式标注「演示数据」——demo 只在显式参数下生效，绝不默认开

它不做的事（边界，勿越）
------------------------
- 不改 `/api/overview` 的九个既有字段（硬约束 H1：只加不删）
- 不参与 E_score / 事件 / 资金任何计算链路（硬约束 H3）
- 不把 `source` 伪造成 "real"：`source` 只许 `real` / `empty` / `stub` 三值，
  **当日无产物时一律 `empty`**（2026-11-25 修正：原先本文件不读产物，九字段由
  `ui/api/adapt_overview.py` 读 `d/out` 与 `e/e.db`；此处只负责「今天到底有没有产物」的判定）

三种状态
--------
| status | 含义 | 触发 |
|---|---|---|
| `pending` | 端口已预留，真数据未接 | 默认 |
| `demo`    | 演示数据（实测值） | `?demo=1` |
| `ok`      | 真数据（正式实现后才会出现） | 由 P0-2 正式实现写入 |

注意：`pending` 与 `demo` 都不是 `ok`。页面在两者上都必须显示来源标记，
否则用户会把 −250.40 当成今天的真实盈亏（这是本模块最想避免的误读）。
"""
from __future__ import annotations

from typing import Any, Dict, List, Optional

SHELL_VERSION = "today-shell/0.3.0"   # 五块全接真数据；唯一版本源，勿再硬编码

# 基准账本日：demo 数值全部取自这一天的实测结果（15 号 §1 证据栏）
AS_OF_BASELINE = "2026-11-16"

DEMO_FLAGS = {"1", "true", "yes", "on"}

# F 因子 16 个里，库内有效值 0 条的 13 个（f_daily.parquet 逐列非空计数实测）
F_DEGRADED: List[str] = [
    "F_oil", "F_fx", "F_rate", "F_credit", "F_vix", "F_commodity", "F_north",
    "F_margin", "F_news", "F_liquid", "F_share", "F_valuation", "F_basis",
]

# pending 态的人话原因。写具体，不写「暂无数据」——
# 「暂无」会让用户以为等一会儿就有，而事实是这块管道还没建。
REASON: Dict[str, str] = {
    "pnl": "端口已预留，真数据未接。账本 e/e.db 有 220 笔成交、可复算；"
           "正式实现（15 号 P0-2）接上后此处显示真实盈亏",
    "strategy": "端口已预留，真数据未接。e/out/health_report{,_live}.json 判级齐全；"
                "正式实现接上后此处显示 6/2 个策略的健康分布",
    "market": "端口已预留，真数据未接。d/out/breadth_daily.parquet 与 f_daily.parquet "
              "覆盖到 2026-11-16；正式实现接上后此处显示涨跌家数与 3/16 有效因子",
    "events": "事件层当前只吃人工填报 d/events/manual.csv，表内 0 条；"
              "财联社/华尔街见闻等抓取源可达，但入库管道尚未建立",
    "flow": "北向资金（262 点/日）与龙虎榜源可达，但未落盘；"
            "F_north 与 F_margin 因子库内有效值 0 条",
}


# --------------------------------------------------------------------------
# 两种态
# --------------------------------------------------------------------------
def _empty_pnl() -> Dict[str, Any]:
    return {
        "amount": None, "pct": None, "equity": None, "init_capital": None,
        "cum_amount": None, "cum_pct": None, "fee": None,
        "valuation": "mark_to_last", "as_of": None,
        "trading_days": None, "stale_days": None,
    }


def _empty_strategy() -> Dict[str, Any]:
    return {"total": None, "by_verdict": {}, "exposure": None, "mdd": None, "as_of": None}


def build_pending() -> Dict[str, Any]:
    """默认态：结构齐全、数值为空、原因写清。前端可直接渲染骨架。"""
    return {
        "source": "shell",
        "status": "pending",
        "is_demo": False,
        "shell_version": SHELL_VERSION,
        "as_of": None,
        "is_today": None,
        "pnl": {
            "status": "pending", "reason": REASON["pnl"],
            "sim": _empty_pnl(), "live": _empty_pnl(),
            "note": "按最后成交价估值（mark_to_last），非收盘价；无成交日不建净值点",
        },
        "strategy": {
            "status": "pending", "reason": REASON["strategy"],
            "sim": _empty_strategy(), "live": _empty_strategy(),
            "attention": [],
        },
        "market": {
            "status": "pending", "reason": REASON["market"],
            "as_of": None,
            "breadth": {"up": None, "down": None, "flat": None, "total": None,
                        "up_ratio": None, "limit_up": None, "zhaban": None,
                        "zhaban_ratio": None},
            "f_factors": {"covered": None, "universe": 16, "items": []},
            "f_total": None, "f_raw": None, "f_dry_run": None,
            "degraded": list(F_DEGRADED),
        },
        "events": {"status": "pending", "reason": REASON["events"],
                   "items": [], "not_for_escore": True},
        "flow": {"status": "pending", "reason": REASON["flow"],
                 "items": [], "not_for_escore": False},
    }


def build_demo() -> Dict[str, Any]:
    """演示态：数值 = 2026-11-17 本机实测值。仅供调视觉，不是今日真实数据。"""
    return {
        "source": "demo",
        "status": "demo",
        "is_demo": True,
        "shell_version": SHELL_VERSION,
        "as_of": AS_OF_BASELINE,
        "is_today": False,
        "pnl": {
            "status": "demo",
            "reason": "演示数据：取自 2026-11-16 账本复算，非今日真实盈亏",
            "sim": {"amount": -250.40, "pct": -0.002458, "equity": 101637.20,
                    "init_capital": 100000.0, "cum_amount": 1637.20, "cum_pct": 0.016372,
                    "fee": 1000.0, "valuation": "mark_to_last", "as_of": AS_OF_BASELINE,
                    "trading_days": 66, "stale_days": 1},
            "live": {"amount": -110.40, "pct": -0.001105, "equity": 99837.20,
                     "init_capital": 100000.0, "cum_amount": -162.80, "cum_pct": -0.001628,
                     "fee": 70.0, "valuation": "mark_to_last", "as_of": AS_OF_BASELINE,
                     "trading_days": 4, "stale_days": 1},
            "note": "按最后成交价估值（mark_to_last），非收盘价；无成交日不建净值点",
        },
        "strategy": {
            "status": "demo",
            "reason": "演示数据：取自 e/out/health_report{,_live}.json",
            "sim": {"total": 6,
                    "by_verdict": {"healthy": 1, "watch": 1, "degraded": 1,
                                   "broken": 1, "warmup": 2},
                    "exposure": 0.0225, "mdd": -0.004492, "as_of": AS_OF_BASELINE},
            "live": {"total": 2, "by_verdict": {"warmup": 2},
                     "exposure": 0.0229, "mdd": -0.001596, "as_of": AS_OF_BASELINE},
            "attention": [
                {"strategy_id": "P20260803-A-0004", "account": "sim",
                 "verdict": "broken", "reasons": ["连亏7笔 ≥7"]},
                {"strategy_id": "P20260803-C-0003", "account": "sim",
                 "verdict": "degraded", "reasons": ["连亏4笔"]},
                {"strategy_id": "P20260803-B-0002", "account": "sim",
                 "verdict": "watch", "reasons": ["连亏2笔"]},
            ],
        },
        "market": {
            "status": "demo",
            "reason": "演示数据：取自 d/out/breadth_daily.parquet 与 f_daily.parquet 末行",
            "as_of": AS_OF_BASELINE,
            "breadth": {"up": 1136, "down": 4346, "flat": 123, "total": 5605,
                        "up_ratio": 0.2027, "limit_up": 34, "zhaban": 30,
                        "zhaban_ratio": 0.4688},
            "f_factors": {"covered": 3, "universe": 16, "items": [
                {"key": "F_volume", "value": 0.9},
                {"key": "F_breadth", "value": 1.0},
                {"key": "F_limit", "value": 0.9},
            ]},
            "f_total": 1.0, "f_raw": 0.9, "f_dry_run": True,
            "degraded": list(F_DEGRADED),
        },
        "events": {"status": "pending", "reason": REASON["events"],
                   "items": [], "not_for_escore": True},
        "flow": {"status": "pending", "reason": REASON["flow"],
                 "items": [], "not_for_escore": False},
    }


# --------------------------------------------------------------------------
# 真数据态：读 T3 产物（15 号 P0-2 正式实现，2026-11-18）
# 口径见 24 号任务书：只读、不写、不填 0、不放示例值。
# --------------------------------------------------------------------------
import pandas as pd
from datetime import datetime as _dt
from pathlib import Path as _Path

D_OUT = _Path(__file__).resolve().parents[2] / "d" / "out"


def _today_str() -> str:
    """本机今日，格式 YYYYMMDD。"""
    return _dt.now().strftime("%Y%m%d")


def _latest(pattern: str) -> Optional[_Path]:
    hits = sorted(D_OUT.glob(pattern))
    return hits[-1] if hits else None


def _cut(text: str, n: int = 60) -> str:
    s = " ".join(str(text or "").split())
    return (s[:n] + "…") if len(s) > n else s


def _fmt_amount(v: float) -> str:
    """金额人话化：≥1e8 → 亿，≥1e4 → 万，否则原值。避免上屏科学计数法。"""
    a = abs(v)
    if a >= 1e8:
        return f"{v / 1e8:.2f}亿"
    if a >= 1e4:
        return f"{v / 1e4:.2f}万"
    return f"{v:g}"


def _resolve_escore(as_of_iso: str, n_candidates: int) -> Dict[str, Any]:
    """事件层打分（唯一口径：d/events/resolve.py，禁止在本文件自算 E_score）。

    manual.csv 是唯一定分输入——ingest 抓取的事件按设计「不猜归簇」，带
    not_for_escore=True，只有人工归簇进 manual.csv 后才进入 E_score。
    引擎不可用时返回 error 文案，绝不静默丢成空态。
    """
    out: Dict[str, Any] = {
        "escore": None, "levels": [],
        "funnel": {"candidates": n_candidates, "clustered": 0, "themes": 0},
        "error": None,
    }
    try:
        from d.events.resolve import LEVELS, load_events, resolve
    except Exception as e:                                  # noqa: BLE001
        out["error"] = f"打分引擎不可用（{type(e).__name__}: {e}）"
        return out
    try:
        mdf = load_events()
        res = resolve(mdf, as_of_iso)
    except Exception as e:                                  # noqa: BLE001
        out["error"] = f"事件层计算失败（{type(e).__name__}: {e}）"
        return out

    levels: List[Dict[str, Any]] = []
    n_themes = 0
    for lv in LEVELS:
        info = (res.get("levels") or {}).get(lv)
        if not info:
            continue
        themes = info.get("themes") or []
        n_themes += len(themes)
        levels.append({
            "level": lv,
            "sum_w": info.get("sum_w"),
            "w_lx": info.get("w_lx"),
            "value": info.get("level_value"),
            "value_disp": f"{float(info.get('level_value') or 0):.4f}",
            "themes": [{
                "theme_id": t.get("theme_id"),
                "raw": t.get("raw"),
                "cap": t.get("cap"),
                "effective": t.get("effective"),
                "effective_disp": f"{float(t.get('effective') or 0):.4f}",
                "days": t.get("days"),
                "recur_times": t.get("recur_times"),
                "last_date": t.get("last_date"),
            } for t in themes],
        })

    ev = float(res.get("e_score") or 1.0)
    out["escore"] = {
        "value": ev,
        "disp": f"{ev:.4f}",
        "as_of": res.get("as_of"),
        "note": res.get("note") or "",
        "effective": bool(n_themes),
    }
    out["levels"] = levels
    out["funnel"] = {
        "candidates": n_candidates,
        "clustered": int(len(mdf)),
        "themes": n_themes,
    }
    return out


def _fill_events(base: Dict[str, Any], today: str) -> None:
    """事件：候选流（parquet）+ 事件层打分（manual.csv → resolve）。

    上屏的不是「最新发生了什么」，而是「量化系统怎么处理这些事件」：
    候选数 → 已归簇数 → E_score 与该值的来源层明细。
    """
    p = D_OUT / f"events_{today}.parquet"
    used = today
    if not p.exists():
        p = _latest("events_*.parquet")
        if p is None:
            return                                  # 无产物：保持 pending
        used = p.stem.replace("events_", "")
    df = pd.read_parquet(p)
    if df.empty:
        return
    if "published_at" in df.columns:
        df = df.sort_values("published_at", ascending=False)
    items: List[Dict[str, Any]] = []
    for _, row in df.head(20).iterrows():
        title = row.get("title")
        brief = row.get("brief")
        text = title if isinstance(title, str) and title.strip() else brief
        if not isinstance(text, str) or not text.strip():
            continue
        at = ""
        pat = row.get("published_at")
        if isinstance(pat, str) and len(pat) >= 16:
            at = pat[11:16]
        items.append({"title": _cut(text), "at": at,
                      "source": row.get("source") or ""})
    if not items:
        return
    tag = "" if used == today else f"（今日无新文件，用 {used} 的产物）"
    # as_of 取「今天」而非产物日：衰减按自然日算，用产物日会把天数差算成 0、高估强度
    as_of_iso = f"{today[:4]}-{today[4:6]}-{today[6:8]}"
    ev = _resolve_escore(as_of_iso, len(items))
    fn = ev["funnel"]
    if fn["themes"]:
        mode = "scored"
        reason = (f"候选 {fn['candidates']} 条 → 已归簇 {fn['clustered']} 条 / "
                  f"{fn['themes']} 个主题参与 E_score{tag}")
    else:
        mode = "candidate_only"
        reason = (f"候选 {fn['candidates']} 条，人工归簇 0 条 → 无主题参与 E_score"
                  f"（抓取层按设计不猜归簇）{tag}")
    if ev["error"]:
        reason = f"{reason}；{ev['error']}"
    base["events"] = {
        "status": "ok",
        "reason": reason,
        "items": items,
        "not_for_escore": fn["themes"] == 0,
        "mode": mode,
        "escore": ev["escore"],
        "levels": ev["levels"],
        "funnel": fn,
    }


def _fill_flow(base: Dict[str, Any], today: str) -> None:
    """资金：按 kind 聚合，绝不逐分钟上屏；空值不上屏、不写 0。"""
    p = D_OUT / f"flow_{today}.parquet"
    used = today
    if not p.exists():
        p = _latest("flow_*.parquet")
        if p is None:
            return
        used = p.stem.replace("flow_", "")
    df = pd.read_parquet(p)
    if df.empty:
        return
    # 源未提供日期时 trade_date 为 NaN/字符串 'nan'，先统一归一，避免污染
    if "trade_date" in df.columns:
        df = df.copy()
        df["trade_date"] = df["trade_date"].replace({"nan": None, "None": "", "": None})
    items: List[Dict[str, str]] = []

    nb = df[df["kind"] == "northbound_minute"]
    for series in ("hgt", "sgt"):
        sub = nb[nb["series"] == series]
        if sub.empty:
            continue
        row = sub.sort_values("as_of").iloc[-1]
        v = row.get("value")
        if pd.isna(v):
            continue
        items.append({"title": f"{row.get('label') or series} 最新 {v:g}"
                               f"（{row.get('as_of') or ''}，{row.get('unit') or ''}）"})

    dtb = df[df["kind"] == "dragon_tiger"].copy()
    if not dtb.empty:
        dtb = dtb[dtb["value"].notna()].copy()
        dtb["_abs"] = dtb["value"].abs()
        for _, row in dtb.sort_values("_abs", ascending=False).head(3).iterrows():
            items.append({"title": f"龙虎榜 {row.get('label') or ''} "
                                   f"{_fmt_amount(float(row.get('value')))}"})

    for _, row in df[df["kind"] == "market_turnover"].iterrows():
        v = row.get("value")
        if pd.isna(v):
            continue
        items.append({"title": f"{row.get('label') or ''} {_fmt_amount(float(v))} "
                               f"{row.get('unit') or ''}".strip()})

    if not items:
        return                                  # 聚合为空：整块回退 pending
    tag = "" if used == today else f"（今日无新文件，用 {used} 的产物）"
    base["flow"] = {
        "status": "ok",
        "reason": f"北向分钟序列按 series 取最新时点、龙虎榜取前 3、成交额全量；"
                  f"共 {len(items)} 条聚合{tag}",
        "items": items,
        "not_for_escore": False,
        "date_source": "源未提供日期",
    }


# --------------------------------------------------------------------------
# 余下三块：pnl / strategy / market（25 号任务书，2026-11-18）
# 硬约束：pnl 必须复用 e.metrics.perf.metrics()，不另算一套口径。
# --------------------------------------------------------------------------
import json
import sqlite3
import sys as _sys
from collections import Counter as _Counter

# server.py 启动时 sys.path 只保证 ui/ 可导入；e/ 与 d/ 在项目根下，需显式补根目录。
_ROOT = _Path(__file__).resolve().parents[2]
if str(_ROOT) not in _sys.path:
    _sys.path.insert(0, str(_ROOT))

E_DIR = _ROOT / "e"
E_DB = E_DIR / "e.db"


def _load_trades(account: str) -> List[Dict[str, Any]]:
    """账本里的**真成交**（`status='filled'`），不再把废单当成交。

    为什么改（内部编号 实测）
    -------------------
    旧实现 `select * from trades where account=?` 把 `status='suppressed'` 的
    151 笔「该拦没拦」的单也算进权益曲线，于是看板「今日盈亏（sim）」显示
    **+163.08 元 / +0.16%**（曲线 11-17→11-19，还跳过了 11-18）；
    而只算真成交（69 笔 filled）时，最后两个权益点是
    11-12 107,728.80 → 11-16 107,700.80，差 **−28.00 元**，且最后成交日就是 11-16。
    同一个账户、同一张看板，对外报的是「+163 元、策略日 11-30」，真账是「−28 元、11-16」。

    P01 探针早就规定「只回放 filled」——这里是同一个判据的看板侧漏网。

    `status` 列不存在时**抛异常**（由 _fill_pnl 转成 pending + 原因），
    绝不默认「全算成交」：老库分不清真单废单，任何猜测都是编数字。
    """
    con = sqlite3.connect(str(E_DB))
    con.row_factory = sqlite3.Row
    try:
        cols = {r[1] for r in con.execute("PRAGMA table_info(trades)")}
        if "status" not in cols:
            raise RuntimeError("trades 表没有 status 列，无法区分真成交与废单")
        rows = [dict(r) for r in con.execute(
            "select * from trades where account=? and status='filled'", (account,))]
    finally:
        con.close()
    return rows


def _note_as_of(base: Dict[str, Any], d: Any) -> None:
    """记录一块产物日期，并让**顶层 as_of 取三块里最早的那个**（最短板）。

    旧实现取 max（最新那块），于是 pnl 停在 11-19、market 停在 11-18 时，
    顶层 as_of 被 strategy 的 11-24 撑成「11-24」——日期往「更新」的方向报。
    """
    if not d:
        return
    s = str(d)
    lo, hi = base.get("_as_of_lo"), base.get("_as_of_hi")
    if lo is None or s < lo:
        base["_as_of_lo"] = s
    if hi is None or s > hi:
        base["_as_of_hi"] = s
    base["as_of"] = base["_as_of_lo"]


def _fill_pnl(base: Dict[str, Any]) -> None:
    from datetime import date as _date
    try:
        from e.metrics.perf import metrics as _metrics
        from e.config import CFG
    except Exception as exc:
        base["pnl"]["reason"] = f"盈亏模块不可用：{exc}"
        return                                      # 模块不可用：保持 pending，但写明原因
    filled: List[str] = []
    errs: List[str] = []
    for acc in ("sim", "live"):
        try:
            m = _metrics(_load_trades(acc), acc)
            curve = m.get("equity_curve") or []
            if len(curve) < 2:
                continue                            # 不足两天：保持 pending
            prev, last = curve[-2], curve[-1]
            init = float(CFG.INIT_CAPITAL)
            eq = float(m["equity_end"])
            p = base["pnl"][acc]
            p.update({
                "amount": round(last["equity"] - prev["equity"], 2),
                "pct": (last["equity"] - prev["equity"]) / prev["equity"],
                "equity": eq, "init_capital": init,
                "cum_amount": round(eq - init, 2), "cum_pct": eq / init - 1,
                "fee": round(float(m.get("fee_total") or 0.0), 2),
                "valuation": "mark_to_last",
                "as_of": last["date"],
                "trading_days": m.get("trading_days"),
                "stale_days": (_date.today() - _date.fromisoformat(last["date"])).days,
            })
            filled.append(last["date"])
        except Exception as exc:
            errs.append(f"{acc}: {exc}")
            continue                                # 单账户失败不影响另一账户
    if filled:
        newest = max(filled)
        base["pnl"]["status"] = "ok"
        base["pnl"]["reason"] = f"取自 e/e.db 账本复算，最新交易日 {newest}（按最后成交价估值）"
        if errs:
            base["pnl"]["reason"] += "（" + "；".join(errs) + " 读取失败）"
        _note_as_of(base, newest)
        base["is_today"] = (newest == _date.today().isoformat())
    elif errs:
        base["pnl"]["reason"] = "盈亏读取失败：" + "；".join(errs)


def _fill_strategy(base: Dict[str, Any]) -> None:
    out = E_DIR / "out"
    files = {"sim": out / "health_report.json", "live": out / "health_report_live.json"}
    filled: List[str] = []
    errs: List[str] = []
    for acc, path in files.items():
        try:
            h = json.loads(path.read_text(encoding="utf-8"))
        except Exception as exc:
            errs.append(f"{acc}: {exc}")
            continue
        strategies = h.get("strategies") or []
        lvl = h.get("account_level") or {}
        base["strategy"][acc] = {
            "total": len(strategies),
            "by_verdict": dict(_Counter(x.get("verdict") for x in strategies)),
            "exposure": lvl.get("exposure"),
            "mdd": lvl.get("mdd"),
            "as_of": h.get("date"),
        }
        filled.append(h.get("date") or "")
    if filled:
        base["strategy"]["status"] = "ok"
        base["strategy"]["reason"] = "取自 e/out/health_report.json 与 health_report_live.json"
        if errs:
            base["strategy"]["reason"] += "（" + "；".join(errs) + " 读取失败）"
        newest = max(filled)
        _note_as_of(base, newest)
        att = []
        for acc, path in files.items():
            try:
                h = json.loads(path.read_text(encoding="utf-8"))
            except Exception:
                continue
            for x in h.get("strategies") or []:
                if x.get("verdict") in ("broken", "degraded", "watch"):
                    att.append({"strategy_id": x.get("strategy_id"), "account": acc,
                                "verdict": x.get("verdict"),
                                "reasons": x.get("reasons") or []})
        base["strategy"]["attention"] = att
    elif errs:
        base["strategy"]["reason"] = "策略健康度读取失败：" + "；".join(errs)


def _fill_market(base: Dict[str, Any]) -> None:
    """市场：breadth_daily + f_daily 末行（先 sort_values 再取，不假设有序）。"""
    try:
        b = pd.read_parquet(D_OUT / "breadth_daily.parquet")
        f = pd.read_parquet(D_OUT / "f_daily.parquet")
    except Exception as exc:
        base["market"]["reason"] = f"市场数据读取失败：{exc}"
        return
    if b.empty or f.empty:
        return
    b = b.sort_values("date").iloc[-1]
    f = f.sort_values("date").iloc[-1]
    total = int(b["total_stock"])
    lu, zb = int(b["limit_up"]), int(b["zhaban"])
    mk = base["market"]
    mk.update({
        "status": "ok",
        "reason": f"取自 d/out/breadth_daily.parquet 与 f_daily.parquet 最新行（{b['date']}）",
        "as_of": str(b["date"]),
        "breadth": {
            "up": int(b["up_cnt"]), "down": int(b["down_cnt"]), "flat": int(b["flat_cnt"]),
            "total": total,
            "up_ratio": (int(b["up_cnt"]) / total) if total else None,
            "limit_up": lu, "zhaban": zb,
            "zhaban_ratio": (zb / (lu + zb)) if (lu + zb) else None,
        },
    })
    fcols = [c for c in f.index if isinstance(c, str) and c.startswith("F_")]
    items = []
    for c in fcols:
        v = f[c]
        if pd.isna(v):
            continue
        items.append({"key": c, "value": float(v)})
    mk["f_factors"] = {"covered": len(items), "universe": len(fcols), "items": items}
    mk["f_total"] = None if pd.isna(f.get("f_total")) else float(f.get("f_total"))
    mk["f_raw"] = None if pd.isna(f.get("f_raw")) else float(f.get("f_raw"))
    mk["f_dry_run"] = None if pd.isna(f.get("f_dry_run")) else bool(f.get("f_dry_run"))
    _note_as_of(base, str(b["date"]))


def today_artifacts(today: Optional[str] = None) -> Dict[str, Any]:
    """今天到底有没有「当日产物」——首屏是否允许显示数字的唯一闸门。

    判定（任一成立才算有当日产物）：
      1. `d/out/scores_<YYYYMMDD>.parquet` 存在（九步流水线当日跑完会落这个文件）
      2. `e/e.db` 的 trades 表里存在 trade_date = 今天的记录（E 侧当日复算过）

    为什么必须有这道闸门：`_fill_events/_fill_flow/_fill_market` 都会回退到
    「最近一次产物」。回退本身没错（方便看历史），但**不能拿它冒充今天**——
    2026-11-25 实测 d/out 最新只到 scores_20261118.parquet，若无闸门首屏会把
    11-18 的数字当成今天的盈亏与涨跌家数，这正是老板说的「看起来像今天的数」。
    """
    today = today or _today_str()
    d_out = _ROOT / "d" / "out"
    scores = d_out / f"scores_{today}.parquet"
    hits = sorted(d_out.glob("scores_*.parquet"))
    latest = hits[-1].stem.replace("scores_", "") if hits else ""
    e_db_today = False
    try:
        con = sqlite3.connect(str(E_DB))
        try:
            row = con.execute(
                "select count(*) from trades where substr(cast(trade_date as varchar),1,10)=?",
                (f"{today[:4]}-{today[4:6]}-{today[6:8]}",)).fetchone()
            e_db_today = bool(row and int(row[0]) > 0)
        finally:
            con.close()
    except Exception as exc:                                # noqa: BLE001
        e_db_today = False
        _note = f"{type(exc).__name__}: {exc}"
    has_today = scores.is_file() or e_db_today
    if has_today:
        reason = f"当日产物：scores_{today}.parquet={'有' if scores.is_file() else '无'} / e.db 今日成交={'有' if e_db_today else '无'}"
    # 否则 reason 留到下面算出 latest_available 之后再生成，保证两处口径一致。
    # 2026-11-28 修正：原来这里用旧的 `latest`（只看 scores=11-18），而
    # latest_available 看 breadth/frontier（11-27），同一页面两处日期打架。
    # 内部编号 03：闸门只回答「今天有没有」，不负责「那退到哪天」。
    # 候选日期取所有「真产物」的最大者，统一成 YYYY-MM-DD，
    # 供首屏显式标注「最新可用 X，落后 N 天」。
    # 2026-11-28 修正：原候选只有 scores + e.db 成交，漏了 breadth_daily 与
    # daily_ext frontier。实测当天这两者已到 11-27，而 scores/e.db 还停 11-19，
    # 首屏因此谎报「最新可用 11-19，落后 9 天」——明明数据已接到 11-27。
    # 注意：这里只修正「最新可用」的标注，**不改变 has_today 判定**，
    # 今日确实没产物就仍然说「今日无数据」，不拿旧产物冒充今天。
    latest_db = _latest_db_trade_date()
    extra_dates: list[str] = []
    try:
        import pandas as _pd
        _bp = d_out / "breadth_daily.parquet"
        if _bp.is_file():
            _b = _pd.read_parquet(_bp, columns=["date"])
            extra_dates.append(str(_b["date"].astype(str).max())[:10].replace("-", ""))
        from d.frontier import market_frontier as _mf
        _fr = str(_mf().get("frontier") or "")[:10].replace("-", "")
        if _fr:
            extra_dates.append(_fr)
    except Exception:  # noqa: BLE001
        pass  # 读不到就退回原候选，不因辅助信号失败而报错
    cands = [x for x in (latest, latest_db.replace("-", "") if latest_db else "",
                         *extra_dates) if x and len(x) == 8]
    render_ymd = max(cands) if cands else ""
    # 内部编号 04（2026-11-29）：**「最新可用」不许再由 breadth/frontier/health_report 决定**。
    # 11-27 目录里只有 health_report.json、没有 scores；评分真产物停在
    # scores_20261118.parquet、行情切片 daily_ext 停在 11-19。原实现取三者最大值得
    # 11-27，首屏因此比「真能用来选股/复盘的数据」新 9 天，属审核口径里的「假新鲜」。
    # 现在：latest_available 只认策略真产物（scores_<date>.parquet 或 e.db 当日成交）；
    # breadth/frontier 的日期另存 render_available，只用于「按哪天渲染历史块」，
    # 行情日另存 market_date，一并进 headline 明示，不冒充策略日。
    # 内部编号 05（2026-11-29）：策略真产物日的算法收敛到 strategy_product_date() 一处，
    # /api/meta/health 的 freshness 也调它，两个接口对「最新可用」只有一个答案。
    _spd = strategy_product_date()
    strat_pool = [x for x in (_spd["ymd"],) if x and len(x) == 8]
    latest_ymd = max(strat_pool) if strat_pool else render_ymd
    latest_available = (f"{latest_ymd[:4]}-{latest_ymd[4:6]}-{latest_ymd[6:8]}"
                        if len(latest_ymd) == 8 else "")
    market_ymd = ""
    try:
        _md = sorted((_ROOT / "d" / "data" / "daily_ext").glob("*.parquet"))
        market_ymd = _md[-1].stem.replace("-", "") if _md else ""
    except Exception:                                    # noqa: BLE001
        market_ymd = ""
    market_date = (f"{market_ymd[:4]}-{market_ymd[4:6]}-{market_ymd[6:8]}"
                   if len(market_ymd) == 8 else "")
    render_available = (f"{render_ymd[:4]}-{render_ymd[4:6]}-{render_ymd[6:8]}"
                        if len(render_ymd) == 8 else "")
    if not has_today:
        reason = (f"今日无数据：d/out 下没有 scores_{today}.parquet，e/e.db 也没有今天的成交；"
                  f"最新可用数据 {latest_available or '无'}，各块按该日显示，不冒充今天")
    behind_days = None
    if latest_available:
        from datetime import date as _date
        try:
            y, m, d = (int(x) for x in latest_available.split("-"))
            behind_days = (_date(int(today[:4]), int(today[4:6]), int(today[6:8]))
                           - _date(y, m, d)).days
        except Exception:                                    # noqa: BLE001
            behind_days = None
    return {"today": today, "has_today": has_today, "scores": str(scores),
            "latest_scores": latest, "e_db_today": e_db_today, "reason": reason,
            "latest_available": latest_available, "behind_days": behind_days,
            # 内部编号 04：三个日期分开给下游，供 headline 并列显示，禁止互相冒充
            "strategy_date": latest_available, "market_date": market_date,
            "render_available": render_available,
            # 内部编号 05：策略真产物日的分解（scores / e.db），两接口共用同一算法
            "strategy_product": _spd}


def _latest_db_trade_date() -> str:
    """账本 e/e.db 的 max(trade_date)，YYYY-MM-DD；读不到返回空串。"""
    try:
        con = sqlite3.connect(str(E_DB))
        try:
            row = con.execute(
                "select max(substr(cast(trade_date as varchar),1,10)) from trades").fetchone()
            return str(row[0] or "") if row else ""
        finally:
            con.close()
    except Exception:                                        # noqa: BLE001
        return ""


def strategy_product_date() -> Dict[str, Any]:
    """策略真产物日（**唯一口径**）：max(scores_*.parquet 日期, e.db max(trade_date))。

    为什么只认这两个源：`scores_<DATE>.parquet` 是九步流水线当日真跑出来的评分产物；
    `e/e.db` 的 trade_date 是 E 侧当日复算过的成交。`health_report` / `breadth_daily` /
    `daily_ext` 只能说明「**行情**到了哪天」，不能说明「**策略**算到了哪天」——
    拿它们当「最新可用」，首屏就会比真能用来选股的数据新好几天（内部编号 04 的假新鲜）。

    内部编号 05（2026-11-29）：本函数是 `/api/overview.staleness.latest_available` 与
    `/api/meta/health.freshness.latest_available` 的**同一个来源**，两处禁止各算一套。

    返回：`{"date": "YYYY-MM-DD"|"", "ymd": "YYYYMMDD"|"",
           "scores": "YYYY-MM-DD"|None, "e_db": "YYYY-MM-DD"|None}`
    """
    d_out = _ROOT / "d" / "out"
    try:
        hits = sorted(d_out.glob("scores_*.parquet"))
        sc = hits[-1].stem.replace("scores_", "") if hits else ""
    except Exception:                                        # noqa: BLE001
        sc = ""
    db_iso = _latest_db_trade_date()
    db = db_iso.replace("-", "")
    cands = [x for x in (sc, db) if x and len(x) == 8]
    ymd = max(cands) if cands else ""
    return {
        "date": (f"{ymd[:4]}-{ymd[4:6]}-{ymd[6:8]}" if len(ymd) == 8 else ""),
        "ymd": ymd,
        "scores": (f"{sc[:4]}-{sc[4:6]}-{sc[6:8]}" if len(sc) == 8 else None),
        "e_db": db_iso or None,
    }


def build_no_data(gate: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    """当日无产物的诚实态：结构齐全、数字全 None、source=empty。

    绝不退回 build_pending 的 "shell" 或上一交易日的真值——前者自称桩、
    后者会被读成「今天的数」。

    2026-11-28 修正：events / flow 是**当日实时采集**（财联社 / 资金流），
    与 scores / e.db 成交是两套独立数据源。实测 11-28 抓到 20 条事件 +
    305 行资金流并落盘 events_20261128 / flow_20261128，但原实现把它们
    跟 pnl/strategy 一起清空，页面五块全空，看着像"全世界没事件"。
    现在：有今日 events/flow 真文件就单独填这两块，**其余三块仍保持 empty**，
    不放宽全局 has_today 闸门（不拿旧数冒充今天）。
    """
    gate = gate or today_artifacts()
    base = build_pending()
    base.update({
        "source": "empty",
        "status": "empty",
        "is_demo": False,
        "as_of": None,
        "is_today": False,
        "data_state": "no_data",
        "latest_artifact_date": gate.get("latest_scores") or None,
        "reason": gate.get("reason") or "今日无数据",
    })
    for k in ("pnl", "strategy", "market", "events", "flow"):
        base[k]["status"] = "empty"
        base[k]["reason"] = gate.get("reason") or "今日无数据"
    # 只放行今日真采集的 events / flow
    today = gate.get("today") or _today_str()
    for key, prefix in (("events", "events_"), ("flow", "flow_")):
        p = _ROOT / "d" / "out" / f"{prefix}{today}.parquet"
        if p.is_file():
            try:
                if key == "events":
                    _fill_events(base, today)
                else:
                    _fill_flow(base, today)
                if (base.get(key) or {}).get("items"):
                    base[key]["status"] = "ok"   # 今日真产物，不是回退
                    base[key]["reason"] = f"今日实时采集 {p.name}"
            except Exception as exc:  # noqa: BLE001
                base[key]["status"] = "empty"
                base[key]["reason"] = f"今日产物读取失败：{type(exc).__name__}: {exc}"
    return base


def build_real(today: Optional[str] = None) -> Dict[str, Any]:
    """真数据态：读 T3 产物。任一块读不到 → 该块单独回退 pending。"""
    today = today or _today_str()
    base = build_pending()                     # 先拿完整骨架，再逐块覆盖
    base["source"] = "parquet"
    base["is_demo"] = False
    base["shell_version"] = SHELL_VERSION       # 单一版本源（原为硬编码 0.2.0，与常量分裂）
    _fill_events(base, today)
    _fill_flow(base, today)
    _fill_pnl(base)
    _fill_strategy(base)
    _fill_market(base)
    # 顶层 status：五块全 ok 才 ok（真·最弱环节）
    blocks = [base[k].get("status") for k in ("pnl", "strategy", "market", "events", "flow")]
    base["status"] = "ok" if all(s == "ok" for s in blocks) else "pending"
    # 顶层 as_of 已在 _note_as_of 里取最早；这里补齐区间端点供前端一眼看出日期不一致
    lo, hi = base.pop("_as_of_lo", None), base.pop("_as_of_hi", None)
    base["as_of_range"] = (f"{lo} ~ {hi}" if lo and hi else (lo or hi))
    if lo:
        base["as_of"] = lo
    return base


# --------------------------------------------------------------------------
# 挂载
# --------------------------------------------------------------------------
def attach(data: Optional[Dict[str, Any]], params: Optional[Dict[str, Any]]) -> Dict[str, Any]:
    """把 today 挂到 /api/overview 的返回体上。**只加键，不动既有键。**

    刻意不返回 None：即使上游 data 是 stub 的桩值，页面也应该拿到 today 结构，
    否则前端要么白屏、要么得写一套「today 不存在怎么办」的分支。
    """
    d = dict(data or {})
    if "today" in d:                       # 幂等：重复调用不覆盖正式实现
        return d
    raw = str((params or {}).get("demo") or "").strip().lower()
    if raw in DEMO_FLAGS:
        d["today"] = build_demo()                 # 显式 demo 优先，保持原行为
    else:
        gate = today_artifacts()
        if not gate["has_today"]:
            # 当日无产物：如实显示「今日无数据」，不读历史文件冒充今天
            d["today"] = build_no_data(gate)
            return d
        try:
            d["today"] = build_real()
        except Exception as exc:                  # 任何读盘失败都不许让首屏 500
            t = build_pending()
            t["reason"] = f"真数据读取失败：{exc}"  # 如实写原因
            d["today"] = t
    return d


if __name__ == "__main__":                 # 手工看一眼结构
    import json
    print(json.dumps(build_pending(), ensure_ascii=False, indent=2)[:1200])
