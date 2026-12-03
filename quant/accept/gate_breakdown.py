# -*- coding: utf-8 -*-
"""逐门通过条数明细（B1 ③ 的 run 级替代证据）。

为什么需要它
------------
`accept` 的 B1 在没有 official 包时退到 run 级证据，而原来能拿到的只有
`gate_report.json` 顶层的 `pbo` / `n_trials` —— 那是**汇总量**，回答不了
「G3 过了几条、G4 卡在哪、G7 是不是全挤在阈值附近」。审计一问就得现场翻 98 条 items。

本模块把 `items[*].gates` 逐门聚合成一张表，落到 `runs/<RUN>/gates_breakdown.md`：
与 `gate_report.json` 同目录同 run，任何一条汇总数都能顺着表回到明细。

三列口径
--------
| 列 | 含义 | 为什么要有它 |
|---|---|---|
| 通过条数 | passed=true 的条数 / 有判决的条数 | B1 ③ 要的就是这个 |
| 极值 | 该门 value 的 min ~ max | 判断「全卡在阈值附近」还是「差得远」 |
| 卡点原因 | failed 条目的 reason 频次 Top3 | 让人不用猜为什么过不去 |

G2 已 RETIRED（不参与判决），表里保留一行说明它为何不在统计里 ——
删掉会让后来的人以为漏了一道门。

用法
----
    python -m accept.gate_breakdown              # 扫全部 run
    python -m accept.gate_breakdown RUN-001      # 只做一个
"""
from __future__ import annotations

import json
import re
from collections import Counter
from pathlib import Path
from typing import Any, Dict, List, Optional

try:                                          # 作为脚本跑（sys.path[0] = accept/）
    from ._safeout import write_report
except ImportError:                           # 作为包导入（accept.xxx）
    from _safeout import write_report  # type: ignore

QUANT = Path(__file__).resolve().parents[1]
RUNS = QUANT / "runs"

GATE_ORDER = ["G1", "G2", "G3", "G4", "G5", "G6", "G7", "G8"]
# 门名必须与 engine/gates.py 头部契约（L4-L11）逐字对齐。
# 2026-11-20 修正：旧版把 G5/G6 写成「PBO / DSR」的顺序反了，G8 误写「换手」。
# 数字来源（gate_report.json 的 G1..G8 键）一直是对的，错的是这张标签表；
# 但标签错会让人按错门去修（把 DSR 门当 PBO 门改），所以必须对齐。
GATE_TITLE = {
    "G1": "编译通过 + 回测跑通",
    "G2": "（已裁撤）与 G4 同判一条 RankIC 序列",
    "G3": "扣成本后累计收益 > 0",
    "G4": "朴素 t > 3.5 且有效天数 T ≥ 120",
    "G5": "DSR > 0.95（分母 = trials 行数）",
    "G6": "PBO < 0.40（CSCV, S=16）",
    "G7": "分段一致 ≥ 3/4 季度 IC 同号",
    "G8": "与已有因子 |rho| < 0.75",
}


def _num(v: Any) -> Optional[float]:
    return float(v) if isinstance(v, (int, float)) and not isinstance(v, bool) else None


def summarize_run(run_dir: Path) -> Optional[Dict[str, Any]]:
    gr = run_dir / "gate_report.json"
    if not gr.is_file():
        return None
    try:
        d = json.loads(gr.read_text(encoding="utf-8"))
    except Exception:                                           # noqa: BLE001
        return None
    items = d.get("items") or []
    if not items:
        return None

    rows: List[Dict[str, Any]] = []
    for g in GATE_ORDER:
        status_cnt: Counter = Counter()
        passed_true = passed_judged = 0
        vals: List[float] = []
        reasons: Counter = Counter()
        for it in items:
            x = (it.get("gates") or {}).get(g) or {}
            status_cnt[str(x.get("status") or "MISSING")] += 1
            p = x.get("passed")
            if isinstance(p, bool):
                passed_judged += 1
                passed_true += int(p)
                if not p:
                    r = str(x.get("reason") or "").strip()
                    reasons[r[:40] or "（无 reason）"] += 1
            v = _num(x.get("value"))
            if v is not None:
                vals.append(v)
        rows.append({
            "gate": g,
            "title": GATE_TITLE.get(g, ""),
            "status": ",".join(f"{k}×{v}" for k, v in status_cnt.items()),
            "passed_true": passed_true,
            "passed_judged": passed_judged,
            "rate": (passed_true / passed_judged) if passed_judged else None,
            "vmin": min(vals) if vals else None,
            "vmax": max(vals) if vals else None,
            "top_reasons": reasons.most_common(3),
        })
    return {"run_id": str(d.get("run_id") or run_dir.name), "items": len(items),
            "pbo": d.get("pbo"), "n_trials": d.get("n_trials"), "rows": rows}


