"""A 屏 · 因子挖掘工具目录与链路可视化（内部编号）。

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

三层扩展（内部编号，老板 2026-12-03 拍板「三层全要，分层展示」）
=============================================================
老板定义：①脚本层 engine/hypotheses*.py 各自干什么；②库层 pandas/numpy/回测框架
是什么、在本项目负责哪一步；③数据层 kh 接口/parquet/复权因子怎么取、口径差异在哪。
每层都要能点进去看细节。

* ``scan_libs()``（库层）：AST 扫全仓 import，按**第三方顶层包名**聚合；「是什么」
  取该包自己的 PyPI Summary（importlib.metadata，不手编）；「负责哪一步」取引用
  文件所在目录的语义（engine→挖掘/回测，d/gate→风控九步……目录→步骤是仓库结构
  事实，不是编造条目）；引用位置 file:line 全部真实。
* ``scan_data()``（数据层）：三张卡各有真源——
  · kh 接口：``d/kh_paths.py`` 模块 docstring + 公开常量/函数（AST，同脚本层判据）；
  · 复权口径：``d/factor_store.py`` / ``engine/panel.py`` 模块 docstring（口径原文照抄）；
  · parquet 清单：pyarrow 元数据（rows/cols/bytes/mtime），**不读全表**。
  扫不到的照样显式标缺，不许拿「文件存在」冒充「口径已写」。
"""
from __future__ import annotations

import ast
import json
import sys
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


def compute_live(days: List[Dict[str, Any]],
                 now: Optional[datetime] = None) -> Dict[str, Any]:
    """TASK-9 / 内部编号：运行链路**实时进度**，全部来自 state/pipeline 真实落盘。

    老板要求（TASK-9）：运行中显示「第 k/N 步 · 当前步名 · 已用时分」，每步完成
    即时刷新；未运行或已结束时回落显示上次结果。进度必须来自后端真实上报，
    不许前端估时。

    真实上报的机制事实（d/pipeline.py ``_run``）：
    · 每步开跑先写 ``status="running"`` + ``started_at`` 再执行（「先落 running，
      崩溃时能看出停在哪」），步结束原子改写终态与 ``duration_ms``。
    · 所以「有没有步在跑」= 任一天的 steps 里存在 ``status=="running"``；
    · 已用时分 = **服务器** now − 该步 started_at（服务器端算好，前端只渲染）。
    · running 步缺 started_at → elapsed=None 并显式写 reason（fail-closed，
      不编造「已用 0 秒」这种假数）。
    """
    now = now or datetime.now()
    running_doc: Optional[Dict[str, Any]] = None
    for d in days:                                  # days 已按日期排序，后者优先
        sts = d.get("steps") or []
        if any(isinstance(s, dict) and s.get("status") == "running" for s in sts):
            running_doc = d
    last = days[-1] if days else None
    fallback = {
        "running": False,
        "reason": "state/pipeline 里没有 status=running 的步（未在运行或已结束）",
        "last_as_of": (last or {}).get("as_of"),
        "last_updated_at": (last or {}).get("updated_at"),
        "N": N_CHAIN_STEPS,
        "note": "回落显示上次结果（本接口 steps/summary 即最近一天记录）",
    }
    if running_doc is None:
        return fallback

    sts = [s for s in (running_doc.get("steps") or []) if isinstance(s, dict)]
    cur_idx = next((i for i, s in enumerate(sts) if s.get("status") == "running"), None)
    if cur_idx is None:                             # 理论不可达（上面已筛过），硬失败不折中
        return {**fallback, "reason": "内部不一致：选中了 running 文档却找不到 running 步"}
    cur = sts[cur_idx]

    def _elapsed(doc_step: Dict[str, Any], running: bool) -> Optional[float]:
        if not running:
            ms = doc_step.get("duration_ms")
            return None if ms is None else round(ms / 1000.0, 3)
        raw = doc_step.get("started_at")
        if not raw:
            return None
        try:
            t0 = datetime.fromisoformat(str(raw))
        except ValueError:
            return None
        return round(max(0.0, (now - t0).total_seconds()), 3)

    elapsed = _elapsed(cur, running=True)
    live_steps = []
    for i, s in enumerate(sts):
        is_run = s.get("status") == "running"
        live_steps.append({
            "key": s.get("key"),
            "name": s.get("name"),
            "status": s.get("status"),
            "started_at": s.get("started_at"),
            "elapsed_sec": _elapsed(s, running=is_run),
            "error": s.get("error"),
            "is_current": (i == cur_idx),
        })

    # k 的语义：当前跑到第几步 = running 步在本次执行序列里的位次（1 起）。
    # N = 九步链路的固定步数（d/pipeline.py STEP_ORDER，写死 9 是结构事实）。
    return {
        "running": True,
        "k": cur_idx + 1,
        "N": N_CHAIN_STEPS,
        "current_step": cur.get("key"),
        "current_step_name": cur.get("name"),
        "current_started_at": cur.get("started_at"),
        "elapsed_sec": elapsed,
        "elapsed_note": (None if elapsed is not None
                         else "running 步缺 started_at 或时间格式不可解析 → 不给假耗时"),
        "as_of": running_doc.get("as_of"),
        "source_file": "state/pipeline/{0}".format(running_doc.get("_file", "")),
        "steps": live_steps,
        "finished": sum(1 for s in sts
                        if s.get("status") in ("ok", "skipped", "failed")),
        "failed": [s for s in sts if s.get("status") == "failed"],
        "note": "已用时分由服务器按 started_at 实算，前端只渲染不估时；"
                "每步结束 d.pipeline 原子改写终态，轮询即得即时刷新",
    }


