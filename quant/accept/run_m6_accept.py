#!/usr/bin/env python
# -*- coding: utf-8 -*-
r"""M6 一键验收：把「主干攻坚清单 · M6」的四条验收命令串成一条，任一不过 rc≠0。

四条（与清单逐字对应，清单里的 `state/baseline.json` 已更正为 `state/loop/baseline.json`）：
  1) accept/report.py --no-run 退出码 = 0
  2) `grep -E "^\| [A-F] " accept/last_report.md` 六组条数均不为 0
  3) `grep -c "0/0" accept/last_report.md` = 0
  4) 算术断言：每组 PASS+WARN+FAIL+BLOCKED == 该组条数；且基线 selftest pass+failed==total

用法：python accept/run_m6_accept.py        （rc=0 全过；rc=1 有不过；rc=2 报告缺失）
"""
from __future__ import annotations

import json
import re
import subprocess
import sys
from pathlib import Path

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

Q = Path(__file__).resolve().parents[1]
REPORT = Q / "accept" / "last_report.md"
BASELINE = Q / "state" / "loop" / "baseline.json"
GROUPS = "ABCDEF"

fails: list[str] = []
oks: list[str] = []


def ok(msg: str) -> None:
    oks.append(msg)
    print(f"[PASS] {msg}")


def bad(msg: str) -> None:
    fails.append(msg)
    print(f"[FAIL] {msg}")


# ---------- 1) report.py --no-run ----------
r = subprocess.run([sys.executable, str(Q / "accept" / "report.py"), "--no-run"],
                   cwd=str(Q), capture_output=True, text=True,
                   encoding="utf-8", errors="replace")
tail = "\n".join([ln for ln in (r.stdout or "").splitlines() if ln.strip()][-4:])
if r.returncode == 0:
    ok(f"1) accept/report.py --no-run rc=0")
else:
    bad(f"1) accept/report.py --no-run rc={r.returncode}；尾部：{tail}")
if "断言全部通过" not in (r.stdout or ""):
    bad("1b) report.py 未打印『断言全部通过』——分母自洽断言没跑到")

if not REPORT.exists():
    print(f"[FAIL] 报告不存在：{REPORT}")
    raise SystemExit(2)
text = REPORT.read_text(encoding="utf-8-sig")

# ---------- 2) 六组条数非 0 ----------
rows = re.findall(r"^\| ([A-F]) [^|]*\| *.+$", text, flags=re.M)
row_lines = [ln for ln in text.splitlines() if re.match(r"^\| [A-F] ", ln)]
if len(row_lines) != 6:
    bad(f"2) 报告里 A–F 行数 = {len(row_lines)}（应 6）")
else:
    counts = {}
    for ln in row_lines:
        g = ln[2]
        m = re.match(r"^\| [A-F] [^|]+\| (\d+) 条 \|", ln)
        counts[g] = int(m.group(1)) if m else -1
    zero = [g for g, v in counts.items() if v <= 0]
    if zero:
        bad(f"2) 条数为 0 的组：{'/'.join(zero)}（{counts}）")
    else:
        ok(f"2) 六组条数均非 0：{counts}")

# ---------- 3) 0/0 计数 ----------
n00 = text.count("0/0")
if n00:
    bad(f"3) 报告含 {n00} 处 '0/0'（空集不得计入通过）")
else:
    ok("3) 报告内 '0/0' 命中 0 处")

# ---------- 4) 算术断言 ----------
# 4a：每组四个分项之和 == 该组条数（直接读报告表格列，不依赖 stdout）
if len(row_lines) == 6:
    for ln in row_lines:
        cells = [c.strip() for c in ln.strip("|").split("|")]
        # 组 | N 条 | 严格通过率 | PASS | WARN | FAIL | BLOCKED | 判定
        try:
            n = int(re.match(r"(\d+) 条", cells[1]).group(1))
            p, w, f, b = (int(cells[i]) for i in (3, 4, 5, 6))
        except Exception:
            bad(f"4a) {cells[0]} 行解析不出 N/PASS/WARN/FAIL/BLOCKED：{ln[:80]}")
            continue
        if p + w + f + b != n:
            bad(f"4a) {cells[0]}：{p}+{w}+{f}+{b}={p + w + f + b} ≠ 条数 {n}")
        elif "/" not in cells[2]:
            bad(f"4a) {cells[0]}：严格通过率列缺失（{cells[2]}）")
    else:
        pass
    if not any(x.startswith("4a)") for x in fails):
        ok("4a) 六组 PASS+WARN+FAIL+BLOCKED 均等于该组条数")

# 4b：基线 selftest 算术（清单第 4 条命令原文）
if not BASELINE.exists():
    bad(f"4b) 基线不存在：{BASELINE.relative_to(Q)}")
else:
    try:
        s = json.loads(BASELINE.read_text(encoding="utf-8-sig"))["selftest"]
        p, f, t = int(s["pass"]), len(s["failed"]), int(s["total"])
        if p + f != t:
            bad(f"4b) 基线 selftest 算术不自洽：{p}+{f}={p + f} ≠ {t}")
        else:
            ok(f"4b) 基线 selftest 算术自洽：pass {p} + failed {f} == total {t}")
            if f:
                print(f"       ↳ 注意：仍有 {f} 组红 {s.get('failed')}（算术自洽不等于全绿）")
    except Exception as exc:
        bad(f"4b) 基线读不出来：{type(exc).__name__}: {exc}")

print("")
if fails:
    print(f"M6 验收：🔴 不通过（{len(fails)} 条不过 / {len(oks)} 条通过）")
    for x in fails:
        print(f"  - {x}")
    raise SystemExit(1)
print(f"M6 验收：🟢 四条全过（{len(oks)} 项断言）")
raise SystemExit(0)
