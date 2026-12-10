"""展示层（presenter）—— 全项目**唯一**允许做 ×100 换算的位置。

依据 P0 公共宪法 §2 第 1 项：
    t_low 叠加门槛 = 26（显示）/ 0.26（存储 0–1）
    全链路内部只用 0–1；「×100 只允许出现在 ui/presenter.py，其余任何位置出现即 FAIL」

因此本模块的职责边界很硬：
  1. 把后端 / stub 给的 0–1 比值、金额、手数，转成人能读的展示串（唯一做 ×100 的地方）
  2. 把枚举 value 映射成中文 label 与徽章语义（页面里不许写死枚举）
  3. 缺字段一律给 None，由前端统一显示「暂无」；**不做任何业务计算**

业务判定（如 S_final >= t_low、五项闸门是否全过、三重校验是否通过）
全部在上游算完，本模块只负责"怎么显示"，不负责"算得对不对"。
"""

from __future__ import annotations

import json
from typing import Any, Dict, Iterable, List, Optional

DASH = "暂无"

# --------------------------------------------------------------------------
# 基础格式化
# --------------------------------------------------------------------------


def pct(x: Any, digits: int = 2, signed: bool = False) -> Optional[str]:
    """0–1 比值 → 百分比展示串。**唯一的 ×100 换算点。**"""
    try:
        v = float(x)
    except (TypeError, ValueError):
        return None
    scaled = v * 100  # ← 宪法 §2 第 1 项：这里允许 ×100
    if signed:
        return f"{scaled:+.{digits}f}%"
    return f"{scaled:.{digits}f}%"


def pct_num(x: Any, digits: int = 2) -> Optional[float]:
    """0–1 比值 → 百分点数值（给需要参与比较/画图的调用方，不是给人看的串）。

    为什么要有这个函数（2026-12-03 第 内部轮次 A8 判红后补）：
      `ui/api/exposure_api.py` 里直接写了 `round(eff * 100, 2)` 三处，被 A8 判「量纲泄漏」。
      那不是误报——宪法 §2 写着「×100 只允许出现在 ui/presenter.py」，
      而敞口是 0–1 比值，×100 是展示换算，确实该在这一层做。

      但调用方（接口/页面/控制组）需要的是**能参与算术的百分点数值**，
      不是 `pct()` 返回的 `"29.89%"` 字符串。所以补一个数值版：
      换算仍然只在本文件发生，调用方不再各写一遍 ×100。

    与 pct() 的分工：
      pct()      → 给人看的串（"29.89%"），带 % 号和正负号
      pct_num()  → 给机器算的数（29.89），可比较、可插表、可断言
    """
    try:
        v = float(x)
    except (TypeError, ValueError):
        return None
    return round(v * 100, digits)  # ← 宪法 §2 第 1 项：×100 只在本文件


def score100(t_low: Any) -> Optional[str]:
    """t_low 存储值 0.26 → 界面「26 分」。**唯一的 t_low ×100 换算点。**"""
    try:
        v = float(t_low)
    except (TypeError, ValueError):
        return None
    return f"{v * 100:.0f} 分"  # ← 0.26 → 26


def num(x: Any, digits: int = 2) -> Optional[str]:
    try:
        return f"{float(x):.{digits}f}"
    except (TypeError, ValueError):
        return None


def money(x: Any) -> Optional[str]:
    """金额：千分位 + 2 位小数 + 元。"""
    try:
        return f"{float(x):,.2f} 元"
    except (TypeError, ValueError):
        return None


def money_signed(x: Any) -> Optional[str]:
    """金额（带正号）：盈亏专用，正数补 +。

    **不改 money()**：E 屏等处依赖它不带号的行为，改了会连带变样。
    """
    try:
        return f"{float(x):+,.2f} 元"
    except (TypeError, ValueError):
        return None


# 策略健康判级标签（health_report 的 verdict）。
# 注意：ENUMS["verdict"] 是另一套（pass/fail/suspect/pending/invalid），
# 语义完全不同，**不能复用**，否则会把 healthy 显示成「待定」。
HEALTH_LABEL = {"healthy": "健康", "watch": "观察", "degraded": "降级",
                "broken": "已破", "warmup": "预热"}
HEALTH_ORDER = ("healthy", "watch", "degraded", "broken", "warmup")


