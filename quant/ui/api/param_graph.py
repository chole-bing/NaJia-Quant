"""参数依赖图（NF72-内部编号）。

数据只有两个来源，**不画没有出处的边**：
  ① `d/param_docs.json` 的 `pairs_with` —— 人工维护的「常一起读」关系；
  ② 同一 `inputs.call_sites` 上的共现 —— 静态扫描得到的事实（同一行代码读了这几个参数）。

两种边分开标 `kind`（declared / co_site），因为它们的可信度不同：
declared 是「设计上就该一起看」，co_site 只是「碰巧同一行读了」——共现不是因果。
页面必须把这两类画成不同线型，否则读图的人会把巧合当依赖。

悬空边（端点不在 69 条里）不静默丢弃，计数后报出来：那说明 param_docs 有脏数据。
"""
from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any, Dict, List, Optional

ROOT = Path(__file__).resolve().parents[2]
DOCS = ROOT / "d" / "param_docs.json"


def _as_list(v: Any) -> List[str]:
    """pairs_with 在 param_docs.json 里既有 list 也有 str（实测）。str 直接遍历会按字符拆开，
    于是图里冒出 232 条「a / s / _」这种悬空边——这不是数据脏，是我读错了类型。

    v2.8.37（2026-12-07）：str 里是「id（中文注解）、id（注解）」的整句，
    按标点拆会把注解里的逗号当成分隔符，切出「正是它把」「score 口径的乘数吃掉」
    这种碎片，然后整句被误判 prose 丢掉——实测 10 条真实关系没进图
    （SLIPPAGE_TICKS↔COMMISSION_RATE「一个按比例一个按价格档位」等）。
    改成直接从整句正则抽取合法参数 id（a.b 形式），注解文字自然被忽略。
    """
    if v is None:
        return []
    if isinstance(v, str):
        return re.findall(r"[A-Za-z_][A-Za-z0-9_]*\.[A-Za-z0-9_.]+", v)
    if isinstance(v, (list, tuple)):
        return [str(x) for x in v if str(x).strip()]
    return [str(v)]


def _docs() -> Dict[str, Any]:
    if not DOCS.is_file():
        return {}
    return {k: v for k, v in json.loads(DOCS.read_text(encoding="utf-8-sig")).items()
            if not str(k).startswith("_")}


def _build() -> Dict[str, Any]:
    rows = _docs()
    if not rows:
        return {"_source": "empty", "_unavailable": True,
                "reason": "d/param_docs.json 缺失或为空", "nodes": [], "edges": []}

    # v2.8.37（2026-12-07）：节点带上 param_docs 已有的大白话字段，供页面悬停/点击直接读。
    # 这些字段是真源里人工维护好的，不在这里现编——「给傻子都能看懂」靠的是把它们显示出来。
    nodes = [{"id": k,
              "name": (v or {}).get("name_cn") or k,
              "tier": (v or {}).get("tier") or "unknown",
              "locked": bool((v or {}).get("locked")),
              "value": (v or {}).get("value"),
              "unit": (v or {}).get("unit") or "",
              "meaning": (v or {}).get("meaning") or "（该参数暂无「是什么」说明）",
              "final_effect": (v or {}).get("final_effect") or "（该参数暂无「调高调低会怎样」说明）",
              "chain": (v or {}).get("chain") or "（该参数暂无「串联影响」说明）"}
             for k, v in sorted(rows.items())]
    ids = {n["id"] for n in nodes}

    edges: List[Dict[str, Any]] = []
    dangling: List[Dict[str, str]] = []
    prose: List[str] = []          # pairs_with 里写成整句而不是 id 的条目，单独计数，不冒充边
    seen = set()

    def _add(a: str, b: str, kind: str, why: str) -> None:
        if a == b:
            return
        key = (a, b, kind) if a < b else (b, a, kind)
        if key in seen:
            return
        seen.add(key)
        for x in (a, b):
            if x not in ids:
                dangling.append({"edge": "{0}->{1}".format(a, b), "missing": x, "kind": kind})
                return
        edges.append({"a": a, "b": b, "kind": kind, "why": why})

    for k, v in rows.items():
        for p in _as_list((v or {}).get("pairs_with")):
            # 实测：pairs_with 里混着带中文注解的写法，如
            # "chain.max_industry_pos（行业集中度）"——注解不是 id 的一部分，剥掉再找；
            # 剥完还找不到就照实记悬空边（不许为了零悬空把错的当对的）。
            cand = re.sub(r"[（(][^）)]*[）)]\s*$", "", p).strip() or p
            # 只认「像参数路径」的候选（a.b / a.b_c）。pairs_with 里有整句中文描述，
            # 拆成词再连边只会造出「正是它把」这种假节点——那不是数据脏，是不该连。
            if not re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*\.[A-Za-z0-9_.]+", cand):
                prose.append("{0}: {1}".format(k, p[:40]))
                continue
            _add(k, cand, "declared", "pairs_with")

    # 同一 call site 上的共现：一行代码读了 3 个参数 → 两两连边（上限 10 个/站点，防爆炸）
    site_map: Dict[str, List[str]] = {}
    for k, v in rows.items():
        for site in ((v or {}).get("inputs") or {}).get("call_sites") or []:
            site_map.setdefault(str(site), []).append(k)
    for site, ks in site_map.items():
        ks = sorted(ks)[:10]
        for i in range(len(ks)):
            for j in range(i + 1, len(ks)):
                _add(ks[i], ks[j], "co_site", site)

    deg: Dict[str, int] = {n["id"]: 0 for n in nodes}
    for e in edges:
        deg[e["a"]] += 1
        deg[e["b"]] += 1
    for n in nodes:
        n["degree"] = deg[n["id"]]
    isolated = [n["id"] for n in nodes if n["degree"] == 0]

    return {
        "_source": "real",
        "nodes_n": len(nodes),
        "edges_n": len(edges),
        "edges_by_kind": {"declared": sum(1 for e in edges if e["kind"] == "declared"),
                          "co_site": sum(1 for e in edges if e["kind"] == "co_site")},
        "prose_skipped_n": len(prose),
        "prose_skipped": prose[:8],
        "dangling_n": len(dangling),
        "dangling": dangling[:10],
        "isolated_n": len(isolated),
        "isolated": isolated[:10],
        "nodes": nodes,
        "edges": edges,
        "note": "declared=设计上的配合；co_site=同一行代码共读（共现非因果）。"
                "悬空边计数不为 0 说明 param_docs 有端点不存在",
    }


def get_graph(params: Optional[Dict[str, Any]] = None,
              _payload: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    """GET /api/params/graph              全图
       GET /api/params/graph?path=<参数>  该参数 1 跳子图（反查「它和谁连」）
    """
    doc = _build()
    if doc.get("_unavailable"):
        return doc
    params = params or {}
    path = str(params.get("path") or "").strip()
    if not path:
        return doc

    ids = {n["id"] for n in doc["nodes"]}
    if path not in ids:
        raise ValueError("参数不存在：{0}（共 {1} 条，见 GET /api/params/graph）".format(
            path, len(ids)))
    keep = {path}
    for e in doc["edges"]:
        if path in (e["a"], e["b"]):
            keep.update((e["a"], e["b"]))
    return {
        "_source": "real",
        "center": path,
        "nodes": [n for n in doc["nodes"] if n["id"] in keep],
        "edges": [e for e in doc["edges"] if e["a"] in keep and e["b"] in keep],
        "nodes_n": len(keep),
        "edges_n": sum(1 for e in doc["edges"] if e["a"] in keep and e["b"] in keep),
        "note": "1 跳子图：只含直接相连的参数",
    }
