# -*- coding: utf-8 -*-
"""R24-02：把 G8 的覆盖证据（逐 trial × 8 门数值 + 8×8 秩相关矩阵）写进 state/gate_report.json。

为什么要这一步：`state/gate_report.json` 原来只有 M1 的参数覆盖 65/65，G8 这条门
「106 trial × 8 指标秩相关」在同一个文件里查不到，等于 G8 的结论不可复核。

本脚本**只做现场重算**，不编数：
  · trial 与门数值来自 `runs/<RUN>/gate_report.json`（有现成的 value/status/passed）
  · 秩相关用 pandas 的 spearman（两两 complete-case，NaN 成对剔除，剔除原因写进 invalid）
  · 缺的 trial / 缺的门一律计数并列出来，**不用 0 或均值填充**

⚠ 已知差异：issue 写「106 trial」，现存最多的一份 run 只有 98 个 trial
（`runs/RUN-001/ic` 98 个 parquet，gate_report.items 98 条）。本脚本把
`n_trials_expected=106 / n_trials_available=98` 两个数都写进去，差 8 条不补齐——
补齐就得造 trial，那是伪造证据。

用法（quant/ 下）：
  .venv\\Scripts\\python.exe scripts/append_g8_coverage.py --dry-run
  .venv\\Scripts\\python.exe scripts/append_g8_coverage.py
"""
from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

QUANT = Path(__file__).resolve().parents[1]
if str(QUANT) not in sys.path:
    sys.path.insert(0, str(QUANT))

GATES = ("G1", "G2", "G3", "G4", "G5", "G6", "G7", "G8")
GAIN = ("G1", "G3", "G4", "G5", "G6", "G7", "G8")     # G2 已 RETIRED，不参与相关
CST = timezone(timedelta(hours=8))
OUT = QUANT / "state" / "gate_report.json"
#: issue R24-02 里写的期望 trial 数。与实存不一致时如实并列，不凑数。
EXPECTED_TRIALS = 106


def pick_run(explicit: str = "") -> tuple[Path, Path]:
    """取 trial 数最多的那份 gate_report.json（并列取最新 mtime）。"""
    if explicit:
        p = Path(explicit)
        return p, p.parent
    cands = sorted(QUANT.glob("runs/*/gate_report.json"),
                   key=lambda p: (len(json.loads(p.read_text(encoding="utf-8")).get("items") or []),
                                  p.stat().st_mtime))
    if not cands:
        raise FileNotFoundError("runs/*/gate_report.json 一份都没有，无法重算 G8")
    p = cands[-1]
    return p, p.parent