def integer(x: Any) -> Optional[str]:
    try:
        return f"{int(x):,}"
    except (TypeError, ValueError):
        return None


def text(x: Any) -> Optional[str]:
    if x is None or x == "":
        return None
    return str(x)


def bar(part: Any, total: Any) -> Optional[float]:
    """进度条宽度（0–100，给 CSS width 用）。这是布局量，不是业务量。"""
    try:
        p, t = float(part), float(total)
    except (TypeError, ValueError):
        return None
    if t <= 0:
        return None
    return round(max(0.0, min(1.0, p / t)) * 100, 1)


def _enum_map(enums: Dict[str, Any], key: str) -> Dict[str, Dict[str, Any]]:
    out: Dict[str, Dict[str, Any]] = {}
    for item in (enums or {}).get(key) or []:
        if isinstance(item, dict) and "value" in item:
            out[str(item["value"])] = item
    return out


def label(enums: Dict[str, Any], key: str, value: Any) -> Optional[str]:
    if value is None or value == "":
        return None
    item = _enum_map(enums, key).get(str(value))
    return (item or {}).get("label") or str(value)


def badge(enums: Dict[str, Any], value: Any) -> Optional[str]:
    """状态徽章语义键：draft 绿 / official 蓝 / pending 黄 / frozen 红。"""
    if value is None or value == "":
        return None
    item = _enum_map(enums, "status").get(str(value))
    return (item or {}).get("badge") or "plain"


def _fmt_by(kind: Optional[str], value: Any) -> Optional[str]:
    if kind == "pct":
        return pct(value)
    if kind == "pct_signed":
        return pct(value, signed=True)
    if kind == "score100":
        return score100(value)
    if kind == "money":
        return money(value)
    if kind == "int":
        return integer(value)
    if kind == "num2":
        return num(value, 2)
    if kind == "num3":
        return num(value, 3)
    if kind is None:
        return text(value)
    return text(value)


# --------------------------------------------------------------------------
# 各端点
# --------------------------------------------------------------------------


def present_meta_enums(data: Dict[str, Any], enums: Dict[str, Any]) -> Dict[str, Any]:
    data = dict(data or {})
    data["count"] = len(data.get("enums") or {})
    return data


def present_meta_health(data: Dict[str, Any], enums: Dict[str, Any]) -> Dict[str, Any]:
    return dict(data or {})


def _shape_today(t: Dict[str, Any]) -> Dict[str, Any]:
    """总览屏「今日」区块的展示层整形（15 号任务书 P0-3）。

    输入是 api/overview_today.py 的契约结构（pending / demo / ok 三态同形），
    输出在原字段上**追加** *_disp，前端只渲染 *_disp，不自己算百分比、不自己拼千分位。
    任何一块结构缺失都不抛错 —— 页面宁可少显示，也不能白屏。
    """
    if not isinstance(t, dict):
        return t
    t = dict(t)

    pnl = dict(t.get("pnl") or {})
    for acc in ("sim", "live"):
        p = dict(pnl.get(acc) or {})
        p["amount_disp"] = money_signed(p.get("amount"))
        p["pct_disp"] = pct(p.get("pct"), signed=True)
        p["equity_disp"] = money(p.get("equity"))
        p["cum_amount_disp"] = money_signed(p.get("cum_amount"))
        p["cum_pct_disp"] = pct(p.get("cum_pct"), signed=True)
        p["fee_disp"] = money(p.get("fee"))
        try:
            v = float(p.get("amount"))
            p["tone"] = "num-up" if v > 0 else ("num-down" if v < 0 else "num-flat")
        except (TypeError, ValueError):
            p["tone"] = "num-flat"
        pnl[acc] = p
    t["pnl"] = pnl

    strat = dict(t.get("strategy") or {})
    for acc in ("sim", "live"):
        s = dict(strat.get(acc) or {})
        s["total_disp"] = integer(s.get("total"))
        by = s.get("by_verdict") or {}
        parts = []
        for k in HEALTH_ORDER:
            n = by.get(k)
            if n:
                parts.append("{0} {1}".format(HEALTH_LABEL.get(k, k), n))
        for k, n in by.items():                       # 未知判级也照显，不吞掉
            if k not in HEALTH_LABEL and n:
                parts.append("{0} {1}".format(k, n))
        s["dist_text"] = " · ".join(parts) if parts else None
        s["exposure_disp"] = pct(s.get("exposure"))
        s["mdd_disp"] = pct(s.get("mdd"), signed=True)
        strat[acc] = s
    for a in strat.get("attention") or []:
        a["verdict_label"] = HEALTH_LABEL.get(a.get("verdict"), a.get("verdict"))
    t["strategy"] = strat

    mkt = dict(t.get("market") or {})
    br = dict(mkt.get("breadth") or {})
    for k in ("up", "down", "flat", "total", "limit_up", "zhaban"):
        br[k + "_disp"] = integer(br.get(k))
    br["up_ratio_disp"] = pct(br.get("up_ratio"))
    br["zhaban_ratio_disp"] = pct(br.get("zhaban_ratio"))
    mkt["breadth"] = br
    ff = dict(mkt.get("f_factors") or {})
    ff["covered_disp"] = integer(ff.get("covered"))
    ff["universe_disp"] = integer(ff.get("universe"))
    ff["summary"] = ("{0}/{1} 有效".format(ff["covered_disp"], ff["universe_disp"])
                     if ff.get("covered_disp") and ff.get("universe_disp") else None)
    mkt["f_factors"] = ff
    mkt["f_total_disp"] = num(mkt.get("f_total"), 2)
    mkt["f_raw_disp"] = num(mkt.get("f_raw"), 2)
    t["market"] = mkt

    return t


