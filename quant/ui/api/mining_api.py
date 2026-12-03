"""A 屏 · 因子挖掘工具目录与链路可视化（HR-70）。

老板原话：「因子挖掘用的工具介绍在哪里？链路每步要可视化可追踪」。
两条硬约束，正好是这一屏最容易糊弄过去的地方：

1. **工具说明必须从代码扫描得出，不许手编列表。**
   所以本模块只做一件事：`ast` 解析 ``engine/*.py`` 与 ``d/f/*.py`` 的公开函数，
   用途取 docstring 首行、输入取真实签名、输出取返回标注或 docstring 的「返回」段、
   失败后果取函数体里真的 ``raise`` 了哪些异常。
   **扫不到就写「未标注」**——手补一句听起来很专业的话，比留空危险得多。

2. **链路状态读 state/pipeline/<date>.json 的真实记录，不拿「文件存在」冒充「跑过」。**
   ``d/pipeline.py`` 每步结束会原子写一条 ``{key,status,started_at,duration_ms,rows,error}``；
   这才是「上次成功何时 / 上次失败原因」的唯一来源。
   产物文件只用来做**加严**：记录说 ok、产物却不在 → 判 failed 并点名缺哪个文件
   （反例控制组就是靠这一条能真的变红，而不是页面永远一片绿）。
"""
from __future__ import annotations

import ast
import json
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional

ROOT = Path(__file__).resolve().parents[2]        # quant/
PIPE_DIR = ROOT / "state" / "pipeline"

# 扫描范围：因子挖掘引擎 + 因子实现。测试文件（_selftest/*_selftest）不进目录——
# 它们不是「工具」，混进来只会把条数做大。
TOOL_ROOTS = ("engine", "d/f")
SKIP_MARKS = ("_selftest", "selftest", "test_")

# 每一步的产物（来自 d/pipeline.py 各步 how 与 d/out 落盘命名）。
# 不在表里的步骤（probe / config）以记录本身为准，不硬造文件。
STEP_ARTIFACTS = {
    "flow": ("d/out", "flow_*.parquet"),
    "ingest": ("d/out", "events_*.parquet"),
    "events": ("d/out", "events_*.parquet"),
    "breadth": ("d/out", "breadth_daily.parquet"),
    "factors": ("d/out", "f_daily.parquet"),
    "chain": ("d/out", "orders_*.csv"),
    "config": ("d/config.yaml", None),
}


# ---------------------------------------------------------------------------
# 一、工具目录（AST 扫描）
# ---------------------------------------------------------------------------
def _doc_first_line(node: ast.AST) -> str:
    """取 docstring 里第一行「说人话」的内容。

    很多函数的 docstring 直接以「返回 xxx」「参数：」开头——那是段落标题，不是用途。
    拿它当用途，目录里就会出现 44 条「返回 (entry_open, tradable)：」这种废话，
    等于没写。所以跳过标题行，取第一句真实描述。
    """
    doc = ast.get_docstring(node) or ""
    skip = ("返回", "Returns", ":returns", "return:", "参数", "Args", ":param",
            "用法", "Usage", "示例", "Example", "-------", "=====")
    for line in doc.splitlines():
        s = line.strip()
        if not s or s.startswith(skip) or set(s) <= set("-=~ "):
            continue
        return s
    return ""


def _returns_section(node: ast.AST) -> str:
    doc = ast.get_docstring(node) or ""
    lines = doc.splitlines()
    for i, line in enumerate(lines):
        s = line.strip()
        if s.startswith(("返回", "Returns", ":returns", "return:")):
            body = [s.split(":", 1)[-1].strip()] if ":" in s else []
            for nxt in lines[i + 1: i + 4]:
                if not nxt.strip() or nxt.strip().startswith(("参数", "Args", "用法")):
                    break
                body.append(nxt.strip())
            return " ".join(x for x in body if x).strip()
    return ""


def _raises(node: ast.AST) -> List[str]:
    out: List[str] = []
    for sub in ast.walk(node):
        if isinstance(sub, ast.Raise) and sub.exc is not None:
            exc = sub.exc
            if isinstance(exc, ast.Call):
                exc = exc.func
            if isinstance(exc, ast.Name):
                out.append(exc.id)
            elif isinstance(exc, ast.Attribute):
                out.append(exc.attr)
    # 去重保序
    seen, uniq = set(), []
    for x in out:
        if x not in seen:
            seen.add(x)
            uniq.append(x)
    return uniq


