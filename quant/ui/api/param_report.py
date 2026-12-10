"""dsh 参数改动的详细分析报告（人工确认前的检阅材料）。

为什么单独一个模块：
    写盘是机械的（备份/改写/校验/回滚），但"改这个参数到底会发生什么"不是机械的。
    用户要求「详细分析报告 + 必须人工确定检查检阅」，意味着报告的职责是
    让人在**点确认之前**能判断该不该批，而不是事后解释为什么变了。

报告回答四件事（对应界面上悬停说明的同一套字段，但更细）：
    1. 这项是什么           ← d/param_docs.json 的 meaning
    2. 改动前后差多少       ← 数值差、百分比差、是否跨过档位/阈值
    3. 改完会发生什么       ← final_effect（静态文档）+ 受影响链路的实测提示
    4. 会连带什么           ← chain + pairs_with，并标出同批里互相影响的组合

另外单独强调两类东西：
    · 硬锁项 —— 改了不重跑 P0，闸门不认（必须显式写在报告顶部，不能藏在正文里）
    · 真源为代码/表文件 —— 不是调参，是改代码/改因子定义，重启与重跑要求不同
"""
from __future__ import annotations

from typing import Any, Dict, List, Optional

from api import config_bridge as cb
from api import param_docs as pdocs
from api import param_write as pw

# 哪些参数改了会影响哪一步。按项目九步链路的真实依赖写，不是泛泛而谈。
STEP_IMPACT: Dict[str, List[str]] = {
    "chain.t_low": ["第6步 准入判定：S_final < t_low 直接 w_target=0",
                    "第7步 权重分配：池子大小变化 → 单只权重被摊薄或集中"],
    "chain.max_symbol_pos": ["第7步 权重裁剪：单标的超过上限会被截断",
                             "第8步 发单量：qty 与 amount 被上限约束"],
    "chain.min_order_amount": ["第8步 发单：低于门槛的候选被丢弃（不是改小额，是整条不发）"],
    "levels.W_L0": ["第6步 层级折减：系统级权重，直接乘进 S_final"],
    "levels.W_L1": ["第6步 层级折减：市场级权重，直接乘进 S_final"],
    "levels.W_L2": ["第6步 层级折减：板块级权重，直接乘进 S_final"],
    "levels.W_L3": ["第6步 层级折减：个券级权重，直接乘进 S_final"],
    "events.cap_ratio": ["第5步 事件合成：单事件对 E_score 的封顶比例"],
    "events.recur_base": ["第5步 事件衰减：重复事件的衰减底数"],
    "events.daily_base": ["第5步 事件衰减：按日衰减底数"],
    "anomaly.z_window": ["突变检测：滚动窗口长度，窗口变化会改变所有 z 分数的历史可比性"],
    "anomaly.cusum_k": ["CUSUM 突变检测：灵敏度阈值"],
    "anomaly.drift_n": ["漂移检测：判定窗口"],
    "dry.f_dry_run": ["全局：F_total 是否强制置 1.0。改这个等于开/关整个 F 因子面"],
}

SOURCE_NOTE = {
    "d/config.yaml": "调参：改 default 值，重启看板即生效；无需重跑因子链路",
    "d/f/registry.yaml": "改因子定义：影响打分主线，改完需重跑因子落盘（f_daily）",
    "e/config.py": "改代码常量：成本/滑点模型，改完需重跑回测与绩效，且要过自检",
}


def _fmt(v: Any) -> str:
    if isinstance(v, bool):
        return "开" if v else "关"
    if isinstance(v, float):
        return ("{0:.6g}").format(v)
    return str(v)