def present_overview(data: Dict[str, Any], enums: Dict[str, Any]) -> Dict[str, Any]:
    d = dict(data or {})

    cards: List[Dict[str, Any]] = []
    for c in d.get("cards") or []:
        c = dict(c)
        # 适配器已经算好显示串的，不再覆盖（2026-11-20）：
        # 有的指标是「1318 / 4136」这种组合值、或「-29.89 元（滞后 3 天）」这种带口径的值，
        # 单靠 (fmt, value) 表达不出来。原来这里无条件覆盖，会把它们抹成 null，
        # 页面就显示「暂无」——数据明明读到了却像没读到。
        if c.get("disp") is None:
            c["disp"] = _fmt_by(c.get("fmt"), c.get("value"))
        c["unit"] = c.get("unit") or ""
        cards.append(c)
    d["cards"] = cards

    market: List[Dict[str, Any]] = []
    for m in d.get("market") or []:
        m = dict(m)
        # 同上：适配器给了 disp_last / disp_chg / tone 就尊重，不覆盖。
        if m.get("disp_last") is None:
            m["disp_last"] = num(m.get("last"), m.get("digits", 3))
        if m.get("disp_chg") is None:
            m["disp_chg"] = pct(m.get("chg"), signed=True)
        if m.get("tone") is None:
            try:
                v = float(m.get("chg"))
                m["tone"] = "num-up" if v > 0 else ("num-down" if v < 0 else "num-flat")
            except (TypeError, ValueError):
                m["tone"] = "num-flat"
        market.append(m)
    d["market"] = market

    stages: List[Dict[str, Any]] = []
    for s in d.get("pipeline") or []:
        s = dict(s)
        s["status_label"] = label(enums, "status", s.get("status"))
        s["status_badge"] = badge(enums, s.get("status"))
        if s.get("progress") is not None:
            s["bar"] = bar(s.get("progress"), s.get("progress_total"))
            s["progress_disp"] = integer(s.get("progress"))
            s["progress_total_disp"] = integer(s.get("progress_total"))
        stages.append(s)
    d["pipeline"] = stages

    alerts: List[Dict[str, Any]] = []
    for a in d.get("alerts") or []:
        a = dict(a)
        a["level_label"] = label(enums, "alert_level", a.get("level"))
        alerts.append(a)
    d["alerts"] = alerts
    d["alert_count_disp"] = integer(d.get("alert_count"))
    d["today"] = _shape_today(d.get("today"))
    return d