N_CHAIN_STEPS = 9          # d/pipeline.py STEP_ORDER 固定九步（结构事实，非拍脑袋）

def _pipeline_verdict(bad: List[Dict[str, Any]], missing_steps: List[str]) -> str:
    """verdict 只许描述事实：异常步与缺失步都点名，一步不缺不异常才配说全绿。"""
    parts: List[str] = []
    if bad:
        parts.append("{0} 步异常：{1}".format(
            len(bad), "、".join("{0}({1})".format(s["key"], s["state"]) for s in bad)))
    if missing_steps:
        parts.append("缺步 {0}：{1}".format(len(missing_steps), "、".join(missing_steps)))
    return "九步全部 ok" if not parts else "；".join(parts)


def get_pipeline(_params: Optional[Dict[str, Any]] = None,
                 _payload: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    days = _load_pipe_days()
    if not days:
        return {
            "_source": "empty",
            "_unavailable": True,
            "reason": "state/pipeline/ 下没有任何一天记录",
            "steps": [],
            "history": [],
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

    # 加严（内部编号 PIPE-VERDICT，内部编号）：partial 日（只跑了部分步）不许总结成
    # 「九步全部 ok」——缺的步不是 ok，是没跑。期望键集以 d.pipeline.ORDER
    # 为唯一真源（导入失败不猜测，缺步检测退化为空集并如实输出）。
    try:
        from d.pipeline import ORDER as _PIPE_ORDER
    except Exception:                                    # noqa: BLE001
        _PIPE_ORDER = []
    _present = {s["key"] for s in steps}
    missing_steps = [k for k in _PIPE_ORDER if k not in _present]

    # 链路时间轴（内部编号，内部编号）：逐日九步状态史，按 as_of 升序，全读 state/pipeline 真源。
    # 口径 = 记录态（record status），不做产物加严——加严只对「最新一天」有意义，
    # 历史天的产物可能已被次日覆盖，拿它倒扣历史会造出假红。
    history = []
    for dday in days:
        hcounts: Dict[str, int] = {}
        for st in dday.get("steps", []):
            s_st = str((st or {}).get("status") or "unknown")
            hcounts[s_st] = hcounts.get(s_st, 0) + 1
        h_total = sum(hcounts.values())
        h_bad = hcounts.get("failed", 0) + hcounts.get("error", 0) + hcounts.get("unknown", 0)
        history.append({
            "date": dday.get("as_of"),
            "updated_at": dday.get("updated_at"),
            "total": h_total,
            "ok": hcounts.get("ok", 0),
            "skipped": hcounts.get("skipped", 0),
            "failed": hcounts.get("failed", 0),
            "unknown": hcounts.get("unknown", 0),
            "steps": [{"key": (st or {}).get("key"),
                       "status": str((st or {}).get("status") or "unknown")}
                      for st in dday.get("steps", []) if isinstance(st, dict)],
            "verdict": ("{0}/{1} ok".format(hcounts.get("ok", 0), h_total)
                        if h_bad == 0 else "{0}/{1} ok，{2} 异常".format(
                            hcounts.get("ok", 0), h_total, h_bad)),
        })

    return {
        "_source": "real",
        "as_of": latest.get("as_of"),
        "updated_at": latest.get("updated_at"),
        "source_file": "state/pipeline/{0}".format(latest.get("_file")),
        "days_on_record": len(days),
        "live": compute_live(days),
        "steps": steps,
        "history": history,
        "summary": {
            "steps": len(steps),
            "by_state": counts,
            "bad": [{"key": s["key"], "state": s["state"], "missing": s["missing_files"]}
                    for s in bad],
            "missing_steps": missing_steps,
            "verdict": _pipeline_verdict(bad, missing_steps),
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


# ---------------------------------------------------------------------------
# 三、库层（内部编号 ②）：AST 扫 import，第三方包聚合
# ---------------------------------------------------------------------------
LIB_SCAN_ROOTS = ("engine", "d", "scripts", "ui", "accept")
_LIB_SKIP_MARKS = SKIP_MARKS + ("__pycache__", "migrations", "_bak")
#: 项目本地顶层包名（不算「库」；判据：仓库里真实存在的目录/包）
_PROJECT_TOPS = {"engine", "d", "c", "b", "e", "scripts", "ui", "accept", "quant"}
#: 第三方 import 名 → PyPI 发行名别名（import 名 ≠ 发行名的已知几例；其余取不到就标缺）
_DIST_NAME_ALIAS = {"yaml": "PyYAML", "cv2": "opencv-python", "sklearn": "scikit-learn",
                    "PIL": "pillow", "dateutil": "python-dateutil", "jwt": "pyjwt"}


def _is_project_local(top: str) -> bool:
    """顶层名在仓库里能解析成真实目录/文件 → 项目本地，不是第三方库。

    脚本常把自身目录塞进 sys.path 再裸名 import（scripts/probes/xxx.py →
    import xxx），所以判据用**全仓 .py 文件名 + 目录名**集合，一次算好缓存。
    """
    global _REPO_NAMES
    if _REPO_NAMES is None:
        skip_marks = ("__pycache__", ".venv", "_设计交接包", "node_modules", "_bak")
        names = set()
        for p in ROOT.rglob("*.py"):
            if not any(m in str(p) for m in skip_marks):
                names.add(p.stem)
        for d in ROOT.rglob("*"):
            if d.is_dir() and not any(m in d.name or m in str(d) for m in skip_marks) \
                    and not d.name.startswith("."):
                names.add(d.name)
        _REPO_NAMES = names
    return top in _REPO_NAMES


_REPO_NAMES: Optional[set] = None


def _third_party_summary(top: str) -> Dict[str, Any]:
    """「是什么」取包自己的 PyPI Summary——不手编。取不到就显式标缺。"""
    try:
        from importlib import metadata as ilm
        dist = _DIST_NAME_ALIAS.get(top, top)
        try:
            ver, md = ilm.version(dist), ilm.metadata(dist) or {}
        except Exception:                                # noqa: BLE001
            ver, md = ilm.version(top), ilm.metadata(top) or {}
        return {"version": ver, "summary": md.get("Summary") or ""}
    except Exception:                                # noqa: BLE001
        return {"version": None, "summary": ""}
#: 目录 → 本项目步骤语义（仓库结构事实：引用发生在哪个目录，就归哪一步）
_DIR_STEP = [
    ("engine", "挖掘/回测引擎（候选生成·回测·评估）"),
    ("d/gate", "风控九步·发单门（F/E/W·敞口档位·M2 组合限额）"),
    ("d/f", "因子实现（F 系列）"),
    ("d/out", "产物落盘区"),
    ("scripts", "运维与校验脚本（探针·闸门·收轮）"),
    ("ui", "看板（HTTP 服务与页面）"),
    ("accept", "验收判据（契约·参数真源）"),
    ("d/", "数据与流水线"),
]


def _dir_semantic(rel_dir: str) -> str:
    rel = rel_dir.replace("\\", "/")
    for pref, label in _DIR_STEP:
        if rel.startswith(pref):
            return label
    return "其他"


def _stdlib_names() -> set:
    try:
        return set(sys.stdlib_module_names)          # py≥3.10
    except AttributeError:                           # pragma: no cover
        return {"json", "ast", "sys", "os", "re", "math", "pathlib", "typing",
                "datetime", "collections", "itertools", "functools", "logging",
                "sqlite3", "unittest", "argparse", "hashlib", "shutil", "time"}


def scan_libs() -> Dict[str, Any]:
    std = _stdlib_names()
    agg: Dict[str, Dict[str, Any]] = {}
    files_n = 0
    for rel in LIB_SCAN_ROOTS:
        base = ROOT / rel
        if not base.is_dir():
            continue
        for path in sorted(base.rglob("*.py")):
            if any(m in str(path) for m in _LIB_SKIP_MARKS):
                continue
            try:
                tree = ast.parse(path.read_text(encoding="utf-8-sig"))
            except Exception:                            # noqa: BLE001
                continue
            files_n += 1
            rel_posix = str(path.relative_to(ROOT)).replace("\\", "/")
            rel_dir = str(path.parent.relative_to(ROOT))
            sem = _dir_semantic(rel_dir)
            for node in ast.walk(tree):
                tops: List[str] = []
                if isinstance(node, ast.Import):
                    tops = [a.name.split(".")[0] for a in node.names]
                elif isinstance(node, ast.ImportFrom) and node.module and node.level == 0:
                    tops = [node.module.split(".")[0]]
                for t in tops:
                    if not t or t in std or t in _PROJECT_TOPS or t == "_" or _is_project_local(t):
                        continue
                    rec = agg.setdefault(t, {"name": t, "sites": [], "steps": set(),
                                             "files": set()})
                    if len(rec["sites"]) < 40:
                        rec["sites"].append({"file": rel_posix, "line": node.lineno})
                    rec["steps"].add(sem)
                    rec["files"].add(rel_posix)
    libs: List[Dict[str, Any]] = []
    for name, rec in sorted(agg.items(), key=lambda kv: -len(kv[1]["files"])):
        meta = _third_party_summary(name)
        libs.append({
            "name": name,
            "version": meta["version"],
            "summary": meta["summary"] or "未标注（该包未安装或无 PyPI Summary）",
            "summary_missing": not meta["summary"],
            "files_n": len(rec["files"]),
            "sites_n": len(rec["sites"]),
            "sites": rec["sites"],
            "steps": sorted(rec["steps"]),
            "on_error": "第三方库：本项目不做 raise 扫描，错误语义以官方文档为准；"
                        "本项目调用处的显式 raise 见脚本层对应条目",
        })
    return {
        "_source": "real",
        "scanned_roots": list(LIB_SCAN_ROOTS),
        "files_scanned": files_n,
        "libs_n": len(libs),
        "libs": libs,
        "note": "import AST 扫描聚合：顶层包名→版本/Summary 取 importlib.metadata（包自述，不手编）；"
                "「负责哪一步」取引用文件所在目录的结构语义；引用位置全部真实 file:line",
        "as_of": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
    }


def get_libs(_params: Optional[Dict[str, Any]] = None,
             _payload: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    return scan_libs()


# ---------------------------------------------------------------------------
# 四、数据层（内部编号 ③）：kh 接口 / 复权口径 / parquet 清单，全部扫真源
# ---------------------------------------------------------------------------
#: 数据层模块卡：kh 接口与复权口径的真源文件（模块 docstring 里就有口径原文）
DATA_MODULES = ("d/kh_paths.py", "d/factor_store.py", "engine/panel.py")
#: parquet 清单扫描目录（真数据 + 产物区；不递归 archive 大目录）
DATA_DIRS = ("data", "d/out")


def _module_card(rel: str) -> Dict[str, Any]:
    """模块 docstring 首段 + 公开函数签名/raise，判据与脚本层完全一致。"""
    p = ROOT / rel
    if not p.is_file():
        return {"module": rel, "exists": False,
                "note": "文件不在：显式标缺，不许拿旧缓存冒充"}
    try:
        tree = ast.parse(p.read_text(encoding="utf-8-sig"))
    except Exception as exc:                             # noqa: BLE001
        return {"module": rel, "exists": False,
                "note": "{0}: {1}".format(type(exc).__name__, exc)}
    doc = ast.get_docstring(tree) or ""
    head = " ".join(s.strip() for s in doc.splitlines()[:8] if s.strip())
    funcs = []
    for node in tree.body:
        if not isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            continue
        if node.name.startswith("_"):
            continue
        funcs.append({
            "name": node.name, "line": node.lineno,
            "purpose": _doc_first_line(node) or "未标注（函数无 docstring）",
            "inputs": _sig(node),
            "raises": _raises(node),
        })
    return {"module": rel, "exists": True,
            "file": rel,
            "doc_head": head or "未标注（模块无 docstring）",
            "doc_missing": not doc,
            "functions": funcs,
            "functions_n": len(funcs)}


def _parquet_meta(p: Path) -> Dict[str, Any]:
    st = p.stat()
    rows = cols = None
    err = None
    try:
        import pyarrow.parquet as pq
        md = pq.ParquetFile(p).metadata
        rows, cols = md.num_rows, md.num_columns
    except Exception as exc:                             # noqa: BLE001
        err = "{0}: {1}".format(type(exc).__name__, exc)
    return {"path": str(p.relative_to(ROOT)).replace("\\", "/"),
            "bytes": st.st_size,
            "mtime": datetime.fromtimestamp(st.st_mtime).strftime("%Y-%m-%d %H:%M:%S"),
            "rows": rows, "cols": cols,
            "meta_error": err}


def scan_data() -> Dict[str, Any]:
    modules = [_module_card(rel) for rel in DATA_MODULES]
    files: List[Dict[str, Any]] = []
    scanned = 0
    for rel in DATA_DIRS:
        base = ROOT / rel
        if not base.is_dir():
            continue
        for p in sorted(base.glob("*.parquet")):
            scanned += 1
            files.append(_parquet_meta(p))
    files.sort(key=lambda x: -x["bytes"])
    return {
        "_source": "real",
        "modules": modules,
        "modules_n": sum(1 for m in modules if m.get("exists")),
        "parquet_scanned": scanned,
        "parquet": files,
        "note": "kh/复权口径照抄模块 docstring 原文（AST 扫描，不手编）；"
                "parquet 行列数取 pyarrow 元数据，不读全表；口径差异以 docstring 原文为准",
        "as_of": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
    }


def get_data(_params: Optional[Dict[str, Any]] = None,
             _payload: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    return scan_data()
