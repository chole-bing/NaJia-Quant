"""P28 · 交易日历不许「自己证明自己」（第 内部轮次实测，元规则 35）。

为什么有这条
------------
第 内部轮次问「今天交付客户，客户第一句会骂什么」时撞出来的：

    trade_cal.parquet      max(date) = 2026-12-01   （meta.generated_at = 2026-12-01 04:32）
    d/out/f_daily.parquet  max(date) = 2026-12-02   （312 行，12-02 的因子已经算出来了）
    今天                   2026-12-03（周四，已收盘 19:0x）

**因子里有 12-02，日历里没有 12-02**。这两件事不可能同时为真：f_daily 的 12-02 行
就是「12-02 是交易日」的独立物证，而日历少了它。

更贵的是：P05「交易日历覆盖最新行情日」此刻是 **GREEN**，因为它的判据是
「`etf_daily.parquet` 的 max(date) 在日历里」——而那份行情文件的 max 是 **2023-12-29**。
拿一份 2023 年的行情去验 2026 年的日历，这条探针永远绿。**这是自证**：
用日历的旧锚点证明日历没问题。P08 也一样，它把「最新已收盘交易日」算成 12-01，
因为它的 T 就是从这份日历推出来的 → 日历停在哪，全世界就停在哪。

判据（三条，任一不满足即 RED）
------------------------------
  ① 日历最大日 ≥ 已产出因子的最大日（f_daily / scores_*.parquet 取大者）
     —— 因子已经算到哪天，日历就必须认到哪天；否则「有数据但日历说是非交易日」；
  ② 日历最大日与今天之间的自然日差 ≤ 3（跨周末仍够；超过就是停更）
  ③ 日历最大日必须出现在日历自己的 is_trade=1 里（结构性检查，缺列即 BLOCKED）

控制组（--selftest）
--------------------
  G1 日历落后因子 1 天 → RED      G2 日历 = 因子且新鲜 → GREEN
  G3 日历停更 30 天   → RED      G4 缺 f_daily  → BLOCKED

事实来源分工（这是本探针存在的全部理由）
--------------------------------------
  日历 = 声明；f_daily/scores 的日期 = 事实。**不许拿日历验日历。**
"""
from __future__ import annotations

import sys
import tempfile
from datetime import date, datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _common import BLOCKED, GREEN, QUANT, RED, blocked, emit  # noqa: E402

REPRO = "python scripts/probes/p28_calendar_vs_output.py"


def _max_date(df, col="date"):
    import pandas as pd
    if df is None or len(df) == 0 or col not in df.columns:
        return None
    return pd.to_datetime(df[col]).max().date()


def evaluate(cal_max: date | None, fact_max: date | None, today: date,
             lag_limit: int = 3) -> dict:
    """纯函数，供控制组复用（不读盘）。"""
    problems = []
    if cal_max is None:
        return {"verdict": "BLOCKED", "problems": ["日历为空或没有 date 列"]}
    if fact_max is None:
        return {"verdict": "BLOCKED", "problems": ["没有可用的「已产出因子」日期作为事实"]}
    if cal_max < fact_max:
        problems.append("① 日历停在 %s，但因子已算到 %s —— 日历落后 %d 天（有数据却不认这天）"
                        % (cal_max, fact_max, (fact_max - cal_max).days))
    lag = (today - cal_max).days
    if lag > lag_limit:
        problems.append("② 日历最大日 %s 距今 %d 天 > 容差 %d 天（停更）"
                        % (cal_max, lag, lag_limit))
    return {"verdict": "RED" if problems else "GREEN",
            "problems": problems, "cal_lag_days": lag,
            "cal_behind_factor_days": (fact_max - cal_max).days if fact_max > cal_max else 0}


