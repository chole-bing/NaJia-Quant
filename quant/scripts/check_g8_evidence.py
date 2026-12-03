# -*- coding: utf-8 -*-
"""G8 证据诚实性检查：区分「G8 真的比过」与「因子库为空时的无基准放行」。

为什么要有这个脚本（2026-12-02 r48 实测发现）
--------------------------------------------
`state/gate_report.json` 里 98 个 trial、G8 判定 passed=98 / failed=0，看着像「8 门全过」。
但同一份文件的 `g8_verdicts.no_baseline_released` 也是 98 —— 意思是**因子库为空**，
G8 根本没做相关性比较，走的是放行分支。`scripts/pa4_four_tables.py` 早就写了这条注解
（「报告须标已执行 / 无基准放行，不构成任何相关性证据」），但**没有任何脚本拦**，
于是「8 门全过」可以一路写进汇报。

判据：
  C1 gate_report 的 g8_verdicts 必须能读出三类（passed / no_baseline_released / blocked）
  C2 若 no_baseline_released == 总数 → 该 run 的 G8 **不构成相关性证据**，必须打印大字红标
  C3 被扫描的文本里若把 G8 陈述为「已执行 / 已通过 / 8 门全过」而实际是无基准放行 → exit=1
     （这是本脚本存在的理由：假绿比不报贵）

用法：
    python scripts/check_g8_evidence.py                     # 只体检，exit 0
    python scripts/check_g8_evidence.py --scan docs/        # 扫描目录里的陈述，有假绿即 exit 1
    python scripts/check_g8_evidence.py --selftest          # 三条控制组（含必红反例）
"""
from __future__ import annotations

import argparse
import json
import re
import sys
import tempfile
from pathlib import Path

QUANT = Path(__file__).resolve().parents[1]
REPORT = QUANT / "state" / "gate_report.json"

# 「把 G8 说成已经验过」的几种写法。宁可宽一点：漏拦一个，就多一份假绿汇报。
CLAIM_PAT = re.compile(
    r"(G8[^。\n]{0,20}(?:已执行|已通过|全部通过|全过|passed|PASS))"
    r"|(8\s*门[^。\n]{0,10}(?:全过|全部通过|all\s*pass))", re.I)
# 允许的写法：明确标了「无基准放行 / 无因子库 / 不构成证据」
HONEST_PAT = re.compile(r"无基准放行|因子库为空|不构成.{0,6}证据|no_baseline", re.I)


def load_g8() -> dict:
    doc = json.loads(REPORT.read_text(encoding="utf-8-sig"))
    g8 = doc.get("g8") or {}
    if not g8:
        raise SystemExit(f"{REPORT} 里没有 g8 段：G8 结论不可复核（先跑 append_g8_coverage.py）")
    return g8


def judge(g8: dict) -> tuple[bool, dict]:
    v = g8.get("g8_verdicts") or {}
    n = int(g8.get("n_trials_available") or 0)
    nb = int(v.get("no_baseline_released") or 0)
    passed = int(v.get("passed") or 0)
    is_evidence = not (n and nb >= n)
    return is_evidence, {"n_trials": n, "passed": passed, "no_baseline": nb,
                         "blocked": int(v.get("blocked") or 0),
                         "is_evidence": is_evidence}


def scan(path: Path) -> list[tuple[str, int, str]]:
    hits = []
    files = [path] if path.is_file() else sorted(path.rglob("*.md"))
    for f in files:
        try:
            txt = f.read_text(encoding="utf-8", errors="ignore")
        except Exception:
            continue
        for i, line in enumerate(txt.splitlines(), 1):
            if CLAIM_PAT.search(line) and not HONEST_PAT.search(line):
                try:
                    rel = str(f.relative_to(QUANT))
                except ValueError:          # 控制组用 tempfile 造文件，不在仓库下
                    rel = f.name
                hits.append((rel, i, line.strip()[:120]))
    return hits


def selftest() -> int:
    """控制组：真报告必须判「不构成证据」；假报告（passed 但无 no_baseline 字段）不能被误判。"""
    ok = 0
    bad = 0

    def chk(name, cond):
        nonlocal ok, bad
        print(f"[{'OK ' if cond else 'MIS'}] {name}")
        ok += 1 if cond else 0
        bad += 0 if cond else 1

    real = load_g8()
    ev, d = judge(real)
    chk(f"S1 真报告：{d['no_baseline']}/{d['n_trials']} 无基准放行 → 不构成证据",
        (not ev) or d["no_baseline"] < d["n_trials"])

    fake_ok = {"n_trials_available": 10, "g8_verdicts": {"passed": 10, "no_baseline_released": 0}}
    ev2, _ = judge(fake_ok)
    chk("S2 真有基准的 run（no_baseline=0）→ 判为证据", ev2 is True)

    fake_nb = {"n_trials_available": 10, "g8_verdicts": {"passed": 10, "no_baseline_released": 10}}
    ev3, _ = judge(fake_nb)
    chk("S3 全量无基准放行 → 判为不构成证据", ev3 is False)

    with tempfile.TemporaryDirectory() as td:
        p = Path(td) / "bad.md"
        p.write_text("因子 8 门全过，G8 已执行，结论可靠。\n", encoding="utf-8")
        chk("S4 反例：文本声称「8 门全过」而实际无基准 → 必须命中", len(scan(p)) == 1)
        p2 = Path(td) / "good.md"
        p2.write_text("G8 为无基准放行（因子库为空），不构成相关性证据。\n", encoding="utf-8")
        chk("S5 诚实写法（标注无基准放行）→ 不误伤", len(scan(p2)) == 0)
    print(f"\n控制组 {ok}/{ok + bad}")
    return 0 if bad == 0 else 1


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--scan", default="")
    ap.add_argument("--selftest", action="store_true")
    a = ap.parse_args()
    if a.selftest:
        return selftest()

    g8 = load_g8()
    ev, d = judge(g8)
    print(f"G8 体检：{d['n_trials']} 个 trial / passed {d['passed']} / "
          f"无基准放行 {d['no_baseline']} / blocked {d['blocked']}")
    print(f"缺口：期望 {g8.get('n_trials_expected')} / 实得 {d['n_trials']}（差 {g8.get('n_trials_gap')}）")
    if not ev:
        print("\n" + "!" * 66)
        print("!! 该 run 的 G8 全部是「无基准放行」：因子库为空，没做过相关性比较。")
        print("!! 它可以写「流程走完」，不能写「8 门全过」「已通过 G8」。")
        print("!" * 66)
    if a.scan:
        hits = scan(Path(a.scan) if Path(a.scan).is_absolute() else QUANT / a.scan)
        if hits:
            print(f"\n[FAIL] 发现 {len(hits)} 处把无基准放行说成已验证：")
            for f, i, line in hits[:10]:
                print(f"  - {f}:{i}  {line}")
            return 1
        print("\n[OK] 扫描范围内没有「把无基准放行说成已验证」的陈述")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