def describe_one(change: Dict[str, Any], view: Dict[str, Any]) -> Dict[str, Any]:
    """单个改动的完整说明块。"""
    path = change["path"]
    frm = change.get("from", view.get("value"))
    to = change.get("to")
    tier = pw.classify(view, path)
    src = pw.src_of(path)
    doc = pdocs.for_param(path)

    # 数值差：只对数字算，布尔/字符串不硬算
    delta = None
    if isinstance(frm, (int, float)) and isinstance(to, (int, float)) \
            and not isinstance(frm, bool) and not isinstance(to, bool):
        d = float(to) - float(frm)
        pct = (d / float(frm) * 100.0) if frm not in (0, 0.0) else None
        delta = {"abs": d, "pct": pct,
                 "dir": "上调" if d > 0 else ("下调" if d < 0 else "不变")}

    # 区间越界提示（用真源 range，不用猜的）
    rng = view.get("range")
    out_of_range = False
    if isinstance(rng, list) and len(rng) == 2 and isinstance(to, (int, float)):
        lo, hi = rng
        if isinstance(lo, (int, float)) and isinstance(hi, (int, float)):
            out_of_range = not (lo <= float(to) <= hi)

    return {
        "path": path,
        "ui_key": change.get("ui_key") or path,
        "label": view.get("label") or path,
        "tier": tier,
        "tier_text": {"free": "可编辑", "soft": "软锁（真源非 config.yaml）",
                      "hard": "硬锁（有 locked_value）"}[tier],
        "source": src,
        "source_note": SOURCE_NOTE.get(src, ""),
        "from": frm,
        "to": to,
        "from_text": _fmt(frm),
        "to_text": _fmt(to),
        "delta": delta,
        "range": rng,
        "out_of_range": out_of_range,
        "reason": change.get("reason") or "",
        "approval_id": change.get("approval_id"),
        # 说明四块（可能 missing）
        "doc": {"missing": doc.get("missing", True),
                "meaning": doc.get("meaning") or "",
                "pairs_with": doc.get("pairs_with") or [],
                "final_effect": doc.get("final_effect") or "",
                "chain": doc.get("chain") or ""},
        # 链路影响
        "steps": STEP_IMPACT.get(path, []),
        # 硬锁警戒
        "needs_p0": tier == pw.TIER_HARD,
    }


def build_report(changes: List[Dict[str, Any]],
                 views: Optional[Dict[str, Dict[str, Any]]] = None) -> Dict[str, Any]:
    """把一批改动整理成可检阅的报告。

    changes: [{path, to, from?, reason?, approval_id?, ui_key?}]
    views:   {path: 真源视图}。不传就现读（三处真源合并）。
    """
    if views is None:
        cfg, _ = cb.read_config_yaml()
        reg, _ = cb.read_f_registry()
        ec, _ = cb.read_e_constants()
        views = {}
        views.update(cfg)
        views.update(reg)
        views.update(ec)

    items: List[Dict[str, Any]] = []
    unknown: List[str] = []
    for c in changes:
        path = c["path"]
        view = views.get(path)
        if view is None:
            unknown.append(path)
            continue
        items.append(describe_one(c, view))

    hard = [i for i in items if i["needs_p0"]]
    soft = [i for i in items if i["tier"] == pw.TIER_SOFT]
    free = [i for i in items if i["tier"] == pw.TIER_FREE]
    oob = [i for i in items if i["out_of_range"]]
    no_doc = [i for i in items if i["doc"]["missing"]]
    by_file: Dict[str, int] = {}
    for i in items:
        by_file[i["source"]] = by_file.get(i["source"], 0) + 1

    # 同批内互相影响：两个参数互为 pairs_with 或 doc 里提到对方的路径
    cross: List[Dict[str, Any]] = []
    paths = {i["path"] for i in items}
    for i in items:
        linked = set(i["doc"]["pairs_with"]) & paths
        for other in linked:
            if i["path"] < other:  # 只记一次
                cross.append({
                    "a": i["path"], "b": other,
                    "why": "两者直接配合使用：同批一起改会让效果叠加，单独改一个更容易判断",
                })

    # 顶部警戒：必须显眼，不能埋在正文
    warnings: List[str] = []
    if hard:
        warnings.append(
            "本批含 {0} 项硬锁（{1}）。写入后会向 p0_pending.jsonl 记账，"
            "**P0 未重跑前闸门不应放行当日发单**。".format(
                len(hard), "、".join(i["path"] for i in hard[:4]) +
                ("…" if len(hard) > 4 else "")))
    if oob:
        warnings.append("本批有 {0} 项越出真源 range（{1}），写入会被拒或需先改 range。".format(
            len(oob), "、".join(i["path"] for i in oob)))
    if "e/config.py" in by_file:
        warnings.append("本批改动 **e/config.py 源码**（成本/滑点常量），"
                        "改完需重跑回测与绩效，并过自检；不是调参。")
    if "d/f/registry.yaml" in by_file:
        warnings.append("本批改动 **d/f/registry.yaml 因子定义**，"
                        "改完需重跑因子落盘（f_daily），否则打分仍用旧阈值。")
    if no_doc:
        warnings.append("{0} 项没有悬停说明（param_docs.json 未收录），"
                        "请先人工确认含义再批：{1}".format(
                            len(no_doc), "、".join(i["path"] for i in no_doc[:4])))

    # 人工确认清单：每条都要能被勾掉或驳回
    checklist = []
    for i in items:
        checklist.append({
            "path": i["path"],
            "ask": "{0}：{1} → {2}{3}".format(
                i["label"], i["from_text"], i["to_text"],
                ("（{0}{1:.1f}%）".format(i["delta"]["dir"], i["delta"]["pct"])
                 if i["delta"] and i["delta"].get("pct") is not None else "")),
            "must_read": "含义" if not i["doc"]["missing"] else "（无说明，需人工判断）",
            "tier": i["tier"],
        })

    return {
        "ok": True,
        "generated_at": pw.now_iso(),
        "summary": {
            "total": len(items),
            "by_tier": {"free": len(free), "soft": len(soft), "hard": len(hard)},
            "by_source": by_file,
            "out_of_range": len(oob),
            "missing_doc": len(no_doc),
            "unknown_paths": unknown,
        },
        "warnings": warnings,
        "items": items,
        "cross_effects": cross,
        "checklist": checklist,
        "approvals": {i["path"]: i["approval_id"] for i in items if i.get("approval_id")},
    }