def present_a_tasks(data: Dict[str, Any], enums: Dict[str, Any]) -> Dict[str, Any]:
    d = dict(data or {})
    tasks: List[Dict[str, Any]] = []
    for t in d.get("tasks") or []:
        t = dict(t)
        t["status_label"] = label(enums, "status", t.get("status"))
        t["status_badge"] = badge(enums, t.get("status"))
        t["strategy_type_label"] = label(enums, "strategy_type", t.get("strategy_type"))
        pr = t.get("progress") or {}
        t["bar"] = bar(pr.get("round"), pr.get("total"))
        t["round_disp"] = integer(pr.get("round"))
        t["total_disp"] = integer(pr.get("total"))
        t["used_backtests_disp"] = integer(pr.get("used_backtests"))
        t["budget_disp"] = integer(pr.get("budget"))
        tasks.append(t)
    d["tasks"] = tasks
    d["budget_disp"] = integer((d.get("budget") or {}).get("left"))
    return d


def present_a_form(data: Dict[str, Any], enums: Dict[str, Any]) -> Dict[str, Any]:
    d = dict(data or {})
    groups: List[Dict[str, Any]] = []
    for g in d.get("groups") or []:
        g = dict(g)
        fields: List[Dict[str, Any]] = []
        for f in g.get("fields") or []:
            f = dict(f)
            f["disp"] = _fmt_by(f.get("fmt"), f.get("value"))
            f["enum_label"] = label(enums, f.get("enum"), f.get("value")) if f.get("enum") else None
            fields.append(f)
        g["fields"] = fields
        groups.append(g)
    d["groups"] = groups
    return d


def present_a_task(data: Dict[str, Any], enums: Dict[str, Any]) -> Dict[str, Any]:
    if not isinstance(data, dict) or not data:
        return {}
    return present_a_tasks({"tasks": [data]}, enums)["tasks"][0]


def present_a_run(data: Dict[str, Any], enums: Dict[str, Any]) -> Dict[str, Any]:
    d = dict(data or {})
    d["status_label"] = label(enums, "status", d.get("state"))
    d["status_badge"] = badge(enums, d.get("state"))
    d["bar"] = bar(d.get("round"), d.get("total"))
    d["round_disp"] = integer(d.get("round"))
    d["total_disp"] = integer(d.get("total"))
    d["used_backtests_disp"] = integer(d.get("used_backtests"))
    d["budget_total_disp"] = integer(d.get("budget_total"))
    return d


def present_a_round(data: Dict[str, Any], enums: Dict[str, Any]) -> Dict[str, Any]:
    d = dict(data or {})
    rows: List[Dict[str, Any]] = []
    for r in d.get("top5") or []:
        r = dict(r)
        r["ic_disp"] = num(r.get("ic"), 4)
        r["fitness_disp"] = num(r.get("fitness"), 3)
        r["verdict_label"] = label(enums, "verdict", r.get("verdict"))
        rows.append(r)
    d["top5"] = rows
    b = dict(d.get("budget") or {})
    b["used_disp"] = integer(b.get("used"))
    b["total_disp"] = integer(b.get("total"))
    d["budget"] = b
    audit: List[Dict[str, Any]] = []
    for a in d.get("audit") or []:
        a = dict(a)
        a["level_label"] = label(enums, "alert_level", a.get("level"))
        audit.append(a)
    d["audit"] = audit
    d["round_disp"] = integer(d.get("round"))
    # 前端 mining.html 用 d.total_disp 显示「第 N/M 轮」。此前只转 round_disp，
    # total_disp 恒 undefined，页面显示成「第 6 / undefined 轮」——补上这一行。
    d["total_disp"] = integer(d.get("total"))
    return d


def present_a_stop(data: Dict[str, Any], enums: Dict[str, Any]) -> Dict[str, Any]:
    d = dict(data or {})
    d["status_label"] = label(enums, "status", d.get("state"))
    d["status_badge"] = badge(enums, d.get("state"))
    return d


def present_a_finalize(data: Dict[str, Any], enums: Dict[str, Any]) -> Dict[str, Any]:
    d = dict(data or {})
    gates: List[Dict[str, Any]] = []
    for g in d.get("gates") or []:
        g = dict(g)
        g["value_disp"] = _fmt_by(g.get("fmt"), g.get("value"))
        g["threshold_disp"] = _fmt_by(g.get("fmt"), g.get("threshold"))
        gates.append(g)
    d["gates"] = gates
    d["rank_label"] = label(enums, "rank", d.get("rank"))
    d["rank_badge"] = badge(enums, "draft" if d.get("rank") == "draft" else d.get("rank"))
    d["package_id"] = text(d.get("package_id"))
    return d


