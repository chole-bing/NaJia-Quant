# -*- coding: utf-8 -*-
"""C 屏（盘感转策略）真产物适配：类型 / 提问模板 / 预览。

三个端点的真源
--------------
c/types     ← `c/templates/registry.yaml` 的 strategies（策略类型登记表）
c/template  ← 同上 + `c/slots/schema.py` 的 SLOTS（8 个槽位＝提问顺序，唯一定义处）
c/preview   ← `c/work/<cfg_id>/`（config.json + strategy.py + assumed.json）

为什么提问不照抄 stubs.C_QUESTIONS
----------------------------------
`c/slots/schema.py` 顶部写得很清楚：槽位的 key / 类型 / 必填 / 默认值**只在那一处定义**，
模板 yaml 只能引用。stubs 的 6 问是手写的样例（q1…q6），字段名与真实 config.json
（universe / direction / entry / exit / sizing / timeframe / filters / costs）对不上，
答完也落不进 C 侧真实的 config。所以这里按 SLOTS 顺序出题，一题一槽。

唯一的"文案缺口"
----------------
schema 里枚举只有值（only_long / full / 1d …），没有中文标签。标签**不自己编**：
从 `c/work/*/config.json` 与 `c/packages/*/config.json` 里已有的 `quote`（用户原话）
反查；查不到就显示原值本身。当前能查到 only_long→只做多、full→满仓、1d→日线。

`c/answer` 仍是 stub（本轮范围外）：它按 stubs.C_QUESTIONS 的 q1…q6 记账，
与本接口的槽位 id 不同构，**下一批接线时要一起改**，否则问答推进会对不上。
"""
from __future__ import annotations

import json
import sys
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional

QUANT = Path(__file__).resolve().parents[2]
C_ROOT = QUANT / "c"
C_TEMPLATES = C_ROOT / "templates"
C_WORK = C_ROOT / "work"
C_PKGS = C_ROOT / "packages"
C_REGISTRY = C_TEMPLATES / "registry.yaml"
C_METHODS = C_ROOT / "methods"

if str(QUANT) not in sys.path:            # c/slots/schema.py 只能按包名导入
    sys.path.insert(0, str(QUANT))

try:
    import yaml
except ImportError:                       # pragma: no cover
    yaml = None                           # type: ignore

try:
    from c.slots import schema as CS
except Exception:                         # pragma: no cover - schema 不可用时如实空态
    CS = None                             # type: ignore


def _load_yaml(path: Path) -> Optional[Dict[str, Any]]:
    if yaml is None or not path.is_file():
        return None
    try:
        data = yaml.safe_load(path.read_text(encoding="utf-8"))
    except Exception:
        return None
    return data if isinstance(data, dict) else None


def _read_json(path: Path) -> Optional[Dict[str, Any]]:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return None
    return data if isinstance(data, dict) else None


def _mtime(path: Path) -> float:
    try:
        return path.stat().st_mtime
    except OSError:
        return 0.0


def _extra_slots(skeleton: Optional[str]) -> List[Dict[str, Any]]:
    if not skeleton:
        return []
    tpl = _load_yaml(C_TEMPLATES / "{0}.yaml".format(skeleton))
    rows = (tpl or {}).get("extra_slots")
    return rows if isinstance(rows, list) else []


def _strategies() -> Optional[List[Dict[str, Any]]]:
    reg = _load_yaml(C_REGISTRY)
    st = (reg or {}).get("strategies")
    if not isinstance(st, dict) or not st:
        return None
    out: List[Dict[str, Any]] = []
    for name, ent in st.items():
        ent = ent if isinstance(ent, dict) else {}
        skel = ent.get("skeleton")
        n_q = (len(CS.SLOTS) if CS is not None else 0) + len(_extra_slots(skel))
        out.append({
            "value": str(name),
            "label": ent.get("name") or str(name),
            "desc": ent.get("desc"),
            "example": ent.get("example"),
            "skeleton": skel,
            "questions": n_q or None,
        })
    return out or None


