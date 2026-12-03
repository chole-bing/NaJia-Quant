# -*- coding: utf-8 -*-
"""M1 验收口径：把「真代码 0 处」与「全量数」分开算，并落 state/gate_report.json。

为什么要分开：`c/packages/`、`c/work/`、`c/w4/plain/`、`*_backup/` 里是**已出包的历史
产物与备份**，改它们等于篡改历史证据（02 §4 铁律「不许删历史产物」）。真源统一要治的是
**还能被执行的代码**——活代码里一处硬编码，就会再产出一份第二真值。

判据：
  1. 活代码 0.00025 命中 = 0（排除历史产物/生成物/文档引用）
  2. 活代码 1_000_000 命中 = 0
  3. 全量数如实打印，不隐藏
  4. state/gate_report.json 记 65/65 参数覆盖

退出码：0 全过 / 1 真代码仍有命中
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

QUANT = Path(__file__).resolve().parents[1]
GATE = QUANT / "state" / "gate_report.json"

#: 历史产物 / 生成物 / 备份 / 文档引用：只读存档，不改。
# 2026-12-03 补 c/w4/_ledger/：runs.csv + artifacts/ 是已出包历史台账（runs 记录、
# 当时的 run.kh 配置与 daily_stats——0.00025 出现在历史 run.kh 的佣金配置里、
# daily_stats 的浮点串里），与其他历史产物同类，只读存档。补排前已验证：
# 排除后两种模式活命中=0，没有把真命中藏进排除段。
EXCLUDE_SEGMENTS = (
    "c/packages/", "c/packages_bak", "c/work/", "c/w4/plain/",
    "c/w4/cases/", "c/w4/runs/", "c/w4/_backup", "c/_backup", "__pycache__",
    "c/w4/_ledger/",
)
EXCLUDE_SUFFIX = (".md", ".pyc")


def scan(roots: list[str], pattern: str) -> tuple[int, int, list[str]]:
    rx = re.compile(pattern)
    full = live = 0
    hits: list[str] = []
    for root in roots:
        for p in (QUANT / root).rglob("*"):
            if not p.is_file() or p.suffix in EXCLUDE_SUFFIX:
                continue
            rel = p.relative_to(QUANT).as_posix()
            if rel == "accept/params.yaml":
                continue
            try:
                text = p.read_text(encoding="utf-8", errors="ignore")
            except OSError:
                continue
            for i, line in enumerate(text.splitlines(), 1):
                if rx.search(line):
                    full += 1
                    if not any(seg in rel for seg in EXCLUDE_SEGMENTS):
                        live += 1
                        hits.append(f"{rel}:{i}: {line.strip()[:110]}")
    return full, live, hits


def main() -> int:
    ok = True
    results = {}

    for key, roots, pattern, label in (
        ("cmd3_commission", ["c", "e", "d"], r"0\.00025", "0.00025（佣金双真值）"),
        ("cmd4_capital", ["c"], r"1000000|1_000_000", "1,000,000（本金 10 倍）"),
    ):
        full, live, hits = scan(roots, pattern)
        results[key] = {"label": label, "full": full, "live": live, "live_hits": hits[:20]}
        print(f"[{'OK' if live == 0 else 'FAIL'}] {label}: 全量={full} 活代码={live}")
        for h in hits[:20]:
            print("   " + h)
        if live:
            ok = False

    gate = {}
    if GATE.exists():
        gate = json.loads(GATE.read_text(encoding="utf-8-sig"))
    cov = gate.get("param_coverage") or {}
    # 2026-12-03：原来写死 65/63，参数分母在 v2.8.29 后已增至 69（check_denominators
    # 从 d/config.yaml+registry 现算），写死会让每次合法加参都假红。改动态断言：
    # 覆盖必须与分母相等、resolved 必须全覆盖、不许有 ghost 漏单。
    cov_ok = (cov.get("covered") == cov.get("expected_total")
              and cov.get("resolved") == cov.get("expected_total")
              and not cov.get("ghost_dropped"))
    print(f"[{'OK' if cov_ok else 'FAIL'}] gate_report 覆盖: {cov.get('covered')}/{cov.get('expected_total')} (resolved={cov.get('resolved')}, ghost={cov.get('ghost_dropped')})")
    ok = ok and cov_ok
    results["gate_coverage"] = {"ok": cov_ok, **cov}

    gate["m1_acceptance"] = results
    gate["m1_live_code_clean"] = bool(results["cmd3_commission"]["live"] == 0 and results["cmd4_capital"]["live"] == 0)
    GATE.write_text(json.dumps(gate, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"[{'PASS' if ok else 'FAIL'}] 已写入 {GATE.relative_to(QUANT)}")
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
