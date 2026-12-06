# -*- coding: utf-8 -*-
"""质量闸门一屏（只读）：探针 / 裁定欠账 / 调优前置体检。

为什么有这条（第 55 轮）
------------------------
`audit_human_rulings.py` 的 25 条违规、`run_probes.py` 的退出码、`tu_preflight.py`
的 TU_READY/TU_BLOCKED 都只活在终端里。老板看板上看到的仍然是「PASS / 达标」，
而这三件事恰好是「PASS 是不是真的」的证据。本接口把它们原样搬上屏。

三条硬规矩（沿用 probe_api 的口径）
----------------------------------
1. **只读**，不重算、不缓存成第二真源；
2. 数字只认结构化字段，不去中文句子里正则抠数；
3. 取不到就 `null` + `missing[]` 写清缺什么，**绝不回落到写死的旧数或默认绿**。
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Dict, List

ROOT = Path(__file__).resolve().parents[2]          # → quant/
LOOP = ROOT / "state" / "loop"


def _pick(glob_pat: str) -> Path | None:
    files = sorted(LOOP.glob(glob_pat), key=lambda p: p.stat().st_mtime)
    return files[-1] if files else None


def _label(p: Path) -> str:
    """给出来源路径的短标签。控制组会在临时目录里跑，relative_to 会 ValueError，
    所以这里必须兜底——否则「缺源」本身会把接口打成 500，正是本卡要防的事。"""
    try:
        return str(p.relative_to(ROOT))
    except ValueError:
        return str(p)


def _load(p: Path | None) -> tuple[dict | None, str]:
    if p is None:
        return None, ""
    try:
        return json.loads(p.read_text(encoding="utf-8-sig")), _label(p)
    except (OSError, ValueError):
        return None, _label(p)


def build() -> Dict[str, Any]:
    missing: List[str] = []

    # ---- 探针 ----
    probe_doc, probe_src = _load(_pick("probe_report_*.json"))
    probe = None
    if probe_doc is None:
        missing.append((probe_src or "state/loop/probe_report_*.json") +
                       "（探针报告，读不到或解析失败）")
    else:
        red = int(probe_doc.get("red") or 0)
        blk = int(probe_doc.get("blocked") or 0)
        probe = {
            "round": probe_doc.get("round"),
            "total": probe_doc.get("total"),
            "green": probe_doc.get("green"),
            "red": red,
            "blocked": blk,
            # 与 run_probes.py 的退出码同义：1 有红 / 2 有 BLOCKED / 0 全绿
            "exit": 1 if red else (2 if blk else 0),
            "src": probe_src,
        }

    # ---- 裁定欠账 ----
    ev_doc, ev_src = _load(_pick("ruling_evidence_*.json"))
    rulings_doc, rulings_src = _load(LOOP / "human_rulings.json")
    rulings = None
    if rulings_doc is None:
        missing.append("state/loop/human_rulings.json（裁定台账）")
    elif ev_doc is None:
        # 台账在、欠账清单不在 → 只报总数，不假装「0 条欠账」
        rs = rulings_doc.get("rulings") or []
        missing.append((ev_src or "state/loop/ruling_evidence_*.json") +
                       "（裁定证据欠账清单）")
        rulings = {
            "applied": sum(1 for r in rs if r.get("applied") is True),
            "unapplied": sum(1 for r in rs if r.get("applied") is not True),
            "implemented": None,
            "decision_only": None,
            "bad_total": None,
            "bad_ids": None,
            "src": rulings_src,
        }
    else:
        rs = rulings_doc.get("rulings") or []
        counts = ev_doc.get("counts") or {}
        rulings = {
            "applied": sum(1 for r in rs if r.get("applied") is True),
            "unapplied": sum(1 for r in rs if r.get("applied") is not True),
            "implemented": counts.get("runtime", 0),
            "decision_only": sum(v for k, v in counts.items() if k != "runtime"),
            "bad_total": ev_doc.get("bad_total"),
            "bad_ids": (ev_doc.get("bad_ids") or [])[:30],
            "src": ev_src,
        }

    # ---- TU 前置体检 ----
    tu_doc, tu_src = _load(_pick("tu_preflight_*.json"))
    tu = None
    if tu_doc is None:
        missing.append((tu_src or "state/loop/tu_preflight_*.json") +
                       "（调优前置体检，读不到或解析失败）")
    else:
        tu = {
            "verdict": tu_doc.get("verdict"),
            "pkg_dirs": tu_doc.get("pkg_dirs"),
            "distinct_config_sha": tu_doc.get("distinct_config_sha"),
            "distinct_strategy_type": tu_doc.get("distinct_strategy_type"),
            "strategy_counts": tu_doc.get("strategy_counts"),
            # HR-77 三分口径（r59）：已开发 / 用途分级 / 可交付生产，结构化直传不抠中文
            "usage_levels": tu_doc.get("usage_levels"),
            "blocked_reasons": tu_doc.get("blocked_reasons") or [],
            "src": tu_src,
        }

    return {
        "probe": probe,
        "rulings": rulings,
        "tu": tu,
        "missing": missing,
        "note": ("本卡只陈述机器判据：探针 exit 由 red/blocked 现场推、"
                 "裁定欠账只数机读清单、TU 只报体检结论。缺源显示 null 与 missing，"
                 "不显示任何默认绿。"),
    }


def get_quality(_params: dict | None = None, _payload: Any = None, **_kw) -> Dict[str, Any]:
    """server 的 API 调用约定是 fn(params, payload)，这里两者都不用。"""
    return build()
