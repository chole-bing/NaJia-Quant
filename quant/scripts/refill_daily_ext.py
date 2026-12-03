# -*- coding: utf-8 -*-
"""补齐 `d/data/daily_ext/*.parquet` 的缺失交易日（盘后包口径）。

为什么要这个脚本（R46 · INCIDENT-F-DAILY 收尾）
------------------------------------------------
2026-12-01 实测：`d/out/f_daily.parquet` 停在 **2026-11-16**，而 `breadth_daily` 已到 12-01。
账本一路上写的是「等 15:30 盘后数据」，实际原因是 **baostock 登录失败**
（`error_code=10002007`）导致 `d/f/compute.py` 的 `build_market_frame` 取不到两市指数。

但指数**根本不必走 baostock**：盘后包（`s_tdx.fetch_day`）本身就带 `sh000001 / sz399106 /
sh000300`，实测 2026-12-01 包 52,855 行三只齐全。缺的不是「数据没发布」，是
**daily_ext 没被补**（11-17 / 11-23 / 11-24 / 11-25 / 12-01 五天没有文件）。

所以这里只做一件事：把缺失交易日从盘后包抓下来，按现有 7 列口径落盘。

安全规则（都是 r45 事故换来的）
-------------------------------
1. **不覆盖已有日期**：已有文件默认跳过（`--force` 才重写），避免再出现「300 行压成 24 行」。
2. **行数护栏**：新拉的一天若行数 < 现存日包行数中位数的 80%，判「薄包」→ 拒写 + exit 1。
3. **指数护栏**：缺 `sh000001` 或 `sz399106` → 拒写 + exit 1（f_daily 的成交额锚）。
4. **非交易日不发请求**：从 `trading_days()` 取日历，周末/节假日不会被打成 404 假错。
5. 每天落 `.verify.json`（行数 / sha256 / 指数收盘），可回读对账。

用法
----
    python scripts/refill_daily_ext.py --start 2026-11-16 --end 2026-12-01 --write
    python scripts/refill_daily_ext.py --date 2026-12-01 --write        # 只补一天
    python scripts/refill_daily_ext.py --date 2026-12-06 --write        # 反例：非交易日 → exit 1
    python scripts/refill_daily_ext.py --start 2026-11-16 --end 2026-12-01   # 只预览

退出码：0 全部就位（含「本来就没有缺」）/ 1 有失败或被护栏拦下 / 2 无法判定（日历取不到）
"""
from __future__ import annotations

import argparse
import hashlib
import json
import statistics
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

EXT_DIR = ROOT / "d" / "data" / "daily_ext"
IDX_REQUIRED = ("sh000001", "sz399106")
THIN_RATIO = 0.80


def _existing_rows() -> list[int]:
    import pandas as pd

    out = []
    for p in sorted(EXT_DIR.glob("*.parquet")):
        try:
            out.append(len(pd.read_parquet(p, columns=["code"])))
        except Exception:
            continue
    return out


def _sha256(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def refill_one(ymd: str, do_write: bool, force: bool, baseline: int) -> dict:
    """抓一天并落盘。返回 {date, status, rows, reason}。status: ok / skip / fail。"""
    import pandas as pd

    from d.sources import s_tdx

    dst = EXT_DIR / f"{ymd}.parquet"
    if dst.exists() and not force:
        return {"date": ymd, "status": "skip", "rows": None, "reason": "已存在，跳过（不覆盖）"}

    try:
        df = s_tdx.fetch_day(ymd.replace("-", ""))
    except Exception as exc:                                  # noqa: BLE001
        return {"date": ymd, "status": "fail", "rows": 0, "reason": f"盘后包不可用：{exc}"}

    n = len(df)
    if n == 0:
        return {"date": ymd, "status": "fail", "rows": 0, "reason": "解析出 0 行"}
    if baseline and n < baseline * THIN_RATIO:
        return {"date": ymd, "status": "fail", "rows": n,
                "reason": f"薄包：{n} 行 < 基线 {baseline} × {THIN_RATIO}，拒写"}
    codes = set(df["code"].astype(str))
    miss = [c for c in IDX_REQUIRED if c not in codes]
    if miss:
        return {"date": ymd, "status": "fail", "rows": n, "reason": f"缺指数行 {miss}，拒写"}

    idx = {c: float(df.loc[df["code"].astype(str) == c, "close"].iloc[0]) for c in IDX_REQUIRED}
    if not do_write:
        return {"date": ymd, "status": "ok", "rows": n, "reason": "预览（未写盘）", "idx": idx}

    EXT_DIR.mkdir(parents=True, exist_ok=True)
    df.to_parquet(dst, index=False)
    meta = {
        "date": ymd, "rows": n, "sha256": _sha256(dst),
        "idx_close": idx, "source": "s_tdx.fetch_day（盘后包）",
        "columns": [str(c) for c in df.columns],
    }
    (EXT_DIR / f"{ymd}.verify.json").write_text(
        json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8")
    return {"date": ymd, "status": "ok", "rows": n, "reason": "已写盘", "idx": idx}


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="补 daily_ext 缺失交易日（盘后包口径）")
    ap.add_argument("--start", help="起始日 YYYY-MM-DD")
    ap.add_argument("--end", help="结束日 YYYY-MM-DD")
    ap.add_argument("--date", help="只补一天 YYYY-MM-DD（可用于反例：非交易日）")
    ap.add_argument("--write", action="store_true", help="真写盘（缺省只预览）")
    ap.add_argument("--force", action="store_true", help="覆盖已存在日期（默认不覆盖）")
    a = ap.parse_args(argv)

    from d.f.backfill_tdx import trading_days

    if a.date:
        try:
            days = trading_days(a.date, a.date)
        except Exception as exc:                              # noqa: BLE001
            print(f"[FAIL] 取交易日历失败：{exc}")
            return 2
        if not days:
            print(f"[FAIL] {a.date} 不是交易日（日历确认）——不发请求、不写盘")
            return 1
    else:
        if not (a.start and a.end):
            print("[FAIL] 需要 --start/--end 或 --date")
            return 1
        try:
            days = trading_days(a.start, a.end)
        except Exception as exc:                              # noqa: BLE001
            print(f"[FAIL] 取交易日历失败：{exc}")
            return 2
    if not days:
        print("[FAIL] 区间内没有交易日")
        return 1

    rows = _existing_rows()
    baseline = int(statistics.median(rows)) if rows else 0
    print(f"日历交易日 {len(days)} 天：{days[0]} ~ {days[-1]}；现存日包 {len(rows)} 个，行数基线 {baseline}")

    res = [refill_one(d, a.write, a.force, baseline) for d in days]
    ok = [r for r in res if r["status"] == "ok"]
    skip = [r for r in res if r["status"] == "skip"]
    bad = [r for r in res if r["status"] == "fail"]
    for r in res:
        tag = {"ok": "OK  ", "skip": "SKIP", "fail": "FAIL"}[r["status"]]
        print(f"  [{tag}] {r['date']}  rows={r['rows']}  {r['reason']}")

    have = {p.stem for p in EXT_DIR.glob("*.parquet")}
    gap = [d for d in days if d not in have]
    print(f"合计 {len(res)}：ok={len(ok)} skip={len(skip)} fail={len(bad)}；仍缺口={gap or '无'}")
    if bad:
        return 1
    if gap:
        print("[WARN] 仍有缺口（未写盘模式？）")
        return 0 if not a.write else 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
