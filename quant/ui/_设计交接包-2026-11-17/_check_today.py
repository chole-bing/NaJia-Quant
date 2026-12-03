#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""15 号任务书的自检脚本：K01–K12。

设计原则（与 _check_params.py 一致）：
  期望值一律**独立复算**，不读接口返回的那个数 —— 否则接口写错了也能自证通过。
  复算源：quant/e/e.db（账本）、quant/d/out/*.parquet（环境数据）。

用法：
  python _check_today.py                          # 只跑离线复算（K02–K11 中不依赖服务的项）
  python _check_today.py --url http://127.0.0.1:8877
  python _check_today.py --url http://127.0.0.1:8877 --json

退出码：0 = 全过（SKIP 不算失败）；1 = 有 FAIL。
"""
from __future__ import annotations

import argparse
import json
import sqlite3
import sys
import urllib.request
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

HERE = Path(__file__).resolve().parent
QUANT = HERE.parent.parent          # quant/
DB = QUANT / "e" / "e.db"
BREADTH = QUANT / "d" / "out" / "breadth_daily.parquet"
F_DAILY = QUANT / "d" / "out" / "f_daily.parquet"
PAGE = QUANT / "ui" / "static" / "pages" / "overview.html"

LEGACY_KEYS = {"headline", "mode", "as_of", "snapshot_id",
               "cards", "market", "pipeline", "alerts", "alert_count"}
NON_FACTOR_COLS = {"date", "f_total", "f_raw", "f_dry_run", "alerts_count", "alerts"}

RESULT: List[Tuple[str, str, str]] = []     # (编号, PASS/FAIL/SKIP, 说明)


def rec(code: str, ok: Optional[bool], msg: str) -> None:
    RESULT.append((code, "SKIP" if ok is None else ("PASS" if ok else "FAIL"), msg))


# ---------------------------------------------------------------- 复算源
def load_trades(account: str) -> List[Dict[str, Any]]:
    con = sqlite3.connect(str(DB))
    con.row_factory = sqlite3.Row
    try:
        rows = [dict(r) for r in con.execute("select * from trades where account=?", (account,))]
    finally:
        con.close()
    if not rows:
        raise RuntimeError(f"e.db 里没有 account={account} 的成交")
    return rows


def recompute_pnl(account: str) -> Dict[str, Any]:
    """用 e/metrics/perf.py 复算该账户最后两日的净值与盈亏。"""
    if str(QUANT) not in sys.path:
        sys.path.insert(0, str(QUANT))
    from e.metrics.perf import metrics          # noqa: WPS433

    m = metrics(load_trades(account), account)
    curve = m.get("equity_curve") or []
    if len(curve) < 2:
        raise RuntimeError(f"{account}: equity_curve 不足两天，无法算当日盈亏")
    prev, last = curve[-2], curve[-1]
    amount = round(last["equity"] - prev["equity"], 2)
    pct = (last["equity"] - prev["equity"]) / prev["equity"]
    return {"amount": amount, "pct": pct, "as_of": last["date"],
            "equity": last["equity"], "trading_days": m.get("trading_days")}


def recompute_strategy() -> Dict[str, Dict[str, Any]]:
    """从 health_report{,_live}.json 复算每账户策略数与 verdict 分布。"""
    out: Dict[str, Dict[str, Any]] = {}
    for acc, name in (("sim", "health_report.json"), ("live", "health_report_live.json")):
        p = QUANT / "e" / "out" / name
        if not p.is_file():
            continue
        doc = json.loads(p.read_text(encoding="utf-8"))
        strategies = doc.get("strategies") or []
        by: Dict[str, int] = {}
        for s in strategies:
            by[s.get("verdict", "unknown")] = by.get(s.get("verdict", "unknown"), 0) + 1
        out[acc] = {"total": len(strategies), "by_verdict": by, "as_of": doc.get("date")}
    return out


def recompute_breadth() -> Dict[str, Any]:
    import pandas as pd
    df = pd.read_parquet(BREADTH).sort_values("date")
    r = df.iloc[-1]
    total = int(r["up_cnt"] + r["down_cnt"] + r["flat_cnt"])
    return {"up": int(r["up_cnt"]), "down": int(r["down_cnt"]), "flat": int(r["flat_cnt"]),
            "total": total, "limit_up": int(r["limit_up"]), "zhaban": int(r["zhaban"]),
            "as_of": str(r["date"])[:10],
            "up_ratio": round(float(r["up_cnt"]) / total, 4),
            "zhaban_ratio": round(float(r["zhaban"]) / (r["limit_up"] + r["zhaban"]), 4)}


def recompute_f_covered() -> Tuple[int, List[str]]:
    import pandas as pd
    df = pd.read_parquet(F_DAILY).sort_values("date")
    r = df.iloc[-1]
    cols = [c for c in df.columns if c not in NON_FACTOR_COLS]
    live = [c for c in cols if pd.notna(r[c])]
    return len(live), live


# ---------------------------------------------------------------- 取接口
def fetch(base: str, path: str) -> Tuple[Optional[int], Any]:
    try:
        with urllib.request.urlopen(base.rstrip("/") + path, timeout=8) as resp:
            return resp.status, json.loads(resp.read().decode("utf-8"))
    except Exception as exc:                      # noqa: BLE001
        return None, exc


# ---------------------------------------------------------------- 判据
def run(base: Optional[str], demo: bool = False) -> None:
    check_page()                                  # K12 与网络无关，永远先跑

    # K02–K11 的复算值先算出来，任何一步失败都如实记 FAIL
    pnl: Dict[str, Dict[str, Any]] = {}
    for acc in ("sim", "live"):
        try:
            pnl[acc] = recompute_pnl(acc)
        except Exception as exc:                  # noqa: BLE001
            rec(f"K02[{acc}]", False, f"复算失败：{exc}")

    if base is None:
        for code in ("K01", "K02", "K03", "K04", "K05", "K06", "K07",
                     "K08", "K09", "K10", "K11"):
            rec(code, None, "未给 --url，跳过接口侧判定")
        return

    path = "/api/overview?demo=1" if demo else "/api/overview"
    status, doc = fetch(base, path)
    if status != 200 or not isinstance(doc, dict):
        rec("K01", False, f"/api/overview 不可用：status={status} err={doc}")
        for code in ("K02", "K03", "K04", "K05", "K06", "K07",
                     "K08", "K09", "K10", "K11"):
            rec(code, None, "接口不可用，无法判定")
        return
    rec("K01", doc.get("ok") is True, f"status={status} ok={doc.get('ok')} source={doc.get('source')}")

    data = doc.get("data") or {}
    today = data.get("today")

    # K11 先查旧字段有没有被删（结构性，先于数值判定）
    missing = LEGACY_KEYS - set(data)
    rec("K11", not missing, "旧字段齐全" if not missing else f"丢了旧字段：{sorted(missing)}")

    if not isinstance(today, dict):
        for code in ("K02", "K03", "K04", "K05", "K06", "K07", "K08", "K09", "K10"):
            rec(code, False, "data.today 不存在（P0-2 未落地）")
        return

    got_pnl = (today.get("pnl") or {})
    for code, acc in (("K02", "sim"), ("K03", "live")):
        exp = pnl.get(acc)
        if not exp:
            continue
        got = (got_pnl.get(acc) or {}).get("amount")
        ok = isinstance(got, (int, float)) and abs(float(got) - exp["amount"]) < 0.01
        rec(code, ok, f"{acc}.amount 接口={got} 复算={exp['amount']}")

    diffs = []
    for acc in ("sim", "live"):
        exp = pnl.get(acc)
        if not exp:
            continue
        got = (got_pnl.get(acc) or {}).get("pct")
        if not isinstance(got, (int, float)):
            diffs.append(f"{acc}.pct 缺失")
            continue
        if abs(float(got) - exp["pct"]) >= 1e-4:
            diffs.append(f"{acc}.pct 接口={got:.6f} 复算={exp['pct']:.6f}")
    rec("K04", not diffs, "pct 一致" if not diffs else "；".join(diffs))

    bad_asof = []
    for acc in ("sim", "live"):
        exp = pnl.get(acc)
        if not exp:
            continue
        got = (got_pnl.get(acc) or {}).get("as_of")
        if not got or str(got)[:10] != exp["as_of"]:
            bad_asof.append(f"{acc}.as_of 接口={got} 复算={exp['as_of']}")
    rec("K05", not bad_asof, "as_of 与账本一致" if not bad_asof else "；".join(bad_asof))

    try:
        exp_strat = recompute_strategy()
    except Exception as exc:                      # noqa: BLE001
        exp_strat = {}
        rec("K06", False, f"策略复算失败：{exc}")
    got_strat = today.get("strategy") or {}
    bad_total = [f"{a}: 接口={(got_strat.get(a) or {}).get('total')} 复算={v['total']}"
                 for a, v in exp_strat.items()
                 if (got_strat.get(a) or {}).get("total") != v["total"]]
    if exp_strat:
        rec("K06", not bad_total, "策略数一致" if not bad_total else "；".join(bad_total))

    bad_sum = []
    for a, v in exp_strat.items():
        g = got_strat.get(a) or {}
        by = g.get("by_verdict") or {}
        if sum(by.values()) != g.get("total"):
            bad_sum.append(f"{a}: by_verdict 合计 {sum(by.values())} ≠ total {g.get('total')}")
        elif by != v["by_verdict"]:
            bad_sum.append(f"{a}: 分布 接口={by} 复算={v['by_verdict']}")
    if exp_strat:
        rec("K07", not bad_sum, "分布自洽" if not bad_sum else "；".join(bad_sum))

    try:
        exp_b = recompute_breadth()
        got_b = (today.get("market") or {}).get("breadth") or {}
        keys = ("up", "down", "flat", "total", "limit_up", "zhaban")
        bad = [f"{k}: 接口={got_b.get(k)} 复算={exp_b[k]}" for k in keys if got_b.get(k) != exp_b[k]]
        rec("K08", not bad, "市场宽度一致" if not bad else "；".join(bad))
    except Exception as exc:                      # noqa: BLE001
        rec("K08", False, f"宽度复算失败：{exc}")

    try:
        n_fac, live_cols = recompute_f_covered()
        got_c = ((today.get("market") or {}).get("f_factors") or {}).get("covered")
        rec("K09", got_c == n_fac, f"covered 接口={got_c} 复算={n_fac}（{','.join(live_cols)}）")
    except Exception as exc:                      # noqa: BLE001
        rec("K09", False, f"F 因子复算失败：{exc}")

    bad_reason = []
    for blk in ("events", "flow"):
        b = today.get(blk) or {}
        if b.get("status") == "ok":
            if not b.get("items"):
                bad_reason.append(f"{blk}: status=ok 但 items 为空")
            continue
        if len(str(b.get("reason") or "")) <= 10:
            bad_reason.append(f"{blk}: 缺 reason 或过短（status={b.get('status')}）")
    rec("K10", not bad_reason, "空态均有原因" if not bad_reason else "；".join(bad_reason))


def check_page() -> None:
    """K12：页面文案。与网络无关，永远第一个跑。"""
    if not PAGE.is_file():
        rec("K12", False, f"页面不存在：{PAGE}")
        return
    html = PAGE.read_text(encoding="utf-8")
    need = ["按最后成交价估值", "市场环境"]
    miss = [w for w in need if w not in html]
    ghost = "暂无数据" in html
    rec("K12", not miss and not ghost,
        "页面文案合格" if not miss and not ghost
        else f"缺：{miss}{'；出现禁词「暂无数据」' if ghost else ''}")


def selftest() -> int:
    """不依赖服务，只证明本脚本的复算链路可用（给 dsh 当基线对拍用）。"""
    bad = 0
    for acc in ("sim", "live"):
        try:
            r = recompute_pnl(acc)
            print(f"✓ pnl[{acc}]      as_of={r['as_of']} amount={r['amount']} "
                  f"pct={r['pct']:.6f} equity={r['equity']} days={r['trading_days']}")
        except Exception as exc:                  # noqa: BLE001
            bad += 1
            print(f"✗ pnl[{acc}]      复算失败：{exc}")
    try:
        for acc, v in recompute_strategy().items():
            print(f"✓ strategy[{acc}] total={v['total']} by_verdict={v['by_verdict']} as_of={v['as_of']}")
    except Exception as exc:                      # noqa: BLE001
        bad += 1
        print(f"✗ strategy        复算失败：{exc}")
    try:
        b = recompute_breadth()
        print(f"✓ breadth        as_of={b['as_of']} up={b['up']} down={b['down']} flat={b['flat']} "
              f"limit_up={b['limit_up']} zhaban={b['zhaban']} up_ratio={b['up_ratio']}")
    except Exception as exc:                      # noqa: BLE001
        bad += 1
        print(f"✗ breadth         复算失败：{exc}")
    try:
        n, cols = recompute_f_covered()
        print(f"✓ f_factors      covered={n} 有效：{cols}")
    except Exception as exc:                      # noqa: BLE001
        bad += 1
        print(f"✗ f_factors       复算失败：{exc}")
    print(f"\n自检 {'通过' if bad == 0 else f'失败 {bad} 项'}")
    return 0 if bad == 0 else 1


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--url", default=None, help="如 http://127.0.0.1:8877；不给则只跑离线项")
    ap.add_argument("--selftest", action="store_true", help="只验证复算链路，不判页面")
    ap.add_argument("--demo", action="store_true",
                    help="用 ?demo=1 验证契约壳的演示值（应与复算一致）")
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args()

    if not DB.is_file():
        print(f"！账本不存在：{DB}")
        return 1
    if args.selftest:
        return selftest()

    run(args.url, args.demo)

    if args.json:
        print(json.dumps([{"code": c, "result": r, "msg": m} for c, r, m in RESULT],
                         ensure_ascii=False, indent=2))
    else:
        for code, res, msg in RESULT:
            mark = {"PASS": "✅", "FAIL": "❌", "SKIP": "⏭"}[res]
            print(f"{mark} {code:10s} {msg}")
        n = {k: sum(1 for _, r, _ in RESULT if r == k) for k in ("PASS", "FAIL", "SKIP")}
        print(f"\n合计 PASS {n['PASS']} / FAIL {n['FAIL']} / SKIP {n['SKIP']}")
    return 1 if any(r == "FAIL" for _, r, _ in RESULT) else 0


if __name__ == "__main__":
    sys.exit(main())
