# -*- coding: utf-8 -*-
"""HR-06：把 C 包里的 kh 结果绝对路径改成「相对标识」（老板 2026-11-25 裁定）。

改什么
------
`c/packages/P*/package.json` 里 `C:\\Users\\<user>\\AppData\\Local\\khQuant\\...` 换成：
  · `kh_run_dir_name`      = `strategy_xxx`（只存目录名，换机器仍可读）
  · `kh_result_dir_rel`    = 相对 `KH_RESULT_ROOT` 的 posix 路径（backtest_results/strategy_xxx）
  · 列表里的 `result_dir` 同样改为相对值

读取侧：`d.kh_paths.resolve_result_dir(value)` 用「探测到的根 + 相对名」拼出绝对路径。

    python scripts/hr06_relativize_packages.py           # 改包（先备份到 ARCHIVE）
    python scripts/hr06_relativize_packages.py --check   # 只看还有没有 C:\\Users
"""
from __future__ import annotations

import argparse
import json
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PACKAGES = ROOT / "c" / "packages"
ARCHIVE = Path(r"E:\_NAJIA_ARCHIVE\hr06_relativize")
sys.path.insert(0, str(ROOT))

from d.kh_paths import KH_RESULT_ROOT, resolve_result_dir  # noqa: E402


def rel_of(value: str) -> str:
    """绝对路径 → 相对 KH_RESULT_ROOT 的 posix 路径；已相对则原样返回。"""
    p = Path(value)
    if not p.is_absolute():
        return p.as_posix()
    try:
        return p.resolve().relative_to(KH_RESULT_ROOT.resolve()).as_posix()
    except ValueError:
        return ""


def convert(obj) -> int:
    n = 0
    if isinstance(obj, dict):
        for k in list(obj.keys()):
            v = obj[k]
            if k in ("kh_result_dir", "result_dir") and isinstance(v, str) and v.strip():
                rel = rel_of(v)
                if rel:
                    obj[k] = rel
                    n += 1
                    if k == "kh_result_dir":
                        obj["kh_run_dir_name"] = Path(rel).name
                        obj["kh_result_dir_rel"] = rel
            else:
                n += convert(v)
    elif isinstance(obj, list):
        for v in obj:
            n += convert(v)
    return n


def scan_users() -> list[tuple[str, int]]:
    hits = []
    for p in sorted(PACKAGES.glob("P*")):
        j = p / "package.json"
        if not j.is_file():
            continue
        for i, line in enumerate(j.read_text(encoding="utf-8").splitlines(), 1):
            if "C:\\Users" in line or "C:/Users" in line:
                hits.append((str(j), i))
    return hits


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--check", action="store_true")
    ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args(argv)
    if not a.check:
        ARCHIVE.mkdir(parents=True, exist_ok=True)
        for p in sorted(PACKAGES.glob("P*")):
            j = p / "package.json"
            if not j.is_file():
                continue
            shutil.copy2(j, ARCHIVE / f"{p.name}.package.json.before")
            doc = json.loads(j.read_text(encoding="utf-8"))
            n = convert(doc)
            if a.dry_run:
                print(f"DRY {p.name}: {n} 处可相对化")
                continue
            j.write_text(json.dumps(doc, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
            print(f"OK  {p.name}: 改写 {n} 处")
    hits = scan_users()
    print(f"CHECK C:\\Users 命中：{len(hits)} 处")
    for h in hits:
        print("  ", h)
    demo = resolve_result_dir("backtest_results/__probe__")
    print(f"READ  demo resolve_result_dir('backtest_results/__probe__') -> {demo}")
    print("RESULT:", "PASS 三包无 C:\\Users 绝对路径" if not hits else "FAIL 仍有绝对路径")
    return 0 if not hits else 1


if __name__ == "__main__":
    raise SystemExit(main())
