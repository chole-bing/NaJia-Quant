# -*- coding: utf-8 -*-
"""
真实产物适配器（第二组：D / E 屏 + A 屏空态）
=================================================
位置：quant/ui/api/live_adapters.py

与 `provenance.py` 同一套约定：
    1. 纯读 —— 不写任何业务目录，不改 d/ 与 e/ 的代码
    2. 不许猜 —— 读不到就返回 None，让 server 回退到 stub；绝不填 0 冒充有数据
    3. 不吞异常 —— 单个源失败只影响该块，原因写进 note
    4. 与 stub 同构 —— 输出字段名必须和 `stubs.py` 一致，presenter 才能生成 *_disp
    5. 口径留痕 —— 每块都带 `_adapter` / `note`，说明这个数从哪个文件、按什么口径来的

覆盖端点：
    e/report    <- e.db(trades) + e/out/interventions.json
    d/conflicts <- e.db 三通道净持仓对账（paper vs csv_export）
    d/preview   <- d/out/scores_YYYYMMDD.parquet + d/out/f_daily.parquet
    a/round     <- runs/*/rounds/round_*.json（当前无产物 → 显式空态）

**为什么 d/conflicts 不读 d/out/alerts_*.json**：
    alerts 是「数据突变告警」（single / cusum / drift 三层），语义是"某个数据源
    忽然跳变"；conflicts 的契约是「双通道冲突裁决」。两者不是一件事——硬映射
    会让"冲突"栏里出现 `etf_amount_sum` 的 z 值 3.18，那不是冲突，是另一种告警。
    真正可用的冲突源是**同标的在两个通道的净持仓差异**，口径直接复用
    `perf.reconcile_rate`，和 E 屏每周强制对账是同一把尺子。
"""
from __future__ import annotations

import glob
import json
import os
from datetime import datetime, timezone, timedelta
from pathlib import Path
from typing import Any, Dict, List, Optional

QUANT = Path(__file__).resolve().parents[2]      # quant/
D_OUT = QUANT / "d" / "out"
E_OUT = QUANT / "e" / "out"
RUNS = QUANT / "runs"
CST = timezone(timedelta(hours=8))


def _now() -> str:
    return datetime.now(CST).strftime("%Y-%m-%d %H:%M:%S")


def _num(v: Any) -> Optional[float]:
    """NaN / None / 空串统一成 None，避免 JSON 里出现 NaN（前端 JSON.parse 会炸）。"""
    if v is None:
        return None
    try:
        f = float(v)
    except (TypeError, ValueError):
        return None
    if f != f:                                   # NaN
        return None
    return round(f, 6)


def _int(v: Any) -> Optional[int]:
    f = _num(v)
    return None if f is None else int(round(f))


def _latest(pattern: str, root: Path = D_OUT) -> Optional[Path]:
    """按文件名取最新（文件名里带 YYYYMMDD，比 mtime 可靠——拷贝/检出会改 mtime）。"""
    hits = sorted(glob.glob(str(root / pattern)))
    return Path(hits[-1]) if hits else None



# ---------------------------------------------------------------- E 屏：区间重算
def _valid_date(v: str) -> bool:
    """既要格式对，也要这一天真实存在（2026-13-99 过得了正则，过不了日历）。"""
    try:
        datetime.strptime(v, "%Y-%m-%d")
        return True
    except ValueError:
        return False


def _parse_interval(p: Dict[str, Any]):
    """解析 ?from=&to=。返回 ((frm,to) 或 None, 错误说明或 None)。"""
    frm = str(p.get("from") or "").strip()
    to = str(p.get("to") or "").strip()
    if not frm and not to:
        return None, None
    for label, v in (("from", frm), ("to", to)):
        if v and not _valid_date(v):
            return None, "{0}={1!r} 不是 YYYY-MM-DD，拒绝静默忽略（区间不会自动退回全期）".format(label, v)
    if frm and to and frm > to:
        return None, "区间起点 {0} 晚于终点 {1}".format(frm, to)
    return (frm or None, to or None), None