def _sig(node: ast.FunctionDef) -> str:
    a = node.args
    parts = [x.arg for x in a.posonlyargs + a.args]
    defaults = [None] * (len(parts) - len(a.defaults)) + list(a.defaults)
    rendered = []
    for name, dflt, arg_node in zip(parts, defaults, a.posonlyargs + a.args):
        ann = ""
        if arg_node.annotation is not None:
            try:
                ann = ": " + ast.unparse(arg_node.annotation)
            except Exception:                                   # pragma: no cover
                ann = ""
        if dflt is not None:
            try:
                rendered.append("{0}{1}={2}".format(name, ann, ast.unparse(dflt)))
                continue
            except Exception:                                   # pragma: no cover
                pass
        rendered.append(name + ann)
    if a.vararg:
        rendered.append("*" + a.vararg.arg)
    for name, dflt, arg_node in zip([x.arg for x in a.kwonlyargs],
                                    [None] * (len(a.kwonlyargs) - len(a.kw_defaults)) + list(a.kw_defaults),
                                    a.kwonlyargs):
        ann = ""
        if arg_node.annotation is not None:
            try:
                ann = ": " + ast.unparse(arg_node.annotation)
            except Exception:                                   # pragma: no cover
                pass
        rendered.append("{0}{1}={2}".format(name, ann, ast.unparse(dflt)) if dflt is not None
                        else name + ann)
    if a.kwarg:
        rendered.append("**" + a.kwarg.arg)
    return "({0})".format(", ".join(rendered))


def scan_tools() -> Dict[str, Any]:
    tools: List[Dict[str, Any]] = []
    files: List[Dict[str, Any]] = []
    for rel in TOOL_ROOTS:
        base = ROOT / rel
        if not base.is_dir():
            continue
        for path in sorted(base.glob("*.py")):
            if any(m in path.stem for m in SKIP_MARKS):
                continue
            try:
                src = path.read_text(encoding="utf-8-sig")
                tree = ast.parse(src)
            except Exception as exc:                            # noqa: BLE001
                files.append({"file": str(path.relative_to(ROOT)).replace("\\", "/"),
                              "error": "{0}: {1}".format(type(exc).__name__, exc)})
                continue
            n = 0
            for node in tree.body:                              # 只收模块顶层函数
                if not isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                    continue
                if node.name.startswith("_"):
                    continue
                n += 1
                ret_ann = ""
                if node.returns is not None:
                    try:
                        ret_ann = ast.unparse(node.returns)
                    except Exception:                           # pragma: no cover
                        ret_ann = ""
                raises = _raises(node)
                purpose = _doc_first_line(node)
                _pkg = rel.replace("/", ".").replace("\\", ".")
                _mod = "{0}.{1}".format(_pkg, path.stem) if _pkg else path.stem
                _args = _arg_names(node)
                tools.append({
                    "id": "{0}::{1}".format(path.stem, node.name),
                    "module": rel,
                    "file": str(path.relative_to(ROOT)).replace("\\", "/"),
                    "line": node.lineno,
                    "purpose": purpose or "未标注（函数无 docstring）",
                    "doc_missing": not purpose,
                    "inputs": _sig(node),
                    "output": ret_ann or _returns_section(node) or "未标注",
                    "failure": ("抛 " + " / ".join(raises)) if raises else "未标注（无显式 raise）",
                    "raises": raises,
                    # NF75 第二层「怎么用」：给出可复制的 import + 调用骨架（参数名来自真实签名）
                    "usage": "from {0} import {1}\n{1}({2})".format(_mod, node.name, _args),
                    # NF75 第三层「出错怎么办」：有显式 raise 就点名；没有就直说「不保证失败即报错」
                    "on_error": (("捕获 {0}；按 docstring 的 Raises 段处理".format(" / ".join(raises)))
                                 if raises else
                                 "无显式 raise：入参不合法时可能返回空结果而不是抛错，"
                                 "调用前必须自己校验参数（这是已知缺口，不是承诺）"),
                })
            files.append({"file": str(path.relative_to(ROOT)).replace("\\", "/"),
                          "functions": n, "lines": src.count("\n") + 1})
    missing_doc = sum(1 for t in tools if t["doc_missing"])
    return {
        "_source": "real",
        "scanned_roots": list(TOOL_ROOTS),
        "files_scanned": len(files),
        "tools_n": len(tools),
        "doc_missing": missing_doc,
        "tools": tools,
        "files": files,
        "note": "本目录由 ast 扫描生成（scripts/gen_mining_tools.py 同一实现）；"
                "purpose 为空的条目显式标 doc_missing，不许手补",
        "as_of": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
    }


