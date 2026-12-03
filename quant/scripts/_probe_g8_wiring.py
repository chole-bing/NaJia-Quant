# coding: utf-8
"""G8 wiring 探针（ruling_6 DR6-04 = C）：最小批次，只验「因子库有没有喂进 G8」。

边界（照裁定 constraints）：
  ① 全部行带 run_id 前缀 `G8PROBE-`，不碰 RUN-001 等既有 run；
  ② 只跑 2 个候选，只读 G8 的 status/value/reason，不改任何门；
  ③ 跑完打印一键删除 SQL；**本文件用完可删，不许留成常驻链路**。

判读：有库时 G8 必须是 ACTIVE + 真实 rho；无库时 RETIRED + value=None。
若两条 trial 都是「无已有因子可比对」，说明 runner 只在 passed_all 后才把因子
写进 existing_factors，而全门通过几乎不可能 → wiring 不通，R6-01 记 still_open。
"""
import sys
from datetime import datetime

import pandas as pd

sys.path.insert(0, ".")
from engine.ledger import Ledger  # noqa: E402
from engine.panel import load_panel  # noqa: E402
from engine.runner import Runner  # noqa: E402

sys.stdout.reconfigure(encoding="utf-8")

RUN_ID = "G8PROBE-" + datetime.now().strftime("%Y%m%dT%H%M%S")
EXPRS = ["ts_delta(close, 5)", "ts_rank(close, 20)"]

etf = pd.read_parquet("data/etf_list.parquet")
codes = etf.loc[(etf["category"] == "股票")
                & (~etf["is_cross_border"].fillna(False).astype(bool)), "code"].tolist()
print(f"run_id={RUN_ID}  codes={len(codes)}")
panel = load_panel(codes=codes, start="2019-01-01", end="2023-12-31")
print(f"panel: dates={len(panel.dates)} codes={len(panel.codes)}")

ledger = Ledger()
runner = Runner(panel, None, ledger, run_id=RUN_ID)

for i, expr in enumerate(EXPRS, 1):
    print(f"\n--- trial {i}: {expr}  (跑前 existing_factors={len(runner.existing_factors)})")
    out = runner.run_trial(expr, 1)
    print(f"ok={out.ok} reason={out.reason} passed_all={out.passed_all}")
    if out.ok:
        g8 = [g for g in out.verdicts if g.gate_id == "G8"]
        g = g8[0]
        print(f"G8 status={g.status} passed={g.passed} value={g.value!r}")
        print(f"G8 reason={g.reason}")
        print(f"跑后 existing_factors={len(runner.existing_factors)}")
        print("all gates: " + " ".join(
            f"{x.gate_id}={x.status if x.status != 'ACTIVE' else x.passed}" for x in out.verdicts))

print("\n" + "=" * 70)
cnt = ledger.conn.execute(
    "select count(*) from trials where run_id like 'G8PROBE%'").fetchone()[0]
print(f"探针写入 trials 行数={cnt}（run_id like 'G8PROBE%'）")
rows = ledger.conn.execute(
    "select gate_id, status, passed, value, reason from verdicts "
    "where trial_id in (select trial_id from trials where run_id like 'G8PROBE%') "
    "and gate_id='G8'").fetchall()
print("G8 探针行：")
for r in rows:
    print("  ", r)
print("\n一键删除（确认后执行）：")
print("  DELETE FROM verdicts WHERE trial_id IN (SELECT trial_id FROM trials WHERE run_id LIKE 'G8PROBE%');")
print("  DELETE FROM trials WHERE run_id LIKE 'G8PROBE%';")
