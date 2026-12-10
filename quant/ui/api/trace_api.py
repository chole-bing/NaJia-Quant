# -*- coding: utf-8 -*-
"""运行追踪接口（内部编号 · 看板 PT「运行追踪」页数据面）
==============================

职责（只读）：
  · GET /api/trace/runs          列出 state/run_trace/*.json 里已记录的 run
  · GET /api/trace?run_id=x      读某次运行的 steps[] 与 effective_params[]
  · GET /api/trace?run_id=x&p=参数路径
                                 反查：某参数被哪一步用走 + 与 accept/params.yaml
                                 默认值差在哪（yaml_default / override / hardcoded）

数据契约（D 路生成，本模块只消费）：
    state/run_trace/<run_id>.json = {
        "run_id": ..., "generated_at": ...,
        "steps": [{step, name?, callsite?, params_used?, ...}],
        "effective_params": [{path, value, source ∈ {yaml_default,override,hardcoded},
                              callsite: 文件:行, ...}]
    }
    D 路可能并行演进字段——本模块对缺字段一律「显式未记录」，不猜、不补造。

诚实原则（页面的硬承诺，接口先守住）：
  · run 文件不存在 / 目录为空 → recorded=false，message 以「本次运行未记录」开头，
    绝不返回编造的 run、绝不返回假步骤；
  · 某参数没出现在 effective_params 里 → 反查结果如实「未记录」，不推断；
  · 只读 state/run_trace/**，不写它（那是 D 路的领地）。
"""
from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any, Dict, List, Optional

ROOT = Path(__file__).resolve().parents[2]          # ui/api/trace_api.py → quant/
TRACE_DIR = ROOT / "state" / "run_trace"
PARAMS_YAML = ROOT / "accept" / "params.yaml"

# run_id 只允许安全字符，防路径穿越（../ 之类直接 400 语义拒绝）
_RUN_ID_OK = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_.\-]{0,120}$")

VALID_SOURCES = ("yaml_default", "override", "hardcoded")


def _safe_run_id(v: Any) -> Optional[str]:
    s = str(v or "").strip()
    return s if _RUN_ID_OK.match(s) else None


def _list_run_files() -> List[Path]:
    if not TRACE_DIR.is_dir():
        return []
    return sorted(TRACE_DIR.glob("*.json"), key=lambda p: p.stat().st_mtime, reverse=True)