def render_text(report: Dict[str, Any]) -> str:
    """把报告渲染成纯文本，供对话区/日志直接看。"""
    L: List[str] = []
    s = report["summary"]
    L.append("参数改动分析报告  {0}".format(report["generated_at"]))
    L.append("=" * 62)
    L.append("共 {0} 项 · 可编辑 {1} / 软锁 {2} / 硬锁 {3}".format(
        s["total"], s["by_tier"]["free"], s["by_tier"]["soft"], s["by_tier"]["hard"]))
    for f, n in s["by_source"].items():
        L.append("  真源 {0}：{1} 项".format(f, n))
    L.append("")
    if report["warnings"]:
        L.append("【必须先看】")
        for w in report["warnings"]:
            L.append("  ⚠ " + w)
        L.append("")
    for i, it in enumerate(report["items"], 1):
        L.append("-" * 62)
        L.append("{0}. {1}  [{2}]".format(i, it["label"], it["path"]))
        L.append("   {0} → {1}{2}".format(
            it["from_text"], it["to_text"],
            ("   （{0} {1:+.4g}，{2:+.2f}%）".format(it["delta"]["dir"],
                                                  it["delta"]["abs"], it["delta"]["pct"])
             if it["delta"] and it["delta"].get("pct") is not None
             else ("   （{0}）".format(it["delta"]["dir"]) if it["delta"] else ""))))
        L.append("   档位：{0} · 真源：{1}".format(it["tier_text"], it["source"]))
        if it["source_note"]:
            L.append("        {0}".format(it["source_note"]))
        if it["doc"]["missing"]:
            L.append("   说明：⚠ 此项暂无说明，需人工判断")
        else:
            L.append("   含义：{0}".format(it["doc"]["meaning"]))
            if it["doc"]["pairs_with"]:
                L.append("   配合：{0}".format("、".join(it["doc"]["pairs_with"])))
            L.append("   影响：{0}".format(it["doc"]["final_effect"]))
            L.append("   连锁：{0}".format(it["doc"]["chain"]))
        if it["steps"]:
            L.append("   命中链路：")
            for st in it["steps"]:
                L.append("     · " + st)
        if it["reason"]:
            L.append("   改动理由：{0}".format(it["reason"]))
    if report["cross_effects"]:
        L.append("")
        L.append("【同批互相影响】")
        for c in report["cross_effects"]:
            L.append("  · {0} × {1}：{2}".format(c["a"], c["b"], c["why"]))
    L.append("")
    L.append("=" * 62)
    L.append("以上为静态分析。批准前请对每一条做勾选确认；")
    L.append("硬锁项写入后需重跑 P0，否则闸门不认当日发单。")
    return "\n".join(L)
