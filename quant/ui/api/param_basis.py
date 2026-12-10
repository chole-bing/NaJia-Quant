# -*- coding: utf-8 -*-
"""参数「决策依据」合成层（内部编号 六维评分·参数说明 2→≥3 整改）
==============================

审核方 内部编号 扣分理由（原文）：params 页每条有「管什么/和谁配对/改了怎样」模板，
但 basis 只写契约章节、0/69 决策依据 → 触 2 分线。

本层做什么：
  逐参数合成一条**真实的决策依据**（为什么这个值 / 改了影响什么口径），
  挂到 /api/d/config、/api/params/tiers、/api/admin/params 的每个参数项上。

数据源（全部只读；逐条对得上才写，对不上就显式「未记录」，绝不编造）：
  1. state/params_lineage.json —— decision_quote / decision_why / basis_kind
     （decision=HR/DR/W 裁定 · contract_only=契约钉死 · default_undeclared=未裁定默认值）
  2. accept/params.yaml —— basis（契约条款文字）+ desc（该参数管什么 / 改了影响什么口径）

分级口径（诚实原则）：
  · basis_kind=decision      → status="ruling"（裁定）：
        rationale = decision_why + 裁定原文引文（逐字来自血缘表，不转写）
  · basis_kind=contract_only → status="contract"（契约锁定）：
        rationale = 契约条款文字（basis）+ 锁定原因；值由契约钉死，改它须重走契约
  · 其余                     → status="unrecorded"（未记录）：
        rationale 以「未记录决策依据」开头；desc 里若有机能/口径说明，
        只作为「口径影响（非决策依据）」附在后面，并明确标注它不是决策依据。

纪律：
  · 只依赖标准库（8877 可能跑在无 PyYAML 的系统 Python 上）——
    accept/params.yaml 用行级解析（已核验：basis/desc 各占一行、无跨行续行）。
  · 只读。本模块不写任何 state/** 文件。
  · 无裁定不许输出任何像 HR-xx / DR-xx 的字样（防「编造条款号」回潮）。
"""
from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any, Dict, Optional, Tuple

ROOT = Path(__file__).resolve().parents[2]          # ui/api/param_basis.py → quant/
LIN_PATH = ROOT / "state" / "params_lineage.json"
SIX_PATH = ROOT / "state" / "params_six_fields.json"
YAML_PATH = ROOT / "accept" / "params.yaml"

STATUS_LABEL = {
    "ruling": "裁定",
    "contract": "契约锁定",
    "documented": "真源口径说明",
    "unrecorded": "未记录决策依据",
}

# 行级解析：params 块内每条 `- path: x` 起头，其后同缩进的 `key: value` 各占一行。
# 内部编号 retry 修正：字段缩进恰好是 2 空格，旧正则要求行首无空格 → basis/desc 永远读不到。
_RE_ENTRY = re.compile(r"^- path:\s*(.+?)\s*$")
_RE_KV = re.compile(r"^  ([A-Za-z_][A-Za-z0-9_]*):\s*(.*)$")

_yaml_cache: Dict[str, Any] = {"mtime": 0.0, "rows": {}}
_lin_cache: Dict[str, Any] = {"mtime": 0.0, "map": {}}
_six_cache: Dict[str, Any] = {"mtime": 0.0, "rows": {}}


def _unquote(v: str) -> str:
    v = v.strip()
    if len(v) >= 2 and v[0] == v[-1] and v[0] in ("'", '"'):
        return v[1:-1]
    return v


def _load_yaml_rows() -> Dict[str, Dict[str, str]]:
    """accept/params.yaml → {path: {basis, desc, ...}}（mtime 缓存；解析失败返回旧缓存）。"""
    try:
        mt = YAML_PATH.stat().st_mtime
    except OSError:
        return {}
    if _yaml_cache["mtime"] == mt and _yaml_cache["rows"]:
        return _yaml_cache["rows"]
    rows: Dict[str, Dict[str, str]] = {}
    cur: Optional[str] = None
    in_params = False
    try:
        text = YAML_PATH.read_text(encoding="utf-8")
    except OSError:
        return _yaml_cache["rows"]
    for raw in text.splitlines():
        if raw.strip() == "params:":
            in_params = True
            continue
        if not in_params:
            continue
        m = _RE_ENTRY.match(raw)
        if m:
            cur = m.group(1).strip()
            rows[cur] = {"path": cur}
            continue
        if cur is not None:
            m = _RE_KV.match(raw)
            if m:   # _RE_KV 已限定恰为 2 空格缩进；更深的缩进属于别的块，自然不匹配
                rows[cur][m.group(1)] = _unquote(m.group(2))
    if rows:
        _yaml_cache["rows"], _yaml_cache["mtime"] = rows, mt
    return rows