def _read_run(run_id: str) -> Optional[Dict[str, Any]]:
    p = TRACE_DIR / (run_id + ".json")
    if not p.is_file():
        return None
    try:
        return json.loads(p.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None


def _default_values() -> Dict[str, Any]:
    """accept/params.yaml 的 default（行级解析，不引 yaml 依赖；只取 path/default 两键）。"""
    out: Dict[str, Any] = {}
    try:
        text = PARAMS_YAML.read_text(encoding="utf-8")
    except OSError:
        return out
    cur: Optional[str] = None
    in_params = False
    for raw in text.splitlines():
        if raw.strip() == "params:":
            in_params = True
            continue
        if not in_params:
            continue
        if raw.startswith("- path:"):
            cur = raw.split(":", 1)[1].strip()
            out[cur] = None
            continue
        if cur and raw.startswith("  default:") and not raw.startswith("   "):
            v = raw.split(":", 1)[1].strip().strip("'\"")
            try:
                out[cur] = float(v) if ("." in v or "e" in v.lower()) else int(v)
            except ValueError:
                out[cur] = v
    return out


# ---------------------------------------------------------------------------
def get_runs(_params: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    """`GET /api/trace/runs`：已记录的 run 清单（目录为空时如实空态）。"""
    files = _list_run_files()
    runs: List[Dict[str, Any]] = []
    for f in files[:50]:
        run_id = f.stem
        doc = None
        try:
            doc = json.loads(f.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            pass
        runs.append({
            "run_id": run_id,
            "file": str(f.relative_to(ROOT)),
            "generated_at": (doc or {}).get("generated_at"),
            "steps_count": len((doc or {}).get("steps") or []),
            "params_count": len((doc or {}).get("effective_params") or []),
            "readable": doc is not None,
            # 内部编号：verdict 透传给清单，前端据此把非法值反例 run 标红（只读 D 路已判定的
            # 字段，本模块不判也不改）。
            "verdict": (doc or {}).get("verdict"),
            "invalid_reasons": (doc or {}).get("invalid_reasons"),
        })
    return {
        "ok": True,
        "trace_dir": str(TRACE_DIR.relative_to(ROOT)),
        "dir_exists": TRACE_DIR.is_dir(),
        "count": len(files),
        "runs": runs,
        "note": ("尚无任何运行追踪记录（state/run_trace/ 为空或不存在）。"
                 "D 路生成 run_trace 后这里会自动列出；页面显式提示「本次运行未记录」，"
                 "不画假图、不编造 run。") if not runs else None,
    }


def get_trace(params: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    """`GET /api/trace`：单次运行的步骤 + 生效参数（可选 ?p= 反查单参数）。"""
    qs = params or {}
    run_id = _safe_run_id(qs.get("run_id"))
    if not run_id:
        avail = [f.stem for f in _list_run_files()[:20]]
        return {
            "ok": False, "error_code": "MISSING_RUN_ID", "recorded": False,
            "message": "缺 run_id 参数。可用 run_id：" + (", ".join(avail) or "（无——本次运行未记录）"),
            "available_runs": avail,
        }

    doc = _read_run(run_id)
    if doc is None:
        avail = [f.stem for f in _list_run_files()[:20]]
        return {
            "ok": True, "recorded": False, "run_id": run_id,
            "message": "本次运行未记录：state/run_trace/%s.json 不存在（或不是合法 JSON）。"
                       "不编造步骤，不画假图。" % run_id,
            "steps": [], "effective_params": [],
            "available_runs": avail,
        }

    steps: List[Dict[str, Any]] = list(doc.get("steps") or [])
    eparams: List[Dict[str, Any]] = list(doc.get("effective_params") or [])
    defaults = _default_values()

    # 每条生效参数补「与 accept/params.yaml 默认值差在哪」。D 路已给 default 的用 D 路
    # 的真值；没给的从 accept/params.yaml 台账补。diff 只比较，不改写 D 路的 source 字段。
    for ep in eparams:
        p = str(ep.get("path") or "")
        dv = ep.get("default", defaults.get(p))
        ep["yaml_default"] = dv
        val = ep.get("value")
        ep["differs_from_default"] = (dv is not None and val is not None and val != dv)
        if ep.get("source") not in VALID_SOURCES:
            ep["source_note"] = "D 路未给合法 source 字段（%r），原样透传不猜" % ep.get("source")

    # 反查：?p=参数路径 → 被哪几步用走 + 默认值差异
    # （D 路步骤字段名是 seq / params_read；params_used 作旧名兜底）
    # 匹配规则：全路径相等，或 section 后缀相等（chain.total_asset ↔ total_asset）。
    # 只做这两种确定性匹配，不做模糊猜测。
    param_filter = str(qs.get("p") or qs.get("param") or "").strip()

    def _pmatch(a: Any) -> bool:
        a = str(a or "")
        return a == param_filter or a.endswith("." + param_filter)

    focused: Optional[Dict[str, Any]] = None
    if param_filter:
        hits = [ep for ep in eparams if _pmatch(ep.get("path"))]
        used_in = []
        for s in steps:
            pu = s.get("params_read", s.get("params_used"))
            names = pu if isinstance(pu, list) else ([pu] if pu else [])
            callsite = str(s.get("callsite") or "")
            if any(_pmatch(n) for n in names) or _pmatch(callsite):
                used_in.append({"seq": s.get("seq"), "name": s.get("name"),
                                "callsite": callsite or None})
        if not hits:
            focused = {
                "path": param_filter, "recorded": False,
                "message": "本次运行未记录该参数（effective_params 与 steps 里都没有它）——"
                           "不推断它「应该」被谁用走。",
                "used_in_steps": [], "yaml_default": defaults.get(param_filter),
            }
        else:
            full_path = str(hits[0].get("path") or param_filter)
            # 内部编号 修（PT-运行追踪）：这里原来只有一个 yaml_default，取自**当前**
            # accept/params.yaml；而该次运行记录里的 default 是**运行时**的值。
            # 实测 PT-内部编号 002-bad-default：运行记录 default=5000，当前 yaml=100000，
            # 页面却显示「yaml 默认值 100000 · 与默认值一致」——两个数差 20 倍还说一致。
            # 那正是这页要防的误读（拿现在的 yaml 解释过去那次运行）。两个时点分开给。
            run_default = hits[0].get("default")
            yaml_now = defaults.get(full_path)
            changed = (run_default is not None and yaml_now is not None
                       and run_default != yaml_now)
            focused = {
                "path": full_path, "query": param_filter, "recorded": True,
                "entries": hits,
                "used_in_steps": used_in,
                "run_time_default": run_default,
                "yaml_default_now": yaml_now,
                "yaml_changed_since_run": changed,
                # 兼容旧字段：语义改为「运行时的默认值」，并另给 now 那个
                "yaml_default": run_default if run_default is not None else yaml_now,
                "differs_from_default": any(h.get("differs_from_default") for h in hits),
                "differs_from_yaml_now": (hits[0].get("value") is not None
                                          and yaml_now is not None
                                          and hits[0].get("value") != yaml_now),
                "note": (("该参数在本次运行后被改过：运行记录默认 %r，当前 accept/params.yaml 为 %r。"
                          "不能拿当前 yaml 解释那次运行。" % (run_default, yaml_now))
                         if changed else None),
            }

    # 整次运行的差异汇总（内部编号 · 内部编号）：逐条 diff 已经有了，但老板要看的是
    # 「这次运行和现在的真源差几项、差在哪」，不是自己在 40 行里找红点。
    d_override = [ep.get("path") for ep in eparams if ep.get("source") == "override"]
    d_now = [ep.get("path") for ep in eparams if ep.get("differs_from_yaml_now")]
    d_nodef = [ep.get("path") for ep in eparams
               if ep.get("yaml_default") is None and ep.get("default") is None]
    diff_summary = {
        "params_recorded": len(eparams),
        "override_count": len(d_override),
        "override_paths": d_override,
        "differs_from_yaml_now_count": len(d_now),
        "differs_from_yaml_now_paths": d_now,
        "no_default_count": len(d_nodef),
        "verdict": ("red" if (doc.get("verdict") == "red") else
                    "changed" if d_now else "consistent"),
        "note": ("该次运行与当前 accept/params.yaml 的差异：{0} 项 override，"
                 "{1} 项运行后又被改过。".format(len(d_override), len(d_now))),
    }

    return {
        "ok": True, "recorded": True, "run_id": run_id,
        "diff_summary": diff_summary,
        "generated_at": doc.get("generated_at") or doc.get("created_at"),
        "schema": doc.get("schema"),
        "verdict": doc.get("verdict"),
        "invalid": doc.get("invalid"),
        "invalid_reasons": doc.get("invalid_reasons"),
        "steps": steps,
        "effective_params": eparams,
        "steps_count": len(steps),
        "params_count": len(eparams),
        "note": ("D 路未下发 effective_params（本次运行未记录生效参数明细）" if not eparams else None),
        "focused": focused,
    }