def build(run_report: Path, run_dir: Path) -> dict:
    rep = json.loads(run_report.read_text(encoding="utf-8"))
    items = rep.get("items") or []
    rows = []
    per_gate = {g: {"valid": 0, "invalid": 0, "invalid_why": {}} for g in GATES}
    for it in items:
        g8 = (it.get("gates") or {}).get("G8") or {}
        row = {"trial_id": it.get("trial_id"), "expr": it.get("expr"),
               "g8_passed": g8.get("passed"), "g8_reason": g8.get("reason")}
        for g in GATES:
            gg = (it.get("gates") or {}).get(g) or {}
            v = gg.get("value")
            ok = isinstance(v, (int, float)) and not isinstance(v, bool)
            row[g] = float(v) if ok else None
            if ok:
                per_gate[g]["valid"] += 1
            else:
                per_gate[g]["invalid"] += 1
                why = (f"status={gg.get('status')}" if not gg else
                       ("非数值 value" if gg.get("value") is not None else "value=None"))
                per_gate[g]["invalid_why"][why] = per_gate[g]["invalid_why"].get(why, 0) + 1
        rows.append(row)

    # 8×8 秩相关：两两 complete-case（成对缺就成对剔，不填 0）
    import pandas as pd
    df = pd.DataFrame([{g: r[g] for g in GAIN} for r in rows], columns=list(GAIN))
    mat = df.corr(method="spearman")
    matrix = {g: {h: (None if pd.isna(mat.loc[g, h]) else round(float(mat.loc[g, h]), 6))
                  for h in GAIN} for g in GAIN}
    pairwise_n = {g: {h: int(df[[g, h]].dropna().shape[0]) for h in GAIN} for g in GAIN}
    # 秩相关为 null 时说明为什么（零方差 / 样本不足），不许留空白让人猜
    null_why: dict[str, str] = {}
    for g in GAIN:
        for h in GAIN:
            if matrix[g][h] is None and g != h:
                var_g = df[g].dropna().nunique()
                var_h = df[h].dropna().nunique()
                null_why[f"{g}~{h}"] = (f"零方差（{g} 取值 {var_g} 种 / {h} 取值 {var_h} 种）"
                                       if min(var_g, var_h) <= 1 else
                                       f"成对样本不足（{pairwise_n[g][h]}）")

    # G8 自身的结论分布：passed / 无基准放行 / 拦下
    n_pass = sum(1 for r in rows if r["g8_passed"] is True)
    n_fail = sum(1 for r in rows if r["g8_passed"] is False)
    n_null = sum(1 for r in rows if r["g8_passed"] is None)
    no_base = sum(1 for r in rows if "无已有因子" in str(r["g8_reason"] or ""))

    ic_files = sorted((run_dir / "ic").glob("*.parquet")) if (run_dir / "ic").exists() else []
    return {
        "schema": "g8_coverage/v1",
        "generated_at": datetime.now(CST).isoformat(timespec="seconds"),
        "generator": "quant/scripts/append_g8_coverage.py",
        "source_run": run_dir.name,
        "source_report": str(run_report.relative_to(QUANT)),
        "n_trials_available": len(items),
        "n_trials_expected": EXPECTED_TRIALS,
        "n_trials_gap": EXPECTED_TRIALS - len(items),
        "gap_note": ("现存 run 的 trial 数即实算上限；缺口不补齐——补齐等于伪造 trial。"
                     "要 106 条需先有产出 106 条 trial 的运行。"),
        "ic_series_files": len(ic_files),
        "n_rows_written": len(rows) * len(GATES),
        "gates": list(GATES),
        "gates_in_corr": list(GAIN),
        "per_gate_validity": per_gate,
        "g8_verdicts": {"passed": n_pass, "failed": n_fail, "null": n_null,
                        "no_baseline_released": no_base},
        "spearman_8x8": matrix,
        "pairwise_n": pairwise_n,
        "spearman_null_reasons": null_why,
        "invalid_rule": "value 非数值（RETIRED / None）→ 该 trial 该门记 None，成对相关时剔除，不填 0",
        "rows": rows,
    }


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="重算 G8 覆盖并追加进 state/gate_report.json")
    ap.add_argument("--report", default="", help="指定 runs/<RUN>/gate_report.json")
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args(argv)
    rp, rd = pick_run(a.report)
    g8 = build(rp, rd)
    cur = json.loads(OUT.read_text(encoding="utf-8")) if OUT.exists() else {}
    new = {**cur, "g8": g8}
    if not a.dry_run:
        OUT.write_text(json.dumps(new, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    if a.json:
        print(json.dumps(g8, ensure_ascii=False, indent=2)[:4000])
    else:
        print(f"source={g8['source_run']} trials={g8['n_trials_available']}"
              f"（期望 {g8['n_trials_expected']}，差 {g8['n_trials_gap']}）"
              f" ic 文件={g8['ic_series_files']}")
        print(f"G8 判定：passed={g8['g8_verdicts']['passed']} failed={g8['g8_verdicts']['failed']} "
              f"null={g8['g8_verdicts']['null']} 无基准放行={g8['g8_verdicts']['no_baseline_released']}")
        print("有效/无效：" + "  ".join(f"{g}={v['valid']}/{v['valid'] + v['invalid']}"
                                    for g, v in g8["per_gate_validity"].items()))
        print("spearman(G3,G4,G5,G8) 例：" + json.dumps(
            {g: {h: g8["spearman_8x8"][g][h] for h in ("G3", "G4", "G5", "G8")}
             for g in ("G3", "G4")}, ensure_ascii=False))
        print(f"{'dry-run 未落盘' if a.dry_run else '已写入 ' + str(OUT)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