def _code_lines(lines: Iterable[Any]) -> List[Dict[str, Any]]:
    out: List[Dict[str, Any]] = []
    for i, ln in enumerate(lines or []):
        if isinstance(ln, dict):
            item = dict(ln)
            item["n"] = i + 1
        else:
            item = {"n": i + 1, "text": str(ln)}
        out.append(item)
    return out


def present_b_parse(data: Dict[str, Any], enums: Dict[str, Any]) -> Dict[str, Any]:
    d = dict(data or {})
    d["lines"] = _code_lines(d.get("formula_lines"))
    d["errors"] = [dict(e) for e in (d.get("errors") or [])]
    d["buy"] = [dict(x) for x in (d.get("buy") or [])]
    d["sell"] = [dict(x) for x in (d.get("sell") or [])]
    d["vars"] = [dict(x) for x in (d.get("vars") or [])]
    d["error_count_disp"] = integer(len(d["errors"]))
    return d


def present_b_translate(data: Dict[str, Any], enums: Dict[str, Any]) -> Dict[str, Any]:
    d = dict(data or {})
    d["lines"] = _code_lines(d.get("code"))
    d["unsupported"] = [dict(x) for x in (d.get("unsupported") or [])]
    return d


def present_b_verify(data: Dict[str, Any], enums: Dict[str, Any]) -> Dict[str, Any]:
    d = dict(data or {})
    m = dict(d.get("metrics") or {})
    m["return_disp"] = pct(m.get("return"), signed=True)
    m["sharpe_disp"] = num(m.get("sharpe"), 2)
    m["mdd_disp"] = pct(m.get("mdd"), signed=True)
    m["win_rate_disp"] = pct(m.get("win_rate"))
    d["metrics"] = m
    d["verdict_label"] = label(enums, "verdict", d.get("verdict"))
    return d


def present_b_report(data: Dict[str, Any], enums: Dict[str, Any]) -> Dict[str, Any]:
    d = dict(data or {})
    items: List[Dict[str, Any]] = []
    for it in d.get("items") or []:
        it = dict(it)
        it["tdx_disp"] = _fmt_by(it.get("fmt"), it.get("tdx"))
        it["kh_disp"] = _fmt_by(it.get("fmt"), it.get("kh"))
        items.append(it)
    d["items"] = items
    d["pass_rate_disp"] = pct(d.get("pass_rate"))
    d["diff_count_disp"] = integer(sum(1 for it in items if not it.get("same")))
    return d


def present_b_grid(data: Dict[str, Any], enums: Dict[str, Any]) -> Dict[str, Any]:
    d = dict(data or {})
    d["count_disp"] = integer(d.get("count"))
    trials: List[Dict[str, Any]] = []
    for t in d.get("trials") or []:
        t = dict(t)
        t["params_disp"] = " · ".join(f"{k}={v}" for k, v in (t.get("params") or {}).items())
        trials.append(t)
    d["trials"] = trials
    return d


def present_b_package(data: Dict[str, Any], enums: Dict[str, Any]) -> Dict[str, Any]:
    d = dict(data or {})
    d["rank_label"] = label(enums, "rank", d.get("rank"))
    d["rank_badge"] = badge(enums, "official" if d.get("rank") == "official" else d.get("rank"))
    d["pass_rate_disp"] = pct(d.get("pass_rate"))
    return d


def present_c_types(data: Dict[str, Any], enums: Dict[str, Any]) -> Dict[str, Any]:
    d = dict(data or {})
    types: List[Dict[str, Any]] = []
    for t in d.get("types") or []:
        t = dict(t)
        t["label"] = t.get("label") or label(enums, "strategy_type", t.get("value"))
        types.append(t)
    d["types"] = types
    return d


def present_c_template(data: Dict[str, Any], enums: Dict[str, Any]) -> Dict[str, Any]:
    d = dict(data or {})
    d["index_disp"] = integer(d.get("index"))
    d["total_disp"] = integer(d.get("total"))
    q = dict(d.get("question") or {})
    q["options"] = [dict(o) for o in (q.get("options") or [])]
    d["question"] = q
    d["progress_disp"] = f"共 {integer(d.get('total')) or DASH} 问 · 第 {integer((d.get('index') or 0) + 1) or DASH} 问"
    return d


