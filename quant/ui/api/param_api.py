"""参数改动 HTTP 面：预览报告 → 人工确认 → 落盘（或直接出报告）。

四条路由（挂在 /api/params/*，不复用 /api/d/config 是为了不把
"改动待审"和"直接保存"混成同一个入口——后者是人工在参数台上手动改，
前者是 dsh 提的待审提案，两者的确认责任方不同）。

    GET  /api/params/tiers            三档划分与各项档位（前端据此显示锁图标）
    POST /api/params/report           给一批改动出详细分析报告，不写盘
    POST /api/params/approve          人工批准某条改动（落一条批准记录）
    POST /api/params/apply            写入。硬锁项必须带与此前批准记录匹配的 approval_id
    GET  /api/params/audit            读批准记录与 P0 待办账本

设计要点：
    · report 与 apply 都必须能单独用。dsh 只出报告不写盘也是合法用法。
    · approve 与 apply 分开，是为了让"批准"这件事留下独立时间戳——
      谁在什么时候批的、批的是哪个目标值，账本里查得到。
    · apply 时若硬锁项没有匹配批准，整批拒绝，不做"部分写入"。
      部分写入会让账本和磁盘状态对不上，比全拒更危险。
"""
from __future__ import annotations

import json
from typing import Any, Dict, List, Optional

from api import config_bridge as cb
from api import param_basis as pbasis
from api import param_docs as pdocs
from api import param_report as pr
from api import param_write as pw


def _views() -> Dict[str, Dict[str, Any]]:
    cfg, _ = cb.read_config_yaml()
    reg, _ = cb.read_f_registry()
    ec, _ = cb.read_e_constants()
    out: Dict[str, Dict[str, Any]] = {}
    out.update(cfg)
    out.update(reg)
    out.update(ec)
    return out


def _normalize_changes(raw: Any) -> List[Dict[str, Any]]:
    """接受两种写法：
        [{"path": "...", "to": x, "reason": "...", "approval_id": "..."}]
        [{"ui_key": "chain__t_low", "value": x}]
    第二种要转成真源路径，否则改写器找不到位置。
    """
    views = _views()
    items: List[Dict[str, Any]] = []
    if not isinstance(raw, list):
        return items
    for it in raw:
        if not isinstance(it, dict):
            continue
        path = it.get("path")
        if not path:
            ui = it.get("ui_key")
            if ui:
                path = cb._ui_to_src(str(ui), views)
        if not path:
            continue
        view = views.get(path)
        to = it.get("to", it.get("value"))
        items.append({
            "path": path,
            "to": to,
            "from": (view or {}).get("value"),
            "reason": it.get("reason") or "",
            "approval_id": it.get("approval_id"),
            "ui_key": it.get("ui_key") or path,
        })
    return items


