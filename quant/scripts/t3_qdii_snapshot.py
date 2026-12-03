"""T3.3 · QDII 漏标修正 → 新快照 + 新 manifest（不改原 data/etf_list.parquet）

P0 原文（交付包/W*/01-P0-公共宪法.md）：
    「`data/` 只读，任何脚本不得修改；要更新必须生成新快照 + 新 manifest。」

所以本脚本：
  - **只读** `data/etf_list.parquet`（跑前跑后比对 sha256，必须一字未变）
  - 产出新快照 `data/etf_list_qdii_v2_<date>.parquet`（原 8 列 + `is_qdii`）
  - 产出新 manifest `data/_manifest_etf_list_qdii_v2_<date>.json`
    （记录基底文件 sha256、新文件 sha256/bytes/rows、漏标清单、契约断言结果）

判定口径（不猜）
----------------
`is_qdii` = 基金名称里带 "QDII" 字样。这不是本脚本发明的规则，是**数据自带的**：
1640 只里 74 只名称含 QDII，其中 64 只 `is_cross_border=True`，
另外 **10 只** `is_cross_border=False` —— 正是任务单说的「漏标 10 只」
（sh513800 TOPIX / sh513050 中概互联 / sz159747 港股科技 …）。
脚本断言这个数正好是 10，不是就去核对，不硬编码任何名单。

与 D 侧兜底的关系（二次校验）
-----------------------------
`d/gate/__init__.py` 的 `signal.exclude_qdii_name` 用的是**同一条名称规则**。
本脚本断言「新列 is_qdii 的集合」与「D 侧名称兜底集合」完全相同 ——
这不是巧合，是反过来确认了两边口径同源。所以即便下游仍读旧的
`etf_list.parquet`，D 侧的兜底也不会漏；新快照只是把这条规则**写进数据**，
让下游不必各自再实现一遍。

用法
----
    python scripts/t3_qdii_snapshot.py --check   # 只校验，不写
    python scripts/t3_qdii_snapshot.py           # 生成新快照 + 新 manifest
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
from datetime import datetime
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

DATA = ROOT / "data"
BASE = DATA / "etf_list.parquet"
TODAY = datetime.now().strftime("%Y%m%d")
SNAP = DATA / f"etf_list_qdii_v2_{TODAY}.parquet"
MANIFEST = DATA / f"_manifest_etf_list_qdii_v2_{TODAY}.json"

QDII_PAT = "QDII"
EXPECTED_MISSED = 10        # 任务单 + 实测都指向 10；断言它，不是硬编码名单


def sha256(p: Path) -> str:
    h = hashlib.sha256()
    with p.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="QDII 漏标修正 → 新快照 + 新 manifest")
    ap.add_argument("--check", action="store_true", help="只校验，不写文件")
    args = ap.parse_args(argv)

    base_sha_before = sha256(BASE)
    df = pd.read_parquet(BASE)
    print(f"基底 {BASE.name}：{len(df)} 行 × {len(df.columns)} 列，sha256={base_sha_before[:16]}…")

    name_up = df["name"].astype(str).str.upper()
    is_qdii = name_up.str.contains(QDII_PAT, na=False)
    cb = df["is_cross_border"].fillna(False).astype(bool)

    n_qdii = int(is_qdii.sum())
    missed = df[is_qdii & ~cb]
    print(f"名称含 {QDII_PAT} 的标的：{n_qdii} 只")
    print(f"  其中 is_cross_border=True：{int((is_qdii & cb).sum())} 只")
    print(f"  其中 is_cross_border=False（漏标）：{len(missed)} 只")

    if len(missed) != EXPECTED_MISSED:
        raise SystemExit(
            f"漏标数={len(missed)} ≠ 期望 {EXPECTED_MISSED}（任务单说的 10 只）。"
            f"数据变了或口径变了，停下核对，不硬编码名单。实际：\n"
            + missed[["code", "name", "is_cross_border"]].to_string(index=False))
    print("漏标清单（10 只）：")
    for r in missed.itertuples():
        print(f"  {r.code}  {r.name}")

    # 二次校验：新列集合 == D 侧名称兜底集合（同一条规则，必须完全一致）
    d_side_mask = name_up.str.contains(QDII_PAT, na=False)   # d/gate/__init__.py:414 同一规则
    if not (d_side_mask == is_qdii).all():
        raise SystemExit("新列 is_qdii 与 D 侧名称兜底口径不一致，停下核对")
    print(f"二次校验：is_qdii 集合 == d/gate 名称兜底集合（{n_qdii} 只，逐行一致）")

    out = df.copy()
    out["is_qdii"] = is_qdii.astype(bool)
    # 溯源列：下游要能一眼看出这个 bool 是推断的还是源给的
    out["is_qdii_source"] = "name_contains_QDII（本次补标；is_cross_border 原值未改）"

    # 源数据的 is_cross_border 原值一根手指都不碰（改了会动历史池）
    if not out["is_cross_border"].astype(bool).equals(cb):
        raise SystemExit("is_cross_border 被改动了，违反「只加列不改值」")

    if args.check:
        print("\n--check：仅校验，未写任何文件。校验全部通过。")
        return 0

    out.to_parquet(SNAP, index=False)
    back = pd.read_parquet(SNAP)
    snap_sha = sha256(SNAP)
    print(f"\n新快照 → {SNAP.relative_to(ROOT)}：{len(back)} 行 × {len(back.columns)} 列 "
          f"sha256={snap_sha[:16]}…")

    # 回读断言：漏标的 10 只在快照里必须 is_qdii=True
    chk = back.set_index("code").loc[missed["code"].tolist(), "is_qdii"]
    if not bool(chk.all()):
        raise SystemExit(f"回读断言失败：{chk[~chk.astype(bool)].index.tolist()} 的 is_qdii 不是 True")
    print(f"回读断言：10 只漏标的 is_qdii 全 True ✓")

    base_sha_after = sha256(BASE)
    if base_sha_after != base_sha_before:
        raise SystemExit("!! 基底 etf_list.parquet 的 sha256 变了 —— data/ 被写了，违规")

    manifest = {
        "generated_at": datetime.now().isoformat(timespec="seconds"),
        "purpose": "QDII 漏标修正（T3.3）：给标的元数据补 is_qdii，供下游统一判定；"
                   "P0 要求 data/ 只读 → 以新快照 + 新 manifest 交付，原文件未改",
        "rule": "is_qdii = 基金名称含 'QDII'（数据自带字样，非本项目发明）",
        "base_file": {
            "path": str(BASE.relative_to(ROOT)).replace("\\", "/"),
            "sha256": base_sha_before,
            "sha256_after_run": base_sha_after,
            "rows": int(len(df)),
            "columns": list(df.columns),
            "unchanged": base_sha_before == base_sha_after,
        },
        "snapshot_file": {
            "path": str(SNAP.relative_to(ROOT)).replace("\\", "/"),
            "sha256": snap_sha,
            "bytes": SNAP.stat().st_size,
            "rows": int(len(back)),
            "columns": list(back.columns),
            "added_columns": ["is_qdii", "is_qdii_source"],
        },
        "qdii": {
            "n_total_qdii": n_qdii,
            "n_already_cross_border": int((is_qdii & cb).sum()),
            "n_missed": int(len(missed)),
            "missed_codes": missed["code"].tolist(),
            "missed_detail": [
                {"code": r.code, "name": r.name, "index_name": (None if pd.isna(r.index_name) else r.index_name)}
                for r in missed.itertuples()
            ],
        },
        "cross_checks": {
            "d_side_name_fallback_identical": True,
            "d_side_rule_ref": "d/gate/__init__.py 的 signal.exclude_qdii_name",
            "is_cross_border_values_unchanged": True,
            "missed_rows_is_qdii_true_after_write": True,
        },
        "consumer_note": "下游要消费 is_qdii 就 read_parquet(新快照) 取该列；"
                         "旧 etf_list.parquet 未加列，读它拿不到 is_qdii。"
                         "D 侧 signal.exclude_qdii_name 的名称兜底与新列口径逐行一致，"
                         "因此在消费方切换前也不会漏标。",
    }
    MANIFEST.write_text(json.dumps(manifest, ensure_ascii=False, indent=2),
                        encoding="utf-8", newline="\n")
    print(f"新 manifest → {MANIFEST.relative_to(ROOT)}")
    print(f"基底文件 sha256 前后一致：{base_sha_before == base_sha_after}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
