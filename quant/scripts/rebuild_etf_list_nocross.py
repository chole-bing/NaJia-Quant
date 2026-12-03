# -*- coding: utf-8 -*-
"""HR-07 · 从 etf_list 里**删掉**跨境/QDII 行（不是置 False）。

老板原话（2026-11-25）：「跨境股票、ETF 我们完全不必做，全部删除，从始至终没想去碰」。
置 is_cross_border=False 只是让过滤看起来生效，数据还在池子里 —— 那是"悄悄过滤"，
不是"不碰"。所以这里删行，并留 manifest 记下删了什么、删了多少行。

判据三条并集（与 d/gate.cross_border_codes 完全同一套）：
  is_cross_border=True / 名称含 QDII / 代码 513 段（上交所跨境 ETF 全部在此段）

用法：
  python scripts/rebuild_etf_list_nocross.py            # 只报告
  python scripts/rebuild_etf_list_nocross.py --write    # 备份 + 删行 + 写 manifest
"""
from __future__ import annotations

import argparse
import hashlib
import json
import shutil
import sys
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import pandas as pd  # noqa: E402

from d.gate import cross_border_codes  # noqa: E402

ETF = ROOT / "data" / "etf_list.parquet"
BACKUP_DIR = Path(r"E:\_NAJIA_ARCHIVE\r14_etf_list_backup")
MANIFEST = ROOT / "data" / "_manifest_etf_list_nocross_20261125.json"


def sha256(p: Path) -> str:
    h = hashlib.sha256()
    with p.open("rb") as f:
        for c in iter(lambda: f.read(1 << 20), b""):
            h.update(c)
    return h.hexdigest()


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--write", action="store_true")
    a = ap.parse_args()

    before_sha = sha256(ETF)
    df = pd.read_parquet(ETF)
    n_before = len(df)
    bad = cross_border_codes(df)
    keep = ~df["code"].astype(str).isin(bad)
    n_del = int((~keep).sum())
    print(f"BEFORE rows={n_before} sha256={before_sha[:12]}")
    print(f"删行 {n_del} 只（跨境/QDII），保留 {n_before - n_del} 只")
    print("删除清单前 10:", bad[:10])
    if not a.write:
        return 0

    BACKUP_DIR.mkdir(parents=True, exist_ok=True)
    shutil.copy2(ETF, BACKUP_DIR / "etf_list.parquet")
    df[keep].reset_index(drop=True).to_parquet(ETF, index=False)
    after_sha = sha256(ETF)
    print(f"AFTER  rows={len(pd.read_parquet(ETF))} sha256={after_sha[:12]}")

    payload = {
        "schema": "etf_list_nocross/v1",
        "generated_at": datetime.now().astimezone().isoformat(timespec="seconds"),
        "ruling": "HR-07（老板 2026-11-25：跨境股票/ETF 全部删除，从始至终没想去碰）",
        "action": "delete_rows",
        "rows_before": n_before,
        "rows_deleted": n_del,
        "rows_after": n_before - n_del,
        "criteria": ["is_cross_border==True", "name contains QDII", "code starts with 513"],
        "deleted_codes": bad,
        "sha256_before": before_sha,
        "sha256_after": after_sha,
        "backup": str(BACKUP_DIR / "etf_list.parquet"),
        "note": ("删行而非置 False：置 False 只是让过滤看起来生效，数据仍在池子里。"
                 "运行时 d/gate.assert_no_cross_border 会对任何塞回来的代码抛 CrossBorderForbidden。"),
    }
    MANIFEST.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print("MANIFEST ->", MANIFEST)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
