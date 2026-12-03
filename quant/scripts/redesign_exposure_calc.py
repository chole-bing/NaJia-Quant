# -*- coding: utf-8 -*-
"""总仓位控制重设计 · 数字核算（2026-12-02，老板口径：账户总仓位 + 持仓 2-4 只）。

只算账、不改生产代码。四个问题：

  Q1 现在这套系统实际最多能买多少？（max_industry_pos=0.40 是总敞口门）
  Q2 现有档位表（40/30/20/10）在 N=2/3/4 只时，实际长什么样？
  Q3 等权缩放方案（每只 = f_raw × 0.20，只数不变）长什么样？
  Q4 小仓位下的交易成本占比 —— 决定"能不能切这么细"。

口径：
  - 全部用 10 万本金（P0 §1）。
  - 佣金 0.03% 双边、最低 5 元/笔（d/config.yaml cost 段，locked）。
  - ETF 免印花税、免过户费（与 e/ 记账口径一致）。
  - "实际占用"= 整手取整后的金额 ÷ 总资产；用真实 ETF 价格分布取中位数 2.0 元做代表，
    并在末尾给价格敏感性（1.0 / 2.0 / 5.0 元）。
"""
from __future__ import annotations

import json
import math
from pathlib import Path

import pandas as pd

QUANT = Path(__file__).resolve().parents[1]
ASSET = 100_000.0
COMM = 0.0003
MIN_COMM = 5.0
LOT = 100
MAX_SYMBOL = 0.20
GROSS_CAP = 0.40          # = chain.max_industry_pos（DR23-01=B 后是总敞口门）
MIN_ORDER = 2000.0
PRICE = 2.0               # 代表价，ETF 主流区间


def round_lot(w: float, price: float = PRICE) -> tuple[int, float]:
    """整手取整后的 (qty, 实际金额)。"""
    amt = w * ASSET
    qty = int(math.floor(amt / price / LOT)) * LOT
    return qty, qty * price


def comm_roundtrip(amount: float) -> float:
    """买入 + 卖出两次的佣金合计（元）。"""
    return 2 * max(amount * COMM, MIN_COMM)


def table_current_levels(n: int) -> list[dict]:
    """现有档位表：直接压总敞口，每只票顶到单票上限 0.20，装不下就少买一只。"""
    rows = []
    for lv, exp in (("L4 正常", 0.40), ("L3 偏冷", 0.30), ("L2 冷", 0.20), ("L1 很冷", 0.10)):
        e = min(GROSS_CAP, exp)
        # 逐只分配：每只 min(0.20), 受总敞口和只数双重约束；不足 2000 元则不发
        used, count, per, detail = 0.0, 0, [], []
        for i in range(n):
            room = e - used
            if room <= 1e-9:
                break
            w = min(MAX_SYMBOL, room)
            qty, amt = round_lot(w)
            if amt < MIN_ORDER:
                detail.append(f"第{i+1}只 {w*100:.1f}%→{amt:.0f}元 碎单不发")
                break
            used += amt / ASSET
            count += 1
            per.append(round(amt / ASSET, 4))
            detail.append(f"第{i+1}只 {w*100:.1f}%→{amt:.0f}元")
        rows.append({
            "档位": lv, "目标敞口": e, "实际只数": count,
            "每只权重": per, "实际占用": round(used, 4),
            "闲置现金": round(1 - used, 4), "明细": detail,
        })
    return rows


def table_equal_weight(n: int, f_levels=(1.00, 0.90, 0.85, 0.80)) -> list[dict]:
    """等权缩放：每只 = f_raw × 0.20，只数 N 不变，总敞口 = N × 每只。"""
    rows = []
    for f in f_levels:
        w = MAX_SYMBOL * f
        qty, amt = round_lot(w)
        used = min(n * amt / ASSET, 1.0)
        rows.append({
            "f_raw": f, "每只权重": round(w, 4), "只数": n,
            "总敞口": round(used, 4), "闲置现金": round(1 - used, 4),
            "单只金额": amt, "单只往返佣金": round(comm_roundtrip(amt), 2),
            "往返成本占单只": round(comm_roundtrip(amt) / amt, 6),
        })
    return rows


def price_sensitivity() -> list[dict]:
    """价格敏感性：同一权重在不同价位下整手误差多大。"""
    out = []
    for px in (0.8, 1.0, 2.0, 3.0, 5.0):
        row = {"price": px}
        for w in (0.10, 0.20):
            qty, amt = round_lot(w, px)
            row[f"w{w:.2f}_qty"] = qty
            row[f"w{w:.2f}_amt"] = amt
            row[f"w{w:.2f}_err_pp"] = round((amt / ASSET - w) * 100, 3)
        out.append(row)
    return out


def main() -> dict:
    fd = QUANT / "d" / "out" / "f_daily.parquet"
    fdist = {}
    if fd.is_file():
        df = pd.read_parquet(fd, columns=["f_raw"]).dropna()
        vc = df["f_raw"].round(2).value_counts().sort_index()
        fdist = {f"{k:.2f}": int(v) for k, v in vc.items()}
        fdist["_total"] = int(len(df))

    out = {
        "asset": ASSET,
        "gross_cap_now": GROSS_CAP,
        "max_symbol_pos": MAX_SYMBOL,
        "f_raw_distribution": fdist,
        "Q1_满仓上限随只数": {
            f"N={n}": {"满仓=N×20%": min(1.0, n * MAX_SYMBOL),
                       "受总敞口门约束后": min(GROSS_CAP, n * MAX_SYMBOL),
                       "若要满仓须把总敞口门提到": min(1.0, n * MAX_SYMBOL)}
            for n in (1, 2, 3, 4, 5)
        },
        "Q2_现有档位表": {f"N={n}": table_current_levels(n) for n in (2, 3, 4)},
        "Q3_等权缩放": {f"N={n}": table_equal_weight(n) for n in (2, 3, 4)},
        "Q4_价格敏感性": price_sensitivity(),
    }
    print(json.dumps(out, ensure_ascii=False, indent=2))
    return out


if __name__ == "__main__":
    main()