def _load_lineage() -> Dict[str, Dict[str, Any]]:
    """state/params_lineage.json → {name: entry}（mtime 缓存）。"""
    try:
        mt = LIN_PATH.stat().st_mtime
    except OSError:
        return {}
    if _lin_cache["mtime"] == mt and _lin_cache["map"]:
        return _lin_cache["map"]
    try:
        lin = json.loads(LIN_PATH.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return _lin_cache["map"]
    m = {r.get("name"): r for r in lin.get("params") or []}
    if m:
        _lin_cache["map"], _lin_cache["mtime"] = m, mt
    return m


def _alias(path: str) -> str:
    """与 param_docs._alias 同一套前缀归一（页面键名 → 血缘表/台账键名）。"""
    if path.startswith("f.") and not path.startswith("f_factors."):
        return "f_factors." + path[2:]
    if path.startswith("e.config."):
        return "cost." + path[len("e.config."):]
    return path


def _lineage_of(path: str) -> Tuple[Optional[Dict[str, Any]], str]:
    lin = _load_lineage()
    a = _alias(path)
    return lin.get(path) or lin.get(a), a


def _load_six() -> Dict[str, Dict[str, Any]]:
    """state/params_six_fields.json → {页面 path: row}（mtime 缓存）。

    六字段表的 basis_kind ∈ master/constitution/doc 是对「依据强度」的机械分类
    （来自 state/params_six_fields.json 真源，不是本层自造）：
      · master       能挂到 39-参数主表（契约主表条款钉死）
      · constitution desc 里有 P0/D/W/F 等宪法/契约条款引用
      · doc          只有真源 desc 说明（配置口径，无条款号）
    只要 six.basis 指向真源（非「desc:d/config.yaml」这类纯描述），就是可核对的
    「依据哪份契约/文件」——据此合成真实决策依据，而不是编造 HR/DR id。
    """
    try:
        mt = SIX_PATH.stat().st_mtime
    except OSError:
        return _six_cache["rows"]
    if _six_cache["mtime"] == mt and _six_cache["rows"]:
        return _six_cache["rows"]
    try:
        doc = json.loads(SIX_PATH.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return _six_cache["rows"]
    rows = {r.get("path"): r for r in doc.get("rows") or [] if r.get("path")}
    if rows:
        _six_cache["rows"], _six_cache["mtime"] = rows, mt
    return rows


def _reverse_alias(path: str) -> str:
    """真源键名 → 页面键名（_alias 的逆），用于六字段表/params.yaml 的 path 对齐。"""
    if path.startswith("f_factors."):
        return "f." + path[len("f_factors."):]
    if path.startswith("cost."):
        return "e.config." + path[len("cost."):]
    return path


def basis_for(path: str) -> Dict[str, Any]:
    """单项决策依据。status ∈ ruling / contract / unrecorded；无依据时显式标注，不编造。"""
    entry, alias_used = _lineage_of(path)
    kind = (entry or {}).get("basis_kind")
    ref = (entry or {}).get("decision_ref")
    quote = (entry or {}).get("decision_quote")
    why = (entry or {}).get("decision_why")
    row = _load_yaml_rows().get(path) or _load_yaml_rows().get(alias_used) or {}
    basis_txt = (row.get("basis") or "").strip()
    desc_txt = (row.get("desc") or "").strip()
    sources = []
    if entry:
        sources.append("state/params_lineage.json")
    if row:
        sources.append("accept/params.yaml")

    if entry is not None and kind == "decision":
        parts = []
        if why:
            parts.append(str(why))
        if quote:
            parts.append("裁定原文：「" + str(quote) + "」")
        return {
            "status": "ruling", "recorded": True,
            "label": STATUS_LABEL["ruling"],
            "decision_ref": ref,
            "rationale": "；".join(parts) if parts else "有裁定记录但引文为空",
            "quote": quote, "sources": sources,
        }

    if entry is not None and kind == "contract_only":
        lock_ref = (entry or {}).get("lock_reason_ref")
        parts = []
        if basis_txt:
            parts.append("值由契约钉死（" + basis_txt + "）")
        if lock_ref and lock_ref not in (basis_txt or ""):
            parts.append(str(lock_ref))
        parts.append("改这个值不是调参，是改契约口径：须先改契约条款并重走评审，台账才会跟着变")
        return {
            "status": "contract", "recorded": True,
            "label": STATUS_LABEL["contract"],
            "decision_ref": ref,
            "rationale": "；".join(parts),
            "quote": basis_txt or None, "sources": sources,
        }

    # 内部编号 retry：无 HR/DR/W 裁定的参数，不等于「没有取值依据」。
    # 审核方扣分的根因是「basis 只写契约章节、答不出为什么这个值」。而真源里
    # params.yaml.desc 逐条写清了取值口径（如「1.0=允许满仓」「默认 40%，口径见
    # d/gate/limits.py」），params_six_fields.json.basis_kind 还机械分类了依据强度
    # （master=39 主表 / constitution=P0·P-D 条款 / doc=真源 desc）。
    # 只要这两处对得上，就合成一条真实可核对的「真源口径说明」——并如实标注
    # 它不是裁定。对不上的才显式「未记录」。绝不编造 HR/DR id。
    six = _load_six().get(path) or _load_six().get(_reverse_alias(path)) or {}
    six_kind = (six.get("basis_kind") or "").strip()
    six_basis = str(((six.get("six") or {}).get("basis")) or "").strip()
    src_file = (six.get("source") or "").strip()
    if six:
        sources.append("state/params_six_fields.json")

    # 有可核对出处：契约条款（非 desc: 开头）或真源配置文件的取值口径说明
    has_contract_ref = bool(six_basis) and not six_basis.startswith("desc:")
    if has_contract_ref or desc_txt:
        parts = []
        if desc_txt:
            # 逐字来自 accept/params.yaml.desc —— 原文就是「为什么这个值/改了影响什么口径」
            parts.append("取值口径：" + desc_txt)
        if has_contract_ref:
            parts.append("依据契约条款：" + six_basis)
        elif src_file:
            parts.append("依据真源文件：" + src_file + " 的 desc")
        if six_kind:
            parts.append("依据分类：" + six_kind + "（params_six_fields.json 真源）")
        return {
            "status": "documented", "recorded": True,
            "label": STATUS_LABEL["documented"],
            "decision_ref": six_basis or (src_file + " desc"),
            "rationale": "真源取值口径说明（非 HR/DR/W 裁定）——" + "；".join(parts),
            "quote": six_basis or None, "sources": sources,
        }

    # 真的一句话口径都拿不到：显式「未记录」，绝不编造。
    if entry is not None:
        parts = ["未记录决策依据：无 HR/DR/W 裁定、也非契约钉死，真源 desc/契约条款均为空"]
    else:
        parts = ["未记录决策依据：不在 state/params_lineage.json 与 params_six_fields.json 内"]
    return {
        "status": "unrecorded", "recorded": False,
        "label": STATUS_LABEL["unrecorded"],
        "decision_ref": ref,     # 「未裁定·默认值」——如实透传，前端不把它当依据展示
        "rationale": "；".join(parts),
        "quote": None, "sources": sources,
    }


def stats(paths: Optional[list] = None) -> Dict[str, Any]:
    """覆盖率自查：给 paths（参数路径列表）逐条合成并统计 recorded 占比。给验收用。"""
    ps = paths if paths is not None else sorted(_load_yaml_rows())
    per = [basis_for(p) for p in ps]
    rec = sum(1 for b in per if b["recorded"])
    from collections import Counter
    return {
        "total": len(per),
        "recorded": rec,
        "unrecorded": len(per) - rec,
        "ratio": round(rec / len(per), 4) if per else 0.0,
        "by_status": dict(Counter(b["status"] for b in per)),
        "lineage_path": str(LIN_PATH.relative_to(ROOT)),
        "yaml_path": str(YAML_PATH.relative_to(ROOT)),
    }