# ---------------------------------------------------------------------------
def get_tiers(_params: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    views = _views()
    items = []
    for path, v in views.items():
        # 内部编号：决策依据（为什么这个值/改了影响什么口径）。
        # 逐条来自 params_lineage + accept/params.yaml；无裁定的显式「未记录决策依据」。
        db = pbasis.basis_for(path)
        # 内部编号：impact 必须每条都有。e.config.* 是 cost.* 的启动期镜像（superseded 不入
        # params.yaml），它自己不是独立旋钮，影响面要跟着正本走，并显式标 mirror_of——
        # 不许留空，也不许自己编一个档。
        imp = pw.impact_of(path)
        mirror_of = None
        if not imp and path.startswith("e.config."):
            canonical = "cost." + path.split(".", 2)[2]
            imp = pw.impact_of(canonical)
            mirror_of = canonical if imp else None
        items.append({
            "path": path,
            "label": v.get("label") or path,
            "tier": pw.classify(v, path),
            "impact": imp,
            "mirror_of": mirror_of,
            "editable": bool(v.get("editable")),
            "has_locked_value": v.get("locked_value") is not None,
            "source": pw.src_of(path),
            "value": v.get("value"),
            "range": v.get("range"),
            "decision_basis": db,
        })
    from collections import Counter
    c = Counter(i["tier"] for i in items)
    return {
        "ok": True,
        "counts": {"free": c.get(pw.TIER_FREE, 0),
                   "soft": c.get(pw.TIER_SOFT, 0),
                   "hard": c.get(pw.TIER_HARD, 0)},
        "items": items,
        # 内部编号：决策依据覆盖统计（recorded = 有裁定或契约条款文字；unrecorded 显式标注未记录）
        "decision_basis_stat": pbasis.stats([i["path"] for i in items]),
        "policy": {
            "free": "可编辑：免批准，直接写",
            "soft": "软锁：可写，记入改动账本；真源非 config.yaml，改完需按真源要求重跑",
            "hard": "硬锁：必须人工批准；写入后向 p0_pending.jsonl 记账，P0 未重跑前闸门不放行",
        },
    }


def post_report(_params: Optional[Dict[str, Any]] = None,
                payload: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    payload = payload or {}
    changes = _normalize_changes(payload.get("changes"))
    if not changes:
        return {"ok": False, "error_code": "EMPTY_CHANGES",
                "message": "没有可分析的改动（changes 为空或路径都对不上真源）"}
    rep = pr.build_report(changes, _views())
    return {"ok": True, "report": rep, "text": pr.render_text(rep)}


def post_approve(_params: Optional[Dict[str, Any]] = None,
                 payload: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    payload = payload or {}
    changes = _normalize_changes(payload.get("changes"))
    if not changes:
        return {"ok": False, "error_code": "EMPTY_CHANGES", "message": "没有要批准的项"}
    views = _views()
    recs = []
    rejected = []
    for c in changes:
        view = views.get(c["path"])
        if view is None:
            rejected.append({"path": c["path"], "reason": "真源中无此参数"})
            continue
        tier = pw.classify(view, c["path"])
        if c["to"] == view.get("value"):
            rejected.append({"path": c["path"], "reason": "目标值等于当前值，无需批准"})
            continue
        rng = view.get("range")
        if isinstance(rng, list) and len(rng) == 2 and isinstance(c["to"], (int, float)):
            lo, hi = rng
            if isinstance(lo, (int, float)) and isinstance(hi, (int, float)):
                if not (lo <= float(c["to"]) <= hi):
                    rejected.append({"path": c["path"],
                                     "reason": "越界：{0} 不在 [{1}, {2}]，先改 range 或放弃".format(
                                         c["to"], lo, hi)})
                    continue
        rec = pw.add_approval({
            "path": c["path"], "from": view.get("value"), "to": c["to"],
            "reason": c.get("reason") or "", "by": payload.get("by") or "human",
            "source": payload.get("source") or "param_console",
            "tier": tier,
        })
        recs.append(rec)
    return {"ok": True, "approved": recs, "rejected": rejected,
            "message": "已记录 {0} 条批准（还需调用 apply 才写盘）".format(len(recs))}


def post_apply(_params: Optional[Dict[str, Any]] = None,
               payload: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    payload = payload or {}
    dry = bool(payload.get("dry_run"))
    changes = _normalize_changes(payload.get("changes"))
    if not changes:
        return {"ok": False, "error_code": "EMPTY_CHANGES", "message": "没有要写入的项"}

    views = _views()
    # 先做全量预检，任何一项不合格就整批拒——不做部分写入
    blocks: List[Dict[str, Any]] = []
    prepared: List[Dict[str, Any]] = []
    # 内部编号 02/B：与钱最相关项后端也拒写，防止绕过前端直接 POST /api/params/apply
    money_tokens = ("COMMISSION_RATE", "SLIPPAGE_TICKS", "MIN_COMMISSION",
                    "INIT_CAPITAL", "total_asset", "cash_budget", "max_total_pos",
                    "max_industry_pos", "min_order_amount", "chain.top_n", "chain.lot")
    for c in changes:
        view = views.get(c["path"])
        if view is None:
            blocks.append({"path": c["path"], "reason": "真源中无此参数"})
            continue
        if (c.get("ui_key") in cb.MONEY_LOCKED_KEYS
                or any(t in str(c["path"]) for t in money_tokens)):
            blocks.append({"path": c["path"], "reason": cb.MONEY_LOCK_REASON})
            continue
        tier = pw.classify(view, c["path"])
        if c["to"] == view.get("value"):
            continue  # 无变化，静默跳过
        rng = view.get("range")
        if isinstance(rng, list) and len(rng) == 2 and isinstance(c["to"], (int, float)):
            lo, hi = rng
            if isinstance(lo, (int, float)) and isinstance(hi, (int, float)):
                if not (lo <= float(c["to"]) <= hi):
                    blocks.append({"path": c["path"],
                                   "reason": "越界：{0} ∉ [{1}, {2}]".format(c["to"], lo, hi)})
                    continue
        if tier == pw.TIER_HARD:
            # 预演也要走批准检查。否则「预演通过 → 真写被拦」，
            # 预演就失去了意义：它该复现真写的全部准入条件，只少最后写盘那一步。
            apr = None
            if c.get("approval_id"):
                for rec in pw.load_approvals():
                    if rec.get("id") == c["approval_id"] and not rec.get("consumed") \
                            and rec.get("path") == c["path"] and rec.get("to") == c["to"]:
                        apr = rec
                        break
            if apr is None:
                apr = pw.find_approval(c["path"], c["to"])
            if apr is None:
                blocks.append({
                    "path": c["path"],
                    "reason": ("硬锁项需先批准：调用 /api/params/approve 拿到 approval_id，"
                               "或在本批 changes 里带上匹配的 approval_id"),
                })
                continue
            c["approval_id"] = apr["id"]
        prepared.append({**c, "tier": tier, "from_view": view})

    if blocks:
        return {"ok": False, "error_code": "PRECHECK_FAILED", "blocked": blocks,
                "message": "整批拒绝（不做部分写入）：{0} 项不合格".format(len(blocks))}

    if not prepared:
        return {"ok": True, "message": "没有实际变化（提交值都等于当前值）",
                "result": {"ok": True, "written": [], "errors": []}}

    rep = pr.build_report(prepared, views)
    result = pw.write_params(prepared, dry_run=dry)

    # 落盘成功后消费批准记录
    if result.get("ok") and not dry:
        for c in prepared:
            if c.get("approval_id"):
                pw.consume_approval(c["approval_id"])

    return {
        "ok": bool(result.get("ok")),
        "dry_run": dry,
        "report": rep,
        "text": pr.render_text(rep),
        "result": result,
        "message": ("预演完成，未落盘" if dry else
                    ("已写入 {0} 个真源文件".format(len(result.get("written") or []))
                     if result.get("ok") else "写入失败，详情见 result.errors")),
    }


def get_audit(_params: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    ap = pw.load_approvals()
    p0 = []
    if pw.P0_PENDING.exists():
        for line in pw.P0_PENDING.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if not line:
                continue
            try:
                p0.append(json.loads(line))
            except Exception:
                continue
    return {
        "ok": True,
        "approvals": ap,
        "approvals_path": str(pw.APPROVALS),
        "p0_pending": p0[-100:],
        "p0_path": str(pw.P0_PENDING),
        "counts": {"approvals": len(ap),
                   "pending_approvals": sum(1 for a in ap if not a.get("consumed") and a.get("approved") is not False),
                   "p0_pending": len(p0)},
    }


# ---------------------------------------------------------------------------
# 切分点（训练段 / 测试段边界）：看板端唯一入口
# ---------------------------------------------------------------------------
# 为什么放进参数台而不是单开一页：切分点的性质与参数一样 —— 改一个数就改了
# 「开发时能看多远」，而它比普通参数更敏感（往晚调 = 放宽防作弊）。
# 所以出入口只有 d.data_root.set_cutover()：强制留痕、拒绝空署名、拒绝空理由。
# 这里只做两件事：把值和历史读出来给人看；把人的意图转给 set_cutover。
def get_cutover(_params: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    """`GET /api/params/cutover`：当前切分点 + 改动历史（含谁改的、为什么改）。"""
    import csv

    from d import data_root as dr

    try:
        cur = dr.cutover_date()
        mode = dr.mode()
        maxd = dr.max_date()
    except Exception as exc:                                    # noqa: BLE001
        return {"ok": False, "error_code": "CUTOVER_UNREADABLE", "_source": "empty",
                "message": f"{type(exc).__name__}: {exc}"}

    history: List[Dict[str, Any]] = []
    hpath = getattr(dr, "SPLIT_HISTORY", None)   # 已是 Path，不再包一层
    if hpath is not None and hpath.is_file():
        try:
            with hpath.open(encoding="utf-8-sig", newline="") as fh:
                for row in csv.DictReader(fh):
                    history.append({k: (row.get(k) or "") for k in
                                    ("changed_at", "old", "new", "by", "reason")})
        except Exception as exc:                                # noqa: BLE001
            return {"ok": True, "_source": "partial", "cutover_date": cur, "mode": mode,
                    "max_date": maxd, "history": [],
                    "message": f"切分点读到了，但历史读不动：{exc}"}

    return {
        "ok": True,
        "_source": "real",
        "cutover_date": cur,
        "mode": mode,
        "max_date": maxd,
        "history": list(reversed(history))[:30],
        "history_count": len(history),
        "note": "切分点 = 开发时能看多远（不是删数据）。改动必须留「谁改的 + 为什么」，"
                "每次改动会自动追加到 data/_split_history.csv。",
        "_adapter": "d.data_root.cutover_date + data/_split_history.csv",
    }


def post_cutover(_params: Optional[Dict[str, Any]] = None,
                 payload: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    """`POST /api/params/cutover`：改切分点（**强制留痕**）。

    准入与 set_cutover 完全一致（不在这里另写一套规则）：
      · 日期必须 YYYY-MM-DD
      · by（谁改的）与 reason（为什么改）必填且不许空白
      · 同值视为未改动，不写痕
    往更晚调 = 放宽防作弊，所以这一步在页面上单独一张卡、单独一次确认，
    不和普通参数混在一次「应用变更」里。
    """
    from d import data_root as dr

    p = payload or {}
    new = str(p.get("cutover_date") or "").strip()
    by = str(p.get("by") or "").strip()
    reason = str(p.get("reason") or "").strip()

    missing = []
    if not new:
        missing.append({"field": "cutover_date", "message": "必须填新的切分点（YYYY-MM-DD）"})
    if not by:
        missing.append({"field": "by", "message": "必须填「谁改的」——无署名不留痕"})
    if not reason:
        missing.append({"field": "reason", "message": "必须填「为什么改」——理由为空等于噪声"})
    if missing:
        return {"ok": False, "error_code": "VALIDATE_FAILED", "errors": missing,
                "message": "留痕三要素不全，未写盘"}

    try:
        res = dr.set_cutover(new, by=by, reason=reason)
    except ValueError as exc:
        return {"ok": False, "error_code": "INVALID_CUTOVER", "message": str(exc)}
    except OSError as exc:
        return {"ok": False, "error_code": "WRITE_DENIED",
                "message": f"写 data/_split.yaml 被拒（{type(exc).__name__}: {exc}）；"
                           f"文件可能被占用或权限不足，未发生任何改动"}
    except Exception as exc:                                    # noqa: BLE001
        return {"ok": False, "error_code": "CUTOVER_WRITE_FAILED",
                "message": f"{type(exc).__name__}: {exc}"}

    changed = bool(res.get("changed"))
    return {
        "ok": True, "_source": "real",
        "changed": changed,
        "old": res.get("old"), "new": res.get("new"),
        "at": res.get("at"),
        "message": (f"切分点 {res.get('old')} → {res.get('new')}，已追加留痕"
                    if changed else f"新值与当前值相同（{res.get('old')}），未写盘也未留痕"),
    }


def get_explain(params: Optional[Dict[str, Any]] = None,
                _payload: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    """GET /api/params/explain?path=<真源路径>  单项参数说明（内部编号 C：参数说明功能闭环）。

    回答四个问题，全部只读真源、不生成文案：
      1. 含义说明   —— d/param_docs.json 的 meaning（缺失时显式「暂无说明」，不静默）
      2. 当前取值   —— 真源三源（d/config.yaml / d/f/registry.yaml / e/config.py）的 value
      3. 来源       —— 真源文件:字段（config_bridge._src_file / _src_label）
      4. 依据       —— param_basis 合成层（裁定引文 / 契约条款 / 真源口径 / 显式未记录）

    path 缺失或参数不存在时抛 ValueError，由 server 以 400 + 明确错误信息返回
    （因此本端点不进 ADAPTERS——适配器异常会回退 stub，把 400 吞成假成功）。
    """
    q = params or {}
    path = str(q.get("path") or q.get("p") or "").strip()
    if not path:
        raise ValueError(
            "缺少 path 参数。用法：GET /api/params/explain?path=<真源路径>"
            "（如 cost.COMMISSION_RATE）；可用路径见参数台各项 _src 或 GET /api/params/tiers")
    views = _views()
    # 页面键名（e.config.x / f.x）与真源键名（cost.x / f_factors.x）双写法都接受，
    # 命中哪个就按哪个返回（requested_path 保留调用方原始写法，便于核对）。
    cands = [path]
    a = pbasis._alias(path)
    if a != path:
        cands.append(a)
    r = pbasis._reverse_alias(path)
    if r != path:
        cands.append(r)
    hit = next((c for c in cands if c in views), None)
    if hit is None:
        raise ValueError(
            "参数不存在：{0}（按 {1} 在真源三源 d/config.yaml、d/f/registry.yaml、"
            "e/config.py 共 {2} 项中均未找到；可用路径见 GET /api/params/tiers）".format(
                path, " / ".join(cands), len(views)))
    view = views[hit] or {}
    ex = pdocs.for_param(hit)
    basis = pbasis.basis_for(hit)
    src_file = cb._src_file(hit)
    # meaning 为空串（说明表收录了条目但 meaning 字段空）时如实标注，不代填文案：
    # 前端展开面板要求四要素里「含义」要么有真源文案、要么显式缺记，不许静默空白。
    meaning = ex.get("meaning")
    meaning_missing = bool(ex.get("missing")) or not (meaning and str(meaning).strip())
    if meaning_missing and not ex.get("missing"):
        meaning = "说明表 d/param_docs.json 收录了此条目，但 meaning 字段为空——如实透传，不代填文案"
    return {
        "ok": True, "_source": "real",
        "path": hit,
        "requested_path": path if path != hit else None,
        # 1. 含义说明
        "meaning": meaning,
        "meaning_missing": meaning_missing,
        "pairs_with": list(ex.get("pairs_with") or []),
        "final_effect": ex.get("final_effect"),
        # 2. 当前取值（真源原值 + 展示值）
        "value": view.get("value"),
        "disp": view.get("disp"),
        "range": view.get("range"),
        "tier": view.get("tier"),
        "editable": view.get("editable"),
        # 3. 来源（真源文件:字段）
        "source": {"file": src_file, "field": hit, "label": cb._src_label(hit)},
        # 4. 依据（含 status/rationale/quote/sources）
        "basis": basis,
    }
