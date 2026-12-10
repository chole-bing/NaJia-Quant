# -*- coding: utf-8 -*-
"""B 屏（通达信公式转换）真产物适配。

覆盖端点
--------
b/report(GET)  ← `b/work/<item_id>/06_compare.json`（对拍结果，脚本真跑出来的）
b/grid(POST)   ← **没有真源**：见 adapt_b_grid 的说明，如实返回 _unavailable

为什么 b/report 的 items 只给「按方向的信号天数」
------------------------------------------------
`06_compare.json` 里两列都有的量只有一组：原公式触发天数(orig_signal_days)
与策略触发天数(strat_signal_days)。前端表格是「通达信口径 / khQuant 口径」两列，
所以只有这一组能名副其实地填进去；consistency / recall / false_pos 都是**单值指标**
（不是两源对比），硬塞进两列会变成"两边写同一个数"的假对比。
单值指标放在顶层字段（pass_rate / recall / verdict / gates），前端另有标签展示。

`b/packages` 目录当前不存在（B 侧还没出过包），所以 packages 返回空列表而不是编一个包号。
"""
from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional

QUANT = Path(__file__).resolve().parents[2]
B_ROOT = QUANT / "b"
B_WORK = B_ROOT / "work"
B_PKGS = B_ROOT / "packages"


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


def _num(v: Any) -> Optional[float]:
    try:
        f = float(v)
    except (TypeError, ValueError):
        return None
    return None if f != f else f


def _int(v: Any) -> Optional[int]:
    f = _num(v)
    return None if f is None else int(f)


def _packages() -> List[Dict[str, Any]]:
    """b/packages/*/package.json 真读；目录不存在就是空列表（B 侧尚未出包）。"""
    if not B_PKGS.is_dir():
        return []
    out: List[Dict[str, Any]] = []
    for p in sorted(B_PKGS.glob("*/package.json")):
        meta = _read_json(p)
        if not meta:
            continue
        out.append({
            "package_id": meta.get("package_id") or p.parent.name,
            "rank": meta.get("rank"),
            "item_id": meta.get("item_id"),
            "pass_rate": _num(meta.get("pass_rate")),
            "created_at": meta.get("created_at"),
        })
    return out


def _pick_compare(params: Dict[str, Any]) -> Optional[Path]:
    """?item=<work_id> 指定；否则取 mtime 最新的一份对拍结果。"""
    want = str(params.get("item") or params.get("item_id") or "").strip()
    if want:
        p = B_WORK / want / "06_compare.json"
        return p if p.is_file() else None
    hits = [p for p in B_WORK.glob("*/06_compare.json") if p.is_file()]
    if not hits:
        return None
    return max(hits, key=_mtime)


def adapt_b_report(params: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    params = params or {}
    path = _pick_compare(params)
    if path is None:
        return {
            "_unavailable": True,
            "reason": "b/work/*/06_compare.json 不存在（还没有跑过对拍），不给样例数",
            "items": [], "packages": _packages(),
            "_adapter": "b/work/*/06_compare.json（未产出）",
        }

    cmp = _read_json(path)
    if cmp is None:
        return {
            "_unavailable": True,
            "reason": "对拍结果读不出来（JSON 解析失败）：{0}".format(path),
            "items": [], "packages": _packages(),
            "_adapter": str(path),
        }

    by_dir = cmp.get("by_direction") if isinstance(cmp.get("by_direction"), dict) else {}

    def _row(key: str, label: str, block: Dict[str, Any]) -> Dict[str, Any]:
        orig = _int(block.get("orig_signal_days"))
        strat = _int(block.get("strat_signal_days"))
        return {
            "key": key,
            "label": label,
            "fmt": "int",
            "tdx": orig,
            "kh": strat,
            "same": orig is not None and orig == strat,
            "consistency": _num(block.get("consistency")),
            "recall": _num(block.get("recall")),
            "false_pos": _num(block.get("false_pos")),
            "verdict": block.get("verdict"),
            "note": block.get("reason"),
        }

    items: List[Dict[str, Any]] = []
    for key, label in (("buy", "买入方向信号天数"), ("sell", "卖出方向信号天数")):
        block = by_dir.get(key)
        if isinstance(block, dict):
            items.append(_row(key, label, block))
    if not items:
        items.append(_row("all", "全口径信号天数", cmp))

    consistency = _num(cmp.get("consistency"))
    return {
        "_source": "real",
        "as_of": datetime.fromtimestamp(_mtime(path)).strftime("%Y-%m-%d %H:%M:%S"),
        "item_id": path.parent.name,
        "items": items,
        # 顶层单值指标：与 items 的两列不重复，前端用标签展示
        "pass_rate": consistency,
        "consistency": consistency,
        "consistency_on_union": _num(cmp.get("consistency_on_union")),
        "recall": _num(cmp.get("recall")),
        "false_pos": _num(cmp.get("false_pos")),
        "direction": cmp.get("direction"),
        "verdict": cmp.get("verdict"),
        "reason": cmp.get("reason"),
        "gates": cmp.get("gates"),
        "by_direction": by_dir or None,
        "diff_count": _int(cmp.get("diff_count")),
        "diffs": (cmp.get("diffs") or [])[:50],
        "n_bars": _int(cmp.get("n_bars")),
        "union_days": _int(cmp.get("union_days")),
        "missed_by_strategy": _int(cmp.get("missed_by_strategy")),
        "extra_by_strategy": _int(cmp.get("extra_by_strategy")),
        "diff_report_md": cmp.get("diff_report_md"),
        "result_dir": cmp.get("result_dir"),
        "packages": _packages(),
        "total": len(items),
        "note": "读自 {0}；判定 {1}{2}".format(
            "b/work/{0}/06_compare.json".format(path.parent.name),
            cmp.get("verdict") or "未知",
            ("：" + str(cmp.get("reason"))) if cmp.get("reason") else ""),
        "_adapter": "b/work/*/06_compare.json",
    }


def adapt_b_grid(_params: Optional[Dict[str, Any]] = None,
                 _payload: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    """参数网格：**B 侧没有真源**，不许编。

    核实过程（2026-11-20）：
      · `b/batch.py:1261` 出包时写的 `param_grid` 恒为 `{}`，不是网格；
      · `b/check_pkg.py:60` 只校验 `param_grid` 是 dict，没有生成逻辑；
      · `grep -rn "grid" b/ c/ engine/` 除上述两处再无实现；
      · `b/work/*/02_candidates.json` 是**公式候选**（RVALID/VOK…），不是参数档位。
    所以这里返回空态 + 原因，而不是像 stub 那样发 8 条 `{fast:5+i*5}` 的假 trial。
    """
    return {
        "_unavailable": True,
        "reason": "B 侧没有参数网格产物：b/batch.py 的 param_grid 恒为空 dict，"
                  "02_candidates.json 是公式候选不是参数档位；不编造 trial",
        "count": 0,
        "trials": [],
        "queued": False,
        "note": "网格生成器尚未实现（需先在 B 侧定义候选参数与档位真源）",
        "_adapter": "b/（无网格真源）",
    }