def present_c_answer(data: Dict[str, Any], enums: Dict[str, Any]) -> Dict[str, Any]:
    d = dict(data or {})
    d["index_disp"] = integer(d.get("index"))
    d["total_disp"] = integer(d.get("total"))
    d["answered_disp"] = integer(len(d.get("answered") or []))
    q = dict(d.get("next") or {})
    q["options"] = [dict(o) for o in (q.get("options") or [])]
    d["next"] = q if q.get("id") else None
    return d


def present_c_preview(data: Dict[str, Any], enums: Dict[str, Any]) -> Dict[str, Any]:
    d = dict(data or {})
    cfg = d.get("config_json")
    if cfg is not None:
        d["config_pretty"] = json.dumps(cfg, ensure_ascii=False, indent=2)
    else:
        d["config_pretty"] = None
    d["code_lines"] = _code_lines(d.get("code"))
    d["field_map"] = [dict(x) for x in (d.get("field_map") or [])]
    return d


def present_c_finalize(data: Dict[str, Any], enums: Dict[str, Any]) -> Dict[str, Any]:
    d = dict(data or {})
    d["rank_label"] = label(enums, "rank", d.get("rank"))
    d["rank_badge"] = badge(enums, d.get("rank"))
    return d


def present_c_mode(data: Dict[str, Any], enums: Dict[str, Any]) -> Dict[str, Any]:
    d = dict(data or {})
    d["mode_label"] = label(enums, "mode", d.get("mode"))
    return d


def present_c_draft(data: Dict[str, Any], enums: Dict[str, Any]) -> Dict[str, Any]:
    d = dict(data or {})
    d["rank_label"] = label(enums, "rank", d.get("rank"))
    d["rank_badge"] = badge(enums, "draft")
    return d


def _present_d_panels(d: Dict[str, Any], enums: Dict[str, Any]) -> List[Dict[str, Any]]:
    out: List[Dict[str, Any]] = []
    for g in d.get("groups") or []:
        g = dict(g)
        params: List[Dict[str, Any]] = []
        for p in g.get("params") or []:
            p = dict(p)
            p["disp"] = _fmt_by(p.get("fmt"), p.get("value"))
            p["tier_label"] = "已定" if p.get("tier") == "fixed" else "建议"
            params.append(p)
        g["params"] = params
        out.append(g)
    return out


def present_d_config(data: Dict[str, Any], enums: Dict[str, Any]) -> Dict[str, Any]:
    d = dict(data or {})
    d["groups"] = _present_d_panels(d, enums)
    d["t_low_disp"] = score100((d.get("t_low") if "t_low" in d else (d.get("thresholds") or {}).get("t_low")))
    d["f_dry_run"] = bool(d.get("f_dry_run"))
    d["updated_at"] = text(d.get("updated_at"))
    return d


def present_d_config_save(data: Dict[str, Any], enums: Dict[str, Any]) -> Dict[str, Any]:
    d = dict(data or {})
    d["trial_id"] = text(d.get("trial_id"))
    d["impacts"] = [dict(x) for x in (d.get("impacts") or [])]
    d["errors"] = [dict(x) for x in (d.get("errors") or [])]
    return d


def present_d_preview(data: Dict[str, Any], enums: Dict[str, Any]) -> Dict[str, Any]:
    d = dict(data or {})
    d["t_low_disp"] = score100(d.get("t_low"))
    d["f_dry_run"] = bool(d.get("f_dry_run"))
    rows: List[Dict[str, Any]] = []
    for r in d.get("orders") or []:
        r = dict(r)
        r["s0_disp"] = num(r.get("s0"), 3)
        r["e_score_disp"] = num(r.get("e_score"), 3)
        r["watch_disp"] = num(r.get("watch"), 2)
        r["f_total_disp"] = num(r.get("f_total"), 3)
        r["s_final_disp"] = num(r.get("s_final"), 3)
        r["w_target_disp"] = num(r.get("w_target"), 3)
        r["w_capped_disp"] = num(r.get("w_capped"), 3)
        r["qty_disp"] = integer(r.get("qty"))
        r["amount_disp"] = money(r.get("amount"))
        r["price_disp"] = num(r.get("price"), 3)
        r["verdict_label"] = label(enums, "verdict", r.get("verdict"))
        rows.append(r)
    d["orders"] = rows
    panel: List[Dict[str, Any]] = []
    for f in d.get("f_panel") or []:
        f = dict(f)
        wb = f.get("would_be")
        if f.get("dry"):
            f["note"] = f"本应触发 ×{num(wb, 2) or DASH}，当前 dry 不生效"
        else:
            f["note"] = f"已生效：×{num(wb, 2) or DASH}"
        f["would_be_disp"] = num(wb, 2)
        panel.append(f)
    d["f_panel"] = panel
    return d


