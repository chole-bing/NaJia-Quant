# -*- coding: utf-8 -*-
"""每日复盘 `daily_review.md`（P-E §七）：固定五节，缺一节不合格。

五节：① 今日盈亏 ② **D 的判断依据**（S₀ → S_final 逐标的推导）③ 数据变化
      ④ 策略健康度 ⑤ 今日待决

第 2 节是本卡的价值所在：没有它，用户永远不知道「今天为什么买了这只、为什么没买那只」。
D 尚未提供 S₀/S_final 时**不编造**：降级为「F 层摘要」并明确标注数据缺口。
"""
from __future__ import annotations

import json
from pathlib import Path

from e.config import CFG, REVIEW_SECTIONS

F_DAILY = CFG.D_OUT / "f_daily.parquet"
BREADTH = CFG.D_OUT / "breadth_daily.parquet"


# ---------------------------------------------------------------- D 侧只读数据
def d_factors(date: str) -> dict | None:
    try:
        import pandas as pd

        if not F_DAILY.exists():
            return None
        df = pd.read_parquet(F_DAILY)
        df["date"] = df["date"].astype(str)
        row = df[df["date"] == date]
        if row.empty:
            return None
        r = row.iloc[-1].to_dict()
        prev = df[df["date"] < date].tail(1)
        r["_prev"] = prev.iloc[-1].to_dict() if not prev.empty else None
        return r
    except Exception as e:  # 只读、可缺，绝不让复盘崩掉
        return {"_error": str(e)}


def d_breadth(date: str) -> dict | None:
    try:
        import pandas as pd

        if not BREADTH.exists():
            return None
        df = pd.read_parquet(BREADTH)
        df["date"] = df["date"].astype(str)
        row = df[df["date"] == date]
        if row.empty:
            return None
        r = row.iloc[-1].to_dict()
        prev = df[df["date"] < date].tail(1)
        r["_prev"] = prev.iloc[-1].to_dict() if not prev.empty else None
        return r
    except Exception:
        return None


def _mk(x) -> dict:
    """D 的 alerts 里同样的字段可能是 dict 也可能是裸字符串，统一成 dict 再取值。"""
    return x if isinstance(x, dict) else {}


def d_alerts(date: str) -> dict | None:
    """D 的三层突变告警（single / cusum / drift）+ tracking + suspect，取 ≤ date 的最新一份。"""
    files = sorted(CFG.D_OUT.glob("alerts_*.json"))
    pick = None
    for f in files:
        m = f.stem.replace("alerts_", "")
        if m.isdigit() and m <= date.replace("-", ""):
            pick = f
    if pick is None:
        return None
    try:
        return json.loads(pick.read_text(encoding="utf-8"))
    except Exception:
        return None


def probe_suspects() -> list[dict]:
    """最近一次源探测里 降级/不可用 的源（作为 §3 的 suspect 清单）。"""
    files = sorted(CFG.D_OUT.glob("probe_*.json"))
    if not files:
        return []
    try:
        payload = json.loads(files[-1].read_text(encoding="utf-8"))
    except Exception:
        return []
    out = []
    for r in payload.get("rows", []):
        if not r.get("available") or r.get("degraded"):
            out.append({"sid": r.get("sid"), "tier": r.get("tier"),
                        "verdict": r.get("verdict"),
                        "note": (r.get("note") or "")[:60]})
    return out


# ---------------------------------------------------------------- 渲染
def _fmt_pct(v, nd=2, sign=True):
    if v is None:
        return "—"
    return f"{v:+.{nd}%}" if sign else f"{v:.{nd}%}"


def _fmt_num(v, nd=2):
    if v is None:
        return "—"
    return f"{v:,.{nd}f}"


def _action_label(t: dict) -> str:
    """把 D 的 decision + side 翻成人话：买 / 卖 / 不买。"""
    if t.get("decision") != "place":
        return "不买/不动"
    return "买入" if t.get("side") == "buy" else "卖出"


