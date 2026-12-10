# -*- coding: utf-8 -*-
"""34 源连通性自检（P-D §3.4 自证）。

用法（在 quant/ 下）：
    python -m d.sources._probe                # 全量 34 源
    python -m d.sources._probe --only sse     # 只探某几个源（逗号分隔）
    python -m d.sources._probe --no-save      # 只看屏幕，不落盘

输出：34 行，逐源给出 源名 / 状态码 / 耗时 / 返回字段数 / 行数 / 是否可用。
判据（硬定义）：
    可用    = 真拿到结构化记录（n_rows > 0 且 n_fields > 0 且 HTTP 200）
    降级    = 站点/文件可达，但只有页面或二进制，无结构化记录
    不可用  = 拿不到（403/404/反爬/需凭据/未安装/离线包缺失）
任何一源异常都不许中断，异常本身作为该源的结果行（保证 34 行全出）。
"""
from __future__ import annotations

import argparse
import csv
import importlib
import json
import sys
import time
from pathlib import Path

if __package__ in (None, ""):  # 允许 `python d/sources/_probe.py` 直接跑
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
    __package__ = "d.sources"

from . import base  # noqa: E402

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:  # noqa: BLE001
    pass

TIER_ORDER = {"必选": 0, "建议": 1, "可选": 2}
TIER_TOTAL = {"必选": 7, "建议": 6, "可选": 21}


def probe_one(sid: str, meta: dict) -> base.FetchResult:
    t0 = time.monotonic()
    try:
        mod = importlib.import_module(f".s_{sid}", __package__)
        res = mod.fetch()
        if not isinstance(res, base.FetchResult):
            raise TypeError(f"fetch() 返回 {type(res).__name__}，应为 FetchResult")
        return res
    except Exception as e:  # noqa: BLE001 —— 适配器写错也要出这一行
        return base.FetchResult(
            sid=sid, status=f"exception:{type(e).__name__}",
            elapsed=time.monotonic() - t0,
            note=f"{type(e).__name__}: {str(e)[:160]}",
        )


def mask(s: str, n: int = 46) -> str:
    s = " ".join(str(s).split())
    return s if len(s) <= n else s[:n - 1] + "…"


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="34 源连通性自检")
    ap.add_argument("--only", default="", help="逗号分隔的 sid，只探这些")
    ap.add_argument("--no-save", action="store_true", help="不落盘")
    ap.add_argument("--out-dir", default="", help="输出目录（默认 d/out）")
    args = ap.parse_args(argv)

    reg, summary = base.load_registry()
    sids = [s["sid"] for s in summary["sources"]] if "sources" in summary else list(reg)
    order = sorted(reg.values(), key=lambda s: (TIER_ORDER.get(s["tier"], 9), sids.index(s["sid"])))
    if args.only:
        want = {x.strip() for x in args.only.split(",") if x.strip()}
        order = [s for s in order if s["sid"] in want]
        missing = want - {s["sid"] for s in order}
        if missing:
            print(f"[WARN] registry 里没有这些 sid：{sorted(missing)}")

    print("=" * 132)
    print(f"P-D 数据源连通性自检   {base.now_ts()}   目标 {len(order)} 源"
          f"（必选7/建议6/可选21）")
    print("=" * 132)
    print(f"{'#':>3} {'档':4} {'源':10} {'sid':13} {'状态码':>12} {'耗时/等待':>13} "
          f"{'字段':>5} {'行数':>12}  {'判定':4}  证据")
    print("-" * 132)

    rows: list[dict] = []
    for i, meta in enumerate(order, 1):
        sid = meta["sid"]
        res = probe_one(sid, meta)
        verdict = "可用" if res.available else ("降级" if res.degraded else "不可用")
        # n_rows 是本次实际取回行数；total_rows 是源端总量。两者不等时显示 "取回/总量"，
        # 避免把抽样（如中证只取 10 条）读成总量。
        if res.total_rows and res.total_rows != res.n_rows:
            rows_disp = f"{res.n_rows}/{res.total_rows}"
        else:
            rows_disp = str(res.n_rows)
        print(f"{i:>3} {meta['tier']:4} {mask(meta['name'], 8):10} {sid:13} "
              f"{str(res.status):>12} {res.elapsed:>6.2f}/{res.waited:<6.2f} {res.n_fields:>5} "
              f"{rows_disp:>12}  {verdict:4}  {mask(res.note, 56)}")
        rows.append({
            "seq": i,
            "sid": sid,
            "name": meta["name"],
            "tier": meta["tier"],
            "category": meta.get("category", ""),
            "probe_kind": meta.get("probe_kind", ""),
            "status": res.status,
            "elapsed_s": round(res.elapsed, 3),
            "n_fields": res.n_fields,
            "n_rows": res.n_rows,
            "total_rows": res.total_rows,
            "available": res.available,
            "degraded": res.degraded,
            "verdict": verdict,
            "note": res.note,
            "raw_bytes": res.raw_bytes,
        })

    # ---- 汇总
    n_ok = sum(1 for r in rows if r["available"])
    n_deg = sum(1 for r in rows if r["degraded"])
    n_bad = len(rows) - n_ok - n_deg
    by_tier = {t: [r for r in rows if r["tier"] == t] for t in TIER_ORDER}
    print("-" * 132)
    for t, item in by_tier.items():
        if item:
            ok = sum(1 for r in item if r["available"])
            deg = sum(1 for r in item if r["degraded"])
            print(f"  {t}档：{len(item)} 源 → 可用 {ok} / 降级 {deg} / 不可用 {len(item)-ok-deg}"
                  f"（应登记 {TIER_TOTAL[t]}）")
    print(f"  合计：{len(rows)} 源 → 可用 {n_ok} / 降级 {n_deg} / 不可用 {n_bad}")
    bad = [r["sid"] for r in rows if not r["available"] and not r["degraded"]]
    if bad:
        print(f"  不可用清单：{', '.join(bad)}")

    # ---- 完整性断言：不允许跳过任何一个源
    expected = 34 if not args.only else len(order)
    if len(rows) != expected:
        print(f"[FAIL] 探测行数 {len(rows)} != 期望 {expected}：有源被跳过", file=sys.stderr)
        return 1
    if not args.only and set(r["sid"] for r in rows) != set(reg):
        print(f"[FAIL] 探测集合与 registry 不一致", file=sys.stderr)
        return 1

    # ---- 落盘
    if not args.no_save:
        out_dir = Path(args.out_dir) if args.out_dir else base.OUT_DIR
        out_dir.mkdir(parents=True, exist_ok=True)
        stamp = time.strftime("%Y%m%d_%H%M%S")
        jpath = out_dir / f"probe_{stamp}.json"
        cpath = out_dir / f"probe_{stamp}.csv"
        doc = {
            "generated_at": base.now_ts(),
            "total": len(rows),
            "summary": {"available": n_ok, "degraded": n_deg, "unavailable": n_bad},
            "by_tier": {t: {"total": len(v),
                            "available": sum(1 for r in v if r["available"]),
                            "degraded": sum(1 for r in v if r["degraded"])}
                        for t, v in by_tier.items()},
            "rows": rows,
        }
        jpath.write_text(json.dumps(doc, ensure_ascii=False, indent=2), encoding="utf-8")
        with open(cpath, "w", encoding="utf-8-sig", newline="") as f:
            w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
            w.writeheader()
            w.writerows(rows)
        print(f"\n  已落盘：{jpath}")
        print(f"          {cpath}")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