def present_d_orders(data: Dict[str, Any], enums: Dict[str, Any]) -> Dict[str, Any]:
    d = dict(data or {})
    rows: List[Dict[str, Any]] = []
    for r in d.get("orders") or []:
        r = dict(r)
        r["amount_disp"] = money(r.get("amount"))
        r["qty_disp"] = integer(r.get("qty"))
        r["price_disp"] = num(r.get("price"), 3)
        r["w_capped_disp"] = num(r.get("w_capped"), 3)
        r["side_label"] = label(enums, "side", r.get("side"))
        rows.append(r)
    d["orders"] = rows
    sup: List[Dict[str, Any]] = []
    for s in d.get("suppressed") or []:
        s = dict(s)
        s["amount_disp"] = money(s.get("amount"))
        s["qty_disp"] = integer(s.get("qty"))
        sup.append(s)
    d["suppressed"] = sup
    d["emitted_count_disp"] = integer(d.get("emitted_count"))
    d["suppressed_count_disp"] = integer(d.get("suppressed_count"))
    d["total_amount_disp"] = money(d.get("total_amount"))
    return d


def present_d_conflicts(data: Dict[str, Any], enums: Dict[str, Any]) -> Dict[str, Any]:
    d = dict(data or {})
    rows: List[Dict[str, Any]] = []
    for c in d.get("conflicts") or []:
        c = dict(c)
        c["a_score_disp"] = num(c.get("a_score"), 3)
        c["b_score_disp"] = num(c.get("b_score"), 3)
        c["verdict_label"] = label(enums, "verdict", c.get("verdict"))
        rows.append(c)
    d["conflicts"] = rows
    d["count_disp"] = integer(len(rows))
    return d


def present_d_liquidate(data: Dict[str, Any], enums: Dict[str, Any]) -> Dict[str, Any]:
    d = dict(data or {})
    impact: List[Dict[str, Any]] = []
    for x in d.get("impact") or []:
        x = dict(x)
        x["qty_disp"] = integer(x.get("qty"))
        x["amount_disp"] = money(x.get("amount"))
        impact.append(x)
    d["impact"] = impact
    d["errors"] = [dict(x) for x in (d.get("errors") or [])]
    return d


def present_e_import(data: Dict[str, Any], enums: Dict[str, Any]) -> Dict[str, Any]:
    d = dict(data or {})
    d["channel_label"] = label(enums, "channel", d.get("channel"))
    d["rows_disp"] = integer(d.get("rows"))
    d["strategies_disp"] = integer(d.get("strategies"))
    d["interventions_disp"] = integer(d.get("interventions_triggered"))
    per = d.get("period") or {}
    d["period_start"] = text(per.get("start"))
    d["period_end"] = text(per.get("end"))
    d["dropped_disp"] = integer(d.get("dropped"))
    return d


def present_e_report(data: Dict[str, Any], enums: Dict[str, Any]) -> Dict[str, Any]:
    d = dict(data or {})
    nav: List[Dict[str, Any]] = []
    for p in d.get("nav") or []:
        p = dict(p)
        p["sim_disp"] = num(p.get("sim"), 4)
        p["live_disp"] = num(p.get("live"), 4)
        nav.append(p)
    d["nav"] = nav

    out_sum: Dict[str, Any] = {}
    for k in ("sim", "live"):
        s = dict((d.get("summary") or {}).get(k) or {})
        s["return_disp"] = pct(s.get("return"), signed=True)
        s["win_rate_disp"] = pct(s.get("win_rate"))
        s["mdd_disp"] = pct(s.get("mdd"), signed=True)
        s["pl_ratio_disp"] = num(s.get("pl_ratio"), 2)
        s["trades_disp"] = integer(s.get("trades"))
        out_sum[k] = s
    d["summary"] = out_sum
    # 内部编号 08/B：账本透支时三项指标不可用，前端按此标记置灰（数值本身不改、不编）
    aw = dict(d.get("accounting_warning") or {})
    aw["overdrawn"] = bool(aw.get("overdrawn"))
    aw["cum_buy_disp"] = aw.get("cum_buy_disp")
    aw["capital_disp"] = aw.get("capital_disp")
    d["accounting_warning"] = aw
    for s in out_sum.values():
        s["metrics_usable"] = not aw["overdrawn"]
        s["unavailable_reason"] = aw.get("note") or ""

    iv: Dict[str, Any] = {}
    for k in ("interventions", "pending"):
        iv[k] = integer((d.get("counts") or {}).get(k))
    d["counts_disp"] = iv
    d["lock_note"] = text(d.get("lock_note"))
    return d