def _md_table(head: list[str], rows: list[list]) -> str:
    out = ["| " + " | ".join(head) + " |",
           "|" + "|".join(["---"] * len(head)) + "|"]
    for r in rows:
        out.append("| " + " | ".join("" if c is None else str(c) for c in r) + " |")
    return "\n".join(out)


def _s1_pnl(ctx: dict) -> str:
    m, attr, base = ctx["account_metrics"], ctx["attribution"], ctx["baseline"]
    lines = [f"## 1 今日盈亏", ""]
    lines.append(f"- 已实现盈亏（已平仓、含手续费）：**{m['total_pnl']:+,.2f} 元**")
    lines.append(f"- 已平仓 {m['closed_trades']} 笔 / 成交 {m['trades']} 笔；"
                 f"胜率 {m['win_rate']:.0%}；盈亏比 {_fmt_num(m['profit_factor'])}；"
                 f"手续费合计 {m['fee_total']:,.2f} 元")
    lines.append(f"- 期末权益 {m['equity_end']:,.2f} 元（初始 {CFG.INIT_CAPITAL:,.0f} 元）；"
                 f"与已实现盈亏之差＝未平仓按最近成交价估值的浮盈亏")
    if attr["by_strategy"]:
        rows = [[r["key"], r["n"], f"{r['pnl']:+,.2f}", f"{r['win_rate']:.0%}"]
                for r in attr["by_strategy"]]
        rows.append(["**合计**", sum(r["n"] for r in attr["by_strategy"]),
                     f"{sum(r['pnl'] for r in attr['by_strategy']):+,.2f}", "—"])
        lines += ["", "**各策略贡献**", "", _md_table(["策略", "平仓笔数", "盈亏(元)", "胜率"], rows)]
    else:
        lines += ["", "_今日无已平仓交易（只有未平仓持仓或全部被跳过）_"]
    if base is not None:
        lines += ["", f"- 与基准对比：{CFG.BASELINE_SYMBOL} 区间收益 **{base:+.2%}**；"
                      f"本账户区间收益 "
                      f"{((m['equity_end'] / CFG.INIT_CAPITAL - 1)):+.2%}"]
    else:
        lines += ["", "- 与基准对比：⚠ 基准行情不可取（TDX/parquet 均无 "
                      f"{CFG.BASELINE_SYMBOL}），本节基准栏留空"]
    return "\n".join(lines)