def _methods() -> List[Dict[str, Any]]:
    """方法论库（HR-71）：读 c/methods/*.yaml，复用 methods_loader 校验，不另写一套解析。

    为什么要单独一组而不是塞进 types：
      types 走 /api/c/template → build，必须存在于 c/templates/registry.yaml 才跑得通；
      methods 是「讲原理 + 必答问题 + 参数槽位 + 生成模板」的方法论，加一种 = 加一个 yaml。
      两者混在一起会让老板选了 trend_structure 之后点「生成」直接抛错——那正是
      「模块存在 ≠ 已接线」的另一种表现。所以 executable 明确标出能否直接生成。
    """
    try:
        from c.methods_loader import load_all, validate_one
    except Exception:
        return []
    if not C_METHODS.is_dir():
        return []

    reg = _load_yaml(C_REGISTRY) or {}
    st = reg.get("strategies") if isinstance(reg.get("strategies"), dict) else {}

    out: List[Dict[str, Any]] = []
    for path, data in load_all(C_METHODS):
        mid = str(data.get("id") or path.stem)
        errs = validate_one(path, data)
        slots = []
        for s in (data.get("参数槽位") or []):
            if not isinstance(s, dict):
                continue
            slots.append({
                "key": s.get("key"),
                "meaning": s.get("含义"),
                "range": s.get("取值"),
                "default": s.get("默认"),
            })
        out.append({
            "id": mid,
            "name": data.get("名称") or mid,
            "fit": data.get("适用盘感") or "",
            "questions": [q for q in (data.get("必答问题") or []) if isinstance(q, str)],
            "slots": slots,
            "template": data.get("生成模板") or "",
            "basis": data.get("依据") or "",
            "executable": mid in st,
            "errors": errs,
            "source": path.name,
        })
    return out


