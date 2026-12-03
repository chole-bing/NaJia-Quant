# 参数台覆盖缺口清册（40 项为什么不在页面上）

> 生成：`scripts/check_param_ui_coverage.py --gap-doc` ｜ 真源 `accept/params.yaml` 69 项 ｜ 页面已上台面 18 项 ｜ 真缺口 48 项（已扣已被取代的镜像）

分类**全部由 params.yaml 元数据机械推出**（locked / kind / tier），不是人凭印象写的理由。
每一行都标了「要不要补」的机械依据；要改哪条，把路径抄给我即可。

| 类别 | 条数 | 含义 |
|---|---|---|
| 建议补入口 | 12 | 普通可调参数，页面上确实该有入口 |
| 结构性 | 31 | kind=structural，改它等于改策略结构（不是调参） |
| 只读（locked） | 5 | locked=true，改值需重走 P0 / 老板裁，页面即便展示也不该可保存 |

## 逐条明细

| # | 参数路径 | 类别 | 现值 | 默认 | 区间 | 单位 | 来源 |
|---|---|---|---|---|---|---|---|
| 1 | `anomaly.cusum_h` | 建议补入口 | 4.0 | 4.0 | 1.0–20.0 |  | d/config.yaml |
| 2 | `anomaly.drift_threshold` | 建议补入口 | 3.0 | 3.0 | 1.5–10.0 |  | d/config.yaml |
| 3 | `anomaly.z_threshold` | 建议补入口 | 3.0 | 3.0 | 1.5–10.0 |  | d/config.yaml |
| 4 | `events.w_min` | 建议补入口 | 0.0 | 0.0 | 0.0–1.0 | 比例（0–1，由 range 推得） | d/config.yaml |
| 5 | `f.F_liquid.L1_pct` | 建议补入口 | 0.1 | 0.1 | 0.05–0.2 | 分位（0–1） | d/f/registry.yaml |
| 6 | `f.F_liquid.L2_ratio` | 建议补入口 | 0.5 | 0.5 | 0.3–0.7 | 比例（0–1，由 range 推得） | d/f/registry.yaml |
| 7 | `f.F_liquid.L3_vs_median` | 建议补入口 | 0.3 | 0.3 | 0.1–0.5 | 比例（0–1，由 range 推得） | d/f/registry.yaml |
| 8 | `f.F_volume.vol_diverge` | 建议补入口 | 0.2 | 0.2 | 0.1–0.5 | % | d/f/registry.yaml |
| 9 | `f.F_volume.vol_panic_drop` | 建议补入口 | -0.03 | -0.03 | -0.08–-0.01 |  | d/f/registry.yaml |
| 10 | `f.F_volume.vol_panic_pct` | 建议补入口 | 0.97 | 0.97 | 0.9–0.99 | % | d/f/registry.yaml |
| 11 | `signal.min_history` | 建议补入口 | 21 | 21 | 5–260 | 条 | d/config.yaml |
| 12 | `signal.momentum_window` | 建议补入口 | 20 | 20 | 5–120 | 交易日 | d/config.yaml |
| 13 | `anomaly.sources_registry` | 结构性 | d/sources/registry.yaml | d/sources/registry.yaml |  | 只 | d/config.yaml |
| 14 | `anomaly.tracking_fast` | 结构性 | 3 | 3 | 1–60 | 家（计数） | d/config.yaml |
| 15 | `anomaly.tracking_mid` | 结构性 | 5 | 5 | 1–60 | 份 | d/config.yaml |
| 16 | `anomaly.tracking_slow` | 结构性 | 10 | 10 | 1–60 | 天 | d/config.yaml |
| 17 | `anomaly.tracking_very_slow` | 结构性 | 20 | 20 | 1–60 | 天 | d/config.yaml |
| 18 | `chain.cash_budget` | 结构性 | 1.0 | 1.0 | 0.0–1.0 | 比例（0–1） | d/config.yaml |
| 19 | `chain.full_exposure_base` | 结构性 | 1.0 | 1.0 | 0.1–1.0 | 比例 | d/config.yaml |
| 20 | `chain.holdings_n` | 结构性 | 4 | 4 | 1–20 | 只 | d/config.yaml |
| 21 | `chain.industry_cap` | 结构性 | 1.0 | 1.0 | 0.1–1.0 | 只 | d/config.yaml |
| 22 | `chain.max_industry_pos` | 结构性 | 0.4 | 0.4 | 0.1–1.0 | 无（布尔/枚举/路径类） | d/config.yaml |
| 23 | `chain.max_total_pos` | 结构性 | 1.0 | 1.0 | 0.2–1.0 | 比例（0–1，由 range 推得） | d/config.yaml |
| 24 | `chain.top_n` | 结构性 | 5 | 5 | 1–20 | 条 | d/config.yaml |
| 25 | `chain.total_asset` | 结构性 | 100000 | 100000 | 10000–100000000 | 元 | d/config.yaml |
| 26 | `data.etf_daily_path` | 结构性 | data/etf_daily.parquet | data/etf_daily.parquet | data/etf_daily.parquet–data/etf_daily_full_archive.parquet |  | d/config.yaml |
| 27 | `dry.f_apply_mode` | 结构性 | score | score | score–post_cap | 无（布尔/枚举/路径类） | d/config.yaml |
| 28 | `events.decay_unit` | 结构性 | natural_day | natural_day | natural_day–trading_day | 无（布尔/枚举/路径类） | d/config.yaml |
| 29 | `f_factors.daily_days` | 结构性 | 300 | 300 | 60–3000 | 交易日 | d/config.yaml |
| 30 | `f_factors.f_daily_path` | 结构性 | d/out/f_daily.parquet | d/out/f_daily.parquet |  | 无（布尔/枚举/路径类） | d/config.yaml |
| 31 | `f_factors.total_rule` | 结构性 | min | min |  | 无（布尔/枚举/路径类） | d/config.yaml |
| 32 | `health.h_regime` | 结构性 | 1.0 | 1.0 | 0.0–1.0 | 比例（0–1，由 range 推得） | d/config.yaml |
| 33 | `health.h_strategy` | 结构性 | 1.0 | 1.0 | 0.0–1.0 | 比例（0–1，由 range 推得） | d/config.yaml |
| 34 | `io.alerts_prefix` | 结构性 | alerts_ | alerts_ |  |  | d/config.yaml |
| 35 | `io.orders_prefix` | 结构性 | orders_ | orders_ |  |  | d/config.yaml |
| 36 | `io.out_dir` | 结构性 | d/out | d/out |  | 条 | d/config.yaml |
| 37 | `io.scores_prefix` | 结构性 | scores_ | scores_ |  |  | d/config.yaml |
| 38 | `levels.enforce_monotone` | 结构性 | True | True | True–False | 条 | d/config.yaml |
| 39 | `signal.pool_category` | 结构性 | 股票 | 股票 | 股票–全部 | 无（布尔/枚举/路径类） | d/config.yaml |
| 40 | `signal.source` | 结构性 | proxy_momentum_rank | proxy_momentum_rank | upstream–proxy_momentum_rank | 分位（0–1） | d/config.yaml |
| 41 | `watchlist.blacklist_force_liquidate` | 结构性 | False | False | True–False | 无（布尔/枚举/路径类） | d/config.yaml |
| 42 | `watchlist.source` | 结构性 | none | none | none–d/out/watchlist.csv | 无（布尔/枚举/路径类） | d/config.yaml |
| 43 | `watchlist.watch_coeff` | 结构性 | 0.5 | 0.5 | 0.0–1.0 | 无（布尔/枚举/路径类） | d/config.yaml |
| 44 | `anomaly.cusum_k` | 只读（locked） | 0.5 | 0.5 | 0.0–3.0 |  | d/config.yaml |
| 45 | `anomaly.drift_n` | 只读（locked） | 20 | 20 | 5–120 | 只 | d/config.yaml |
| 46 | `anomaly.z_window` | 只读（locked） | 60 | 60 | 20–250 | 天 | d/config.yaml |
| 47 | `cost.INIT_CAPITAL` | 只读（locked） | 100000.0 | 100000.0 | 10000.0–100000000.0 | 元 | d/config.yaml |
| 48 | `cost.MIN_COMMISSION` | 只读（locked） | 5.0 | 5.0 | 0.0–50.0 | 元 | d/config.yaml |
