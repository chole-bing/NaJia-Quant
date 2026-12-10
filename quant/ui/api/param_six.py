"""参数六段说明书（内部编号 · 老板原话「选六段大白话 + 依赖箭头图」）。

老板给的反例是 `F_volume M2 缩量`：原来只有一句
「5日均成交量>20日均量且低于此值→触发缩量」，不懂项目的人看完仍不知道
「谁给它、什么格式、它算什么、结果给谁、有没有校验」。所以六段固定为：

  ① 名字与大白话   ② 输入契约（谁给/格式/区间）   ③ 运行时做了什么运算
  ④ 输出契约（给谁/有无校验）   ⑤ 连锁（和谁配合）   ⑥ 决策依据（哪条裁定/哪个文件）

数据全部来自 `d/param_docs.json`（由 scripts/gen_params_doc.py 从 accept/params.yaml +
人工段落生成）与 `state/run_trace/*.json` 的真实 callsite。**抽不到就写「缺」**，
不许用「暂无说明」四个字糊过去，也不许拿契约章节号冒充依据（元规则 49）。

与既有气泡的分工：气泡（bubbleHtml）是悬停快查；本接口是**可交付的说明书**，
多出 ②③④ 三段与依赖箭头，并且逐段标 missing，页面据此把「缺」画成红标。
"""
from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any, Dict, List, Optional

ROOT = Path(__file__).resolve().parents[2]
DOCS = ROOT / "d" / "param_docs.json"
TRACE_DIR = ROOT / "state" / "run_trace"

SEGMENTS = (
    ("what", "① 它是什么（大白话）"),
    ("input", "② 输入契约：谁给、什么格式、什么区间"),
    ("runtime", "③ 运行时：拿它做了什么运算"),
    ("output", "④ 输出契约：结果给谁、有没有校验"),
    ("chain", "⑤ 连锁：和谁配合、互相怎么影响"),
    ("basis", "⑥ 决策依据：哪条裁定 / 哪个文件"),
)


def _as_list(v: Any) -> List[str]:
    """同 param_graph：pairs_with 可能是 str，直接遍历会拆成字符。"""
    if v is None:
        return []
    if isinstance(v, str):
        return [x for x in re.split(r"[、,，;；\s]+", v.strip()) if x]
    if isinstance(v, (list, tuple)):
        return [str(x) for x in v if str(x).strip()]
    return [str(v)]


def _load_docs() -> Dict[str, Any]:
    if not DOCS.is_file():
        return {}
    return json.loads(DOCS.read_text(encoding="utf-8-sig"))


def _trace_evidence(path: str) -> List[Dict[str, Any]]:
    """从运行追踪里找这个参数真实被读到时的情况（source/value/callsite）。"""
    out: List[Dict[str, Any]] = []
    if not TRACE_DIR.is_dir():
        return out
    for p in sorted(TRACE_DIR.glob("*.json")):
        try:
            d = json.loads(p.read_text(encoding="utf-8-sig"))
        except Exception:                                    # noqa: BLE001
            continue
        for e in (d.get("effective_params") or []):
            if isinstance(e, dict) and e.get("path") == path:
                out.append({"run_id": d.get("run_id") or p.stem,
                            "value": e.get("value"), "source": e.get("source"),
                            "callsite": e.get("callsite"),
                            "in_range": e.get("in_range")})
    return out[-3:]