def adapt_c_types(_params: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    types = _strategies()
    if types is None:
        return {
            "_unavailable": True,
            "reason": "c/templates/registry.yaml 读不到或 strategies 为空",
            "types": [],
            "_adapter": "c/templates/registry.yaml（不可读）",
        }
    methods = _methods()
    return {
        "_source": "real",
        "types": types,
        "methods": methods,
        "methods_note": (
            "方法论库来自 c/methods/*.yaml，新增一种只需加 yaml 不改代码。"
            "executable=false 表示尚未登记进 c/templates/registry.yaml："
            "可看原理与必答问题，但不能直接生成策略包——不假装能用。"
        ),
        "as_of": datetime.fromtimestamp(_mtime(C_REGISTRY)).strftime("%Y-%m-%d %H:%M:%S"),
        "note": "类型来自 C 侧模板登记表；未登记的类型渲染时会直接抛错，所以这里也只列已登记的",
        "_adapter": "c/templates/registry.yaml + c/methods/*.yaml",
    }


def _value_labels() -> Dict[str, str]:
    """枚举值 → 用户原话（从已落盘的 config.json 的 quote 反查，不自己编文案）。"""
    out: Dict[str, str] = {}
    files: List[Path] = []
    for base in (C_WORK, C_PKGS):
        if base.is_dir():
            files.extend(sorted(base.glob("*/config.json")))
    for p in files:
        cfg = _read_json(p) or {}
        for val in (cfg.get("slots") or {}).values():
            if not isinstance(val, dict):
                continue
            v, q = val.get("value"), val.get("quote")
            if isinstance(v, (str, int, float)) and isinstance(q, str) and q.strip():
                out.setdefault(str(v), q.strip())
    return out


def _questions(strategy: str, skeleton: Optional[str]) -> List[Dict[str, Any]]:
    """SLOTS 顺序即提问顺序；枚举选项的 label 走 _value_labels() 反查。"""
    if CS is None:
        return []
    labels = _value_labels()
    rows = list(CS.SLOTS) + [s for s in _extra_slots(skeleton) if isinstance(s, dict)]
    out: List[Dict[str, Any]] = []
    for s in rows:
        if not isinstance(s, CS.SlotDef):
            # extra_slots 里的项是 dict（schema 之外），原样转成题目
            key = str(s.get("key") or s.get("id") or "")
            if not key:
                continue
            out.append({"id": key, "text": s.get("ask") or s.get("label") or key,
                        "kind": "select" if s.get("values") else "text",
                        "options": [{"value": v, "label": labels.get(str(v), str(v))}
                                    for v in (s.get("values") or [])],
                        "default": s.get("default"), "why": s.get("note")})
            continue
        opts = [{"value": str(v), "label": labels.get(str(v), str(v))}
                for v in s.choice_values]
        out.append({
            "id": s.key,
            "text": s.ask,
            "kind": "select" if s.typ == "enum" else "text",
            "options": opts,
            "default": (list(s.default) if isinstance(s.default, (list, tuple))
                        else s.default),
            "why": s.note,
            "typ": s.typ,
            "must_ask": bool(s.must_ask),
            "strategy": strategy,
        })
    return out


def adapt_c_template(params: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    params = params or {}
    types = _strategies()
    if types is None:
        return {
            "_unavailable": True,
            "reason": "c/templates/registry.yaml 读不到，无法给出提问模板",
            "_adapter": "c/templates/registry.yaml（不可读）",
        }
    by_val = {t["value"]: t for t in types}
    want = str(params.get("type") or "").strip() or types[0]["value"]
    ent = by_val.get(want)
    if ent is None:
        return {
            "_source": "real",
            "ok": False,
            "error_code": "TEMPLATE_NOT_FOUND",
            "message": "未注册该类型：{0}（已注册：{1}）".format(
                want, "、".join(sorted(by_val))),
            "type": want,
        }

    qs = _questions(want, ent.get("skeleton"))
    if not qs:
        return {
            "_unavailable": True,
            "reason": "c/slots/schema.py 不可用，取不到槽位定义（不拿手写问题顶替）",
            "_adapter": "c/slots/schema.py（不可读）",
        }

    try:
        idx = int(params.get("index") or 0)
    except (TypeError, ValueError):
        idx = 0
    idx = max(0, min(idx, len(qs) - 1))

    return {
        "_source": "real",
        "type": want,
        "label": ent.get("label"),
        "template_id": ent.get("skeleton"),
        "total": len(qs),
        "index": idx,
        "question": qs[idx],
        "question_list": [{"id": q["id"], "text": q["text"]} for q in qs],
        "answers": {},
        "note": "题目按 c/slots/schema.py 的 8 个槽位顺序出；答案落点就是 config.json 的同名槽位",
        "_adapter": "c/slots/schema.py + c/templates/registry.yaml",
    }


def _render_vars(skeleton: Optional[str]) -> Dict[str, str]:
    """槽位 → 渲染变量名（来自模板 render.lines，如 entry→ENTRY_EXPR）。"""
    tpl = _load_yaml(C_TEMPLATES / "{0}.yaml".format(skeleton or ""))
    lines = ((tpl or {}).get("render") or {}).get("lines") or []
    out: Dict[str, str] = {}
    for row in lines:
        if not isinstance(row, dict):
            continue
        slot, line = row.get("slot"), str(row.get("line") or "")
        if not slot or "=" not in line:
            continue
        out[str(slot)] = line.split("=", 1)[0].strip()
    return out


def _field_map(cfg: Dict[str, Any], code: List[str], skeleton: Optional[str]) -> List[Dict[str, Any]]:
    """槽位 → strategy.py 的行号（真按变量名在渲染产物里定位，不猜行号）。"""
    vars_ = _render_vars(skeleton)
    slots = cfg.get("slots") or {}
    out: List[Dict[str, Any]] = []
    for slot, var in vars_.items():
        val = slots.get(slot)
        if not isinstance(val, dict):
            continue
        line_no = None
        for i, text in enumerate(code, start=1):
            if text.strip().startswith(var):
                line_no = i
                break
        quote = val.get("quote")
        out.append({
            "field": "{0}.value".format(slot),
            "slot": slot,
            "var": var,
            "line": line_no,
            "source": (str(quote) if quote else ("assumed" if val.get("assumed") else "未标注")),
            "assumed": bool(val.get("assumed")),
        })
    return out


def adapt_c_preview(params: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    """默认取 mtime 最新的 work/<cfg_id>/；?cfg=<cfg_id> 指定。"""
    params = params or {}
    want = str(params.get("cfg") or params.get("cfg_id") or "").strip()
    if want:
        work = C_WORK / want
        if not (work / "config.json").is_file():
            return {
                "_unavailable": True,
                "reason": "c/work/{0}/config.json 不存在".format(want),
                "_adapter": "c/work/{0}/（缺 config.json）".format(want),
            }
    else:
        cands = [p for p in C_WORK.glob("*/config.json") if p.is_file()] if C_WORK.is_dir() else []
        if not cands:
            return {
                "_unavailable": True,
                "reason": "c/work/*/config.json 一个都没有（C 侧还没生成过配置）",
                "_adapter": "c/work/*/config.json（未产出）",
            }
        work = max(cands, key=_mtime).parent

    cfg = _read_json(work / "config.json")
    if cfg is None:
        return {
            "_unavailable": True,
            "reason": "config.json 解析失败：{0}".format(work / "config.json"),
            "_adapter": str(work / "config.json"),
        }

    code: List[str] = []
    strat = work / "strategy.py"
    if strat.is_file():
        try:
            code = strat.read_text(encoding="utf-8").splitlines()
        except Exception:
            code = []

    assumed = _read_json(work / "assumed.json") or {}
    assumed_fields = [str(f.get("slot")) for f in (assumed.get("fields") or [])
                      if isinstance(f, dict) and f.get("slot")]

    pkg_meta = _read_json(work / "package.json") or {}
    # work/<cfg_id>/ 通常没有 package.json（那只在出包后才有）。骨架要靠
    # strategy_type 回 registry 查，不能因此把 field_map 交白卷。
    skeleton = pkg_meta.get("template_id")
    if not skeleton:
        reg = _load_yaml(C_REGISTRY) or {}
        ent = (reg.get("strategies") or {}).get(str(cfg.get("strategy_type") or ""))
        if isinstance(ent, dict):
            skeleton = ent.get("skeleton")

    packages: List[Dict[str, Any]] = []
    if C_PKGS.is_dir():
        for p in sorted(C_PKGS.glob("*/package.json")):
            m = _read_json(p) or {}
            packages.append({
                "package_id": m.get("package_id") or p.parent.name,
                "rank": m.get("rank"),
                "strategy_type": m.get("strategy_type"),
                "template_id": m.get("template_id"),
                "created_at": m.get("created_at") or datetime.fromtimestamp(
                    _mtime(p)).strftime("%Y-%m-%d %H:%M:%S"),
            })

    return {
        "_source": "real",
        "cfg_id": work.name,
        "as_of": datetime.fromtimestamp(_mtime(work / "config.json")).strftime("%Y-%m-%d %H:%M:%S"),
        "config_json": cfg,
        "strategy_type": cfg.get("strategy_type"),
        "template_id": skeleton,
        "code": code,
        "code_lines_count": len(code),
        "field_map": _field_map(cfg, code, skeleton),
        "assumed_fields": assumed_fields,
        "assumed_count": len(assumed_fields),
        "strategy_sha256": pkg_meta.get("strategy_sha256"),
        "config_sha256": pkg_meta.get("config_sha256"),
        "rank": pkg_meta.get("rank"),
        "mode": pkg_meta.get("mode"),
        "packages": packages,
        "note": "取 c/work/{0}/（config.json + strategy.py 真产物）；packages 为已出包清单".format(
            work.name),
        "_adapter": "c/work/<cfg_id>/config.json + strategy.py",
    }
