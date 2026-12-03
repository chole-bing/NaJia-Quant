# coding: utf-8
"""Q02 三票核验：跑 kh 拿真实成交 + 按「前复权」正确口径对照本地行情。

为什么要有这个脚本（前因）
--------------------------------------------------------------------------
Q02 要解决的问题是：我们从来没用人眼核过 khQuant 吐出来的成交明细。
之前的对照（state/loop/q02_kh_vs_local.csv）用的是 `raw * adj_factor`，
而 kh 用的是 **前复权（dividend_type=front）**，正确口径是

    front(t) = raw(t) * adj_factor(t) / adj_factor(最新日)

除以最新因子这一步漏了，导致算出 10~13% 的「差异」——那是对照方法的错，
不是 kh 的错。这个脚本把口径修正过来，并顺手把标的从 1 只扩到 3 只。

它做四件事
--------------------------------------------------------------------------
1. 以 C-0003 真实跑批配置为模板，只改 `data.stock_list`（策略文件一字不改，
   保证「被测对象仍是同一条策略」）；
2. 抢 kh 全局锁后调 kh.exe 真跑（不抢锁就跳过，绝不强跑）；
3. 从结果目录读 trades.csv（utf-8-sig）；
4. 与本地 etf_daily 的前复权价逐笔对照，输出 q02_verify_data.json。

不做什么
--------------------------------------------------------------------------
- 不判断「一致/不一致」的最终结论——那是老板人眼要下的判断；
  本脚本只给「本地前复权参考值 + 数值差」，供他在通达信上独立核对。
- 不改任何历史产物，只新增文件。
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

QUANT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(QUANT))

import pandas as pd  # noqa: E402

from b.verify import run_kh as RK  # noqa: E402

TEMPLATE = Path(
    r"C:\Users\14997\AppData\Local\khQuant\backtest_results"
    r"\strategy_c0089e65-526967d0_20200101_20231229_20261124_230113"
    r"\full__tmp_ccuht6cq_run.kh"
)
WORK = QUANT / "state" / "loop" / "q02_extra"
OUT = QUANT / "state" / "loop" / "q02_verify_data.json"
DATA = QUANT / "data" / "etf_daily.parquet"

TICKETS = ["510300.SH", "510500.SH", "159915.SZ"]


def local_code(kh_code: str) -> str:
    """510300.SH -> sh510300；159915.SZ -> sz159915（本地 parquet 的写法）。"""
    num, mk = kh_code.split(".")
    return ("sh" if mk == "SH" else "sz") + num


def build_cfg(code: str) -> Path:
    cfg = json.loads(TEMPLATE.read_text(encoding="utf-8"))
    cfg["data"]["stock_list"] = [code]
    WORK.mkdir(parents=True, exist_ok=True)
    p = WORK / f"cfg_{code}.json"
    p.write_text(json.dumps(cfg, ensure_ascii=False, indent=2), encoding="utf-8")
    return p


def find_existing(code: str) -> Path | None:
    """找已经跑好的结果目录，避免重复占机器（kh 单次约 5 秒，但没必要重跑）。

    判定三条同时成立才算命中：目录名含同一回测区间、目录里有 trades.csv、
    该 csv 的 code 列只有这一只票。任一不满足就不复用——**宁可多跑一次，
    也不拿错票的结果冒充**。
    """
    root = RK.RESULTS_ROOT
    if not root.exists():
        return None
    best: tuple[float, Path] | None = None
    for p in root.iterdir():
        if not p.is_dir() or not p.name.startswith("strategy_"):
            continue
        if "_20200101_20231229_" not in p.name:
            continue
        tp = p / "trades.csv"
        if not tp.exists():
            continue
        try:
            t = pd.read_csv(tp, encoding="utf-8-sig", usecols=["code"])
        except Exception:
            continue
        codes = set(t["code"].astype(str).unique())
        if codes != {code}:
            continue
        m = tp.stat().st_mtime
        if best is None or m > best[0]:
            best = (m, p)
    return best[1] if best else None


def run_one(code: str) -> dict:
    """跑一只票；已有可复用结果就用现成的。"""
    old = find_existing(code)
    if old is not None:
        return {"code": code, "exit_code": 0, "result_dir": str(old),
                "reused": True, "elapsed_s": 0.0, "stdout_tail": "reused"}
    cfg_path = build_cfg(code)
    try:
        lock = RK.acquire_lock(f"q02-{code}")
    except Exception as e:  # 锁被占（比如自动循环正在跑批）
        return {"code": code, "error": f"抢不到 kh 锁：{e}"}
    try:
        run = RK.run_kh(cfg_path, item_id=f"q02-{code}",
                        executor="scripts.q02_run_extra", timeout_s=900)
        return {"code": code, "exit_code": run.exit_code,
                "result_dir": str(run.result_dir) if run.result_dir else None,
                "reused": False,
                "elapsed_s": round(run.elapsed_s, 1),
                "stdout_tail": run.stdout_tail[-300:]}
    except Exception as e:
        return {"code": code, "error": f"kh 运行失败：{e}"}
    finally:
        try:
            RK.release_lock(reason=f"q02 {code} done")
        except Exception as e:  # 释放失败不许吞掉已拿到结果，但要留痕
            print(f"  !! 释放锁异常（不影响结果）：{e}")


def load_local(code: str) -> pd.DataFrame:
    df = pd.read_parquet(DATA)
    lc = local_code(code)
    d = df[df["code"].astype(str).str.lower() == lc].copy()
    d["date"] = pd.to_datetime(d["date"]).dt.strftime("%Y-%m-%d")
    d = d.sort_values("date")
    latest_adj = float(d["adj_factor"].iloc[-1]) if len(d) else 0.0
    # 前复权：除以最新因子（这一步就是上次漏掉的那一步）
    for c in ("open", "high", "low", "close", "preclose"):
        if c in d.columns:
            d["front_" + c] = d[c] * d["adj_factor"] / latest_adj
    d["adj_latest"] = latest_adj
    return d


def collect(fills_path: Path, code: str) -> list[dict]:
    t = pd.read_csv(fills_path, encoding="utf-8-sig")
    t.columns = [c.strip() for c in t.columns]
    t["date"] = pd.to_datetime(t["datetime"]).dt.strftime("%Y-%m-%d")
    loc = load_local(code).set_index("date")
    rows = []
    for _, r in t.iterrows():
        d = r["date"]
        kh_price = float(r["price"])
        if d not in loc.index:
            rows.append({"date": d, "side": str(r["action"]), "qty": int(r["volume"]),
                         "kh_price": kh_price, "local_front": None,
                         "diff_pct": None, "note": "本地行情缺该日"})
            continue
        L = loc.loc[d]
        f = float(L["front_close"])
        diff = (kh_price - f) / f * 100 if f else None
        rows.append({
            "date": d, "side": str(r["action"]), "qty": int(r["volume"]),
            "kh_price": kh_price,
            "local_front": round(f, 4),
            "local_raw": round(float(L["close"]), 4),
            "local_open": round(float(L["front_open"]), 4),
            "local_high": round(float(L["front_high"]), 4),
            "local_low": round(float(L["front_low"]), 4),
            "diff_pct": None if diff is None else round(diff, 3),
        })
    return rows


def main() -> int:
    result = {"schema": "q02_verify/v1", "tickets": []}
    for code in TICKETS:
        print(f"[{code}] 起跑 ...", flush=True)
        info = run_one(code)
        if info.get("error") or not info.get("result_dir"):
            result["tickets"].append({**info, "fills": []})
            print("  -> 失败/复用未命中：", info.get("error") or info.get("result_dir"))
            continue
        tp = Path(info["result_dir"]) / "trades.csv"
        if not tp.exists():
            result["tickets"].append({**info, "fills": [], "error": "结果目录无 trades.csv"})
            continue
        fills = collect(tp, code)
        big = [f for f in fills if f["diff_pct"] is not None and abs(f["diff_pct"]) > 0.5]
        result["tickets"].append({**info, "trades_csv": str(tp),
                                  "n_fills": len(fills),
                                  "n_over_0p5pct": len(big),
                                  "fills": fills})
        print(f"  -> {len(fills)} 笔，差>0.5% 的 {len(big)} 笔")
    OUT.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    print("写出：", OUT)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
