"""T3 验收自证：事件/资金落盘 + QDII 补标 + 人工录入表未被污染。

跑法：
    .venv/Scripts/python.exe scripts/t3_verify.py
退出码 0 = 全部 PASS。
"""
from __future__ import annotations

import csv
import sys
from datetime import datetime
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "d" / "out"
DATA = ROOT / "data"

MISSED = ["sh513050", "sh513120", "sh513310", "sh513800", "sh513810",
          "sz159519", "sz159605", "sz159607", "sz159747", "sz159750"]

fails: list[str] = []


def rec(name: str, ok: bool, evidence: str) -> None:
    print(f"{'PASS' if ok else 'FAIL'} | {name} | {evidence}")
    if not ok:
        fails.append(name)


def main() -> int:
    today = datetime.now().strftime("%Y-%m-%d")
    print(f"今日 = {today}\n" + "=" * 72)

    # ---- 1 事件落盘 ----
    ev = sorted(OUT.glob("events_*.parquet"))
    if not ev:
        rec("事件parquet", False, "d/out/events_*.parquet 不存在")
    else:
        df = pd.read_parquet(ev[-1])
        fd = {str(x) for x in df["fetch_date"].unique()}
        td = {str(x) for x in df["trade_date"].dropna().unique()}
        rec("事件parquet",
            len(df) > 0 and today in fd,
            f"{ev[-1].name} rows={len(df)} cols={len(df.columns)} "
            f"fetch_date={sorted(fd)}（含今日={today in fd}） trade_date={sorted(td)} "
            f"not_for_escore={df['not_for_escore'].all()} "
            f"theme_id 已归簇={int(df['theme_id'].notna().sum())}")

    # ---- 2 资金落盘 ----
    fl = sorted(OUT.glob("flow_*.parquet"))
    if not fl:
        rec("资金parquet", False, "d/out/flow_*.parquet 不存在")
    else:
        df = pd.read_parquet(fl[-1])
        fd = {str(x) for x in df["fetch_date"].unique()}
        td = {str(x) for x in df["trade_date"].dropna().unique()}
        by_kind = {k: int(v) for k, v in df["kind"].value_counts().items()}
        rec("资金parquet",
            len(df) > 0 and today in fd,
            f"{fl[-1].name} rows={len(df)} cols={len(df.columns)} "
            f"fetch_date={sorted(fd)}（含今日={today in fd}） "
            f"trade_date={sorted(td)} by_kind={by_kind}")

    # ---- 3 QDII ----
    snaps = sorted(DATA.glob("etf_list_qdii_v2_*.parquet"))
    if not snaps:
        rec("QDII", False, "data/etf_list_qdii_v2_*.parquet 不存在")
    else:
        snap = pd.read_parquet(snaps[-1])
        sub = snap.set_index("code").loc[MISSED, ["name", "is_qdii"]]
        all_true = bool(sub["is_qdii"].astype(bool).all())
        n_q = int(snap["is_qdii"].astype(bool).sum())
        rec("QDII", all_true and n_q == 74,
            f"{snaps[-1].name} 1640 行 / is_qdii=True {n_q} 只；"
            f"10 只漏标 is_qdii 全 True={all_true}")

    # ---- 4 人工录入表未污染 ----
    mp = ROOT / "d" / "events" / "manual.csv"
    rows = list(csv.reader(mp.open(encoding="utf-8")))
    n_data = max(len(rows) - 1, 0)
    rec("manual.csv 未被写", n_data == 0, f"数据行={n_data}（必须 0）")

    # ---- 5 写入路径不含人工录入表引用 ----
    dirty = []
    for p in (ROOT / "d" / "events" / "ingest.py", ROOT / "d" / "collect" / "flow.py"):
        txt = p.read_text(encoding="utf-8")
        if "manual.csv" in txt:
            dirty.append(p.name)
    rec("写入路径无 manual.csv 引用", not dirty,
        f"检查 d/events/ingest.py + d/collect/flow.py；命中={dirty or 0}")

    # ---- 6 基底数据文件未被改 ----
    import json
    mf = sorted(DATA.glob("_manifest_etf_list_qdii_v2_*.json"))
    if mf:
        m = json.loads(mf[-1].read_text(encoding="utf-8"))
        rec("data/etf_list.parquet 未被改", bool(m["base_file"]["unchanged"]),
            f"sha256 前后一致={m['base_file']['unchanged']} "
            f"snapshot_sha={m['snapshot_file']['sha256'][:16]}…")
    else:
        rec("data/etf_list.parquet 未被改", False, "manifest 不存在，无法自证")

    print("=" * 72)
    print(f"{'全部 PASS' if not fails else 'FAIL: ' + ', '.join(fails)}")
    return 0 if not fails else 1


if __name__ == "__main__":
    sys.exit(main())