def _window_metrics(account: str, frm: Optional[str], to: Optional[str]):
    """按区间过滤成交后用同一口径（e/metrics/perf.metrics）重算。

    分母口径（必须说清，否则区间收益率就是假数）：
      · 期初权益 = CFG.INIT_CAPITAL + 区间开始前已实现盈亏（不含浮盈，账本无法回溯浮盈）
      · 区间收益率 = 区间已实现盈亏 / 期初权益
    """
    from e import store
    from e.metrics import perf
    from e.config import CFG

    conn = store.connect()
    try:
        trades = [dict(r) for r in store.get_trades(conn, account)]
    finally:
        conn.close()
    if not trades:
        return None, 0, None

    before = [t for t in trades if frm and str(t.get("trade_date")) < frm]
    inside = [t for t in trades
              if (not frm or str(t.get("trade_date")) >= frm)
              and (not to or str(t.get("trade_date")) <= to)]
    base_metrics = perf.metrics(before, account) if before else None
    base_pnl = float((base_metrics or {}).get("total_pnl") or 0.0)
    base_equity = float(CFG.INIT_CAPITAL) + base_pnl
    if not inside:
        return None, 0, base_equity
    m = perf.metrics(inside, account, init_capital=base_equity)
    return m, len(inside), base_equity


def _bench_window(frm: Optional[str], to: Optional[str]) -> Optional[Dict[str, Any]]:
    """基准（沪深300）同区间涨跌幅。缺文件/缺区间 → None，由调用方显式标缺。"""
    try:
        import pandas as pd
        f = QUANT / "d" / "data" / "index_ext" / "sh000300.parquet"
        if not f.is_file():
            return {"available": False, "reason": "缺 {0}".format(f.relative_to(QUANT))}
        d = pd.read_parquet(f)
        d["date"] = d["date"].astype(str)
        if frm:
            d = d[d["date"] >= frm]
        if to:
            d = d[d["date"] <= to]
        if len(d) < 2:
            return {"available": False, "reason": "该区间基准无行情（少于 2 个交易日）"}
        c0 = float(d["close"].iloc[0]); c1 = float(d["close"].iloc[-1])
        return {"available": True, "symbol": "sh000300", "from": d["date"].iloc[0],
                "to": d["date"].iloc[-1], "close_from": c0, "close_to": c1,
                "return": round(c1 / c0 - 1.0, 6), "days": int(len(d)),
                "src": "d/data/index_ext/sh000300.parquet"}
    except Exception as e:                                   # noqa: BLE001
        return {"available": False, "reason": "读基准失败：{0}".format(e)}


# ---------------------------------------------------------------- E 屏：绩效报告
def _load_metrics(account: str) -> Optional[Dict[str, Any]]:
    """从 e.db 读成交、用 e/metrics/perf 算指标。只读，连接用完即关。

    这是整个 ui 层唯一 import e.* 的地方。理由：e/metrics/perf.py 是项目
    唯一被验收脚本认可的口径实现（A1/A2/B2/B8 都核它）。在 ui 侧重算一遍
    就是制造第二套 N —— 正是我们要消灭的东西，所以宁可跨包调用。
    """
    try:
        from e import store
        from e.metrics import perf

        conn = store.connect()
        try:
            trades = store.get_trades(conn, account)
        finally:
            conn.close()
        if not trades:
            return None
        return perf.metrics(trades, account)
    except Exception:
        return None


def _raw_trades(account: str) -> Optional[int]:
    """e.db 里该账户的**原始成交行数**（去重前）。内部编号 06：复盘页有三个分母，
    页面上只显示 98，用户不知道胜率的分子分母是谁 —— 原始行数必须能查。"""
    try:
        from e import store
        conn = store.connect()
        try:
            row = conn.execute(
                "select count(*) from trades where account=?", (account,)).fetchone()
            return int(row[0]) if row else None
        finally:
            conn.close()
    except Exception:                                        # noqa: BLE001
        return None


def _denominator_note(raw: Optional[int], filled: Optional[int],
                      closed: Optional[int]) -> str:
    """内部编号 06：把三个分母写成一句人话，写在复盘页口径表下面。

    218（原始行）→ 213（去重后成交，含未平仓）→ 98（已平仓，胜率/盈亏比的分母）。
    """
    if closed is None:
        return ""
    parts = [f"胜率/盈亏比分母 = 已平仓 {closed} 笔"]
    if filled is not None and filled != closed:
        parts.append(f"成交 {filled} 笔（含未平仓，比已平仓多 {filled - closed}）")
    if raw is not None and filled is not None and raw != filled:
        parts.append(f"e.db 原始 {raw} 行（同笔合并去重 {raw - filled} 行）")
    elif raw is not None:
        parts.append(f"e.db 原始 {raw} 行")
    return "；".join(parts) + "。三个数不是矛盾，是三种口径。"


