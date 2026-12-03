# -*- coding: utf-8 -*-
"""探针结果接口（只读 state/loop/probe_report_*.json）—— 给看板「把红灯的数说真」。

为什么有这条（R46 实测）
------------------------
overview.html / risk.html 上那条 F 折减红灯横幅，文字是**手写死**的：

    【红灯】F 折减超期：dry 已持续 300 个交易日（校准期 60），超期 240 …

2026-12-01 17:2x 实测真实值是 311 / 251 —— 横幅比真源落后一整轮，而它顶着
「数据源 P11、probe_report_41.json」的注释，看起来像读出来的。对外页面上的
数字只要有一个是抄的，其余数字就都不可信了。

本模块守三条：
  1. **只读**探针报告，不重算、不缓存成第二真源；
  2. 数字只认 `facts` 结构化字段，**不去 fact 那句中文里正则抠数**（改文案就静默失效）；
  3. 取不到就显式说「无法判定 + 缺什么」，**绝不回落到写死的旧数**。
"""
from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, Optional

ROOT = Path(__file__).resolve().parents[2]          # → quant/
LOOP = ROOT / "state" / "loop"


def _list_reports() -> list[Path]:
    if not LOOP.is_dir():
        return []
    def _key(p: Path) -> tuple[int, float]:
        digits = "".join(ch for ch in p.stem if ch.isdigit())
        return (int(digits) if digits else -1, p.stat().st_mtime)
    return sorted(LOOP.glob("probe_report_*.json"), key=_key)


def latest_report() -> tuple[Optional[dict], str]:
    """返回 (报告内容, 出处说明)。没有报告时 (None, 原因)。"""
    files = _list_reports()
    if not files:
        return None, f"{LOOP.relative_to(ROOT)} 下没有 probe_report_*.json"
    p = files[-1]
    try:
        return json.loads(p.read_text(encoding="utf-8-sig")), str(p.relative_to(ROOT))
    except (OSError, ValueError) as exc:
        return None, f"{p.name} 读不了：{type(exc).__name__}: {exc}"


def _probe(report: Optional[dict], pid: str) -> Optional[dict]:
    for r in (report or {}).get("results") or []:
        if r.get("probe") == pid:
            return r
    return None


def f_reduction_banner(report: Optional[dict], src: str = "") -> Dict[str, Any]:
    """把 P11 的结果翻译成横幅内容。纯函数，方便拿假报告做反例。

    返回 {show, tone, text, numbers, source}
      tone ∈ danger（超期红灯）/ ok（校准期内）/ unknown（取不到，指数不明说）
    """
    if report is None:
        return {"show": True, "tone": "unknown", "numbers": None, "source": src or "无",
                "text": "【无法判定】F 折减状态：没有探针报告，不显示任何数字（先跑 "
                        "scripts/run_probes.py --round <NN> --write）"}
    p11 = _probe(report, "P11")
    if p11 is None:
        return {"show": True, "tone": "unknown", "numbers": None, "source": src,
                "text": "【无法判定】F 折减状态：本轮探针报告里没有 P11，不显示任何数字"}
    facts = p11.get("facts") or {}
    need = ("dry_days", "calib", "overdue")
    lack = [k for k in need if not isinstance(facts.get(k), (int, float))]
    if lack:
        return {"show": True, "tone": "unknown", "numbers": None, "source": src,
                "text": f"【无法判定】F 折减状态：P11 没给出结构化数字（缺 {', '.join(lack)}），"
                        f"不拿 fact 中文里的数字凑"}
    nums = {"dry_days": int(facts["dry_days"]), "calib": int(facts["calib"]),
            "overdue": int(facts["overdue"]),
            "suppressed_uneffective": int(facts.get("suppressed_uneffective") or 0),
            "threshold": int(facts.get("threshold") or 0)}
    verdict = str(p11.get("verdict") or "").upper()
    rnd = report.get("round")
    if verdict == "RED":
        return {"show": True, "tone": "danger", "numbers": nums, "source": src,
                "text": (f"【红灯】F 折减超期：dry 已持续 {nums['dry_days']} 个交易日"
                         f"（校准期 {nums['calib']}），超期 {nums['overdue']}，"
                         f"其中 {nums['suppressed_uneffective']} 天该折未折；"
                         f"转正待老板审批（HR-75）。数据源：P11 @ 第 {rnd} 轮")}
    if verdict == "GREEN":
        return {"show": True, "tone": "ok", "numbers": nums, "source": src,
                "text": (f"F 折减：dry 已持续 {nums['dry_days']} 个交易日，"
                         f"校准期 {nums['calib']}，未超期。数据源：P11 @ 第 {rnd} 轮")}
    return {"show": True, "tone": "unknown", "numbers": nums, "source": src,
            "text": f"【无法判定】F 折减状态：P11 本轮判 {verdict or '空'}（数据不足）"}


def get_latest(params: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    """`GET /api/probes/latest`：本轮探针结论 + F 折减横幅内容。"""
    report, src = latest_report()
    if report is None:
        return {"ok": False, "error_code": "NO_PROBE_REPORT", "source": src,
                "banner": f_reduction_banner(None, src),
                "message": f"取不到探针报告：{src}"}
    results = report.get("results") or []
    mtime = ""
    try:
        mtime = datetime.fromtimestamp((ROOT / src).stat().st_mtime).astimezone().isoformat(timespec="seconds")
    except OSError:
        pass
    return {
        "ok": True,
        "round": report.get("round"),
        "generated_at": mtime,
        "source": src,
        "counts": {"total": report.get("total"), "red": report.get("red"),
                   "blocked": report.get("blocked"), "green": report.get("green")},
        "banner": f_reduction_banner(report, src),
        "probes": [{"probe": r.get("probe"), "verdict": r.get("verdict"),
                    "title": r.get("title"), "fact": r.get("fact"),
                    "repro": r.get("repro"), "facts": r.get("facts")} for r in results],
    }