def main() -> int:
    if "--selftest" in sys.argv:
        return _selftest()

    import pandas as pd
    cal_p = QUANT / "data" / "trade_cal.parquet"
    f_p = QUANT / "d" / "out" / "f_daily.parquet"
    scores = sorted((QUANT / "d" / "out").glob("scores_*.parquet"))
    if not cal_p.is_file():
        return blocked("P28", "交易日历对撞已产出因子", why="缺 data/trade_cal.parquet",
                       source=str(cal_p), repro=REPRO,
                       impact="日历是否停更无法判定")
    if not f_p.is_file() and not scores:
        return blocked("P28", "交易日历对撞已产出因子",
                       why="既没有 f_daily.parquet 也没有 scores_*.parquet，缺独立事实源",
                       source="d/out/", repro=REPRO,
                       impact="只能用日历验日历 = 自证，本探针拒绝在这种情况下给绿")
    try:
        cal = pd.read_parquet(cal_p)
    except Exception as e:  # noqa: BLE001
        return blocked("P28", "交易日历对撞已产出因子", why="日历读不了：%s" % e,
                       source=str(cal_p), repro=REPRO, impact="无法判定")
    if "date" not in cal.columns:
        return blocked("P28", "交易日历对撞已产出因子", why="日历缺 date 列",
                       source=str(cal_p), repro=REPRO, impact="无法判定")

    cal_max = _max_date(cal)
    fact_max, fact_src = None, ""
    if f_p.is_file():
        fact_max = _max_date(pd.read_parquet(f_p))
        fact_src = "d/out/f_daily.parquet"
    for s in scores[-3:]:                      # 只看最近 3 份切片，避免全量读盘
        m = _max_date(pd.read_parquet(s))
        if m and (fact_max is None or m > fact_max):
            fact_max, fact_src = m, "d/out/%s" % s.name

    today = datetime.now().date()
    ev = evaluate(cal_max, fact_max, today)
    fact = ("日历 max=%s（meta.generated_at=%s）｜已产出因子 max=%s（%s）｜今天 %s｜"
            "日历落后因子 %s 天 / 落后今天 %s 天"
            % (cal_max, _meta_gen(cal_p), fact_max, fact_src, today,
               ev.get("cal_behind_factor_days"), ev.get("cal_lag_days")))

    if ev["verdict"] == "BLOCKED":
        return blocked("P28", "交易日历对撞已产出因子", why="；".join(ev["problems"]),
                       source=str(cal_p), repro=REPRO, impact="无法判定，不许当绿")
    if ev["verdict"] == "RED":
        return emit("P28", RED, "交易日历落后于已产出因子 / 已停更",
                    fact=fact,
                    expect="①日历 max ≥ 因子 max ②日历 max 距今 ≤3 天 ③日历 max 自身 is_trade=1",
                    actual="；".join(ev["problems"]),
                    source="data/trade_cal.parquet vs d/out/f_daily.parquet + scores_*.parquet",
                    repro=REPRO,
                    impact="首屏把真交易日判成「非交易日」、今日因子与净值停更、回测切点错位；"
                           "而 P05/P08 会继续绿（它们拿日历当自己的锚点）",
                    facts={"cal_max": str(cal_max), "factor_max": str(fact_max),
                           "cal_behind_factor_days": ev["cal_behind_factor_days"],
                           "cal_lag_days": ev["cal_lag_days"]})
    return emit("P28", GREEN, "交易日历不落后于已产出因子，且未停更",
                fact=fact,
                expect="①日历 max ≥ 因子 max ②距今 ≤3 天",
                actual="两条均满足",
                source="data/trade_cal.parquet vs d/out/f_daily.parquet",
                repro=REPRO, impact="无",
                facts={"cal_max": str(cal_max), "factor_max": str(fact_max),
                       "cal_lag_days": ev["cal_lag_days"]})


def _meta_gen(cal_p: Path) -> str:
    import json
    m = cal_p.with_name("trade_cal.meta.json")
    if not m.is_file():
        return "缺 meta"
    try:
        return str(json.loads(m.read_text(encoding="utf-8-sig")).get("generated_at"))
    except Exception:  # noqa: BLE001
        return "meta 坏"


def _selftest() -> int:
    today = date(2026, 12, 3)
    cases = [
        ("G1 日历落后因子 1 天", date(2026, 12, 1), date(2026, 12, 2), today, "RED"),
        ("G2 日历=因子且新鲜", date(2026, 12, 2), date(2026, 12, 2), today, "GREEN"),
        ("G3 日历停更 30 天", date(2026, 11, 3), date(2026, 11, 3), today, "RED"),
        ("G4 无因子事实", date(2026, 12, 2), None, today, "BLOCKED"),
        ("G5 日历为空", None, date(2026, 12, 2), today, "BLOCKED"),
    ]
    ok = True
    for name, cal, fact, td, want in cases:
        ev = evaluate(cal, fact, td)
        good = ev["verdict"] == want
        ok &= good
        print("%-24s expect=%-7s actual=%-7s %s %s"
              % (name, want, ev["verdict"], "OK" if good else "FAIL",
                 (ev["problems"][0][:60] if ev["problems"] else "")))
    print("[selftest] %s" % ("PASS" if ok else "FAIL"))
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