def _fmt(v: Optional[float]) -> str:
    if v is None:
        return "—"
    if abs(v) >= 1000 or (v != 0 and abs(v) < 0.001):
        return f"{v:.3e}"
    return f"{v:.4f}"


def render_md(s: Dict[str, Any]) -> str:
    L: List[str] = []
    L.append(f"# 逐门通过条数 · {s['run_id']}")
    L.append("")
    L.append(f"> 由 `python -m accept.gate_breakdown` 生成，数据源 `runs/{s['run_id']}/gate_report.json`。"
             f"共 {s['items']} 条 trial，顶层 pbo={s['pbo']}，n_trials={s['n_trials']}。")
    L.append(">")
    L.append("> 这张表就是 B1 ③ 要的 run 级替代证据：每道门各自的通过条数，"
             "不是「全过 7 条」这种汇总量。")
    L.append("")
    L.append("| 门 | 含义 | 判决状态 | 通过条数 | 通过率 | value 极值 |")
    L.append("|---|---|---|---|---|---|")
    for r in s["rows"]:
        rate = "—" if r["rate"] is None else f"{r['rate'] * 100:.1f}%"
        cnt = "—" if not r["passed_judged"] else f"{r['passed_true']} / {r['passed_judged']}"
        ext = "—" if r["vmin"] is None else f"{_fmt(r['vmin'])} ~ {_fmt(r['vmax'])}"
        L.append(f"| **{r['gate']}** | {r['title']} | {r['status']} | {cnt} | {rate} | {ext} |")
    L.append("")
    L.append("## 卡点原因（各门 failed 条目的 reason 频次 Top3）")
    L.append("")
    any_reason = False
    for r in s["rows"]:
        if r["top_reasons"]:
            any_reason = True
            L.append(f"- **{r['gate']}**：" + "；".join(f"「{x}」×{n}" for x, n in r["top_reasons"]))
    if not any_reason:
        L.append("- 各门均无 failed 条目（或 failed 未写 reason）")
    L.append("")
    L.append("## 怎么读这张表")
    L.append("")
    L.append("- **通过条数**是硬指标：某门 0/98 说明它真的在拦人，不是「差不多过了」。")
    L.append("- **value 极值**看的是「差多少」：极值贴着阈值 → 调参一下可能过（要警惕过拟合）；"
             "极值离阈值很远 → 该门与当前因子族不匹配，换族比调参更实在。")
    L.append("- **G2 不参与统计**：2026-11-16 裁撤（D29），与 G4 判同一条 RankIC 序列，"
             "G4 ⊆ G2，独家拦下 0 条。表里保留它、通过数记 0/0，是为了让「8 道门」这个数对得上。")
    return "\n".join(L) + "\n"


def build(run: str) -> Path:
    rd = RUNS / run
    s = summarize_run(rd)
    if s is None:
        raise SystemExit(f"[SKIP] {run}：没有 gate_report.json 或 items 为空")
    out, note = write_report(rd / "gates_breakdown.md", render_md(s), newline="\n")
    if out is None:
        raise SystemExit(f"[FAIL] gates_breakdown.md {note}")
    if note != "ok":
        print(f"⚠ gates_breakdown.md {note}")
    return out


def main(argv: List[str]) -> int:
    targets = argv or [p.name for p in sorted(RUNS.iterdir())
                       if p.is_dir() and (p / "gate_report.json").is_file()]
    if not targets:
        print("没有任何 run 带 gate_report.json")
        return 1
    for run in targets:
        try:
            p = build(run)
            print(f"[OK] {p.relative_to(QUANT)}")
        except SystemExit as exc:
            print(str(exc))
    return 0


if __name__ == "__main__":
    import sys
    sys.exit(main(sys.argv[1:]))