def present_e_interventions(data: Dict[str, Any], enums: Dict[str, Any]) -> Dict[str, Any]:
    d = dict(data or {})
    rows: List[Dict[str, Any]] = []
    for it in d.get("queue") or []:
        it = dict(it)
        it["channel_label"] = label(enums, "channel", it.get("source_channel"))
        it["status_label"] = label(enums, "status", it.get("status"))
        it["status_badge"] = badge(enums, it.get("status"))
        cool = dict(it.get("cooling") or {})
        cool["elapsed_disp"] = integer(cool.get("elapsed"))
        cool["need_disp"] = integer(cool.get("need"))
        it["cooling"] = cool
        quota = dict(it.get("quota") or {})
        quota["used_disp"] = integer(quota.get("used"))
        quota["limit_disp"] = integer(quota.get("limit"))
        it["quota"] = quota
        rows.append(it)
    d["queue"] = rows
    d["count_disp"] = integer(len(rows))
    d["locked"] = bool(d.get("locked"))
    return d


def present_e_approve(data: Dict[str, Any], enums: Dict[str, Any]) -> Dict[str, Any]:
    d = dict(data or {})
    d["checks"] = [dict(x) for x in (d.get("checks") or [])]
    d["missing"] = [dict(x) for x in (d.get("missing") or [])]
    return d


def present_e_lock(data: Dict[str, Any], enums: Dict[str, Any]) -> Dict[str, Any]:
    d = dict(data or {})
    d["locked"] = bool(d.get("locked"))
    d["note"] = text(d.get("note"))
    return d


# --------------------------------------------------------------------------
# 路由 → presenter 映射
# --------------------------------------------------------------------------

PRESENTERS = {
    "meta/enums": present_meta_enums,
    "meta/health": present_meta_health,
    "overview": present_overview,
    "a/tasks": present_a_tasks,
    "a/form": present_a_form,
    "a/task": present_a_task,
    "a/run": present_a_run,
    "a/round": present_a_round,
    "a/stop": present_a_stop,
    "a/finalize": present_a_finalize,
    "b/parse": present_b_parse,
    "b/translate": present_b_translate,
    "b/verify": present_b_verify,
    "b/report": present_b_report,
    "b/grid": present_b_grid,
    "b/package": present_b_package,
    "c/types": present_c_types,
    "c/template": present_c_template,
    "c/answer": present_c_answer,
    "c/preview": present_c_preview,
    "c/finalize": present_c_finalize,
    "c/mode": present_c_mode,
    "c/draft": present_c_draft,
    "d/config": present_d_config,
    "d/config_save": present_d_config_save,
    "d/preview": present_d_preview,
    "d/orders": present_d_orders,
    "d/conflicts": present_d_conflicts,
    "d/liquidate": present_d_liquidate,
    "e/import": present_e_import,
    "e/report": present_e_report,
    "e/interventions": present_e_interventions,
    "e/approve": present_e_approve,
    "e/lock": present_e_lock,
}


def present(key: str, data: Any, enums: Optional[Dict[str, Any]] = None) -> Any:
    """入口：找不到 presenter 就原样返回（只有 /api/meta/* 会走到）。"""
    fn = PRESENTERS.get(key)
    if not fn:
        return data
    try:
        return fn(data or {}, enums or {})
    except Exception as exc:  # 展示层不许把整页打崩
        out = dict(data or {}) if isinstance(data, dict) else {"raw": data}
        out["_present_error"] = f"{type(exc).__name__}: {exc}"
        return out