def get_tools(_params: Optional[Dict[str, Any]] = None,
              _payload: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    return scan_tools()


# ---------------------------------------------------------------------------
# 二、链路可视化（读真实记录 + 产物加严）
# ---------------------------------------------------------------------------
def _load_pipe_days() -> List[Dict[str, Any]]:
    out = []
    if not PIPE_DIR.is_dir():
        return out
    for p in sorted(PIPE_DIR.glob("*.json")):
        if p.name.startswith("_"):
            continue
        try:
            d = json.loads(p.read_text(encoding="utf-8-sig"))
        except Exception:                                        # noqa: BLE001
            continue
        if isinstance(d, dict) and isinstance(d.get("steps"), list):
            d["_file"] = p.name
            out.append(d)
    return out


def _artifact(step_key: str) -> Optional[Dict[str, Any]]:
    spec = STEP_ARTIFACTS.get(step_key)
    if not spec:
        return None
    rel, pattern = spec
    p = ROOT / rel
    if pattern is None:
        if not p.is_file():
            return {"path": rel, "exists": False, "lines": None,
                    "mtime": None, "missing_files": [rel]}
        st = p.stat()
        try:
            lines = p.read_text(encoding="utf-8-sig", errors="ignore").count("\n") + 1
        except Exception:                                        # noqa: BLE001
            lines = None
        return {"path": rel, "exists": True, "lines": lines,
                "mtime": datetime.fromtimestamp(st.st_mtime).strftime("%Y-%m-%d %H:%M:%S"),
                "missing_files": []}
    hits = sorted(p.glob(pattern)) if p.is_dir() else []
    if not hits:
        return {"path": "{0}/{1}".format(rel, pattern), "exists": False, "lines": None,
                "mtime": None, "missing_files": ["{0}/{1}".format(rel, pattern)]}
    newest = max(hits, key=lambda x: x.stat().st_mtime)
    st = newest.stat()
    return {
        "path": str(newest.relative_to(ROOT)).replace("\\", "/"),
        "exists": True,
        "lines": None,
        "bytes": st.st_size,
        "mtime": datetime.fromtimestamp(st.st_mtime).strftime("%Y-%m-%d %H:%M:%S"),
        "missing_files": [],
        "candidates": len(hits),
    }


def get_pipeline(_params: Optional[Dict[str, Any]] = None,
                 _payload: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    days = _load_pipe_days()
    if not days:
        return {
            "_source": "empty",
            "_unavailable": True,
            "reason": "state/pipeline/ 下没有任何一天记录",
            "steps": [],
            "note": "无记录就是无记录，页面显示灰态，不许显示绿",
        }

    latest = days[-1]
    by_key: Dict[str, List[Dict[str, Any]]] = {}
    for d in days:
        for st in d["steps"]:
            if isinstance(st, dict) and st.get("key"):
                by_key.setdefault(st["key"], []).append({**st, "_date": d.get("as_of")})

    steps = []
    for st in latest["steps"]:
        key = st.get("key")
        runs = by_key.get(key, [])
        oks = [r for r in runs if r.get("status") == "ok"]
        fails = [r for r in runs if r.get("status") not in (None, "ok", "skipped")]
        art = _artifact(key)

        # 加严：记录说 ok，但产物不在 → 这一步今天不能算过。
        broken = bool(art and not art["exists"])
        state = st.get("status") or "unknown"
        if broken and state == "ok":
            state = "failed"

        steps.append({
            "key": key,
            "name": st.get("name"),
            "state": state,
            "record_status": st.get("status"),
            "started_at": st.get("started_at"),
            "elapsed_ms": st.get("duration_ms"),
            "rows": st.get("rows"),
            "error": st.get("error"),
            "artifact": art,
            "missing_files": (art or {}).get("missing_files") or [],
            "artifact_broken": broken,
            "last_ok_date": oks[-1]["_date"] if oks else None,
            "last_fail": ({"date": fails[-1]["_date"], "error": fails[-1].get("error")}
                          if fails else None),
            "status_source": "state/pipeline/{0}".format(latest.get("_file")),
        })

    counts: Dict[str, int] = {}
    for s in steps:
        counts[s["state"]] = counts.get(s["state"], 0) + 1
    bad = [s for s in steps if s["state"] not in ("ok", "skipped")]
    return {
        "_source": "real",
        "as_of": latest.get("as_of"),
        "updated_at": latest.get("updated_at"),
        "source_file": "state/pipeline/{0}".format(latest.get("_file")),
        "days_on_record": len(days),
        "steps": steps,
        "summary": {
            "steps": len(steps),
            "by_state": counts,
            "bad": [{"key": s["key"], "state": s["state"], "missing": s["missing_files"]}
                    for s in bad],
            "verdict": "九步全部 ok" if not bad else "{0} 步异常：{1}".format(
                len(bad), "、".join("{0}({1})".format(s["key"], s["state"]) for s in bad)),
        },
        "note": "状态与耗时读 state/pipeline 真实记录；产物只用于加严"
                "（记录 ok 但文件不在 → 判 failed 并点名缺哪个）",
    }

def _arg_names(node: ast.AST) -> str:
    """从签名生成调用骨架：只写参数名，不编造示例值（编值就是假文档）。"""
    a = getattr(node, "args", None)
    if a is None:
        return ""
    names = [x.arg for x in list(getattr(a, "posonlyargs", [])) + list(a.args)]
    if names and names[0] in ("self", "cls"):
        names = names[1:]
    if getattr(a, "vararg", None):
        names.append("*" + a.vararg.arg)
    names += [x.arg for x in a.kwonlyargs]
    if getattr(a, "kwarg", None):
        names.append("**" + a.kwarg.arg)
    return ", ".join(names)