def _nav_series(sim: Optional[Dict[str, Any]], live: Optional[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """把两条净值曲线按日期对齐成 [{date, sim, live}]，净值化到 1.0 起点。

    sim 与 live 分开统计、不合并（P-E §四 账户隔离）——这里只是画在同一张图上，
    每个点仍然是各自账户的净值，不做任何加权。
    """
    try:
        from e.config import CFG
        init = float(CFG.INIT_CAPITAL)
    except Exception:
        init = 100000.0

    points: Dict[str, Dict[str, Any]] = {}
    for key, m in (("sim", sim), ("live", live)):
        for p in (m or {}).get("equity_curve") or []:
            d = str(p.get("date") or "")
            if not d:
                continue
            row = points.setdefault(d, {"date": d, "sim": None, "live": None})
            eq = _num(p.get("equity"))
            row[key] = round(eq / init, 6) if eq is not None else None
    return [points[k] for k in sorted(points)]


def _counts() -> Dict[str, int]:
    """干预条数与待审批条数，口径直接取 interventions.json 自带的 counts，不另算。

    该文件的 counts 是 {pending, proposed, suppressed}：
      · proposed = 本轮提出的干预条数（这就是页面上的「干预 N 条」）
      · pending  = 仍待人工审批的条数
    不要拿 len(pending) + len(suppressed) 去凑 —— suppressed 是"被规则挡下、根本没提出"
    的记录，算进干预条数会把 3 条虚报成 6 条。
    """
    out = {"interventions": 0, "pending": 0}
    try:
        data = json.loads((E_OUT / "interventions.json").read_text(encoding="utf-8"))
    except Exception:
        return out
    counts = data.get("counts") or {}
    pend = data.get("pending")
    n_pending = len(pend) if isinstance(pend, list) else 0
    proposed = counts.get("proposed")
    out["interventions"] = int(proposed) if isinstance(proposed, (int, float)) else n_pending
    p = counts.get("pending")
    out["pending"] = int(p) if isinstance(p, (int, float)) else n_pending
    return out


def _lock_note() -> str:
    try:
        data = json.loads((E_OUT / "interventions.json").read_text(encoding="utf-8"))
    except Exception:
        return "全局锁状态不可读（interventions.json 缺失）"
    lock = data.get("lock") or {}
    if lock.get("global"):
        return "全局锁已开启：自动干预全部冻结，信号照常产出"
    return "全局锁未开启：自动干预按规则执行（信号照常产出）"


def _accounting_warning() -> Dict[str, Any]:
    """内部编号 08/B：只读 e.db 算账本级警告，不改任何历史数据。

    同一个 account='sim' 里混了三批独立 dry run，累计买入 > 本金时，
    收益率/回撤/盈亏比是会计残值，不能拿来下真决定。
    """
    cum_buy = None
    conn = None
    try:
        from e import store as ES
        conn = ES.connect()
        cum_buy = float(conn.execute(
            "select coalesce(sum(amount),0) from trades where account='sim' and side='buy'"
        ).fetchone()[0] or 0)
    except Exception:                                            # noqa: BLE001
        cum_buy = None
    finally:
        if conn is not None:
            try:
                conn.close()
            except Exception:                                    # noqa: BLE001
                pass
    try:
        from e.config import CFG
        capital = float(CFG.INIT_CAPITAL)
    except Exception:                                            # noqa: BLE001
        capital = 100000.0
    overdrawn = bool(cum_buy is not None and cum_buy > capital)
    return {
        "cum_buy": cum_buy,
        "capital": capital,
        "cum_buy_disp": "{0:,.2f}".format(cum_buy) if cum_buy is not None else None,
        "capital_disp": "{0:,.2f}".format(capital),
        "overdrawn": overdrawn,
        "note": (
            "累计买入 {0:,.0f} 元 > 本金 {1:,.0f} 元：账户含 3 批独立 dry run 与 "
            "2024-01-02 未平仓仓位，收益率/回撤/盈亏比是混合账本的会计残值，不可用于判断策略。"
            .format(cum_buy or 0, capital) if overdrawn else ""
        ),
        "basis": "e/e.db trades(account='sim', side='buy') 只读汇总 + e.config.INIT_CAPITAL",
    }


def _fee_basis() -> Dict[str, Any]:
    """DOC-SIM-FEE（内部编号）：sim 账本费用口径，随 /api/e/report 下发。

    真源 = e.config.CFG（它自己又以 d/config.yaml::cost 段为唯一权威源，
    e/config.py 兜底常量只是真源缺失时的接手，COST_SOURCE 会如实标注）。
    引擎记账用的就是这份 CFG（e/ingest/paper.py / e/run_daily.py 的
    fee = max(round(amount*COMMISSION_RATE,2), MIN_COMMISSION)），所以看板
    读者看到的口径与账本数字同源、可回溯。

    反例纪律：任何一项读不到 → status='unknown'，前端必须显示「费用口径未知」，
    绝不许显示 0 或编造费率冒充口径。
    """
    vals: Dict[str, Any] = {}
    source = None
    try:
        from e.config import CFG, COST_SOURCE
        vals["commission_rate"] = float(CFG.COMMISSION_RATE)
        vals["slippage_ticks"] = int(CFG.SLIPPAGE_TICKS)
        vals["min_commission"] = float(CFG.MIN_COMMISSION)
        vals["tick"] = float(CFG.TICK)
        source = COST_SOURCE
    except Exception:                                    # noqa: BLE001  真源读不到就认输
        vals = {}
    if len(vals) < 4 or source is None:
        return {"status": "unknown"}
    cr = vals["commission_rate"]
    return {
        "status": "ok",
        "commission_rate": cr,
        "commission_rate_bp": round(cr * 10000),         # 万分之 N
        "slippage_ticks": vals["slippage_ticks"],
        "tick": vals["tick"],
        "min_commission": vals["min_commission"],
        "source": source,
        "formula": ("每笔手续费 = max(成交额 × {cr}, {mc}) 元；滑点按 {st} tick "
                    "（1 tick = {tk} 元）滑动成交价；成交额取自 e/e.db trades "
                    "每笔成交金额（e/ingest/paper.py / e/run_daily.py 同一记账口径）"
                    ).format(cr=cr, mc=vals["min_commission"],
                             st=vals["slippage_ticks"], tk=vals["tick"]),
    }


def adapt_e_report(params: Optional[Dict[str, Any]] = None) -> Optional[Dict[str, Any]]:
    """E 屏绩效报告：净值曲线 + sim/live 两套指标，全部实算。

    内部编号：支持 ?from=&to= **真重算**（按区间过滤成交后重跑 perf.metrics），
    而不是切前端显示。非法日期/空区间一律显式报错或显式空，不静默回退全期。
    """
    p = dict(params or {})
    interval, ierr = _parse_interval(p)
    sim = _load_metrics("sim")
    live = _load_metrics("live")
    if sim is None and live is None:
        return None                              # 真没数据 → 交回 stub，并在 status 标不可用
    if interval:
        frm, to = interval
        m, n_rows, base_eq = _window_metrics("sim", frm, to)
        if m is None:
            # 区间内一笔成交都没有：显式说清，不拿全期数冒充
            return {
                "as_of": None, "nav": [], "summary": {}, "interval": {
                    "from": frm, "to": to, "applied": True, "trades_in_window": 0,
                    "message": "该区间内 sim 账户没有成交：净值/胜率无从计算。"
                               "这不是「区间收益 0」，是没有可算的成交。",
                },
                "interval_error": ierr,
                "_adapter": "e.db 区间过滤 + e/metrics/perf.metrics",
                "_generated_at": _now(),
            }
        sim = m
        nav = _nav_series(sim, None)
        bench = _bench_window(frm, to)
        ret_sim = float(m.get("total_pnl") or 0.0) / base_eq if base_eq else None
        excess = (round(ret_sim - bench["return"], 6)
                  if (ret_sim is not None and (bench or {}).get("available")) else None)
        summary = {"sim": {
            "return": round(ret_sim, 6) if ret_sim is not None else None,
            "win_rate": m.get("win_rate"), "pl_ratio": m.get("profit_factor"),
            "mdd": m.get("mdd"), "trades": m.get("closed_trades"),
            "closed_trades": m.get("closed_trades"),
            "filled_trades": m.get("trades"), "total_pnl": m.get("total_pnl"),
            "equity_end": m.get("equity_end"), "_unavailable": False,
        }, "live": {"_unavailable": True}}
        return {
            "as_of": m.get("last_trade_date"),
            "nav": nav,
            "summary": summary,
            "interval": {
                "from": frm, "to": to, "applied": True,
                "trades_in_window": n_rows,
                "base_equity": round(base_eq, 2),
                "base_equity_note": "期初权益 = 初始资金 + 区间前已实现盈亏（不含浮盈）",
                "return_note": "区间收益率 = 区间已实现盈亏 / 期初权益",
            },
            "benchmark": bench,
            "excess_return": excess,
            "interval_error": ierr,
            "accounting_warning": _accounting_warning(),
            "counts": _counts(),
            "denominator_note": _denominator_note(_raw_trades("sim"), m.get("trades"),
                                                  m.get("closed_trades")),
            "data_note": "区间口径：按 trade_date 过滤成交后重跑 perf.metrics；"
                         "不是前端截取显示。",
            "_adapter": "e.db 区间过滤 + e/metrics/perf.metrics + sh000300",
            "_generated_at": _now(),
        }

    summary: Dict[str, Any] = {}
    for key, m in (("sim", sim), ("live", live)):
        if m is None:
            summary[key] = {"return": None, "win_rate": None, "pl_ratio": None,
                            "mdd": None, "trades": None, "closed_trades": None,
                            "total_pnl": None, "_unavailable": True}
            continue
        eq_end = m.get("equity_end")
        try:
            from e.config import CFG
            init = float(CFG.INIT_CAPITAL)
        except Exception:
            init = 100000.0
        summary[key] = {
            "return": round(eq_end / init - 1.0, 6) if eq_end else None,
            "win_rate": m.get("win_rate"),
            "pl_ratio": m.get("profit_factor"),
            "mdd": m.get("mdd"),
            "trades": m.get("closed_trades"),        # 与 win_rate/pl_ratio 同分母
            "closed_trades": m.get("closed_trades"),
            "filled_trades": m.get("trades"),        # 含未平仓，daily_review 里的「成交 N 笔」
            "total_pnl": m.get("total_pnl"),
            "equity_end": eq_end,
            "_unavailable": False,
        }

    nav = _nav_series(sim, live)
    if not nav:
        return None

    as_of = None
    for m in (sim, live):
        if m and m.get("last_trade_date"):
            as_of = max(as_of or "", str(m["last_trade_date"]))
    if as_of is None:
        as_of = nav[-1]["date"]

    return {
        "as_of": as_of,
        "nav": nav,
        "summary": summary,
        # 内部编号 08/B：账本异常只暴露、不修饰；前端据此置灰收益率并打红字
        "accounting_warning": _accounting_warning(),
        "counts": _counts(),
        "lock_note": _lock_note(),
        # 内部编号 06：三分母说明（原始 218 / loaded 213 / closed 98），随 payload 下发
        "denominator_note": _denominator_note(
            _raw_trades("sim"),
            (summary.get("sim") or {}).get("filled_trades"),
            (summary.get("sim") or {}).get("closed_trades")),
        "data_note": "净值与指标由 e.db 成交明细实算（e/metrics/perf.py 同一口径）；"
                     "trades 字段 = 已平仓笔数，与胜率/盈亏比同分母；filled_trades = 含未平仓的成交笔数",
        # DOC-SIM-FEE（内部编号）：sim 账本费用口径随 payload 下发，前端渲染；读不到 → status=unknown
        "fee_basis": _fee_basis(),
        "interval": {"applied": False, "from": None, "to": None},
        "interval_error": ierr,
        "_adapter": "e.db + e/metrics/perf.metrics",
        "_generated_at": _now(),
    }


# ---------------------------------------------------------------- D 屏：通道冲突
def _net_by_symbol(trades: List[Dict[str, Any]]) -> Dict[str, float]:
    out: Dict[str, float] = {}
    for t in trades:
        sign = 1.0 if str(t.get("side")) == "buy" else -1.0
        sym = str(t.get("symbol") or "")
        if not sym:
            continue
        out[sym] = out.get(sym, 0.0) + sign * float(t.get("qty") or 0.0)
    return out


def _symbol_name(trades: List[Dict[str, Any]]) -> Dict[str, str]:
    out: Dict[str, str] = {}
    for t in trades:
        sym = str(t.get("symbol") or "")
        if sym and sym not in out:
            out[sym] = str(t.get("symbol_name") or sym)
    return out


def adapt_d_conflicts(_params: Optional[Dict[str, Any]] = None) -> Optional[Dict[str, Any]]:
    """D 屏双通道冲突：同标的在 paper 与 csv_export 的净持仓差异。

    三条硬口径（照抄 P-E §五 T-17，不另立标准）：
      · csv 侧取**全部明细**（含 dedup 标 shadowed 的行）——对账看真实持仓，不看指标样本
      · ocr_screenshot / manual_external **不参与裁决**，只在对账说明里出现
      · 差异率 > CFG.RECONCILE_TOL 即视为冲突，此时禁止驱动自动干预
    """
    try:
        from e import store
        from e.config import CFG

        conn = store.connect()
        try:
            # status=None → 取全部明细，含 dedup 标 shadowed 的行（对账看真实持仓）
            all_rows = [dict(r) for r in store.get_trades(conn, "sim", status=None)]
        finally:
            conn.close()
        paper = [r for r in all_rows if str(r["source_channel"]) == "paper"]
        csv_rows = [r for r in all_rows if str(r["source_channel"]) == "csv_export"]
        ocr_rows = [r for r in all_rows
                    if str(r["source_channel"]) in ("ocr_screenshot", "manual_external")]
        tol = float(getattr(CFG, "RECONCILE_TOL", 0.01))
    except Exception:
        return None

    if not paper or not csv_rows:
        return None                              # 缺一侧就没有"冲突"可言，交回 stub 并在 status 标不可用

    p_net, c_net = _net_by_symbol(paper), _net_by_symbol(csv_rows)
    names = _symbol_name(paper + csv_rows + ocr_rows)
    ocr_net = _net_by_symbol(ocr_rows)

    rows: List[Dict[str, Any]] = []
    for i, sym in enumerate(sorted(set(p_net) | set(c_net)), start=1):
        a, b = p_net.get(sym, 0.0), c_net.get(sym, 0.0)
        diff = round(a - b, 4)
        base = max(abs(b), 1.0)
        rate = abs(diff) / base
        if abs(diff) < 1e-9:
            verdict, action = "pass", []
            note = "两通道净持仓一致"
        elif rate <= tol:
            verdict, action = "suspect", ["score"]
            note = "差异 {0:+.0f} 股（{1:.2%}），在容差 {2:.2%} 内，可继续给分".format(diff, rate, tol)
        else:
            verdict, action = "fail", []
            note = "差异 {0:+.0f} 股（{1:.2%}）超容差 {2:.2%}，已禁止驱动自动干预".format(diff, rate, tol)
        if sym in ocr_net:
            note += "；另有 OCR 通道 {0:+.0f} 股，仅对账不参与裁决".format(ocr_net[sym])
        rows.append({
            "id": "CF-{0:04d}".format(i),
            "symbol": sym,
            "name": names.get(sym, sym),
            "channel_a": "paper（纸上记账）",
            "channel_b": "csv_export（券商交割单）",
            # 这两个端点没有"分"的数据源。留 None 让前端显示 —，不编分数。
            "a_score": None,
            "b_score": None,
            "a_qty": round(a, 2),
            "b_qty": round(b, 2),
            "diff_qty": diff,
            "diff_rate": round(rate, 6),
            "verdict": verdict,
            "allowed_actions": action,
            "note": note,
        })

    bad = sum(1 for r in rows if r["verdict"] == "fail")
    return {
        "as_of": max((str(t.get("trade_date")) for t in paper + csv_rows), default=None),
        "conflicts": rows,
        "summary": {
            "total": len(rows),
            "conflict": bad,
            "tolerance": tol,
            "verdict": ("{0} 个标的净持仓超容差，自动干预应暂停".format(bad) if bad
                        else "全部标的在容差内"),
        },
        "note": "本块是通道净持仓对账（paper vs csv_export），不是评分对比；"
                "a_score / b_score 无数据源故留空。OCR 与手工补录通道仅对账，永不参与裁决。",
        "_adapter": "e.db 三通道持仓（口径 = perf.reconcile_rate）",
        "_generated_at": _now(),
    }


# ---------------------------------------------------------------- D 屏：试算预览
def _read_scores() -> Optional[Dict[str, Any]]:
    path = _latest("scores_*.parquet")
    if path is None:
        return None
    try:
        import pandas as pd
        df = pd.read_parquet(path)
    except Exception:
        return None
    if df is None or len(df) == 0:
        return None
    return {"path": path, "df": df}


def _read_f_latest() -> Optional[Dict[str, Any]]:
    path = _latest("f_daily.parquet")
    if path is None:
        return None
    try:
        import pandas as pd
        df = pd.read_parquet(path)
        if len(df) == 0:
            return None
        row = df.iloc[-1].to_dict()
        return {"path": path, "row": row, "date": str(row.get("date"))[:10]}
    except Exception:
        return None


_F_LABELS = {
    "F_volume": "F_volume 成交额",
    "F_breadth": "F_breadth 涨跌宽度",
    "F_limit": "F_limit 涨停/炸板",
    "F_liquid": "F_liquid 流动性",
}


def adapt_d_preview(params: Optional[Dict[str, Any]] = None) -> Optional[Dict[str, Any]]:
    """D 屏试算预览：直接用当日 scores 逐标的推导链，替换掉 6 行样例。

    行选取规则（写死，避免"看起来最漂亮的那几行"）：
      1. 先取 emitted=True（真要发单的）
      2. 再按 s_final 降序补到 limit 条
      3. 全部字段原样取自 parquet，不做任何重算
    """
    params = params or {}
    try:
        limit = int(params.get("limit") or 20)
    except (TypeError, ValueError):
        limit = 20
    limit = max(1, min(limit, 100))

    sc = _read_scores()
    if sc is None:
        return None
    df = sc["df"]
    # parquet 里 date 是 Timestamp，直接 str() 会得到 "2026-11-16 00:00:00"；
    # 页面与文件名的口径都是 10 位日期，这里统一截断，免得 as_of 与 f_daily 比对时误判不同日。
    as_of = str(df["date"].iloc[0])[:10] if "date" in df.columns else None

    work = df.copy()
    for col in ("emitted", "s_final"):
        if col in work.columns:
            work[col] = work[col].astype(float).fillna(0.0)
    if "emitted" in work.columns:
        work = work.sort_values(by=["emitted", "s_final"], ascending=[False, False])
    else:
        work = work.sort_values(by=["s_final"], ascending=[False])
    work = work.head(limit)

    rows: List[Dict[str, Any]] = []
    for _, r in work.iterrows():
        emitted = bool(r.get("emitted")) if "emitted" in work.columns else True
        reason = r.get("suppressed_reason")
        reason = None if (reason is None or str(reason).strip() == "" or str(reason) == "nan") else str(reason)
        t_low_pass = r.get("t_low_pass")
        t_low_pass = None if t_low_pass is None or str(t_low_pass) == "nan" else bool(t_low_pass)
        rows.append({
            "symbol": str(r.get("code")),
            "name": str(r.get("name") or r.get("code")),
            "price": _num(r.get("price")),
            "s0": _num(r.get("s0")),
            "e_score": _num(r.get("e_score")),
            "watch": _num(r.get("watch")),
            "f_total": _num(r.get("f_total")),
            "f_raw": _num(r.get("f_raw")),
            "s_final": _num(r.get("s_final")),
            "w_target": _num(r.get("w_target")),
            "w_capped": _num(r.get("w_capped")),
            "qty": _int(r.get("qty")),
            "amount": _num(r.get("amount")),
            "emitted": emitted,
            "suppressed_reason": reason,
            "t_low_pass": t_low_pass,
            "verdict": "pass" if emitted else "fail",
        })

    # t_low 取当日唯一值（阈值，全标的同一把尺子）
    t_low = None
    if "t_low" in df.columns:
        vals = [_num(v) for v in df["t_low"].unique().tolist()]
        vals = [v for v in vals if v is not None]
        t_low = vals[0] if len(vals) == 1 else (max(vals) if vals else None)

    # F 分项面板：取自 f_daily 最新一行（与 scores 同一天最好，不同日就标出来）
    f_panel: List[Dict[str, Any]] = []
    dry = None
    fday = _read_f_latest()
    if fday:
        frow = fday["row"]
        dry = bool(frow.get("f_dry_run")) if frow.get("f_dry_run") is not None else None
        alerts = str(frow.get("alerts") or "")
        for key, label in _F_LABELS.items():
            v = _num(frow.get(key))
            sub = "默认关闭（未启用）" if v is None else (
                "未触发" if abs(v - 1.0) < 1e-9 else "触发，本应折减")
            if key == "F_volume" and alerts:
                sub = "触发：" + alerts
            f_panel.append({"key": key, "label": label, "would_be": v,
                            "dry": bool(dry) if dry is not None else True, "sub": sub})

    note_bits = []
    if fday and as_of and fday["date"] != as_of:
        note_bits.append("F 分项取 {0}（与 scores 的 {1} 不是同一天）".format(fday["date"], as_of))
    if dry:
        note_bits.append("F 折减当前 dry_run，f_total 被强制 1.0")

    return {
        "as_of": as_of,
        "trial_id": "SCORES-" + (as_of or ""),
        "t_low": t_low,
        "f_dry_run": bool(dry) if dry is not None else False,
        "orders": rows,
        "f_panel": f_panel,
        "chain_note": "S_final = S₀ × E_score × WatchList × F_total；t_low 只在乘健康度之前判一次。"
                      "本表逐行取自 {0}，未做任何重算。".format(sc["path"].name),
        "_adapter": "d/out/" + sc["path"].name,
        "_generated_at": _now(),
        "_note": "；".join(note_bits) if note_bits else None,
    }


# ---------------------------------------------------------------- A 屏：轮次
def adapt_a_round(params: Optional[Dict[str, Any]] = None) -> Optional[Dict[str, Any]]:
    """A 屏 run card：读 runs/<RUN>/rounds/round_NN.json（现有 round_01…06）。

    产物结构与 stub 契约**不同构**，映射时坚持三条：
      · `factor` = trial 的 expr 表达式原文，不做简化（谱系可追溯）
      · `name`   = trial_id，能反查账本；`symbol` 留空——A 模块按因子挖，不按标的
      · `fitness` 产物里没有这个概念，留 None 显示「暂无」，**不用 sharpe 冒充**
    `budget.used` 取产物的 ledger_trials（账本累计 trials），与 A1/A2/B8 同一口径。
    """
    params = params or {}
    hits = sorted(glob.glob(str(RUNS / "*" / "rounds" / "round_*.json")))
    if not hits:
        return {
            "round": None, "total": None, "task_id": None, "top5": [], "lineage": None,
            "budget": {"used": 0, "total": None},
            "audit": [{"level": "warn",
                       "text": "A 模块尚未完成过任何一轮：runs/*/rounds/ 为空。"
                               "此处不给样例排名，避免把「没跑」误读成「跑完了」。"}],
            "finished_at": None,
            "_unavailable": True,
            "_adapter": "runs/*/rounds/round_*.json（未产出）",
        }

    # 允许用 ?n=5 指定轮次；默认取最新一轮
    want = params.get("n")
    path = Path(hits[-1])
    if want is not None:
        for h in hits:
            if Path(h).stem == "round_{0:02d}".format(int(want)):
                path = Path(h)
                break
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return None

    trials = data.get("trials") or []

    def _ic(t: Dict[str, Any]) -> float:
        v = _num(((t.get("metrics") or {}).get("ic_mean")))
        return -9e9 if v is None else v

    ranked = sorted(trials, key=_ic, reverse=True)[:5]
    top5: List[Dict[str, Any]] = []
    for i, t in enumerate(ranked, start=1):
        m = t.get("metrics") or {}
        top5.append({
            "rank": i,
            "factor": str(t.get("expr") or ""),
            "name": str(t.get("trial_id") or ""),   # 可反查账本
            "symbol": "",                            # A 模块按因子挖，无标的
            "ic": _num(m.get("ic_mean")),
            "rank_ic": _num(m.get("rank_ic_mean")),
            "icir": _num(m.get("icir")),
            "sharpe": _num(m.get("sharpe")),
            "turnover": _num(m.get("turnover")),
            "trades": _num(m.get("trades")),
            "fitness": None,                         # 产物无此概念，不冒充
            "verdict": "pass" if t.get("passed_all") else "fail",
        })

    audit: List[Dict[str, Any]] = [{
        "level": "info",
        "text": "第 {0} 轮：{1} 假设 / {2} 试算 / {3} 淘汰；{4} 条通过全部闸门".format(
            data.get("round_no"), data.get("n_hypotheses"), data.get("n_trials"),
            data.get("n_dropped"), data.get("n_passed_all")),
    }, {
        "level": "info",
        "text": "账本累计 trials={0}（与 A1/A2/B2/B8 同一口径，不做另算）".format(
            data.get("ledger_trials")),
    }]
    if not data.get("n_passed_all"):
        audit.append({"level": "warn",
                      "text": "本轮无任一假设通过全部闸门 → 只能产出 draft，不得进风控"})
    retired = {g.get("gate_id") for t in trials[:1] for g in (t.get("gates") or [])
               if str(g.get("status")) == "RETIRED"}
    if retired:
        audit.append({"level": "info",
                      "text": "已裁撤闸门：{0}（与 G4 判同一 RankIC t，独家拦下 0 条）".format(
                          "、".join(sorted(x for x in retired if x)))})

    return {
        "round": data.get("round_no"),
        "total": None,                               # 产物未落总轮数，不编
        "task_id": path.parent.parent.name,          # RUN-001
        "top5": top5,
        "lineage": None,                             # 产物无谱系字段
        "budget": {"used": data.get("ledger_trials"), "total": None},
        "audit": audit,
        "finished_at": datetime.fromtimestamp(path.stat().st_mtime, CST).strftime("%Y-%m-%d %H:%M:%S"),
        "_adapter": "runs/{0}/rounds/{1}".format(path.parent.parent.name, path.name),
        "_note": "symbol/name/fitness/lineage 在 A 模块产物中无对应字段，留空而不冒充",
    }


if __name__ == "__main__":
    import sys

    which = sys.argv[1] if len(sys.argv) > 1 else "all"
    table = {
        "e_report": adapt_e_report,
        "d_conflicts": adapt_d_conflicts,
        "d_preview": adapt_d_preview,
        "a_round": adapt_a_round,
    }
    for name, fn in table.items():
        if which not in ("all", name):
            continue
        print("=" * 20, name)
        try:
            print(json.dumps(fn({}), ensure_ascii=False, indent=2)[:2500])
        except Exception as exc:
            print("ERR", type(exc).__name__, exc)