def _seg(docs: Dict[str, Any], path: str) -> Dict[str, Any]:
    v = docs.get(path)
    if not isinstance(v, dict):
        return {"path": path, "found": False, "segments": [], "arrows": [],
                "note": "d/param_docs.json 未收录该参数 → 六段全部「缺」，不编"}

    inputs = v.get("inputs") or {}
    calls = [str(x) for x in (inputs.get("call_sites") or [])]
    pairs = _as_list(v.get("pairs_with"))
    traces = _trace_evidence(path)

    what = " / ".join(x for x in [v.get("name_cn"), v.get("meaning")] if x)
    # 内部编号④（内部编号）：param_docs 里人工维护的整段说明优先——v["input"] 是补段返工
    # 写的「谁喂它+格式+读点+校验」整段；给整段就不再拼装碎片，避免一段话被拆散。
    input_text = str(v.get("input") or "").strip()
    if input_text:
        inp = [input_text]
    else:
        inp = []
        inp.append("来源：{0}（locator={1}）".format(v.get("source") or "缺", v.get("locator") or "缺"))
        inp.append("类型/区间：{0}，默认 {1}，单位 {2}".format(
            v.get("range") if v.get("range") is not None else "缺",
            v.get("default") if v.get("default") is not None else "缺",
            inputs.get("unit") or v.get("unit") or "缺"))
        if calls:
            inp.append("读取点 {0} 处：{1}".format(len(calls), "、".join(calls[:6])
                                                   + ("…" if len(calls) > 6 else "")))
        else:
            inp.append("读取点：缺（静态扫描不到 call_sites）")

    # 内部编号：段内容为空但登记了「为什么没有」时，把原因显示出来，missing 仍为 True。
    # 只显示原因、不冒充内容——否则页面一个红标配一片空白，等于让用户猜。
    # 内部编号 修顺序：原因必须在拼「运行证据」**之前**落地。此前先拼 traces 再判 `not runtime`，
    # 于是只要有一条 value trace，runtime 就非空 → 缺因永远不显示，页面出现
    # 「红标 missing=True + 只有一句运行证据 + 不告诉你为什么缺」的自相矛盾形态（io.out_dir 实测）。
    runtime = v.get("runtime") or ""
    if not runtime and v.get("runtime_missing_reason"):
        runtime = "缺：" + str(v["runtime_missing_reason"])
    if traces:
        runtime = (runtime + "｜") if runtime else ""
        runtime += "运行证据：" + "；".join(
            "{0} 读到 {1}（source={2}，callsite={3}）".format(
                t["run_id"], t["value"], t["source"], t["callsite"]) for t in traces)

    out_contract = v.get("outputs") or ""
    if not out_contract and v.get("outputs_missing_reason"):
        out_contract = "缺：" + str(v["outputs_missing_reason"])
    segs = [
        {"key": "what", "label": SEGMENTS[0][1], "text": what, "missing": not what},
        {"key": "input", "label": SEGMENTS[1][1], "text": "；".join(inp),
         "missing": not v.get("source") or not calls},
        # 内部编号 · PARAMDOC-RUNTIME-GAP：运行证据（「某 run_id 读到某值」）只说明这个值被谁读过，
        # 不等于「拿它做了什么运算」。此前把 traces 当内容 → 判据绿着、③ 段其实只有一句 value
        # trace，于是 66 条参数「六段齐全」而 runtime 段全是空的。
        # 判据 = 文档里是否真有 runtime 文本；缺因（runtime_missing_reason）不算内容，
        # 它只让 text 显示「缺：为什么」，missing 仍为 True，不冒充已有内容。
        {"key": "runtime", "label": SEGMENTS[2][1], "text": runtime,
         "missing": not v.get("runtime")},
        {"key": "output", "label": SEGMENTS[3][1], "text": out_contract,
         "missing": not v.get("outputs")},
        {"key": "chain", "label": SEGMENTS[4][1],
         "text": "；".join([x for x in [v.get("chain"), ("常一起读：" + "、".join(pairs)) if pairs else ""] if x]),
         "missing": not (v.get("chain") or pairs)},
        {"key": "basis", "label": SEGMENTS[5][1],
         "text": str(v.get("decision") or "").strip() or v.get("basis") or "",
         "missing": not (str(v.get("decision") or "").strip() or v.get("basis"))},
    ]
    # 依赖箭头：文件 → 读取点 → 产物。只画有证据的边，没证据就少一条，不硬凑。
    arrows = [{"from": v.get("source") or "?", "to": calls[0] if calls else "?",
               "label": "读取"},
              {"from": calls[0] if calls else "?", "to": out_contract or "?",
               "label": "产出" if out_contract else "产出（缺）"}]
    if pairs:
        arrows.append({"from": path, "to": "、".join(pairs[:3]), "label": "共同读取"})

    missing_n = sum(1 for s in segs if s["missing"])
    return {
        "path": path, "found": True,
        "name": v.get("name_cn") or path,
        "tier": v.get("tier"), "locked": v.get("locked"),
        "segments": segs,
        "arrows": arrows,
        "call_sites": calls,
        "coverage": "{0}/6 段有内容".format(6 - missing_n),
        "missing_n": missing_n,
    }


def _denominators() -> Dict[str, Any]:
    """四个分母 + 各自含义（现场从 scripts/param_denominator_report.py 数，禁写死）。

    内部编号：老板/审核方问「一共多少参数」时，系统里有血缘 76 / 说明 69 / 配置 57 三个数，
    各回答不同问题。接口必须把它们连同含义一起给出，并在缺失时如实标 null + reason，
    不许只回一个裸 count 让人猜。
    """
    try:
        import sys as _sys
        _root = Path(__file__).resolve().parents[2]
        if str(_root) not in _sys.path:
            _sys.path.insert(0, str(_root))
        from scripts.param_denominator_report import compute as _compute
        rep = _compute()
        return {
            "_source": "real",
            "lineage": rep["lineage"], "docs": rep["docs"], "config": rep["config"],
            "page": rep["page"], "page_reason": rep.get("page_reason"),
            "canonical": rep["canonical"], "canonical_note": rep["canonical_note"],
            "labels": rep["labels"],
        }
    except Exception as exc:                                   # noqa: BLE001
        return {"_source": "empty", "reason": f"分母无法现场计算：{type(exc).__name__}: {exc}"}


def get_six(params: Optional[Dict[str, Any]] = None,
            _payload: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    """GET /api/params/six?path=chain.max_symbol_pos（不给 path 则返回索引）。"""
    params = params or {}
    docs = _load_docs()
    rows = {k: v for k, v in docs.items() if not str(k).startswith("_")}
    path = str(params.get("path") or params.get("p") or "").strip()

    if not path:
        idx = [{"path": k, "name": (v or {}).get("name_cn") or k,
                "tier": (v or {}).get("tier")}
               for k, v in sorted(rows.items())]
        # 内部编号：对外「一共有多少参数」必须带口径，不许只丢一个裸数（审核方连续多轮：三口径并存）
        return {"_source": "real" if idx else "empty", "count": len(idx), "params": idx,
                "denominators": _denominators(),
                "hint": "带 ?path=<参数路径> 取六段；denominators 说明四个数各回答什么"}

    if path not in rows:
        raise ValueError("参数不存在：{0}（共 {1} 条，见 GET /api/params/six 索引）".format(
            path, len(rows)))
    return {"_source": "real", **_seg(rows, path)}
