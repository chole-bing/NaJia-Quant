# -*- coding: utf-8 -*-
"""参数一致性审计：accept/params.yaml 与三个真源逐条核对。

这是 R16-04「同一参数两个真值」与 R18-06「真源三文件不存在」的堵口器。
判据共五条，全部机判，没有"大致通过"：

  1. 每条 params.yaml 记录的 value，必须等于从它自己的 locator 现场解析出来的值。
  2. params.yaml 的 path 集合，必须与 state/params_six_fields.json 的 path 集合完全一致
     （双向：缺一条、多一条都红）。
  3. 已确认幽灵条目（三真源里不存在）必须不在 params.yaml 里。
  4. 三个源文件指纹未变（改了源却没重跑生成器）。
  5. c/ 下 .py 运行代码不得写死 0.00025 / 1000000 / 1_000_000 字面量
     （历史出包产物走排除清单，见 C_SCAN_* 常量；R19-01 裁定方案 A）。

任何一条不满足 → 打印字段级差异（path / 期望 / 实际 / 出处）→ exit=1。

用法：
    python scripts/audit_consistency.py            # 全量审计
    python scripts/audit_consistency.py --json     # 机器可读输出（给闸门用）
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import yaml

sys.path.insert(0, str(Path(__file__).resolve().parent))
from build_params_yaml import (  # noqa: E402
    KNOWN_GHOSTS, OUT, QUANT, ResolveError, SIX, resolve,
)

# ---- 第 5 判据：c/ 真代码写死字面量扫描 ----
# 只扫 c/ 下的 .py 运行代码；下面三条清单集中声明"哪些历史产物不算真代码"，
# 理由随常量注明，判断逻辑里不散落路径字符串。
C_SCAN_ROOT = QUANT / "c"
C_SCAN_EXCLUDE_DIRS = (
    "packages",     # 前缀匹配：c/packages 与 c/packages_bak_* 全部历史出包产物，按 M1 口径不改
    "work",         # 精确：c/work 工作缓存
    "w4",           # 精确：c/w4 整目录历史留档（含 plain / runs / cases / _ledger / _backup 子目录）
    "__pycache__",  # 精确：任意层级的 Python 编译缓存
)
C_SCAN_EXCLUDE_SUFFIXES = (".md", ".json", ".csv")  # 非 .py 的历史留档/台账，即便日后改扫全文件也跳过
C_SCAN_FORBIDDEN = ("0.00025", "1000000", "1_000_000")  # 禁用字面量：R17-01 佣金 / R18-05 本金真值漂移源


def _scan_c_forbidden(root: Path):
    """扫 root 下 .py 运行代码，返回 (命中列表, 实扫文件数)。

    命中元素为 (文件:行号, 字面量)。目录排除由 C_SCAN_EXCLUDE_DIRS 完全驱动：
    目录名的任一级同时匹配"等于或以其开头"即跳过（packages_bak_* 由 packages 前缀覆盖）。
    """
    hits = []
    scanned = 0
    if not root.exists():
        return hits, scanned
    for path in sorted(root.rglob("*.py")):
        rel = path.relative_to(root)
        if any(
            d == rule or d.startswith(rule)
            for d in rel.parts[:-1]
            for rule in C_SCAN_EXCLUDE_DIRS
        ):
            continue
        if path.suffix.lower() in C_SCAN_EXCLUDE_SUFFIXES:
            continue
        scanned += 1
        text = path.read_text(encoding="utf-8", errors="replace")
        for lineno, line in enumerate(text.splitlines(), 1):
            for lit in C_SCAN_FORBIDDEN:
                if lit in line:
                    hits.append((f"{path}:{lineno}", lit))
    return hits, scanned


def main() -> int:
    as_json = "--json" in sys.argv
    problems = []

    if not OUT.exists():
        print(f"[FAIL] 唯一真源不存在：{OUT}")
        return 1

    doc = yaml.safe_load(OUT.read_text(encoding="utf-8")) or {}
    rows = doc.get("params") or []
    six = json.loads(SIX.read_text(encoding="utf-8-sig"))

    # ---- 判据 1：每条 value 与源现场解析值一致 ----
    for row in rows:
        path = row.get("path")
        if not path:
            problems.append({"check": "schema", "path": "?", "detail": "缺少 path 字段"})
            continue
        try:
            real, source, locator, kind, locked, _ = resolve(path)
        except ResolveError as e:
            problems.append({"check": "resolve", "path": path, "detail": str(e)})
            continue

        if row.get("value") != real:
            problems.append({"check": "value", "path": path,
                             "expected": real, "actual": row.get("value"),
                             "locator": locator, "source": source})
        if row.get("source") != source:
            problems.append({"check": "source", "path": path,
                             "expected": source, "actual": row.get("source"),
                             "locator": locator})
        if row.get("locked") != locked:
            problems.append({"check": "locked", "path": path,
                             "expected": locked, "actual": row.get("locked"),
                             "locator": locator})

    # ---- 判据 2：path 集合双向一致 ----
    have = {r.get("path") for r in rows}
    want = {r["path"] for r in six["rows"] if r["path"] not in KNOWN_GHOSTS}
    for p in sorted(want - have):
        problems.append({"check": "missing", "path": p, "detail": "六字段里有、params.yaml 里没有"})
    for p in sorted(have - want):
        problems.append({"check": "extra", "path": p, "detail": "params.yaml 里有、六字段里没有"})

    # ---- 判据 3：幽灵不得混入 ----
    for g in sorted(KNOWN_GHOSTS & have):
        problems.append({"check": "ghost", "path": g, "detail": "已确认三真源不存在，不许进真源"})

    # ---- 判据 4：源文件指纹未变（改了源却没重跑生成器）----
    from build_params_yaml import _sha16, SRC_CFG, SRC_PY, SRC_REG  # noqa: E402
    for src in (SRC_CFG, SRC_REG, SRC_PY):
        old = (doc.get("sources") or {}).get(src)
        new = _sha16(src)
        if old and old != new:
            problems.append({"check": "stale", "path": src,
                             "expected": new, "actual": old,
                             "detail": "源文件已变，params.yaml 是旧的，请重跑 build_params_yaml.py"})

    # ---- 判据 5：c/ 真代码不得写死旧字面量（R19-01 方案 A）----
    hits5, scanned5 = _scan_c_forbidden(C_SCAN_ROOT)
    for loc, lit in hits5:
        problems.append({"check": "forbidden_literal", "path": loc,
                         "detail": f"c/ 真代码写死 {lit}，应改用 c.param_ref 常量"})

    report = {
        "ok": not problems,
        "params_yaml": str(OUT),
        "count": len(rows),
        "source_counts": {s: sum(1 for r in rows if r.get("source") == s)
                          for s in (SRC_CFG, SRC_REG, SRC_PY)},
        "check5": {
            "executed": True,
            "root": str(C_SCAN_ROOT),
            "scanned_files": scanned5,
            "forbidden": list(C_SCAN_FORBIDDEN),
            "hits": [f"{loc} ({lit})" for loc, lit in hits5],
        },
        "problems": problems,
    }

    if as_json:
        print(json.dumps(report, ensure_ascii=False, indent=1))
    else:
        print(f"params.yaml: {OUT}")
        print(f"条数: {len(rows)}   按源: {report['source_counts']}")
        print(f"第5判据已执行：扫 {C_SCAN_ROOT} 下 .py 真代码 {scanned5} 个文件，"
              f"写死字面量 {'/'.join(C_SCAN_FORBIDDEN)} 命中 {len(hits5)} 处"
              f"（历史产物按 C_SCAN_EXCLUDE_* 排除清单跳过）")
        if problems:
            print(f"\n[FAIL] {len(problems)} 处不一致：")
            for p in problems:
                line = f"  - [{p['check']}] {p['path']}"
                if "expected" in p:
                    line += f"  期望={p['expected']!r} 实际={p['actual']!r}"
                if p.get("locator"):
                    line += f"  出处={p['locator']}"
                if p.get("detail"):
                    line += f"  {p['detail']}"
                print(line)
        else:
            print("\n[OK] 四条判据全部通过：value/source/locked 与源一致、path 集合双向一致、无幽灵、指纹未过期")

    return 0 if not problems else 1


if __name__ == "__main__":
    raise SystemExit(main())