def _s2_decision(ctx: dict) -> str:
    traces = ctx.get("traces") or []
    lines = ["## 2 D 的判断依据（今天为什么买 / 为什么不买）", ""]
    has_trace = any(t.get("s0") is not None and t.get("s_final") is not None
                    for t in traces)
    if not traces:
        lines.append("⚠ 今日没有拿到 D 的 orders（`d/out/orders_*.csv` 不存在），"
                     "本节无法逐标的解释。")
        f = ctx.get("d_f")
        if f and not f.get("_error"):
            lines.append(f"可用信息：F 层 `f_total={f.get('f_total')}`"
                         f"（`f_raw={f.get('f_raw')}`，dry={f.get('f_dry_run')}），"
                         f"触发告警 `{f.get('alerts') or '无'}`。")
        return "\n".join(lines)

    placed = [t for t in traces if t.get("decision") in ("place",)]
    skipped = [t for t in traces if t.get("decision") not in ("place",)]
    filled = [t for t in placed if t.get("fill_status") == "filled"]

    if has_trace:
        rows = []
        for t in placed:
            rows.append([
                t.get("trade_date"), t.get("strategy_id"), t.get("symbol"),
                t.get("side"), _action_label(t),
                f"{t.get('s0'):.2f}" if t.get("s0") is not None else "—",
                f"{t.get('s_final'):.2f}" if t.get("s_final") is not None else "—",
                t.get("top_layer") or "—",
                (t.get("events") or "—"), (t.get("f_factors") or "—"),
                t.get("reason") or "—", t.get("fill_status") or "—",
                t.get("fill_note") or "—",
            ])
        if rows:
            lines.append("**出手的标的**（S₀ → S_final 推导链）：")
            lines.append(_md_table(
                ["日期", "策略", "标的", "方向", "动作", "S₀", "S_final", "主导层",
                 "事件", "F 因子", "D 给的原因", "成交结果", "成交说明"], rows))
        else:
            lines.append("**出手的标的**：今日无出手（全部被 D 判定为不下手）。")
    else:
        lines.append("⚠ D 未提供 `s0 / s_final` 列：本节降级为 F 层摘要（无法逐标的解释传导链）。")
        f = ctx.get("d_f") or {}
        if f:
            lines.append(f"- `f_total={f.get('f_total')}` / `f_raw={f.get('f_raw')}` / "
                         f"dry={f.get('f_dry_run')} / 告警={f.get('alerts') or '无'}")
        if placed:
            rows = [[t.get("trade_date"), t.get("strategy_id"), t.get("symbol"),
                     t.get("reason") or "—", t.get("fill_status") or "—"]
                    for t in placed]
            lines += ["", _md_table(["日期", "策略", "标的", "D 给的原因", "成交结果"], rows)]

    lines += ["", "**一句话解释**："]
    lines.append(f"- 买/卖出手 {len(placed)} 张，实际成交 {len(filled)} 张"
                 f"（未成交原因见「成交结果」列）。")
    if skipped:
        # 真实 D orders 常有数百行「被抑制」，逐条列会把复盘淹没——按原因聚合
        if len(skipped) <= 12:
            lines.append(f"- 明确不买/不动 {len(skipped)} 张，逐条原因：" +
                         "；".join(f"{s['symbol']}→{s.get('reason') or '未写原因'}"
                                  for s in skipped))
        else:
            from collections import Counter

            cnt = Counter((s.get("reason") or "未写原因") for s in skipped)
            lines.append(f"- 明确不买/不动 {len(skipped)} 张，按原因聚合：")
            for why, n in cnt.most_common(8):
                lines.append(f"  - {n} 张：{why[:90]}")
            if len(cnt) > 8:
                lines.append(f"  - 其余 {len(cnt) - 8} 类原因略")
    inferred = [t for t in traces if t.get("side_inferred")]
    if inferred:
        lines.append(f"- ⚠ {len(inferred)} 张订单没有方向列（D 的 gate 一期只出买单），"
                     f"E 按 `buy` 推断；等 D 补 side 列后此推断自动失效。")
    for f in ctx.get("fills") or []:
        lines.append(f"- 成交回填：{f['trade_date']} {f['symbol']} {f['side']} "
                     f"{f['qty']:g} 股 @ {f['price']:.3f}（{f.get('valuation_source')}）")
    return "\n".join(lines)


