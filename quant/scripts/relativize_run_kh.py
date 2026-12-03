# -*- coding: utf-8 -*-
"""DR13-01=A · 把包内 run.kh 的机器地址改成相对标识。

背景：3 个 C 包的 run.kh 写着 `E:\\Quant\\khQuant\\data` 与本机绝对 strategy 路径；
12 个 w4 包更糟，指向 2026-11-24 已被整体删除的旧根 `E:\\量化\\khQuant\\数据`。
包是要交给别人复跑的东西，存机器地址 = 搬过去就跑不起来（换台机器还会读到别人
机器上的同名目录，静默用错数据）。

本脚本只做三件事，不动其它字段：
  system.userdata_path  → "kh_data"（运行时由 d/kh_paths.materialize_run_kh 换成真根）
  strategy_file         → 相对 run.kh 所在目录的 posix 路径；跨盘无法相对时只留文件名
  原文件备份到 E:\\_NAJIA_ARCHIVE\\r14_run_kh_backup\\

用法：
  python scripts/relativize_run_kh.py            # 只报告
  python scripts/relativize_run_kh.py --write    # 实写（先备份）
"""
from __future__ import annotations

import argparse
import json
import shutil
import sys
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from d.kh_paths import KH_DATA_TOKEN  # noqa: E402

BACKUP = Path(r"E:\_NAJIA_ARCHIVE\r14_run_kh_backup")
#: 只跳过真正的编辑器备份与虚拟环境；`packages_bak_<ts>` 是**包的副本**，
#: 老板要的是「15 个 run.kh 全干净」，备份里那份也指向已删的旧根，一样要改。
SKIP_PARTS = ("_backup", ".venv")


def targets() -> list[Path]:
    out = []
    for p in ROOT.rglob("*.kh"):
        if any(s in part for part in p.parts for s in SKIP_PARTS):
            continue
        rel = p.relative_to(ROOT).parts
        if len(rel) > 1 and rel[0] == "b" and rel[1] == "work":
            continue                      # b/work 是 scratch 配置，由 b 侧启动器独占读取
        out.append(p)
    return sorted(out)


def _rel(base: Path, target: Path) -> tuple[str, str]:
    """返回 (新值, 说明)。优先相对 base（允许 `..`，只要不跨盘）；跨盘才只留文件名。"""
    try:
        import os
        rel = os.path.relpath(target, base)
        if not rel.startswith("\\\\"):        # 跨盘时 relpath 会退回 \\?\ 或绝对串
            return Path(rel).as_posix(), "relative"
    except ValueError:                        # Windows 跨盘
        pass
    return target.name, "name_only"


def process(p: Path, write: bool) -> dict:
    txt = p.read_text(encoding="utf-8")
    cfg = json.loads(txt)
    base = p.parent
    changes: dict[str, str] = {}

    sysblk = cfg.get("system") or {}
    raw_data = str(sysblk.get("userdata_path") or "")
    if raw_data != KH_DATA_TOKEN:
        sysblk["userdata_path"] = KH_DATA_TOKEN
        cfg["system"] = sysblk
        changes["system.userdata_path"] = raw_data

    raw_strat = str(cfg.get("strategy_file") or "")
    if raw_strat:
        sp = Path(raw_strat)
        if sp.is_absolute():
            new, how = _rel(base, sp)
            cfg["strategy_file"] = new
            changes["strategy_file"] = f"{raw_strat}  # -> {new} ({how})"
        elif not (base / sp).exists():
            changes["strategy_file"] = f"{raw_strat}  # 已是相对路径但解析不到文件（未改，需人工看）"

    if write and changes:
        BACKUP.mkdir(parents=True, exist_ok=True)
        rel = p.relative_to(ROOT)
        dst = BACKUP / rel
        dst.parent.mkdir(parents=True, exist_ok=True)
        if not dst.exists():
            shutil.copy2(p, dst)
        p.write_text(json.dumps(cfg, ensure_ascii=False, indent=4) + "\n", encoding="utf-8")
    return {"file": str(p.relative_to(ROOT)), "changed": changes}


def scan() -> tuple[int, int]:
    files = targets()
    bad = 0
    for p in files:
        t = p.read_text(encoding="utf-8")
        if "E:\\\\" in t or "E:\\\\" in t or '": "E:' in t or "C:\\\\" in t or '": "C:' in t:
            bad += 1
    return len(files), bad


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--write", action="store_true")
    a = ap.parse_args()
    n0, bad0 = scan()
    print(f"BEFORE: .kh total={n0} with_drive_letter={bad0}")
    rows = [process(p, a.write) for p in targets()]
    for r in rows:
        if r["changed"]:
            print(" ", r["file"])
            for k, v in r["changed"].items():
                print(f"    {k}: {v}")
    n1, bad1 = scan()
    print(f"AFTER : .kh total={n1} with_drive_letter={bad1} (write={a.write})")
    print(f"AT {datetime.now().astimezone().isoformat(timespec='seconds')}")
    if a.write:
        print("BACKUP:", BACKUP)
    return 0 if bad1 == 0 or not a.write else 1


if __name__ == "__main__":
    raise SystemExit(main())
