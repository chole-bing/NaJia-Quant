# -*- coding: utf-8 -*-
"""R31-05/B：b/runs 证据链缺口清单（只读扫描，不跑新 trial、不改 G4 阈值）。

裁定 B 要求「明确的缺口清单：缺哪些字段 / 哪些包」，不许只写「样本不足」。
本脚本把 12 个 c 包逐包核对 Q11 双 sha / C6 重渲 / G4 显著性 / run 归属字段，
再核对 b/runs 与各 RUN 的 gate_report / breakdown / rounds 产物，输出 Markdown。
凡是读不到的，一律记 MISSING，不猜、不补、不静默当通过。
"""
from __future__ import annotations

import glob
import json
from collections import Counter
from datetime import datetime
from pathlib import Path

Q = Path(__file__).resolve().parents[1]
OUT = Q / "reports" / "b_runs_evidence_gap.md"

# 一条包证据链至少要有这些字段；缺哪个记哪个
PKG_FIELDS = [
    ("gates.Q11.sha_a", lambda d: (d.get("gates") or {}).get("Q11", {}).get("sha_a") if isinstance((d.get("gates") or {}).get("Q11"), dict) else None),
    ("gates.Q11.sha_b", lambda d: (d.get("gates") or {}).get("Q11", {}).get("sha_b") if isinstance((d.get("gates") or {}).get("Q11"), dict) else None),
    ("render_deterministic", lambda d: d.get("render_deterministic")),
    ("gates.G4", lambda d: (d.get("gates") or {}).get("G4")),
    ("gates.G5", lambda d: (d.get("gates") or {}).get("G5")),
    ("rank=official", lambda d: d.get("rank") if str(d.get("rank", "")).lower() == "official" else None),
    ("kh_run_id", lambda d: d.get("kh_run_id")),
    ("run_id（建仓批次）", lambda d: d.get("run_id")),
]


def _load(p: Path) -> dict:
    try:
        return json.loads(p.read_text(encoding="utf-8"))
    except Exception:
        return {}


def main() -> None:
    lines: list[str] = []
    ts = datetime.now().astimezone().isoformat(timespec="seconds")
    lines.append("# b/runs 证据链缺口清单（R31-05/B）\n")
    lines.append(f"- 生成时间：{ts}（真实系统时间）")
    lines.append("- 方法：只读扫描包清单、RUN 产物、trials 账本；不跑新 trial、不动 G4 阈值")
    lines.append("- 结论格式：逐包逐字段列 MISSING，不以「样本不足」概括\n")

    # 1. b/runs 目录
    lines.append("## 1. b/runs 与 RUN 产物缺口\n")
    bruns = Q / "b" / "runs"
    lines.append(f"- `b/runs/` 存在？{'是' if bruns.is_dir() else '否 —— MISSING：连一条可引用的 run 证据目录都没有'}")
    runs = sorted(Q.glob("runs/*"))
    lines.append(f"- 顶层 `runs/` 下有 {len(runs)} 个目录：{[p.name for p in runs]}")
    for r in runs:
        need = ["gate_report.json", "gates_breakdown.md", "rounds"]
        have = []
        for n in need:
            if n == "gates_breakdown.md":
                ok = any(r.glob("gates_breakdown*.md"))
            else:
                ok = (r / n).exists()
            if ok:
                have.append(n)
        miss = [n for n in need if n not in have]
        lines.append(f"  - {r.name}: 有 {have or '[]'}；缺 {miss or '[]'}")
    reps = sorted(Q.glob("runs/*/gate_report.json"))
    lines.append(f"- gate_report.json 共 {len(reps)} 份；全部逐门结果来自这些文件，Q11/C6 双 sha 不在其中")

    # 2. 逐包字段缺口
    lines.append("\n## 2. 12 个包逐字段缺口（字段级，不是「样本不足」）\n")
    lines.append("| 包 | rank | 缺的字段 | 可自证(Q11 双 sha + C6) |")
    lines.append("|---|---|---|---|")
    total_missing = Counter()
    pkgs = []
    for pat in ("b/packages/*/package.json", "c/packages/*/package.json"):
        for p in sorted(Q.glob(pat)):
            d = _load(p)
            pkgs.append((p, d))
            miss = [name for name, fn in PKG_FIELDS if fn(d) in (None, "", False)]
            for m in miss:
                total_missing[m] += 1
            q11 = (d.get("gates") or {}).get("Q11")
            pair = bool(isinstance(q11, dict) and q11.get("sha_a") and q11.get("sha_b"))
            lines.append(f"| {p.parent.name} | {d.get('rank')} | {', '.join(miss) or '无'} | "
                         f"{'是' if pair else '否'} |")
    lines.append(f"\n- 包总数 {len(pkgs)}；official 包 {sum(1 for _, d in pkgs if str(d.get('rank', '')).lower() == 'official')} 个")
    lines.append("- 按字段汇总缺口（缺的个数 / 包总数）：")
    for name, fn in PKG_FIELDS:
        lines.append(f"  - `{name}`：{total_missing[name]}/{len(pkgs)} 缺")

    # 3. 账本 trial 字段
    lines.append("\n## 3. trials 账本字段缺口（裁定文写 98 条，实测以本段为准）\n")
    try:
        sys_path = str(Q)
        if sys_path not in __import__("sys").path:
            __import__("sys").path.insert(0, sys_path)
        from accept.check import duck
        con = duck()
        cols = [r[0] for r in con.execute("describe trials").fetchall()]
        n = con.execute("select count(*) from trials").fetchone()[0]
        con.close()
        lines.append(f"- trials 共 {n} 条；字段：{cols}")
        for f in ("p_value", "pvalue", "t_stat", "tstat", "n_effective", "effect_size", "run_id"):
            lines.append(f"  - `{f}`：{'有' if f in cols else 'MISSING（无法出 p 值分布 / 无法按 run 归因）'}")
    except Exception as exc:                                    # noqa: BLE001
        lines.append(f"- 账本读取失败：{type(exc).__name__}: {exc}（如实记缺口，不猜）")

    # 4. 结论：缺口清单而不是「样本不足」
    lines.append("\n## 4. 结论（可执行下一步）\n")
    lines.append("- 本清单回答的是「还差什么」：字段级见 §2/§3，包级见 §2 表格，run 级见 §1。")
    lines.append("- 在 Q11 双 sha、C6 重渲、run_id 批次三项补齐前，无法判断 98 条 trial 是「样本差一点」还是「现族不可达」；")
    lines.append("  继续加样本前必须先补上述字段。本轮不跑新 trial、不改 G4 阈值。")
    lines.append("- 注意：本清单是证据链缺口，不是「换数据源」的结论；换源属 L2，需主 Agent 另裁。")

    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"WROTE {OUT.relative_to(Q)}  lines={len(lines)}")
    print("PKG", len(pkgs), "MISSING_Q11_PAIR", sum(1 for _, d in pkgs
          if not isinstance((d.get('gates') or {}).get('Q11'), dict)
          or not (d.get('gates') or {}).get('Q11', {}).get('sha_a')
          or not (d.get('gates') or {}).get('Q11', {}).get('sha_b')))


if __name__ == "__main__":
    main()