def _s3_data(ctx: dict) -> str:
    f, b = ctx.get("d_f"), ctx.get("d_b")
    lines = ["## 3 数据变化", ""]
    if f and not f.get("_error"):
        prev = f.get("_prev") or {}
        lines.append(f"- **F 层**（{ctx['date']}）：`f_total={f.get('f_total')}`，"
                     f"`f_raw={f.get('f_raw')}`，dry={f.get('f_dry_run')}；"
                     f"告警 {f.get('alerts_count')} 条：`{f.get('alerts') or '无'}`")
        chg = []
        for k, v in f.items():
            if k.startswith("F_") and k in prev and v is not None and prev.get(k) is not None:
                if abs(float(v) - float(prev[k])) > 1e-9:
                    chg.append(f"{k}: {float(prev[k]):.2f}→{float(v):.2f}")
        lines.append("- F 因子变化：" + ("；".join(chg) if chg else "无变化"))
    else:
        lines.append(f"- F 层数据：⚠ 不可用（{f.get('_error') if f else 'f_daily.parquet 缺失'}）")
    if b:
        prev = b.get("_prev") or {}
        lines.append(f"- **市场宽度**：涨 {b.get('up_cnt')} / 跌 {b.get('down_cnt')} / "
                     f"平 {b.get('flat_cnt')}，涨停 {b.get('limit_up')}、炸板 {b.get('zhaban')}；"
                     f"下跌家数变化 {int(b.get('down_cnt', 0)) - int(prev.get('down_cnt', 0)):+d}")
    suspects = ctx.get("suspects") or []
    al = ctx.get("d_alerts")
    if al:
        hits = al.get("alerts") or []
        lines.append("")
        lines.append(f"- **D 三层突变**（as_of {al.get('as_of')}）：{len(hits)} 条")
        for a in hits[:10]:
            a = _mk(a)
            extra = "".join(f" {k}={a[k]}" for k in ("z", "cusum", "drift") if a.get(k) is not None)
            lines.append(f"  - `{a.get('series') or a.get('name') or '?'}`"
                         f"（{a.get('source_sid') or '—'}）{a.get('type')} "
                         f"{a.get('date')} 值={a.get('value')}{extra}")
        tr = al.get("tracking") or {}
        per = tr.get("per_series") if isinstance(tr, dict) else {}
        track = [(k, _mk(v)) for k, v in (per or {}).items() if _mk(v).get("active")]
        lines.append(f"- **tracking 中**：{len(track)} 个源" +
                     ("：" + "、".join(f"{k}(剩{v.get('remaining_days')}天)" for k, v in track)
                      if track else "（无）"))
        if isinstance(tr, dict) and tr.get("active_days_max") is not None:
            lines.append(f"- tracking 最长剩余天数：{tr['active_days_max']}")
        sus_al = al.get("suspect") or []
        if sus_al:
            lines.append(f"- **D 标 suspect**：{len(sus_al)} 个 —— " +
                         "、".join(str(_mk(s).get("name") or _mk(s).get("source_sid") or s)
                                  for s in sus_al[:8]))
        if al.get("coverage_note"):
            lines.append(f"- 覆盖说明：{al['coverage_note']}")
    else:
        lines.append("- D 三层突变告警：⚠ 未产出 `d/out/alerts_*.json`（该日无突变文件）")
    lines.append("")
    if suspects:
        lines.append("**suspect / 降级源**（不进 D 的折减计算）：")
        for s in suspects[:12]:
            lines.append(f"- `{s['sid']}`（{s['tier']}）{s['verdict']}：{s['note']}")
    else:
        lines.append("- suspect：无（最近一次源探测没有降级/不可用源）")
    lines.append("")
    lines.append("- tracking 状态：F 因子 dry 期内只记录不折减（P0 第 25 项），"
                 "本日不参与权重调整。")
    return "\n".join(lines)


def _s4_health(ctx: dict) -> str:
    entries = ctx["entries"]
    prev = ctx.get("prev_entries") or {}
    lines = ["## 4 策略健康度", ""]
    rows = []
    for e in entries:
        p = prev.get(e["strategy_id"])
        if p is None:
            delta = "新增"
        elif p.get("verdict") != e["verdict"]:
            delta = f"{p['verdict']} → {e['verdict']}"
        else:
            delta = "无变化"
        rows.append([e["strategy_id"], e["verdict"], f"{e['weight_coeff']:.1f}",
                     _fmt_num(e["rolling_ir_20d"]), _fmt_num(e["rolling_ir_60d"]),
                     _fmt_pct(e["mdd_60d"]), e["consecutive_losses"],
                     delta, e["since"], "；".join(e["reasons"])])
    lines.append(_md_table(["策略", "verdict", "权重", "IR₂₀", "IR₆₀", "MDD₆₀",
                            "连亏", "变化", "since", "原因"], rows))
    broke = [e for e in entries if e["verdict"] == "broken"]
    warm = [e for e in entries if e["verdict"] == "warmup"]
    if warm:
        lines += ["", "**冷启动说明**：" + "、".join(
            f"{e['strategy_id']}（{e['reasons'][0]}）" for e in warm) +
            "。冷启动期权重强制 1.0，只记录不降权（P-E §3.1 / T-16）。"]
    if broke:
        lines += ["", "**需人工恢复**：" + "、".join(
            f"{e['strategy_id']}（{e['reasons'][0]}）" for e in broke) +
            "。broken 权重为 0，指标回升也不会自动回升，必须人工 `resume`。"]
    return "\n".join(lines)


