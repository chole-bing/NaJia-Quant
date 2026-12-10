# -*- coding: utf-8 -*-
"""策略研判卡：把已落盘的 T3 判断结论接到总览屏。

为什么需要它
------------
总览屏原有两块：
  * `/api/overview` 的四个指标卡 = 数据"接进来没有"（盈亏/涨跌/因子/告警）
  * `/api/overview/analysis` 的研判卡 = dsh brief 技能产出的"人话研判"

第二块依赖 dsh 宿主在跑，且要以工单方式把快照交给 agent 再写回回执。
实测 2026-11-28：dsh 未运行、两条历史工单 `analysis=null`
（raw="agent 没有产出文本，可能被中断"），所以研判区长期是空壳。

但 T3 的 `d/out/<date>/health_report.json` 里**本来就有机器判断结论**：
verdict / rolling_ir / mdd / consecutive_losses / reasons，
`interventions.json` 里还有 pending / executed / suppressed 的动作。
这些是真产物，不依赖 dsh，也不依赖今天有没有新数据。

本模块只做一件事：把这些已有结论如实读出来，标清数据日和来源，给页面一块
"不依赖 dsh 也能看到判断结果"的卡。**不重新计算、不推断、不编数。**

口径纪律（与 `adapt_overview.py` 一致）
--------------------------------------
1. 读不到就 `status=absent`，写清原因；绝不把旧结论当今天。
2. `as_of` 取 health_report.json 里的 `date` 字段，不用文件 mtime 冒充数据日。
3. `verdict` 原样透传，不翻译、不升级（broken 就是 broken，不改叫 watch）。
4. `_source` 只写真实来源路径，方便复核。
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Dict, List, Optional

QUANT = Path(__file__).resolve().parents[2]
D_OUT = QUANT / "d" / "out"

# verdict 只用于排序与配色，不改语义。顺序 = 风险从高到低。
VERDICT_ORDER = {"broken": 0, "degraded": 1, "watch": 2, "warmup": 3, "healthy": 4}
VERDICT_LABEL = {
    "broken": "已失效",
    "degraded": "降权",
    "watch": "观察",
    "warmup": "预热中",
    "healthy": "健康",
}


def _read_json(path: Path) -> Optional[Dict[str, Any]]:
    try:
        return json.loads(path.read_text(encoding="utf-8-sig"))
    except Exception:
        return None


def _latest_report_dir() -> Optional[Path]:
    """取 d/out 下**含 health_report.json** 的最新日期目录。

    刻意不按目录名排序取最新：d/out 里还有 orders_*.csv / probe_*.json 等
    非日期目录，且 2026-11-25 的目录是 M5 补跑生成的。只认真有产物的目录。
    """
    cands: List[Path] = []
    for p in D_OUT.iterdir() if D_OUT.is_dir() else []:
        if not p.is_dir():
            continue
        # 目录名实测是 2026-11-25（带横线，10 字符）。也兼容 20261125 写法，
        # 但不认 orders_*/probe_* 等非日期目录。两种都按"能否解析成合法日期"判。
        try:
            from datetime import date
            if len(p.name) == 8 and p.name.isdigit():
                date(int(p.name[:4]), int(p.name[4:6]), int(p.name[6:8]))
            else:
                parts = p.name.split("-")
                if len(parts) != 3:
                    continue
                date(int(parts[0]), int(parts[1]), int(parts[2]))
        except (ValueError, TypeError):
            continue
        if (p / "health_report.json").is_file():
            cands.append(p)
    return max(cands, key=lambda p: p.name) if cands else None


def build() -> Dict[str, Any]:
    """返回可直接挂到 /api/overview 的 `strategy_verdict` 段。"""
    base: Dict[str, Any] = {
        "status": "absent",
        "as_of": None,
        "source": None,
        "note": None,
        "strategies": [],
        "counts": {},
        "account_level": None,
        "interventions": None,
    }

    d = _latest_report_dir()
    if d is None:
        base["note"] = "d/out 下没有含 health_report.json 的日期目录，无判断结论可读"
        return base

    hr = _read_json(d / "health_report.json")
    if hr is None:
        base["note"] = f"{d.name}/health_report.json 读取失败或不是合法 JSON"
        base["source"] = str(d / "health_report.json")
        return base

    strategies = hr.get("strategies") or []
    rows: List[Dict[str, Any]] = []
    for s in strategies:
        if not isinstance(s, dict):
            continue
        v = str(s.get("verdict") or "").lower()
        rows.append({
            "strategy_id": s.get("strategy_id"),
            "verdict": v,
            "verdict_label": VERDICT_LABEL.get(v, v or "未知"),
            "weight_coeff": s.get("weight_coeff"),
            # 内部编号 06=A（内部编号③）：weight_basis 透传（旧报告无此字段时如实为 null，不编造）
            "weight_basis": s.get("weight_basis"),
            "rolling_ir_20d": s.get("rolling_ir_20d"),
            "rolling_ir_60d": s.get("rolling_ir_60d"),
            "mdd_60d": s.get("mdd_60d"),
            "consecutive_losses": s.get("consecutive_losses"),
            "reasons": s.get("reasons") or [],
        })
    rows.sort(key=lambda r: (VERDICT_ORDER.get(r["verdict"], 99), str(r["strategy_id"])))

    counts: Dict[str, int] = {}
    for r in rows:
        counts[r["verdict"]] = counts.get(r["verdict"], 0) + 1

    # 干预清单：有就读，没有就如实留空，不假装没做事
    iv = _read_json(d / "interventions.json")
    iv_sum = None
    if iv is not None:
        iv_sum = {
            "counts": iv.get("counts") or {},
            "scan_note": iv.get("scan_note"),
            "pending_ids": [x.get("id") for x in (iv.get("pending") or []) if isinstance(x, dict)],
        }

    base.update({
        "status": "ok" if rows else "absent",
        "as_of": hr.get("date"),
        "source": str(d / "health_report.json"),
        "note": None if rows else "health_report.json 里 strategies 为空",
        "strategies": rows,
        "counts": counts,
        "account_level": hr.get("account_level"),
        "interventions": iv_sum,
    })
    return base


def attach(data: Dict[str, Any]) -> Dict[str, Any]:
    """只加一个键，不动既有键（含 dsh 工单通道的 `analysis`）。"""
    if not isinstance(data, dict):
        return data
    data = dict(data)
    try:
        data["strategy_verdict"] = build()
    except Exception as exc:  # noqa: BLE001
        data["strategy_verdict"] = {
            "status": "error", "as_of": None, "source": None,
            "note": f"策略研判挂载异常：{type(exc).__name__}: {exc}",
            "strategies": [], "counts": {},
        }
    return data
