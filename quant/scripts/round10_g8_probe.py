# coding: utf-8
"""R10 · 验 DR8-01=C 后半截：批次收尾 ≥2 因子时补算真实 Spearman 并回写 G8。

走 Runner.run_round（不是直接 evaluate），边界：
  ① run_id 前缀 `R10G8-`，不碰 RUN-001/002/003；
  ② 只跑 2 个候选、200 只股票子集、2021-01-01~2023-12-31（不越切分点）；
  ③ 跑完只读 G8 行，打印删除 SQL（探针行可删，不参与因子选择结论）。
"""
import sys
from datetime import datetime

import pandas as pd

sys.path.insert(0, ".")
from engine.ledger import Ledger  # noqa: E402
from engine.panel import load_panel  # noqa: E402
from engine.runner import Runner  # noqa: E402

sys.stdout.reconfigure(encoding="utf-8")

RUN_ID = "R10G8-" + datetime.now().strftime("%Y%m%dT%H%M%S")
EXPRS = [{"expr": "ts_delta(close, 5)"}, {"expr": "ts_rank(close, 20)"}]

etf = pd.read_parquet("data/etf_list.parquet")
codes = etf.loc[(etf["category"] == "股票")
                & (~etf["is_cross_border"].fillna(False).astype(bool)), "code"].tolist()[:200]
print(f"run_id={RUN_ID} codes={len(codes)}")
panel = load_panel(codes=codes, start="2021-01-01", end="2023-12-31")
print(f"panel: dates={len(panel.dates)} codes={len(panel.codes)}")

ledger = Ledger()
runner = Runner(panel, None, ledger, run_id=RUN_ID)
res = runner.run_round(EXPRS, round_no=1, max_trials=2)
print(f"run_round: n_trials={len(res['outcomes'])} n_g8_filled={res.get('n_g8_filled')}")

rows = ledger.conn.execute(
    "select v.trial_id, v.status, v.passed, v.value, v.reason from verdicts v"
    " join trials t using(trial_id) where t.run_id=? and v.gate_id='G8'",
    [RUN_ID]).fetchall()
print("G8 rows:")
for r in rows:
    print("  ", r)

n_real = sum(1 for r in rows if r[3] is not None and r[3] != 0.0)
print(f"real-rho rows (value not null and != 0.0) = {n_real}")
dup = ledger.conn.execute(
    "select v.trial_id, count(*) n from verdicts v join trials t using(trial_id)"
    " where t.run_id=? and v.gate_id='G8' group by 1 having n>1", [RUN_ID]).fetchall()
print(f"dup = {dup}")
print("\n清理 SQL：")
print(f"  DELETE FROM verdicts WHERE trial_id IN (SELECT trial_id FROM trials WHERE run_id='{RUN_ID}');")
print(f"  DELETE FROM results WHERE trial_id IN (SELECT trial_id FROM trials WHERE run_id='{RUN_ID}');")
print(f"  DELETE FROM trials WHERE run_id='{RUN_ID}';")