def _s5_todo(ctx: dict) -> str:
    ivs, conflicts, raises = ctx.get("interventions") or [], ctx.get("conflicts") or [], \
        ctx.get("raises") or []
    lines = ["## 5 今日待决", ""]
    if ivs:
        lines.append("**待审批干预**（E 只建议，人点批准）：")
        rows = [[iv["id"], iv["strategy_id"], iv["action"],
                 json.dumps(iv["params"], ensure_ascii=False),
                 iv["state"], iv["source_channel"], iv["reason"][:60]]
                for iv in ivs]
        lines += ["", _md_table(["ID", "策略", "动作", "参数", "状态", "来源", "原因"], rows)]
    else:
        lines.append("- 待审批干预：无（本日未触发规则，或全部被护栏拦下，见 suppress 记录）")
    sup = ctx.get("suppressed") or []
    if sup:
        lines.append("- 被护栏拦下：" + "；".join(
            f"{s.get('strategy_id') or s.get('id') or '—'}：{s.get('reason')}" for s in sup))
    lines += ["", f"- 冲突队列：{'、'.join(conflicts) if conflicts else '无（D 未提供冲突/未触发）'}"]
    lines += ["", "**RAISE / 未决项**："]
    for r in raises:
        lines.append(f"- {r}")
    if not raises:
        lines.append("- 无")
    lock = ctx.get("lock") or {}
    lines += ["", f"- 全局锁：{'🔒 生效（自动调参已冻结，信号照常）' if lock.get('global') else '未开启'}"
                  + (f"；原因：{lock.get('reason')}" if lock.get("reason") else "")]
    rec = ctx.get("reconcile")
    if rec:
        state = "✅ 通过" if rec["ok"] else "❌ 未通过 → 已写 reconcile_lock，暂停自动干预"
        lines.append(f"- 每周对账（T-17）：{state}；差异率 {rec['rate']:.2%}"
                     f"（Σ|paper−csv| {rec['numerator']:g} / Σcsv {rec['denominator']:g}，"
                     f"阈值 {rec['tolerance']:.0%}）")
        if not rec["ok"]:
            diff = {s: (rec["paper_qty"].get(s, 0), rec["csv_qty"].get(s, 0))
                    for s in set(rec["paper_qty"]) | set(rec["csv_qty"])
                    if abs(rec["paper_qty"].get(s, 0) - rec["csv_qty"].get(s, 0)) > 0}
            lines.append(f"  - 差异标的（paper / csv）：" +
                         "；".join(f"{s} {v[0]:g}/{v[1]:g}" for s, v in list(diff.items())[:10]))
            lines.append("  - 待人工确认后以 csv 为基线重建 paper 持仓，再解除 reconcile_lock")
    return "\n".join(lines)


def render(ctx: dict) -> str:
    head = [f"# 每日复盘 {ctx['date']} · 账户 `{ctx['account']}`", "",
            f"> 生成时间：{ctx.get('generated_at', '')}　|　"
            f"数据：paper={ctx['ingest']['paper']} csv={ctx['ingest']['csv']} "
            f"ocr={ctx['ingest']['ocr']}，去重后 {ctx['ingest']['kept']} 笔"
            f"（OCR 仅审计，不参与指标与干预）", ""]
    body = [_s1_pnl(ctx), _s2_decision(ctx), _s3_data(ctx), _s4_health(ctx), _s5_todo(ctx)]
    text = "\n\n".join(["\n".join(head)] + body) + "\n"
    # 自检：五节必须齐全（缺一节不合格）
    missing = [s for s in REVIEW_SECTIONS if f"## {REVIEW_SECTIONS.index(s) + 1} {s}" not in text]
    if missing:
        raise AssertionError(f"E_REVIEW_INCOMPLETE: 缺节 {missing}")
    return text


def write(path: Path, ctx: dict) -> str:
    text = render(ctx)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    return text
