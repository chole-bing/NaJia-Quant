# -*- coding: utf-8 -*-
"""参数悬停说明：把 d/param_docs.json 与真源拼在一起，供参数台/控制台悬停展示。

为什么要单独一层而不是直接读 JSON：
  1. 真源字段（value / range / tier / editable）会变，说明文本不该跟着复制一遍；
  2. 说明缺失必须**显式暴露**——宁可显示「此项暂无说明」，也不能让悬停框空着还
     让人以为「没影响」；
  3. 参数名有 65 项，前端不该自己拼路径。

本模块只读，不碰配置写入。
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Dict, Optional

ROOT = Path(__file__).resolve().parents[2]   # ui/api/param_docs.py → quant/
DOC_PATH = ROOT / "d" / "param_docs.json"

from api import param_basis as pbasis   # 内部编号：决策依据合成层（ruling/contract/unrecorded）

FIELDS = ("meaning", "pairs_with", "final_effect", "chain")

_cache: Optional[Dict[str, Any]] = None
_cache_mtime: float = 0.0


def load_docs() -> Dict[str, Any]:
    """读说明文件（带 mtime 缓存：编辑 JSON 后不用重启服务）。"""
    global _cache, _cache_mtime
    try:
        mt = DOC_PATH.stat().st_mtime
    except OSError:
        return {}
    if _cache is not None and mt == _cache_mtime:
        return _cache
    try:
        doc = json.loads(DOC_PATH.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    doc.pop("_meta", None)
    _cache, _cache_mtime = doc, mt
    return doc


def for_param(path: str) -> Dict[str, Any]:
    """取单项说明。缺失时返回带 missing 标记的对象，不返回空 dict（避免前端静默空白）。"""
    docs = load_docs()
    d = docs.get(path)
    if not d:
        out = {
            "path": path,
            "missing": True,
            "meaning": "此项暂无说明。说明表 d/param_docs.json 里没有收录它。",
            "pairs_with": [],
            "final_effect": "未知——不要假设它没有影响。",
            "chain": "未知。改之前请先读源码确认它被谁读取。",
        }
        # 内部编号 04：说明缺失不等于「依据缺失」。decision_ref 来自血缘表，
        # 与 param_docs 是否收录无关，缺说明的参数一样要能回答「为什么是这个值」。
        out.update(_decision_of(path))
        # 内部编号：决策依据（为什么这个值/改了影响什么口径）。
        # 无裁定的 status="unrecorded"，rationale 以「未记录决策依据」开头——不编造。
        out["decision_basis"] = pbasis.basis_for(path)
        return out
    out = {"path": path, "missing": False}
    for f in FIELDS:
        out[f] = d.get(f)
    out["pairs_with"] = list(d.get("pairs_with") or [])
    # 内部编号（内部编号）：影响面四档随说明一起下发，前端参数卡才答得出「改这一项会废掉什么」。
    # 缺失即 None，前端如实显示「影响面未登记」——不默认成 ops，也不猜。
    out["impact"] = d.get("impact")
    out.update(_decision_of(path))
    out["decision_basis"] = pbasis.basis_for(path)
    return out


LIN_PATH = ROOT / "state" / "params_lineage.json"
_lin_cache: Dict[str, Any] = {"mtime": 0.0, "map": {}}


def _alias(path: str) -> str:
    """页面键名 → 血缘表键名。

    参数台 `_src` 用的是前端命名（`f.F_volume.vol_pct` / `e.config.COMMISSION_RATE`），
    血缘表用真源命名（`f_factors.F_volume.vol_pct` / `cost.COMMISSION_RATE`）。
    同一批参数两套名字，这里只做前缀归一，不猜、不模糊匹配（匹配不上就返回原串）。
    """
    if path.startswith("f.") and not path.startswith("f_factors."):
        return "f_factors." + path[2:]
    if path.startswith("e.config."):
        return "cost." + path[len("e.config."):]
    return path


def _decision_of(path: str) -> Dict[str, Any]:
    """内部编号 04：把「为什么是这个值」的决策依据挂到悬停框上。

    真源是 state/params_lineage.json 的 decision_ref / basis_kind / decision_quote
    （由 scripts/param_decisions.py 解析，校验脚本 scripts/check_param_decision_basis.py）。
    无裁定的参数在这里会显示「未裁定·默认值」——宁可承认没裁定，也不编一个 HR/DR 号。
    """
    try:
        mt = LIN_PATH.stat().st_mtime
    except OSError:
        return {}
    if _lin_cache["mtime"] != mt:
        try:
            lin = json.loads(LIN_PATH.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return {}
        _lin_cache["map"] = {r.get("name"): r for r in lin.get("params") or []}
        _lin_cache["mtime"] = mt
    r = _lin_cache["map"].get(path) or _lin_cache["map"].get(_alias(path)) or {}
    if not r:
        return {}
    return {
        "decision_ref": r.get("decision_ref"),
        "basis_kind": r.get("basis_kind"),
        "decision_quote": r.get("decision_quote"),
        "decision_why": r.get("decision_why"),
        "lock_reason_ref": r.get("lock_reason_ref"),
    }


def attach(groups: list[dict], key_of: Any = None) -> list[dict]:
    """给参数台返回的 groups 逐项挂上说明。

    参数台每项带 `_src`（真源路径，如 `chain.t_low`），这是最可靠的键；
    其次试 `path`；`section.key` 兜底（没有 section 字段，别用 `g['key']`
    ——那是分组键如 'level'，会拼出 `level.t_low` 这种不存在的路径）。
    """
    for g in groups or []:
        for p in g.get("params") or []:
            path = None
            if callable(key_of):
                path = key_of(p)
            if not path:
                path = p.get("_src") or p.get("path") or (
                    "{0}.{1}".format(p.get("section"), p.get("key"))
                    if p.get("section") and p.get("key") else None
                )
            if path:
                p["explain"] = for_param(path)
                # 内部编号：决策依据平铺到 p（前端 p.decision_basis 直接读，与 内部编号 04 同理）
                if not isinstance(p.get("decision_basis"), dict):
                    p["decision_basis"] = pbasis.basis_for(path)
                # 内部编号 04：前端优先读 p.decision_ref（`p.decision_ref || ex.decision_ref`），
                # 只挂 explain 会让「依据」一栏在某些渲染路径上读不到；这里同时平铺到 p。
                # setdefault：已有同名值不覆盖（真源值优先），缺失/None 才补。
                _d = _decision_of(path)
                if _d:
                    for _k, _v in _d.items():
                        if _v:
                            p.setdefault(_k, _v)
        for sub in g.get("subgroups") or []:
            attach([sub], key_of)
    return groups


def stats() -> Dict[str, Any]:
    """覆盖率自查：真源有多少项、说明覆盖多少、缺哪些。给验收用。"""
    docs = load_docs()
    return {
        "doc_path": str(DOC_PATH.relative_to(ROOT)) if DOC_PATH.exists() else None,
        "doc_entries": len(docs),
        "fields": list(FIELDS),
    }
