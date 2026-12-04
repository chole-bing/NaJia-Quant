/* 自动生成：tools/build.py —— 不要手改。
   快照时间：2026-12-04 15:47:18
   接口数：43；键为 path（不含 query）。
   值是服务端原始信封 {ok, endpoint, data, ...}，api() 会解包成 .data。 */
window.__NJ_SNAP__ = {
"/api/a/form": {
"data": {
"_adapter": "config_bridge.read_config_yaml + d.data_root.cutover_date",
"groups": [
{
"fields": [
{
"disp": "2023-12-29",
"enum_label": null,
"help": "dev 模式的数据读取上限。改动必须走 d.data_root.set_cutover()，会自动追加 data/_split_history.csv 留痕（手改 yaml 不留痕，验收时对不上）",
"key": "cutover_date",
"label": "切分点",
"readonly": true,
"type": "text",
"value": "2023-12-29"
}
],
"key": "split",
"title": "一、训练 / 测试切分（唯一真源 data/_split.yaml）"
},
{
"fields": [
{
"disp": "4.0",
"enum_label": null,
"help": "CUSUM ≥ 此值 → 触发 cusum（持续漂移）。**触发阈值**（公式原值），dry 期可校准",
"key": "cusum_h",
"label": "anomaly.cusum_h",
"readonly": true,
"src": "anomaly.cusum_h",
"tier": "tunable",
"type": "number",
"value": 4.0
},
{
"disp": "0.5",
"enum_label": null,
"help": "**公式常数**：CUSUM 参考值 k，CUSUM_t = max(0, CUSUM_(t−1) + z_t − 0.5)。改它 = 换公式",
"key": "cusum_k",
"label": "anomaly.cusum_k",
"readonly": true,
"src": "anomaly.cusum_k",
"tier": "locked",
"type": "number",
"value": 0.5
},
{
"disp": "20",
"enum_label": null,
"help": "**公式常数**：N 日累积的 N（(x_t/x_(t−N) − 1)/(σ_daily·√N)）。任务卡 §5.1 只写「N 日累积」未给 N，此值按 §5.2 极慢档 20 取，标 assumed",
"key": "drift_n",
"label": "anomaly.drift_n",
"readonly": true,
"src": "anomaly.drift_n",
"tier": "locked",
"type": "number",
"value": 20
},
{
"disp": "3.0",
"enum_label": null,
"help": "N 日累积 ≥ 此值 → 触发 drift。**触发阈值**，dry 期可校准",
"key": "drift_threshold",
"label": "anomaly.drift_threshold",
"readonly": true,
"src": "anomaly.drift_threshold",
"tier": "tunable",
"type": "number",
"value": 3.0
},
{
"disp": "d/sources/registry.yaml",
"enum_label": null,
"help": "34 源登记表（每源 tracking_days 已写在这里，anomaly 只读不改）",
"key": "sources_registry",
"label": "anomaly.sources_registry",
"readonly": true,
"src": "anomaly.sources_registry",
"tier": "struct",
"type": "number",
"value": "d/sources/registry.yaml"
},
{
"disp": "3",
"enum_label": null,
"help": "快档 tracking 天数（P0 第 22 项）：原油/商品期货、北向、涨跌家数、热点情绪、全市场成交额",
"key": "tracking_fast",
"label": "anomaly.tracking_fast",
"readonly": true,
"src": "anomaly.tracking_fast",
"tier": "struct",
"type": "number",
"value": 3
},
{
"disp": "5",
"enum_label": null,
"help": "中档 tracking 天数：VIX/期权 IV、新闻密度、ETF 份额、基差、ETF 成交额",
"key": "tracking_mid",
"label": "anomaly.tracking_mid",
"readonly": true,
"src": "anomaly.tracking_mid",
"tier": "struct",
"type": "number",
"value": 5
},
{
"disp": "10",
"enum_label": null,
"help": "慢档 tracking 天数：汇率、10Y 国债、DR007、信用利差、指数估值",
"key": "tracking_slow",
"label": "anomaly.tracking_slow",
"readonly": true,
"src": "anomaly.tracking_slow",
"tier": "struct",
"type": "number",
"value": 10
},
{
"disp": "20",
"enum_label": null,
"help": "极慢档 tracking 天数：社融、PMI、LPR、季报",
"key": "tracking_very_slow",
"label": "anomaly.tracking_very_slow",
"readonly": true,
"src": "anomaly.tracking_very_slow",
"tier": "struct",
"type": "number",
"value": 20
},
{
"disp": "3.0",
"enum_label": null,
"help": "|z| ≥ 此值 → 触发 single（单日突变）。**触发阈值**：dry 期可用真实序列校准误报率",
"key": "z_threshold",
"label": "anomaly.z_threshold",
"readonly": true,
"src": "anomaly.z_threshold",
"tier": "tunable",
"type": "number",
"value": 3.0
},
{
"disp": "60",
"enum_label": null,
"help": "**公式常数**：单日 z = (x − μ60) / σ60 的 μ/σ 窗口（天）。改它 = 换公式",
"key": "z_window",
"label": "anomaly.z_window",
"readonly": true,
"src": "anomaly.z_window",
"tier": "locked",
"type": "number",
"value": 60
},
{
"disp": "1.0",
"enum_label": null,
"help": "第 7 步「账户剩余」预算上限占总资产比例。1.0 = 允许满仓",
"key": "cash_budget",
"label": "chain.cash_budget",
"readonly": true,
"src": "chain.cash_budget",
"tier": "struct",
"type": "number",
"value": 1.0
},
{
"disp": "1.0",
"enum_label": null,
"help": "满仓基准【v2.8.29 / HR-106 老板声明账户最多可用 100% 资金】。档位系数 λ 是相对该基准的百分比，1.0 = 100%。",
"key": "full_exposure_base",
"label": "chain.full_exposure_base",
"readonly": true,
"src": "chain.full_exposure_base",
"tier": "struct",
"type": "number",
"value": 1.0
},
{
"disp": "4",
"enum_label": null,
"help": "持仓只数 N【v2.8.29 / HR-110 老板要求控制台可调】。单票上限 = 满仓基准 × 档位系数 ÷ N；N=2 满仓→50%，N=4 满仓→25%。",
"key": "holdings_n",
"label": "chain.holdings_n",
"readonly": true,
"src": "chain.holdings_n",
"tier": "struct",
"type": "number",
"value": 4
},
{
"disp": "1.0",
"enum_label": null,
"help": "行业上限（第 7 步 min 的第 3 项）。一期 ETF 无行业分类字段（etf_list 只有 category=股票/债券/商品），取 1.0 = 不启用；启用需先有权威行业分类源",
"key": "industry_cap",
"label": "chain.industry_cap",
"readonly": true,
"src": "chain.industry_cap",
"tier": "struct",
"type": "number",
"value": 1.0
},
{
"disp": "100",
"enum_label": null,
"help": "最小交易单位（份）。ETF 一级申赎 100 份起，场内交易 1 份起，下单按 100 份对齐",
"key": "lot",
"label": "chain.lot",
"readonly": true,
"src": "chain.lot",
"tier": "struct",
"type": "number",
"value": 100
},
{
"disp": "0.4",
"enum_label": null,
"help": "单行业仓位上限（M2 / R18-01，06-契约-D网关-v3 §9.4）。同一行业持仓权重之和超过该值即拒单；默认 40%，行业口径见 d/gate/limits.py",
"key": "max_industry_pos",
"label": "chain.max_industry_pos",
"readonly": true,
"src": "chain.max_industry_pos",
"tier": "struct",
"type": "number",
"value": 0.4
},
{
"disp": "0.5",
"enum_label": null,
"help": "单标的权重上限【v2.8.29 / HR-110 派生值】。运行时由 exposure.effective_limits 按 base×λ÷N 覆盖；此处 default 是未开启档位时的兜底上限。老板授权改宪法：原 locked=0.20 / range[0.15,0.25] 已废。",
"key": "max_symbol_pos",
"label": "chain.max_symbol_pos",
"readonly": true,
"src": "chain.max_symbol_pos",
"tier": "struct",
"type": "number",
"value": 0.5
},
{
"disp": "1.0",
"enum_label": null,
"help": "组合总仓位上限（M2 / R18-01，06-契约-D网关-v3 §9.4）。持仓市值/账户权益超过该值即拒单；1.0 = 不允许加杠杆",
"key": "max_total_pos",
"label": "chain.max_total_pos",
"readonly": true,
"src": "chain.max_total_pos",
"tier": "struct",
"type": "number",
"value": 1.0
},
{
"disp": "2000",
"enum_label": null,
"help": "碎单过滤门槛（元）。只过滤碎单，**不是**仓位地板；小仓位照常发单（P0 第 10 项，F5 分水岭）",
"key": "min_order_amount",
"label": "chain.min_order_amount",
"readonly": true,
"src": "chain.min_order_amount",
"tier": "locked",
"type": "number",
"value": 2000
},
{
"disp": "0.26",
"enum_label": null,
"help": "准入门槛（0–1 存储，UI 显示 26）。第 6 步只在乘 H 之前判一次；折减后不再判第二次（W-1 定夺）。改 value 需重走 P0",
"key": "t_low",
"label": "chain.t_low",
"readonly": true,
"src": "chain.t_low",
"tier": "locked",
"type": "number",
"value": 0.26
},
{
"disp": "5",
"enum_label": null,
"help": "指令表最多 N 条（第 9 步与 Top-5 调仓粒度对齐）。按 w_capped 降序截断，被截断的记 suppressed_reason=out_of_top_n",
"key": "top_n",
"label": "chain.top_n",
"readonly": true,
"src": "chain.top_n",
"tier": "struct",
"type": "number",
"value": 5
},
{
"disp": "100000",
"enum_label": null,
"help": "账户总资产（元）。本金 10 万（P0 §1）",
"key": "total_asset",
"label": "chain.total_asset",
"readonly": true,
"src": "chain.total_asset",
"tier": "struct",
"type": "number",
"value": 100000
},
{
"disp": "0.0003",
"enum_label": null,
"help": "双边佣金费率（成交额 × 此值，与券商最低佣金取大）。改它 = 改所有历史回测的净收益，需重走 P0",
"key": "COMMISSION_RATE",
"label": "cost.COMMISSION_RATE",
"readonly": true,
"src": "cost.COMMISSION_RATE",
"tier": "locked",
"type": "number",
"value": 0.0003
},
{
"disp": "100000.0",
"enum_label": null,
"help": "纸面记账初始本金（元，P-E §五）。与 chain.total_asset 同值；改它 = 改所有收益率分母，需重走 P0",
"key": "INIT_CAPITAL",
"label": "cost.INIT_CAPITAL",
"readonly": true,
"src": "cost.INIT_CAPITAL",
"tier": "locked",
"type": "number",
"value": 100000.0
},
{
"disp": "5.0",
"enum_label": null,
"help": "券商最低佣金（元/笔，佣金不足此值按此值收）。改它 = 改小单成本，需重走 P0",
"key": "MIN_COMMISSION",
"label": "cost.MIN_COMMISSION",
"readonly": true,
"src": "cost.MIN_COMMISSION",
"tier": "locked",
"type": "number",
"value": 5.0
},
{
"disp": "1",
"enum_label": null,
"help": "滑点（tick 数，买入上滑 / 卖出下滑）。1 tick = 0.001 元。改它 = 改所有成交价，需重走 P0",
"key": "SLIPPAGE_TICKS",
"label": "cost.SLIPPAGE_TICKS",
"readonly": true,
"src": "cost.SLIPPAGE_TICKS",
"tier": "locked",
"type": "number",
"value": 1
},
{
"disp": "data/etf_daily.parquet",
"enum_label": null,
"help": "ETF 日线数据源（基础）。正式集到 2023-12-29（712,503 行）；as_of 超出时 trading_dates 自动切 full_archive（到 2026-11-13），当日仍缺再由 fetch_day 补到 d/data/daily_ext/。补行**绝不写回** data/etf_daily*.parquet（sha256 已冻结）",
"key": "etf_daily_path",
"label": "data.etf_daily_path",
"readonly": true,
"src": "data.etf_daily_path",
"tier": "struct",
"type": "number",
"value": "data/etf_daily.parquet"
},
{
"disp": "post_cap",
"enum_label": null,
"help": ">-",
"key": "f_apply_mode",
"label": "dry.f_apply_mode",
"readonly": true,
"src": "dry.f_apply_mode",
"tier": "struct",
"type": "number",
"value": "post_cap"
},
{
"disp": "False",
"enum_label": null,
"help": "F 因子 dry 期【v2.8.29 / HR-111 老板 2026-12-02 裁定解除】。false → f_total 取 d/out/f_daily.parquet 真实合成值。⚠ 本系统不存在券商下单通道：orders.py 只算数量、run_day 终点是本地 orders_*.csv、note='已发单（人工执行）'，解除 dry 不会碰真钱。",
"key": "f_dry_run",
"label": "dry.f_dry_run",
"readonly": true,
"src": "dry.f_dry_run",
"tier": "locked",
"type": "number",
"value": false
},
{
"disp": "1.2",
"enum_label": null,
"help": "**公式常数**：单主题折减封顶 = W_Lx × 此值（P0 第 18 项）。改了等于换公式，历史 E_score 全部不可比",
"key": "cap_ratio",
"label": "events.cap_ratio",
"readonly": true,
"src": "events.cap_ratio",
"tier": "locked",
"type": "number",
"value": 1.2
},
{
"disp": "0.9",
"enum_label": null,
"help": "**公式常数**：距最后一次出现的日衰减底数 0.9^days，从最后一次出现起算。改它 = 换公式",
"key": "daily_base",
"label": "events.daily_base",
"readonly": true,
"src": "events.daily_base",
"tier": "locked",
"type": "number",
"value": 0.9
},
{
"disp": "natural_day",
"enum_label": null,
"help": "衰减天数口径。natural_day = 自然日（含周末长假，国庆后首日 0.9^7≈0.478）；与 events/resolve.py 一致",
"key": "decay_unit",
"label": "events.decay_unit",
"readonly": true,
"src": "events.decay_unit",
"tier": "struct",
"type": "number",
"value": "natural_day"
},
{
"disp": "0.8",
"enum_label": null,
"help": "**公式常数**：同一 theme 复发衰减底数 0.8^(n−1)，第 1 次 1.0、第 2 次 0.8…。改它 = 换公式",
"key": "recur_base",
"label": "events.recur_base",
"readonly": true,
"src": "events.recur_base",
"tier": "locked",
"type": "number",
"value": 0.8
},
{
"disp": "0.0",
"enum_label": null,
"help": "层内单个事件的 wᵢ 下限（06 §11.2）。0.0 = **未设置（unset）**：事件层不额外裁剪 w_base；06 给出权威值后填入。注意它是层内下限，不参与跨层比较",
"key": "w_min",
"label": "events.w_min",
"readonly": true,
"src": "events.w_min",
"tier": "tunable",
"type": "number",
"value": 0.0
},
{
"disp": "300",
"enum_label": null,
"help": "f_daily 输出多少交易日。**临时值 300**（够 250 日分位 + 50 缓冲）；全历史（约 1900 日）另行作为独立后台任务，不应改这里来跑全量",
"key": "daily_days",
"label": "f_factors.daily_days",
"readonly": true,
"src": "f_factors.daily_days",
"tier": "struct",
"type": "number",
"value": 300
},
{
"disp": "d/out/f_daily.parquet",
"enum_label": null,
"help": "F 因子每日结果路径（compute.py 产出），scores 从这里取当日 f_total / f_raw",
"key": "f_daily_path",
"label": "f_factors.f_daily_path",
"readonly": true,
"src": "f_factors.f_daily_path",
"tier": "struct",
"type": "number",
"value": "d/out/f_daily.parquet"
},
{
"disp": "min",
"enum_label": null,
"help": "F_total 合成规则。**硬锁 min**，禁止连乘、禁止按顺序截断、禁止设下限（P-D §八 第 2 条）",
"key": "total_rule",
"label": "f_factors.total_rule",
"readonly": true,
"src": "f_factors.total_rule",
"tier": "struct",
"type": "number",
"value": "min"
},
{
"disp": "1.0",
"enum_label": null,
"help": "择时健康度 H_regime（第 6b 步乘入）。W6 未接，1.0 = 中性占位",
"key": "h_regime",
"label": "health.h_regime",
"readonly": true,
"src": "health.h_regime",
"tier": "struct",
"type": "number",
"value": 1.0
},
{
"disp": "1.0",
"enum_label": null,
"help": "策略健康度 H_strategy（第 6b 步乘入，**不进 S_final**）。W6 策略健康度未接，1.0 = 中性不折减；接上后按 W6 证据下调，禁止拍脑袋",
"key": "h_strategy",
"label": "health.h_strategy",
"readonly": true,
"src": "health.h_strategy",
"tier": "struct",
"type": "number",
"value": 1.0
},
{
"disp": "alerts_",
"enum_label": null,
"help": "告警文件前缀 → alerts_YYYYMMDD.json",
"key": "alerts_prefix",
"label": "io.alerts_prefix",
"readonly": true,
"src": "io.alerts_prefix",
"tier": "struct",
"type": "number",
"value": "alerts_"
},
{
"disp": "orders_",
"enum_label": null,
"help": "指令表前缀 → orders_YYYYMMDD.csv",
"key": "orders_prefix",
"label": "io.orders_prefix",
"readonly": true,
"src": "io.orders_prefix",
"tier": "struct",
"type": "number",
"value": "orders_"
},
{
"disp": "d/out",
"enum_label": null,
"help": "产物目录（相对 quant/）。所有产物必须写在工作根内（P0 §0 第 4 条）",
"key": "out_dir",
"label": "io.out_dir",
"readonly": true,
"src": "io.out_dir",
"tier": "struct",
"type": "number",
"value": "d/out"
},
{
"disp": "scores_",
"enum_label": null,
"help": "分值文件前缀 → scores_YYYYMMDD.parquet",
"key": "scores_prefix",
"label": "io.scores_prefix",
"readonly": true,
"src": "io.scores_prefix",
"tier": "struct",
"type": "number",
"value": "scores_"
},
{
"disp": "0.8",
"enum_label": null,
"help": "L0 层级折减上限（W_Lx 是层级折减上限，不是加成）",
"key": "W_L0",
"label": "levels.W_L0",
"readonly": true,
"src": "levels.W_L0",
"tier": "locked",
"type": "number",
"value": 0.8
},
{
"disp": "0.4",
"enum_label": null,
"help": "L1 层级折减上限",
"key": "W_L1",
"label": "levels.W_L1",
"readonly": true,
"src": "levels.W_L1",
"tier": "locked",
"type": "number",
"value": 0.4
},
{
"disp": "0.2",
"enum_label": null,
"help": "L2 层级折减上限",
"key": "W_L2",
"label": "levels.W_L2",
"readonly": true,
"src": "levels.W_L2",
"tier": "locked",
"type": "number",
"value": 0.2
},
{
"disp": "0.1",
"enum_label": null,
"help": "L3 层级折减上限",
"key": "W_L3",
"label": "levels.W_L3",
"readonly": true,
"src": "levels.W_L3",
"tier": "locked",
"type": "number",
"value": 0.1
},
{
"disp": "True",
"enum_label": null,
"help": "必须 W_L0 ≥ W_L1 ≥ W_L2 ≥ W_L3；倒挂即加载报错拒绝启动（P-D §九 最后一条）",
"key": "enforce_monotone",
"label": "levels.enforce_monotone",
"readonly": true,
"src": "levels.enforce_monotone",
"tier": "struct",
"type": "number",
"value": true
},
{
"disp": "21",
"enum_label": null,
"help": "计算占位 S₀ 所需最小历史条数；不足 → S₀=NULL 并从池中剔除（不编造）",
"key": "min_history",
"label": "signal.min_history",
"readonly": true,
"src": "signal.min_history",
"tier": "tunable",
"type": "number",
"value": 21
},
{
"disp": "20",
"enum_label": null,
"help": "占位 S₀ 的动量窗口（交易日）：adj_close_t / adj_close_(t-N) − 1 的横截面百分位",
"key": "momentum_window",
"label": "signal.momentum_window",
"readonly": true,
"src": "signal.momentum_window",
"tier": "tunable",
"type": "number",
"value": 20
},
{
"disp": "股票",
"enum_label": null,
"help": "ETF 池类别过滤（P0 第 16 项：宽基 + 行业主题）。跨境/QDII 已从 data/etf_list.parquet 删行，不设开关（老板 HR-07：不是过滤，是不碰）",
"key": "pool_category",
"label": "signal.pool_category",
"readonly": true,
"src": "signal.pool_category",
"tier": "struct",
"type": "number",
"value": "股票"
},
{
"disp": "proxy_momentum_rank",
"enum_label": null,
"help": "S₀ 来源。upstream = 读 A/B/C 信号表（scores.csv）；proxy_momentum_rank = 用动量横截面分位占位。占位会写进 scores 的 s0_source 列，上游接管后必须切走",
"key": "source",
"label": "signal.source",
"readonly": true,
"src": "signal.source",
"tier": "struct",
"type": "number",
"value": "proxy_momentum_rank"
},
{
"disp": "True",
"enum_label": null,
"help": "黑名单是否禁止买入（§七 禁止项 7：用 block_buy 表达，**不能用分数表达**）。只禁买，不清仓",
"key": "blacklist_block_buy",
"label": "watchlist.blacklist_block_buy",
"readonly": true,
"src": "watchlist.blacklist_block_buy",
"tier": "struct",
"type": "number",
"value": true
},
{
"disp": "False",
"enum_label": null,
"help": "黑名单是否强制清仓（§七 禁止项 7 点名字段）。默认 false = 永不清仓；置 true 属人工勾选的极端操作，须单独留痕",
"key": "blacklist_force_liquidate",
"label": "watchlist.blacklist_force_liquidate",
"readonly": true,
"src": "watchlist.blacklist_force_liquidate",
"tier": "struct",
"type": "number",
"value": false
},
{
"disp": "none",
"enum_label": null,
"help": "观察名单来源。none = 无名单 → watch=1.0、block_buy=false（黑名单永不清仓）",
"key": "source",
"label": "watchlist.source",
"readonly": true,
"src": "watchlist.source",
"tier": "struct",
"type": "number",
"value": "none"
},
{
"disp": "0.5",
"enum_label": null,
"help": "观察名单折减系数（第 3 步 WatchList_coeff，1.0 / 0.5）。黑名单走 blacklist_block_buy，不折减分数",
"key": "watch_coeff",
"label": "watchlist.watch_coeff",
"readonly": true,
"src": "watchlist.watch_coeff",
"tier": "struct",
"type": "number",
"value": 0.5
}
],
"key": "params",
"title": "二、当前生效参数（d/config.yaml，共 57 项，只读）"
}
],
"lock_notice": "参数锁定发生在 RUN 开跑那一刻（params_locked_at 落台账），锁在后端判定，不靠界面置灰。此处只展示当前生效值。",
"locked": false,
"note": "参数值来自 d/config.yaml 真源；切分点来自 data/_split.yaml。"
},
"endpoint": "a/form",
"job_id": null,
"job_started_at": null,
"method": "GET",
"ok": true,
"source": "real",
"ts": "2026-12-04 15:47:16"
},
"/api/a/round": {
"data": {
"_adapter": "runs/RUN-001/rounds/round_06.json",
"_note": "symbol/name/fitness/lineage 在 A 模块产物中无对应字段，留空而不冒充",
"audit": [
{
"level": "info",
"level_label": "提示",
"text": "第 6 轮：20 假设 / 20 试算 / 0 淘汰；0 条通过全部闸门"
},
{
"level": "info",
"level_label": "提示",
"text": "账本累计 trials=98（与 A1/A2/B2/B8 同一口径，不做另算）"
},
{
"level": "warn",
"level_label": "警告",
"text": "本轮无任一假设通过全部闸门 → 只能产出 draft，不得进风控"
},
{
"level": "info",
"level_label": "提示",
"text": "已裁撤闸门：G2（与 G4 判同一 RankIC t，独家拦下 0 条）"
}
],
"budget": {
"total": null,
"total_disp": null,
"used": 98,
"used_disp": "98"
},
"finished_at": "2026-11-16 21:54:14",
"lineage": null,
"round": 6,
"round_disp": "6",
"task_id": "RUN-001",
"top5": [
{
"factor": "rank(ts_argmax(high, 20))",
"fitness": null,
"fitness_disp": null,
"ic": 0.018536,
"ic_disp": "0.0185",
"icir": 0.058016,
"name": "T-8117e84a8c32",
"rank": 1,
"rank_ic": 0.020974,
"sharpe": -0.423383,
"symbol": "",
"trades": 2071.051587,
"turnover": 0.404502,
"verdict": "fail",
"verdict_label": "未过"
},
{
"factor": "rank(ts_delta(high, 60))",
"fitness": null,
"fitness_disp": null,
"ic": 0.017126,
"ic_disp": "0.0171",
"icir": 0.050602,
"name": "T-deeaae718684",
"rank": 2,
"rank_ic": 0.015406,
"sharpe": -0.143419,
"symbol": "",
"trades": 1086.269841,
"turnover": 0.212162,
"verdict": "fail",
"verdict_label": "未过"
},
{
"factor": "rank(ts_pctchange(high, 20))",
"fitness": null,
"fitness_disp": null,
"ic": 0.017015,
"ic_disp": "0.0170",
"icir": 0.043387,
"name": "T-2ddb7570e0b0",
"rank": 3,
"rank_ic": 0.014551,
"sharpe": -0.334028,
"symbol": "",
"trades": 1671.785714,
"turnover": 0.326521,
"verdict": "fail",
"verdict_label": "未过"
},
{
"factor": "rank(ts_delta(low, 60))",
"fitness": null,
"fitness_disp": null,
"ic": 0.015636,
"ic_disp": "0.0156",
"icir": 0.046207,
"name": "T-22a9ff871d6e",
"rank": 4,
"rank_ic": 0.013911,
"sharpe": -0.206566,
"symbol": "",
"trades": 1100.634921,
"turnover": 0.214968,
"verdict": "fail",
"verdict_label": "未过"
},
{
"factor": "rank(ts_delta(high, 20))",
"fitness": null,
"fitness_disp": null,
"ic": 0.01558,
"ic_disp": "0.0156",
"icir": 0.045978,
"name": "T-6d70c5708d22",
"rank": 5,
"rank_ic": 0.013609,
"sharpe": -0.303579,
"symbol": "",
"trades": 1661.964286,
"turnover": 0.324602,
"verdict": "fail",
"verdict_label": "未过"
}
],
"total": null,
"total_disp": null
},
"endpoint": "a/round",
"job_id": null,
"job_started_at": null,
"method": "GET",
"ok": true,
"source": "real",
"ts": "2026-12-04 15:47:16"
},
"/api/a/tasks": {
"data": {
"_adapter": "ledger.duckdb:trials",
"as_of": "2026-12-04 15:47:16",
"budget": {
"left": null,
"total": null,
"used": 104
},
"budget_disp": null,
"note": "任务 = 账本里的 run；used_backtests 不含 dryrun；预算总额无真实字段，显示「暂无」",
"tasks": [
{
"actions": [
{
"action": "a/run",
"blocked_reason": null,
"lock_path": "state\\jobs\\.lock.a-run",
"state": "free"
},
{
"action": "a/stop",
"blocked_reason": null,
"lock_path": "state\\jobs\\.lock.a-stop",
"state": "free"
}
],
"bar": null,
"blocked_reason": null,
"budget_disp": null,
"clickable": true,
"created_at": "2026-11-25 04:59:04",
"id": "R10G8-20261125T045904",
"locked_at": null,
"name": "R10G8-20261125T045904",
"note": "账本 trials 2 条；无 rounds 结论产物（n_passed_all 未知，按 draft 呈现）",
"progress": {
"budget": null,
"round": 1,
"total": null,
"used_backtests": 2
},
"role": null,
"round_disp": "1",
"status": "draft",
"status_badge": "draft",
"status_label": "草稿",
"strategy_type": null,
"strategy_type_label": null,
"total_disp": null,
"used_backtests_disp": "2"
},
{
"actions": [
{
"action": "a/run",
"blocked_reason": null,
"lock_path": "state\\jobs\\.lock.a-run",
"state": "free"
},
{
"action": "a/stop",
"blocked_reason": null,
"lock_path": "state\\jobs\\.lock.a-stop",
"state": "free"
}
],
"bar": null,
"blocked_reason": null,
"budget_disp": null,
"clickable": true,
"created_at": "2026-11-16 18:05:51",
"id": "RUN-001",
"locked_at": "2026-11-18 00:25:34",
"name": "RUN-001",
"note": "账本 trials 98 条；0 条通过全部闸门；A6 锁参核验 未通过",
"progress": {
"budget": null,
"round": 6,
"total": null,
"used_backtests": 98
},
"role": null,
"round_disp": "6",
"status": "draft",
"status_badge": "draft",
"status_label": "草稿",
"strategy_type": null,
"strategy_type_label": null,
"total_disp": null,
"used_backtests_disp": "98"
},
{
"actions": [
{
"action": "a/run",
"blocked_reason": null,
"lock_path": "state\\jobs\\.lock.a-run",
"state": "free"
},
{
"action": "a/stop",
"blocked_reason": null,
"lock_path": "state\\jobs\\.lock.a-stop",
"state": "free"
}
],
"bar": null,
"blocked_reason": null,
"budget_disp": null,
"clickable": true,
"created_at": "2026-11-19 16:35:50",
"id": "RUN-002",
"locked_at": "2026-11-19 16:35:36",
"name": "RUN-002 · 正式统计",
"note": "账本 trials 4 条；其中 dryrun 2 条（不入正式统计）；无 rounds 结论产物（n_passed_all 未知，按 draft 呈现）；A6 锁参核验 通过",
"progress": {
"budget": null,
"round": 6,
"total": null,
"used_backtests": 2
},
"role": "formal",
"round_disp": "6",
"status": "draft",
"status_badge": "draft",
"status_label": "草稿",
"strategy_type": null,
"strategy_type_label": null,
"total_disp": null,
"used_backtests_disp": "2"
},
{
"actions": [
{
"action": "a/run",
"blocked_reason": null,
"lock_path": "state\\jobs\\.lock.a-run",
"state": "free"
},
{
"action": "a/stop",
"blocked_reason": null,
"lock_path": "state\\jobs\\.lock.a-stop",
"state": "free"
}
],
"bar": null,
"blocked_reason": null,
"budget_disp": null,
"clickable": true,
"created_at": "2026-11-19 16:43:20",
"id": "RUN-003",
"locked_at": "2026-11-19 16:42:45",
"name": "RUN-003 · 复现校验",
"note": "账本 trials 2 条；无 rounds 结论产物（n_passed_all 未知，按 draft 呈现）；A6 锁参核验 通过",
"progress": {
"budget": null,
"round": 6,
"total": null,
"used_backtests": 2
},
"role": "repro-verification",
"round_disp": "6",
"status": "draft",
"status_badge": "draft",
"status_label": "草稿",
"strategy_type": null,
"strategy_type_label": null,
"total_disp": null,
"used_backtests_disp": "2"
},
{
"actions": [
{
"action": "a/run",
"blocked_reason": null,
"lock_path": "state\\jobs\\.lock.a-run",
"state": "free"
},
{
"action": "a/stop",
"blocked_reason": null,
"lock_path": "state\\jobs\\.lock.a-stop",
"state": "free"
}
],
"bar": null,
"blocked_reason": null,
"budget_disp": null,
"clickable": true,
"created_at": null,
"id": "G8PROBE-20261125T005854",
"locked_at": null,
"name": "G8PROBE-20261125T005854",
"note": "账本 trials 0 条；无 rounds 结论产物（n_passed_all 未知，按 draft 呈现）",
"progress": {
"budget": null,
"round": null,
"total": null,
"used_backtests": 0
},
"role": null,
"round_disp": null,
"status": "draft",
"status_badge": "draft",
"status_label": "草稿",
"strategy_type": null,
"strategy_type_label": null,
"total_disp": null,
"used_backtests_disp": "0"
}
]
},
"endpoint": "a/tasks",
"job_id": null,
"job_started_at": null,
"method": "GET",
"ok": true,
"source": "real",
"ts": "2026-12-04 15:47:16"
},
"/api/actions/preflight": {
"data": {
"blocked": 0,
"clickable": 13,
"count": 13,
"note": "全部可点",
"ok": true,
"rows": [
{
"action": "a/task",
"blocked_reason": null,
"label": "生成九步执行计划（dry-run）",
"lock_path": "state\\jobs\\.lock.a-task",
"state": "free"
},
{
"action": "a/run",
"blocked_reason": null,
"label": "跑 A 线九步（真实执行）",
"lock_path": "state\\jobs\\.lock.a-run",
"state": "free"
},
{
"action": "a/stop",
"blocked_reason": null,
"label": "停止正在跑的 a/run",
"lock_path": "state\\jobs\\.lock.a-stop",
"state": "free"
},
{
"action": "a/finalize",
"blocked_reason": null,
"label": "A 侧定稿 = 出 official 包（c.build）",
"lock_path": "state\\jobs\\.lock.a-finalize",
"state": "free"
},
{
"action": "b/parse",
"blocked_reason": null,
"label": "源码入库（b.batch ingest）",
"lock_path": "state\\jobs\\.lock.b-parse",
"state": "free"
},
{
"action": "b/translate",
"blocked_reason": null,
"label": "公式翻译跑批（b.batch run）",
"lock_path": "state\\jobs\\.lock.b-translate",
"state": "free"
},
{
"action": "b/verify",
"blocked_reason": null,
"label": "对拍状态（b.batch status）",
"lock_path": "state\\jobs\\.lock.b-verify",
"state": "free"
},
{
"action": "b/package",
"blocked_reason": "前置不满足（ALL_OFFICIAL）：b/packages 下 1 个包全部已是 official，没有可升级对象：['P20261201-B-000",
"label": "升级正式包（b.batch promote-official）",
"lock_path": "state\\jobs\\.lock.b-package",
"precond": true,
"state": "free"
},
{
"action": "c/mode",
"blocked_reason": null,
"label": "切换 C 屏问答模式（写 c/work/ui_mode.json）",
"lock_path": "state\\jobs\\.lock.c-mode",
"state": "free"
},
{
"action": "c/answer",
"blocked_reason": null,
"label": "保存问答答案（写 c/work/ui_answers.json）",
"lock_path": "state\\jobs\\.lock.c-answer",
"state": "free"
},
{
"action": "c/draft",
"blocked_reason": null,
"label": "出草稿包（c.build --rank draft）",
"lock_path": "state\\jobs\\.lock.c-draft",
"state": "free"
},
{
"action": "c/finalize",
"blocked_reason": null,
"label": "出正式包（c.build --package --rank official）",
"lock_path": "state\\jobs\\.lock.c-finalize",
"state": "free"
},
{
"action": "d/liquidate",
"blocked_reason": null,
"label": "生成清仓指令清单（不代替下单）",
"lock_path": "state\\jobs\\.lock.d-liquidate",
"state": "free"
}
],
"src": "ui/api/jobs.preflight（读 state/jobs/.lock.* 与 pid 存活；前置判据复用 scripts/check_actions.probe）"
},
"endpoint": "actions/preflight",
"job_id": null,
"job_started_at": null,
"method": "GET",
"ok": true,
"source": "real",
"ts": "2026-12-04 15:47:18"
},
"/api/admin/inspect": {
"data": {
"accept": {
"available": true,
"by_status": {
"PASS": 42
},
"fails": [],
"generated_at": "2026-12-04T15:19:52",
"note": "accept/_last_check.json（标准名）",
"path": "accept/_last_check.json",
"summary": {
"A": {
"BLOCKED": 0,
"FAIL": 0,
"PASS": 11,
"WARN": 0
},
"B": {
"BLOCKED": 0,
"FAIL": 0,
"PASS": 9,
"WARN": 0
},
"C": {
"BLOCKED": 0,
"FAIL": 0,
"PASS": 5,
"WARN": 0
},
"D": {
"BLOCKED": 0,
"FAIL": 0,
"PASS": 6,
"WARN": 0
},
"E": {
"BLOCKED": 0,
"FAIL": 0,
"PASS": 6,
"WARN": 0
},
"F": {
"BLOCKED": 0,
"FAIL": 0,
"PASS": 5,
"WARN": 0
}
},
"total": 42
},
"as_of": "2026-12-04T15:47:17+08:00",
"daily_gaps": {
"accepted_days": 6,
"accepted_list": [
"2026-11-20",
"2026-11-26",
"2026-11-27",
"2026-11-28",
"2026-12-03",
"2026-12-04"
],
"checked_days": 10,
"current_streak_ok": 0,
"gap_day_list": [
"2026-11-20",
"2026-11-26",
"2026-11-27",
"2026-11-28",
"2026-12-03",
"2026-12-04"
],
"historical_gap_days": 6,
"note": "历史缺口 6 天（其中已登记接受 6 天）/ 当前连续 0 天九步全 ok；检查 10 个交易日 state。未登记缺口的 0 天（无）。注意：「已登记接受」表示原因可追溯，**不等于缺口不存在**——别把这一行读成「历史是干净的」。",
"src": "state/pipeline/_integrity.json",
"unregistered_gap_days": []
},
"endpoint_summary": {
"partial": 0,
"real": 75,
"stub": 0,
"total": 75
},
"endpoints": [
{
"handler": "post_a_finalize",
"key": "a/finalize",
"method": "POST",
"path": "/api/a/finalize",
"state": "real",
"state_note": "ADAPTERS 已注册"
},
{
"handler": "get_a_form",
"key": "a/form",
"method": "GET",
"path": "/api/a/form",
"state": "real",
"state_note": "ADAPTERS 已注册"
},
{
"handler": "get_a_round",
"key": "a/round",
"method": "GET",
"path": "/api/a/round",
"state": "real",
"state_note": "ADAPTERS 已注册"
},
{
"handler": "post_a_run",
"key": "a/run",
"method": "POST",
"path": "/api/a/run",
"state": "real",
"state_note": "ADAPTERS 已注册"
},
{
"handler": "post_a_stop",
"key": "a/stop",
"method": "POST",
"path": "/api/a/stop",
"state": "real",
"state_note": "ADAPTERS 已注册"
},
{
"handler": "post_a_task",
"key": "a/task",
"method": "POST",
"path": "/api/a/task",
"state": "real",
"state_note": "ADAPTERS 已注册"
},
{
"handler": "get_a_tasks",
"key": "a/tasks",
"method": "GET",
"path": "/api/a/tasks",
"state": "real",
"state_note": "ADAPTERS 已注册"
},
{
"handler": "preflight_all",
"key": "actions/preflight",
"method": "GET",
"path": "/api/actions/preflight",
"state": "real",
"state_note": "ADAPTERS 已注册"
},
{
"handler": "adapt_inspect",
"key": "admin/inspect",
"method": "GET",
"path": "/api/admin/inspect",
"state": "real",
"state_note": "ADAPTERS 已注册"
},
{
"handler": "adapt_params",
"key": "admin/params",
"method": "GET",
"path": "/api/admin/params",
"state": "real",
"state_note": "ADAPTERS 已注册"
},
{
"handler": "apply_preset",
"key": "admin/params/apply",
"method": "POST",
"path": "/api/admin/params/apply",
"state": "real",
"state_note": "ADAPTERS 已注册"
},
{
"handler": "adapt_pipeline",
"key": "admin/pipeline",
"method": "GET",
"path": "/api/admin/pipeline",
"state": "real",
"state_note": "ADAPTERS 已注册"
},
{
"handler": "<lambda>",
"key": "ask",
"method": "GET",
"path": "/api/ask",
"state": "real",
"state_note": "ADAPTERS 已注册"
},
{
"handler": "handle_create",
"key": "ask_create",
"method": "POST",
"path": "/api/ask",
"state": "real",
"state_note": "ADAPTERS 已注册"
},
{
"handler": "post_b_grid",
"key": "b/grid",
"method": "POST",
"path": "/api/b/grid",
"state": "real",
"state_note": "ADAPTERS 已注册"
},
{
"handler": "post_b_package",
"key": "b/package",
"method": "POST",
"path": "/api/b/package",
"state": "real",
"state_note": "ADAPTERS 已注册"
},
{
"handler": "post_b_parse",
"key": "b/parse",
"method": "POST",
"path": "/api/b/parse",
"state": "real",
"state_note": "ADAPTERS 已注册"
},
{
"handler": "get_b_report",
"key": "b/report",
"method": "GET",
"path": "/api/b/report",
"state": "real",
"state_note": "ADAPTERS 已注册"
},
{
"handler": "post_b_translate",
"key": "b/translate",
"method": "POST",
"path": "/api/b/translate",
"state": "real",
"state_note": "ADAPTERS 已注册"
},
{
"handler": "post_b_verify",
"key": "b/verify",
"method": "POST",
"path": "/api/b/verify",
"state": "real",
"state_note": "ADAPTERS 已注册"
},
{
"handler": "post_c_answer",
"key": "c/answer",
"method": "POST",
"path": "/api/c/answer",
"state": "real",
"state_note": "ADAPTERS 已注册"
},
{
"handler": "post_c_draft",
"key": "c/draft",
"method": "POST",
"path": "/api/c/draft",
"state": "real",
"state_note": "ADAPTERS 已注册"
},
{
"handler": "post_c_finalize",
"key": "c/finalize",
"method": "POST",
"path": "/api/c/finalize",
"state": "real",
"state_note": "ADAPTERS 已注册"
},
{
"handler": "post_freeform",
"key": "c/freeform",
"method": "POST",
"path": "/api/c/freeform",
"state": "real",
"state_note": "ADAPTERS 已注册"
},
{
"handler": "post_confirm",
"key": "c/freeform/confirm",
"method": "POST",
"path": "/api/c/freeform/confirm",
"state": "real",
"state_note": "ADAPTERS 已注册"
},
{
"handler": "post_materialize",
"key": "c/freeform/materialize",
"method": "POST",
"path": "/api/c/freeform/materialize",
"state": "real",
"state_note": "ADAPTERS 已注册"
},
{
"handler": "get_methods",
"key": "c/methods",
"method": "GET",
"path": "/api/c/methods",
"state": "real",
"state_note": "ADAPTERS 已注册"
},
{
"handler": "post_c_mode",
"key": "c/mode",
"method": "POST",
"path": "/api/c/mode",
"state": "real",
"state_note": "ADAPTERS 已注册"
},
{
"handler": "get_c_preview",
"key": "c/preview",
"method": "GET",
"path": "/api/c/preview",
"state": "real",
"state_note": "ADAPTERS 已注册"
},
{
"handler": "get_c_template",
"key": "c/template",
"method": "GET",
"path": "/api/c/template",
"state": "real",
"state_note": "ADAPTERS 已注册"
},
{
"handler": "get_c_types",
"key": "c/types",
"method": "GET",
"path": "/api/c/types",
"state": "real",
"state_note": "ADAPTERS 已注册"
},
{
"handler": "get_d_config",
"key": "d/config",
"method": "GET",
"path": "/api/d/config",
"state": "real",
"state_note": "ADAPTERS 已注册"
},
{
"handler": "post_d_config",
"key": "d/config_save",
"method": "POST",
"path": "/api/d/config",
"state": "real",
"state_note": "ADAPTERS 已注册"
},
{
"handler": "get_d_conflicts",
"key": "d/conflicts",
"method": "GET",
"path": "/api/d/conflicts",
"state": "real",
"state_note": "ADAPTERS 已注册"
},
{
"handler": "post_d_liquidate",
"key": "d/liquidate",
"method": "POST",
"path": "/api/d/liquidate",
"state": "real",
"state_note": "ADAPTERS 已注册"
},
{
"handler": "get_d_orders",
"key": "d/orders",
"method": "GET",
"path": "/api/d/orders",
"state": "real",
"state_note": "ADAPTERS 已注册"
},
{
"handler": "post_d_preview",
"key": "d/preview",
"method": "POST",
"path": "/api/d/preview",
"state": "real",
"state_note": "ADAPTERS 已注册"
},
{
"handler": "post_e_approve",
"key": "e/approve",
"method": "POST",
"path": "/api/e/approve",
"state": "real",
"state_note": "ADAPTERS 已注册"
},
{
"handler": "post_e_import",
"key": "e/import",
"method": "POST",
"path": "/api/e/import",
"state": "real",
"state_note": "ADAPTERS 已注册"
},
{
"handler": "get_e_interventions",
"key": "e/interventions",
"method": "GET",
"path": "/api/e/interventions",
"state": "real",
"state_note": "ADAPTERS 已注册"
},
{
"handler": "post_e_lock",
"key": "e/lock",
"method": "POST",
"path": "/api/e/lock",
"state": "real",
"state_note": "ADAPTERS 已注册"
},
{
"handler": "get_e_report",
"key": "e/report",
"method": "GET",
"path": "/api/e/report",
"state": "real",
"state_note": "ADAPTERS 已注册"
},
{
"handler": "chain",
"key": "exposure/chain",
"method": "GET",
"path": "/api/exposure/chain",
"state": "real",
"state_note": "ADAPTERS 已注册"
},
{
"handler": "get_levels",
"key": "exposure/levels",
"method": "GET",
"path": "/api/exposure/levels",
"state": "real",
"state_note": "ADAPTERS 已注册"
},
{
"handler": "analyze",
"key": "factor/analyze",
"method": "GET",
"path": "/api/factor/analyze",
"state": "real",
"state_note": "ADAPTERS 已注册"
},
{
"handler": "series",
"key": "factor/series",
"method": "GET",
"path": "/api/factor/series",
"state": "real",
"state_note": "ADAPTERS 已注册"
},
{
"handler": "api_job_list",
"key": "job",
"method": "GET",
"path": "/api/job",
"state": "real",
"state_note": "ADAPTERS 已注册"
},
{
"handler": "api_job_submit_missing",
"key": "job",
"method": "POST",
"path": "/api/job",
"state": "real",
"state_note": "ADAPTERS 已注册"
},
{
"handler": "get_quality",
"key": "loop/quality",
"method": "GET",
"path": "/api/loop/quality",
"state": "real",
"state_note": "ADAPTERS 已注册"
},
{
"handler": "get_meta_enums",
"key": "meta/enums",
"method": "GET",
"path": "/api/meta/enums",
"state": "real",
"state_note": "ADAPTERS 已注册"
},
{
"handler": "get_meta_health",
"key": "meta/health",
"method": "GET",
"path": "/api/meta/health",
"state": "real",
"state_note": "ADAPTERS 已注册"
},
{
"handler": "get_meta_enums",
"key": "meta/not_wired",
"method": "GET",
"path": "/api/meta/not_wired",
"state": "real",
"state_note": "ADAPTERS 已注册"
},
{
"handler": "get_pipeline",
"key": "mining/pipeline",
"method": "GET",
"path": "/api/mining/pipeline",
"state": "real",
"state_note": "ADAPTERS 已注册"
},
{
"handler": "get_tools",
"key": "mining/tools",
"method": "GET",
"path": "/api/mining/tools",
"state": "real",
"state_note": "ADAPTERS 已注册"
},
{
"handler": "get_overview",
"key": "overview",
"method": "GET",
"path": "/api/overview",
"state": "real",
"state_note": "ADAPTERS 已注册"
},
{
"handler": "get_overview",
"key": "overview/analysis",
"method": "GET",
"path": "/api/overview/analysis",
"state": "real",
"state_note": "ADAPTERS 已注册"
},
{
"handler": "get_overview",
"key": "overview/analysis/request",
"method": "POST",
"path": "/api/overview/analysis/request",
"state": "real",
"state_note": "ADAPTERS 已注册"
},
{
"handler": "post_apply",
"key": "params/apply",
"method": "POST",
"path": "/api/params/apply",
"state": "real",
"state_note": "ADAPTERS 已注册"
},
{
"handler": "post_approve",
"key": "params/approve",
"method": "POST",
"path": "/api/params/approve",
"state": "real",
"state_note": "ADAPTERS 已注册"
},
{
"handler": "get_audit",
"key": "params/audit",
"method": "GET",
"path": "/api/params/audit",
"state": "real",
"state_note": "ADAPTERS 已注册"
},
{
"handler": "get_cutover",
"key": "params/cutover",
"method": "GET",
"path": "/api/params/cutover",
"state": "real",
"state_note": "ADAPTERS 已注册"
},
{
"handler": "post_cutover",
"key": "params/cutover",
"method": "POST",
"path": "/api/params/cutover",
"state": "real",
"state_note": "ADAPTERS 已注册"
},
{
"handler": "get_explain",
"key": "params/explain",
"method": "GET",
"path": "/api/params/explain",
"state": "real",
"state_note": "ADAPTERS 已注册"
},
{
"handler": "get_graph",
"key": "params/graph",
"method": "GET",
"path": "/api/params/graph",
"state": "real",
"state_note": "ADAPTERS 已注册"
},
{
"handler": "post_report",
"key": "params/report",
"method": "POST",
"path": "/api/params/report",
"state": "real",
"state_note": "ADAPTERS 已注册"
},
{
"handler": "get_six",
"key": "params/six",
"method": "GET",
"path": "/api/params/six",
"state": "real",
"state_note": "ADAPTERS 已注册"
},
{
"handler": "get_tiers",
"key": "params/tiers",
"method": "GET",
"path": "/api/params/tiers",
"state": "real",
"state_note": "ADAPTERS 已注册"
},
{
"handler": "get_meta_enums",
"key": "pref",
"method": "GET",
"path": "/api/pref",
"state": "real",
"state_note": "ADAPTERS 已注册"
},
{
"handler": "get_meta_enums",
"key": "pref",
"method": "POST",
"path": "/api/pref",
"state": "real",
"state_note": "ADAPTERS 已注册"
},
{
"handler": "get_latest",
"key": "probes/latest",
"method": "GET",
"path": "/api/probes/latest",
"state": "real",
"state_note": "ADAPTERS 已注册"
},
{
"handler": "fallback_provenance",
"key": "provenance",
"method": "GET",
"path": "/api/provenance",
"state": "real",
"state_note": "ADAPTERS 已注册"
},
{
"handler": "adapt_runs",
"key": "runs",
"method": "GET",
"path": "/api/runs",
"state": "real",
"state_note": "ADAPTERS 已注册"
},
{
"handler": "get_meta_enums",
"key": "theme/list",
"method": "GET",
"path": "/api/theme/list",
"state": "real",
"state_note": "ADAPTERS 已注册"
},
{
"handler": "get_trace",
"key": "trace",
"method": "GET",
"path": "/api/trace",
"state": "real",
"state_note": "ADAPTERS 已注册"
},
{
"handler": "get_runs",
"key": "trace/runs",
"method": "GET",
"path": "/api/trace/runs",
"state": "real",
"state_note": "ADAPTERS 已注册"
}
],
"gap_summary": {
"P0": 0,
"P1": 7,
"P2": 0
},
"gaps": [
{
"detail": "runs/RUN-001/rounds 距今 425.9 小时（阈值 168）",
"fix": "确认日更/批跑调度是否还在跑（当前无调度器，需手工或补 cron）",
"level": "P1",
"stage": "W2",
"title": "W2 产物过期：轮次结果"
},
{
"detail": "runs/RUN-001/gate_report.json 距今 219.1 小时（阈值 168）",
"fix": "确认日更/批跑调度是否还在跑（当前无调度器，需手工或补 cron）",
"level": "P1",
"stage": "W2",
"title": "W2 产物过期：闸门报告"
},
{
"detail": "runs/RUN-001/pool_snapshot.parquet 距今 429.7 小时（阈值 168）",
"fix": "确认日更/批跑调度是否还在跑（当前无调度器，需手工或补 cron）",
"level": "P1",
"stage": "W2",
"title": "W2 产物过期：池快照"
},
{
"detail": "runs/RUN-001/params_lock_audit.json 距今 399.3 小时（阈值 168）",
"fix": "确认日更/批跑调度是否还在跑（当前无调度器，需手工或补 cron）",
"level": "P1",
"stage": "W2",
"title": "W2 产物过期：参数锁审计"
},
{
"detail": "b/_ledger/INBOX.csv 距今 89.2 小时（阈值 24）",
"fix": "确认日更/批跑调度是否还在跑（当前无调度器，需手工或补 cron）",
"level": "P1",
"stage": "W3",
"title": "W3 产物过期：入库台账 INBOX"
},
{
"detail": "c/packages 距今 337.5 小时（阈值 168）",
"fix": "确认日更/批跑调度是否还在跑（当前无调度器，需手工或补 cron）",
"level": "P1",
"stage": "W4",
"title": "W4 产物过期：已出包"
},
{
"detail": "e/out/health_report_live.json 距今 408.8 小时（阈值 48）",
"fix": "确认日更/批跑调度是否还在跑（当前无调度器，需手工或补 cron）",
"level": "P1",
"stage": "W6",
"title": "W6 产物过期：健康度（实盘）"
}
],
"pages": [
{
"file": "pages/overview.html",
"path": "/"
},
{
"file": "pages/mining.html",
"path": "/a"
},
{
"file": "pages/admin.html",
"path": "/admin"
},
{
"file": "pages/convert.html",
"path": "/b"
},
{
"file": "pages/pitch.html",
"path": "/c"
},
{
"file": "pages/risk.html",
"path": "/d"
},
{
"file": "pages/review.html",
"path": "/e"
},
{
"file": "pages/help.html",
"path": "/help"
},
{
"file": "pages/params.html",
"path": "/params"
},
{
"file": "pages/trace.html",
"path": "/trace"
}
],
"stages": [
{
"checks": [
{
"age_hours": 438.1,
"counts": {},
"critical": true,
"exists": true,
"files": null,
"fresh_hours": 720,
"kind": "dir",
"label": "W0 卡目录",
"mtime": "2026-11-16T09:40:35+08:00",
"note": "",
"path": "../交付包/W0-主控",
"rows": 3,
"rows_unit": "项",
"size_kb": 42.3,
"state": "fresh"
},
{
"age_hours": 226.8,
"counts": {},
"critical": true,
"exists": true,
"files": null,
"fresh_hours": 720,
"kind": "file",
"label": "公共宪法 P0",
"mtime": "2026-11-25T05:00:38+08:00",
"note": "",
"path": "../交付包/00-先看这个.md",
"rows": null,
"rows_unit": "",
"size_kb": 7.3,
"state": "fresh"
}
],
"endpoints": [],
"id": "W0",
"intro": "任务卡、公共宪法、多代理调度规则的源头。控制台只核对卡是否在位。",
"missing_critical": [],
"n_missing": 0,
"n_ok": 2,
"n_stale": 0,
"name": "主控",
"page": null,
"page_label": "无屏（卡片与宪法）",
"verdict": "ok"
},
{
"checks": [
{
"age_hours": 432.7,
"counts": {},
"critical": true,
"exists": true,
"files": null,
"fresh_hours": 720,
"kind": "parquet",
"label": "ETF 日线（正式集）",
"mtime": "2026-11-16T15:03:47+08:00",
"note": "",
"path": "data/etf_daily.parquet",
"rows": 712503,
"rows_unit": "行",
"size_kb": 18613.8,
"state": "fresh"
},
{
"age_hours": 429.7,
"counts": {},
"critical": false,
"exists": true,
"files": null,
"fresh_hours": 720,
"kind": "parquet",
"label": "ETF 日线（全档）",
"mtime": "2026-11-16T18:05:09+08:00",
"note": "",
"path": "data/etf_daily_full_archive.parquet",
"rows": 1531798,
"rows_unit": "行",
"size_kb": 43132.5,
"state": "fresh"
},
{
"age_hours": 219.1,
"counts": {},
"critical": true,
"exists": true,
"files": null,
"fresh_hours": 720,
"kind": "parquet",
"label": "ETF 名单",
"mtime": "2026-11-25T12:38:33+08:00",
"note": "",
"path": "data/etf_list.parquet",
"rows": 1433,
"rows_unit": "行",
"size_kb": 42.6,
"state": "fresh"
},
{
"age_hours": 432.7,
"counts": {},
"critical": false,
"exists": true,
"files": null,
"fresh_hours": 720,
"kind": "file",
"label": "数据清单",
"mtime": "2026-11-16T15:04:03+08:00",
"note": "",
"path": "data/_manifest.json",
"rows": null,
"rows_unit": "",
"size_kb": 3.4,
"state": "fresh"
},
{
"age_hours": 6.5,
"counts": {},
"critical": false,
"exists": true,
"files": null,
"fresh_hours": 720,
"kind": "dir",
"label": "补行目录",
"mtime": "2026-12-04T09:16:01+08:00",
"note": "",
"path": "d/data/daily_ext",
"rows": 28,
"rows_unit": "项",
"size_kb": 10261.5,
"state": "fresh"
}
],
"endpoints": [
"overview",
"provenance",
"meta/health"
],
"id": "W1",
"intro": "ETF 日线与名单。所有下游分数的原料，冻结 sha256，补行只写 daily_ext。",
"missing_critical": [],
"n_missing": 0,
"n_ok": 5,
"n_stale": 0,
"name": "数据",
"page": "/",
"page_label": "总览",
"verdict": "ok"
},
{
"checks": [
{
"age_hours": 425.9,
"counts": {},
"critical": true,
"exists": true,
"files": 6,
"fresh_hours": 168,
"kind": "glob",
"label": "轮次结果",
"mtime": "2026-11-16T21:54:14+08:00",
"note": "最新 round_06.json",
"path": "runs/RUN-001/rounds",
"rows": 6,
"rows_unit": "个文件",
"size_kb": 59.4,
"state": "stale"
},
{
"age_hours": 219.1,
"counts": {},
"critical": true,
"exists": true,
"files": null,
"fresh_hours": 168,
"kind": "file",
"label": "闸门报告",
"mtime": "2026-11-25T12:42:11+08:00",
"note": "",
"path": "runs/RUN-001/gate_report.json",
"rows": null,
"rows_unit": "",
"size_kb": 253.6,
"state": "stale"
},
{
"age_hours": 429.7,
"counts": {},
"critical": false,
"exists": true,
"files": null,
"fresh_hours": 168,
"kind": "parquet",
"label": "池快照",
"mtime": "2026-11-16T18:02:23+08:00",
"note": "",
"path": "runs/RUN-001/pool_snapshot.parquet",
"rows": 361298,
"rows_unit": "行",
"size_kb": 2537.9,
"state": "stale"
},
{
"age_hours": 399.3,
"counts": {},
"critical": false,
"exists": true,
"files": null,
"fresh_hours": 168,
"kind": "file",
"label": "参数锁审计",
"mtime": "2026-11-18T00:26:43+08:00",
"note": "",
"path": "runs/RUN-001/params_lock_audit.json",
"rows": null,
"rows_unit": "",
"size_kb": 1.3,
"state": "stale"
}
],
"endpoints": [
"a/tasks",
"a/form",
"a/round",
"a/task",
"a/run",
"a/stop",
"a/finalize"
],
"id": "W2",
"intro": "轮次跑批 → 五闸门 → 双段验收。gate_report 与账本 N 必须同源，这是 A2 的老账。",
"missing_critical": [],
"n_missing": 0,
"n_ok": 0,
"n_stale": 4,
"name": "挖掘（A）",
"page": "/a",
"page_label": "因子挖掘",
"verdict": "stale"
},
{
"checks": [
{
"age_hours": 89.2,
"counts": {},
"critical": true,
"exists": true,
"files": null,
"fresh_hours": 24,
"kind": "csv",
"label": "入库台账 INBOX",
"mtime": "2026-11-30T22:35:20+08:00",
"note": "",
"path": "b/_ledger/INBOX.csv",
"rows": 4,
"rows_unit": "行",
"size_kb": 0.6,
"state": "stale"
},
{
"age_hours": 79.7,
"counts": {},
"critical": true,
"exists": true,
"files": 1,
"fresh_hours": 168,
"kind": "glob",
"label": "已出包（check_pkg 通过）",
"mtime": "2026-12-01T08:07:55+08:00",
"note": "最新 package.json",
"path": "b/packages",
"rows": 1,
"rows_unit": "个文件",
"size_kb": 7.1,
"state": "fresh"
}
],
"endpoints": [
"b/parse",
"b/translate",
"b/verify",
"b/report",
"b/grid",
"b/package"
],
"id": "W3",
"intro": "公式 → 代码 → k-h run 自检 → 出包。INBOX 是幂等账本，包目录是最终交付物。",
"missing_critical": [],
"n_missing": 0,
"n_ok": 1,
"n_stale": 1,
"name": "转换（B）",
"page": "/b",
"page_label": "通达信转换",
"verdict": "stale"
},
{
"checks": [
{
"age_hours": 24.2,
"counts": {},
"critical": true,
"exists": true,
"files": 31,
"fresh_hours": 168,
"kind": "glob",
"label": "策略工作区",
"mtime": "2026-12-03T15:32:44+08:00",
"note": "最新 config.json",
"path": "c/work",
"rows": 31,
"rows_unit": "个文件",
"size_kb": 0.9,
"state": "fresh"
},
{
"age_hours": 337.5,
"counts": {},
"critical": false,
"exists": true,
"files": 1,
"fresh_hours": 168,
"kind": "glob",
"label": "已出包",
"mtime": "2026-11-20T14:17:44+08:00",
"note": "最新 REVIEW-ROUND2-2026-11-20.md",
"path": "c/packages",
"rows": 1,
"rows_unit": "个文件",
"size_kb": 12.5,
"state": "stale"
}
],
"endpoints": [
"c/types",
"c/template",
"c/answer",
"c/preview",
"c/finalize",
"c/mode",
"c/draft"
],
"id": "W4",
"intro": "问句式口述 → config.json。cfg_id 是 config 内容 sha 前 12 位。",
"missing_critical": [],
"n_missing": 0,
"n_ok": 1,
"n_stale": 1,
"name": "盘感（C）",
"page": "/c",
"page_label": "盘感转策略",
"verdict": "stale"
},
{
"checks": [
{
"age_hours": 0.0,
"counts": {},
"critical": true,
"exists": true,
"files": null,
"fresh_hours": 720,
"kind": "file",
"label": "参数真源 config.yaml",
"mtime": "2026-12-04T15:44:18+08:00",
"note": "",
"path": "d/config.yaml",
"rows": null,
"rows_unit": "",
"size_kb": 17.4,
"state": "fresh"
},
{
"age_hours": 6.5,
"counts": {},
"critical": true,
"exists": true,
"files": 10,
"fresh_hours": 24,
"kind": "newest_parquet",
"label": "分值表 scores_*",
"mtime": "2026-12-04T09:16:02+08:00",
"note": "最新 scores_20261203.parquet（共 10 个）",
"path": "d/out",
"rows": 434,
"rows_unit": "行",
"size_kb": 47.4,
"state": "fresh"
},
{
"age_hours": 6.5,
"counts": {
"emitted": 2
},
"critical": true,
"exists": true,
"files": 12,
"fresh_hours": 24,
"kind": "newest_csv",
"label": "指令表 orders_*",
"mtime": "2026-12-04T09:16:02+08:00",
"note": "最新 orders_20261203.csv（共 12 个）",
"path": "d/out",
"rows": 434,
"rows_unit": "行",
"size_kb": 94.6,
"state": "fresh"
},
{
"age_hours": 6.5,
"counts": {},
"critical": false,
"exists": true,
"files": 10,
"fresh_hours": 24,
"kind": "glob",
"label": "告警 alerts_*",
"mtime": "2026-12-04T09:16:02+08:00",
"note": "最新 alerts_20261203.json",
"path": "d/out",
"rows": 10,
"rows_unit": "个文件",
"size_kb": 7.0,
"state": "fresh"
},
{
"age_hours": 6.5,
"counts": {},
"critical": false,
"exists": true,
"files": null,
"fresh_hours": 48,
"kind": "parquet",
"label": "因子日频 f_daily",
"mtime": "2026-12-04T09:15:35+08:00",
"note": "",
"path": "d/out/f_daily.parquet",
"rows": 313,
"rows_unit": "行",
"size_kb": 13.6,
"state": "fresh"
},
{
"age_hours": 6.2,
"counts": {},
"critical": false,
"exists": true,
"files": 7,
"fresh_hours": 24,
"kind": "newest_parquet",
"label": "事件层 events_*",
"mtime": "2026-12-04T09:35:44+08:00",
"note": "最新 events_20261204.parquet（共 7 个）",
"path": "d/out",
"rows": 20,
"rows_unit": "行",
"size_kb": 16.2,
"state": "fresh"
},
{
"age_hours": 6.7,
"counts": {},
"critical": false,
"exists": true,
"files": null,
"fresh_hours": 48,
"kind": "parquet",
"label": "宽度 breadth_daily",
"mtime": "2026-12-04T09:06:50+08:00",
"note": "",
"path": "d/out/breadth_daily.parquet",
"rows": 331,
"rows_unit": "行",
"size_kb": 12.8,
"state": "fresh"
},
{
"age_hours": 6.2,
"counts": {},
"critical": false,
"exists": true,
"files": 7,
"fresh_hours": 24,
"kind": "newest_parquet",
"label": "资金流 flow_*",
"mtime": "2026-12-04T09:35:44+08:00",
"note": "最新 flow_20261204.parquet（共 7 个）",
"path": "d/out",
"rows": 305,
"rows_unit": "行",
"size_kb": 17.2,
"state": "fresh"
}
],
"endpoints": [
"d/config",
"d/preview",
"d/orders",
"d/conflicts",
"d/liquidate"
],
"id": "W5",
"intro": "九步传导链。今天真正落地的产物是分值与指令表，因子/事件/宽度是它们的输入。",
"missing_critical": [],
"n_missing": 0,
"n_ok": 8,
"n_stale": 0,
"name": "风控（D）",
"page": "/d",
"page_label": "风控网关",
"verdict": "ok"
},
{
"checks": [
{
"age_hours": 0.1,
"counts": {},
"critical": true,
"exists": true,
"files": null,
"fresh_hours": 48,
"kind": "file",
"label": "健康度（模拟）",
"mtime": "2026-12-04T15:41:35+08:00",
"note": "",
"path": "e/out/health_report.json",
"rows": null,
"rows_unit": "",
"size_kb": 2.3,
"state": "fresh"
},
{
"age_hours": 408.8,
"counts": {},
"critical": false,
"exists": true,
"files": null,
"fresh_hours": 48,
"kind": "file",
"label": "健康度（实盘）",
"mtime": "2026-11-17T14:58:07+08:00",
"note": "",
"path": "e/out/health_report_live.json",
"rows": null,
"rows_unit": "",
"size_kb": 0.8,
"state": "stale"
},
{
"age_hours": 0.1,
"counts": {},
"critical": false,
"exists": true,
"files": null,
"fresh_hours": 168,
"kind": "file",
"label": "干预账本",
"mtime": "2026-12-04T15:41:35+08:00",
"note": "",
"path": "e/out/interventions.json",
"rows": null,
"rows_unit": "",
"size_kb": 2.2,
"state": "fresh"
},
{
"age_hours": 0.0,
"counts": {},
"critical": false,
"exists": true,
"files": null,
"fresh_hours": 720,
"kind": "file",
"label": "复盘库 e.db",
"mtime": "2026-12-04T15:47:17+08:00",
"note": "",
"path": "e/e.db",
"rows": null,
"rows_unit": "",
"size_kb": 1520.0,
"state": "fresh"
}
],
"endpoints": [
"e/report",
"e/interventions",
"e/import",
"e/approve",
"e/lock"
],
"id": "W6",
"intro": "三通道入账、策略健康度、干预审批。健康度是 D 第 6b 步的输入。",
"missing_critical": [],
"n_missing": 0,
"n_ok": 3,
"n_stale": 1,
"name": "复盘（E）",
"page": "/e",
"page_label": "绩效复盘",
"verdict": "stale"
},
{
"checks": [
{
"age_hours": 5.4,
"counts": {},
"critical": false,
"exists": true,
"files": null,
"fresh_hours": 720,
"kind": "file",
"label": "设计令牌",
"mtime": "2026-12-04T10:24:23+08:00",
"note": "",
"path": "ui/static/tokens.css",
"rows": null,
"rows_unit": "",
"size_kb": 13.4,
"state": "fresh"
},
{
"age_hours": 29.0,
"counts": {},
"critical": false,
"exists": true,
"files": null,
"fresh_hours": 720,
"kind": "file",
"label": "导航脚本",
"mtime": "2026-12-03T10:44:46+08:00",
"note": "",
"path": "ui/static/nav_common.js",
"rows": null,
"rows_unit": "",
"size_kb": 38.3,
"state": "fresh"
},
{
"age_hours": 5.4,
"counts": {},
"critical": true,
"exists": true,
"files": 11,
"fresh_hours": 720,
"kind": "glob",
"label": "页面文件",
"mtime": "2026-12-04T10:25:25+08:00",
"note": "最新 overview.html",
"path": "ui/static/pages",
"rows": 11,
"rows_unit": "个文件",
"size_kb": 58.8,
"state": "fresh"
},
{
"age_hours": 0.1,
"counts": {},
"critical": true,
"exists": true,
"files": null,
"fresh_hours": 720,
"kind": "file",
"label": "本地服务",
"mtime": "2026-12-04T15:42:12+08:00",
"note": "",
"path": "ui/server.py",
"rows": null,
"rows_unit": "",
"size_kb": 67.0,
"state": "fresh"
}
],
"endpoints": [
"meta/enums",
"meta/health"
],
"id": "W7",
"intro": "令牌层 + 公共样式 + 导航脚本 + 页面文件。控制台也挂在这一层。",
"missing_critical": [],
"n_missing": 0,
"n_ok": 4,
"n_stale": 0,
"name": "界面",
"page": null,
"page_label": "九屏 + 导航",
"verdict": "ok"
},
{
"checks": [
{
"age_hours": 53.4,
"counts": {},
"critical": true,
"exists": true,
"files": null,
"fresh_hours": 720,
"kind": "file",
"label": "验收器",
"mtime": "2026-12-02T10:21:11+08:00",
"note": "",
"path": "accept/check.py",
"rows": null,
"rows_unit": "",
"size_kb": 108.7,
"state": "fresh"
},
{
"age_hours": 0.5,
"counts": {},
"critical": true,
"exists": true,
"files": null,
"fresh_hours": 168,
"kind": "file",
"label": "最近一次结果",
"mtime": "2026-12-04T15:19:52+08:00",
"note": "",
"path": "accept/_last_check.json",
"rows": null,
"rows_unit": "",
"size_kb": 13.8,
"state": "fresh"
},
{
"age_hours": 40.7,
"counts": {},
"critical": false,
"exists": true,
"files": null,
"fresh_hours": 720,
"kind": "file",
"label": "黄金样例",
"mtime": "2026-12-02T23:05:20+08:00",
"note": "",
"path": "accept/golden_case.json",
"rows": null,
"rows_unit": "",
"size_kb": 9.2,
"state": "fresh"
},
{
"age_hours": 69.8,
"counts": {},
"critical": false,
"exists": true,
"files": null,
"fresh_hours": 720,
"kind": "file",
"label": "基线哈希",
"mtime": "2026-12-01T18:00:18+08:00",
"note": "",
"path": "accept/_check_baseline.sha256",
"rows": null,
"rows_unit": "",
"size_kb": 0.1,
"state": "fresh"
}
],
"endpoints": [],
"id": "W8",
"intro": "accept/ 双段验收 + golden case。_last_check.json 是最近一次全量结果。",
"missing_critical": [],
"n_missing": 0,
"n_ok": 4,
"n_stale": 0,
"name": "验收",
"page": "/admin",
"page_label": "控制台（本屏）",
"verdict": "ok"
}
],
"summary": {
"gap": 0,
"ok": 5,
"stages": 9,
"stale": 4
},
"threshold_note": "阈值按产物节奏设定：日更 24h / 周迭代 168h / 冻结源 720h"
},
"endpoint": "admin/inspect",
"job_id": null,
"job_started_at": null,
"method": "GET",
"ok": true,
"source": "real",
"ts": "2026-12-04 15:47:17"
},
"/api/admin/params": {
"data": {
"as_of": "2026-12-04T15:47:17+08:00",
"daily_gaps": {
"accepted_days": 6,
"accepted_list": [
"2026-11-20",
"2026-11-26",
"2026-11-27",
"2026-11-28",
"2026-12-03",
"2026-12-04"
],
"checked_days": 10,
"current_streak_ok": 0,
"gap_day_list": [
"2026-11-20",
"2026-11-26",
"2026-11-27",
"2026-11-28",
"2026-12-03",
"2026-12-04"
],
"historical_gap_days": 6,
"note": "历史缺口 6 天（其中已登记接受 6 天）/ 当前连续 0 天九步全 ok；检查 10 个交易日 state。未登记缺口的 0 天（无）。注意：「已登记接受」表示原因可追溯，**不等于缺口不存在**——别把这一行读成「历史是干净的」。",
"src": "state/pipeline/_integrity.json",
"unregistered_gap_days": []
},
"decision_basis_stat": {
"recorded": 57,
"total": 57,
"unrecorded": 0
},
"endpoint_summary": {
"partial": 0,
"real": 75,
"stub": 0,
"total": 75
},
"endpoints": [
{
"handler": "post_a_finalize",
"key": "a/finalize",
"method": "POST",
"path": "/api/a/finalize",
"state": "real",
"state_note": "ADAPTERS 已注册"
},
{
"handler": "get_a_form",
"key": "a/form",
"method": "GET",
"path": "/api/a/form",
"state": "real",
"state_note": "ADAPTERS 已注册"
},
{
"handler": "get_a_round",
"key": "a/round",
"method": "GET",
"path": "/api/a/round",
"state": "real",
"state_note": "ADAPTERS 已注册"
},
{
"handler": "post_a_run",
"key": "a/run",
"method": "POST",
"path": "/api/a/run",
"state": "real",
"state_note": "ADAPTERS 已注册"
},
{
"handler": "post_a_stop",
"key": "a/stop",
"method": "POST",
"path": "/api/a/stop",
"state": "real",
"state_note": "ADAPTERS 已注册"
},
{
"handler": "post_a_task",
"key": "a/task",
"method": "POST",
"path": "/api/a/task",
"state": "real",
"state_note": "ADAPTERS 已注册"
},
{
"handler": "get_a_tasks",
"key": "a/tasks",
"method": "GET",
"path": "/api/a/tasks",
"state": "real",
"state_note": "ADAPTERS 已注册"
},
{
"handler": "preflight_all",
"key": "actions/preflight",
"method": "GET",
"path": "/api/actions/preflight",
"state": "real",
"state_note": "ADAPTERS 已注册"
},
{
"handler": "adapt_inspect",
"key": "admin/inspect",
"method": "GET",
"path": "/api/admin/inspect",
"state": "real",
"state_note": "ADAPTERS 已注册"
},
{
"handler": "adapt_params",
"key": "admin/params",
"method": "GET",
"path": "/api/admin/params",
"state": "real",
"state_note": "ADAPTERS 已注册"
},
{
"handler": "apply_preset",
"key": "admin/params/apply",
"method": "POST",
"path": "/api/admin/params/apply",
"state": "real",
"state_note": "ADAPTERS 已注册"
},
{
"handler": "adapt_pipeline",
"key": "admin/pipeline",
"method": "GET",
"path": "/api/admin/pipeline",
"state": "real",
"state_note": "ADAPTERS 已注册"
},
{
"handler": "<lambda>",
"key": "ask",
"method": "GET",
"path": "/api/ask",
"state": "real",
"state_note": "ADAPTERS 已注册"
},
{
"handler": "handle_create",
"key": "ask_create",
"method": "POST",
"path": "/api/ask",
"state": "real",
"state_note": "ADAPTERS 已注册"
},
{
"handler": "post_b_grid",
"key": "b/grid",
"method": "POST",
"path": "/api/b/grid",
"state": "real",
"state_note": "ADAPTERS 已注册"
},
{
"handler": "post_b_package",
"key": "b/package",
"method": "POST",
"path": "/api/b/package",
"state": "real",
"state_note": "ADAPTERS 已注册"
},
{
"handler": "post_b_parse",
"key": "b/parse",
"method": "POST",
"path": "/api/b/parse",
"state": "real",
"state_note": "ADAPTERS 已注册"
},
{
"handler": "get_b_report",
"key": "b/report",
"method": "GET",
"path": "/api/b/report",
"state": "real",
"state_note": "ADAPTERS 已注册"
},
{
"handler": "post_b_translate",
"key": "b/translate",
"method": "POST",
"path": "/api/b/translate",
"state": "real",
"state_note": "ADAPTERS 已注册"
},
{
"handler": "post_b_verify",
"key": "b/verify",
"method": "POST",
"path": "/api/b/verify",
"state": "real",
"state_note": "ADAPTERS 已注册"
},
{
"handler": "post_c_answer",
"key": "c/answer",
"method": "POST",
"path": "/api/c/answer",
"state": "real",
"state_note": "ADAPTERS 已注册"
},
{
"handler": "post_c_draft",
"key": "c/draft",
"method": "POST",
"path": "/api/c/draft",
"state": "real",
"state_note": "ADAPTERS 已注册"
},
{
"handler": "post_c_finalize",
"key": "c/finalize",
"method": "POST",
"path": "/api/c/finalize",
"state": "real",
"state_note": "ADAPTERS 已注册"
},
{
"handler": "post_freeform",
"key": "c/freeform",
"method": "POST",
"path": "/api/c/freeform",
"state": "real",
"state_note": "ADAPTERS 已注册"
},
{
"handler": "post_confirm",
"key": "c/freeform/confirm",
"method": "POST",
"path": "/api/c/freeform/confirm",
"state": "real",
"state_note": "ADAPTERS 已注册"
},
{
"handler": "post_materialize",
"key": "c/freeform/materialize",
"method": "POST",
"path": "/api/c/freeform/materialize",
"state": "real",
"state_note": "ADAPTERS 已注册"
},
{
"handler": "get_methods",
"key": "c/methods",
"method": "GET",
"path": "/api/c/methods",
"state": "real",
"state_note": "ADAPTERS 已注册"
},
{
"handler": "post_c_mode",
"key": "c/mode",
"method": "POST",
"path": "/api/c/mode",
"state": "real",
"state_note": "ADAPTERS 已注册"
},
{
"handler": "get_c_preview",
"key": "c/preview",
"method": "GET",
"path": "/api/c/preview",
"state": "real",
"state_note": "ADAPTERS 已注册"
},
{
"handler": "get_c_template",
"key": "c/template",
"method": "GET",
"path": "/api/c/template",
"state": "real",
"state_note": "ADAPTERS 已注册"
},
{
"handler": "get_c_types",
"key": "c/types",
"method": "GET",
"path": "/api/c/types",
"state": "real",
"state_note": "ADAPTERS 已注册"
},
{
"handler": "get_d_config",
"key": "d/config",
"method": "GET",
"path": "/api/d/config",
"state": "real",
"state_note": "ADAPTERS 已注册"
},
{
"handler": "post_d_config",
"key": "d/config_save",
"method": "POST",
"path": "/api/d/config",
"state": "real",
"state_note": "ADAPTERS 已注册"
},
{
"handler": "get_d_conflicts",
"key": "d/conflicts",
"method": "GET",
"path": "/api/d/conflicts",
"state": "real",
"state_note": "ADAPTERS 已注册"
},
{
"handler": "post_d_liquidate",
"key": "d/liquidate",
"method": "POST",
"path": "/api/d/liquidate",
"state": "real",
"state_note": "ADAPTERS 已注册"
},
{
"handler": "get_d_orders",
"key": "d/orders",
"method": "GET",
"path": "/api/d/orders",
"state": "real",
"state_note": "ADAPTERS 已注册"
},
{
"handler": "post_d_preview",
"key": "d/preview",
"method": "POST",
"path": "/api/d/preview",
"state": "real",
"state_note": "ADAPTERS 已注册"
},
{
"handler": "post_e_approve",
"key": "e/approve",
"method": "POST",
"path": "/api/e/approve",
"state": "real",
"state_note": "ADAPTERS 已注册"
},
{
"handler": "post_e_import",
"key": "e/import",
"method": "POST",
"path": "/api/e/import",
"state": "real",
"state_note": "ADAPTERS 已注册"
},
{
"handler": "get_e_interventions",
"key": "e/interventions",
"method": "GET",
"path": "/api/e/interventions",
"state": "real",
"state_note": "ADAPTERS 已注册"
},
{
"handler": "post_e_lock",
"key": "e/lock",
"method": "POST",
"path": "/api/e/lock",
"state": "real",
"state_note": "ADAPTERS 已注册"
},
{
"handler": "get_e_report",
"key": "e/report",
"method": "GET",
"path": "/api/e/report",
"state": "real",
"state_note": "ADAPTERS 已注册"
},
{
"handler": "chain",
"key": "exposure/chain",
"method": "GET",
"path": "/api/exposure/chain",
"state": "real",
"state_note": "ADAPTERS 已注册"
},
{
"handler": "get_levels",
"key": "exposure/levels",
"method": "GET",
"path": "/api/exposure/levels",
"state": "real",
"state_note": "ADAPTERS 已注册"
},
{
"handler": "analyze",
"key": "factor/analyze",
"method": "GET",
"path": "/api/factor/analyze",
"state": "real",
"state_note": "ADAPTERS 已注册"
},
{
"handler": "series",
"key": "factor/series",
"method": "GET",
"path": "/api/factor/series",
"state": "real",
"state_note": "ADAPTERS 已注册"
},
{
"handler": "api_job_list",
"key": "job",
"method": "GET",
"path": "/api/job",
"state": "real",
"state_note": "ADAPTERS 已注册"
},
{
"handler": "api_job_submit_missing",
"key": "job",
"method": "POST",
"path": "/api/job",
"state": "real",
"state_note": "ADAPTERS 已注册"
},
{
"handler": "get_quality",
"key": "loop/quality",
"method": "GET",
"path": "/api/loop/quality",
"state": "real",
"state_note": "ADAPTERS 已注册"
},
{
"handler": "get_meta_enums",
"key": "meta/enums",
"method": "GET",
"path": "/api/meta/enums",
"state": "real",
"state_note": "ADAPTERS 已注册"
},
{
"handler": "get_meta_health",
"key": "meta/health",
"method": "GET",
"path": "/api/meta/health",
"state": "real",
"state_note": "ADAPTERS 已注册"
},
{
"handler": "get_meta_enums",
"key": "meta/not_wired",
"method": "GET",
"path": "/api/meta/not_wired",
"state": "real",
"state_note": "ADAPTERS 已注册"
},
{
"handler": "get_pipeline",
"key": "mining/pipeline",
"method": "GET",
"path": "/api/mining/pipeline",
"state": "real",
"state_note": "ADAPTERS 已注册"
},
{
"handler": "get_tools",
"key": "mining/tools",
"method": "GET",
"path": "/api/mining/tools",
"state": "real",
"state_note": "ADAPTERS 已注册"
},
{
"handler": "get_overview",
"key": "overview",
"method": "GET",
"path": "/api/overview",
"state": "real",
"state_note": "ADAPTERS 已注册"
},
{
"handler": "get_overview",
"key": "overview/analysis",
"method": "GET",
"path": "/api/overview/analysis",
"state": "real",
"state_note": "ADAPTERS 已注册"
},
{
"handler": "get_overview",
"key": "overview/analysis/request",
"method": "POST",
"path": "/api/overview/analysis/request",
"state": "real",
"state_note": "ADAPTERS 已注册"
},
{
"handler": "post_apply",
"key": "params/apply",
"method": "POST",
"path": "/api/params/apply",
"state": "real",
"state_note": "ADAPTERS 已注册"
},
{
"handler": "post_approve",
"key": "params/approve",
"method": "POST",
"path": "/api/params/approve",
"state": "real",
"state_note": "ADAPTERS 已注册"
},
{
"handler": "get_audit",
"key": "params/audit",
"method": "GET",
"path": "/api/params/audit",
"state": "real",
"state_note": "ADAPTERS 已注册"
},
{
"handler": "get_cutover",
"key": "params/cutover",
"method": "GET",
"path": "/api/params/cutover",
"state": "real",
"state_note": "ADAPTERS 已注册"
},
{
"handler": "post_cutover",
"key": "params/cutover",
"method": "POST",
"path": "/api/params/cutover",
"state": "real",
"state_note": "ADAPTERS 已注册"
},
{
"handler": "get_explain",
"key": "params/explain",
"method": "GET",
"path": "/api/params/explain",
"state": "real",
"state_note": "ADAPTERS 已注册"
},
{
"handler": "get_graph",
"key": "params/graph",
"method": "GET",
"path": "/api/params/graph",
"state": "real",
"state_note": "ADAPTERS 已注册"
},
{
"handler": "post_report",
"key": "params/report",
"method": "POST",
"path": "/api/params/report",
"state": "real",
"state_note": "ADAPTERS 已注册"
},
{
"handler": "get_six",
"key": "params/six",
"method": "GET",
"path": "/api/params/six",
"state": "real",
"state_note": "ADAPTERS 已注册"
},
{
"handler": "get_tiers",
"key": "params/tiers",
"method": "GET",
"path": "/api/params/tiers",
"state": "real",
"state_note": "ADAPTERS 已注册"
},
{
"handler": "get_meta_enums",
"key": "pref",
"method": "GET",
"path": "/api/pref",
"state": "real",
"state_note": "ADAPTERS 已注册"
},
{
"handler": "get_meta_enums",
"key": "pref",
"method": "POST",
"path": "/api/pref",
"state": "real",
"state_note": "ADAPTERS 已注册"
},
{
"handler": "get_latest",
"key": "probes/latest",
"method": "GET",
"path": "/api/probes/latest",
"state": "real",
"state_note": "ADAPTERS 已注册"
},
{
"handler": "fallback_provenance",
"key": "provenance",
"method": "GET",
"path": "/api/provenance",
"state": "real",
"state_note": "ADAPTERS 已注册"
},
{
"handler": "adapt_runs",
"key": "runs",
"method": "GET",
"path": "/api/runs",
"state": "real",
"state_note": "ADAPTERS 已注册"
},
{
"handler": "get_meta_enums",
"key": "theme/list",
"method": "GET",
"path": "/api/theme/list",
"state": "real",
"state_note": "ADAPTERS 已注册"
},
{
"handler": "get_trace",
"key": "trace",
"method": "GET",
"path": "/api/trace",
"state": "real",
"state_note": "ADAPTERS 已注册"
},
{
"handler": "get_runs",
"key": "trace/runs",
"method": "GET",
"path": "/api/trace/runs",
"state": "real",
"state_note": "ADAPTERS 已注册"
}
],
"gap_summary": {
"P0": 0,
"P1": 0,
"P2": 0
},
"gaps": [],
"note": "参数台的 /api/d/config 已改为读真源（api/config_bridge.py 聚合 d/config.yaml + d/f/registry.yaml + e/config.py），与本页同一套口径。两处仍可能不同：本页只展示 d/config.yaml 的 50 项，参数台额外含 F 因子阈值与成本常量。",
"pages": [
{
"file": "pages/overview.html",
"path": "/"
},
{
"file": "pages/mining.html",
"path": "/a"
},
{
"file": "pages/admin.html",
"path": "/admin"
},
{
"file": "pages/convert.html",
"path": "/b"
},
{
"file": "pages/pitch.html",
"path": "/c"
},
{
"file": "pages/risk.html",
"path": "/d"
},
{
"file": "pages/review.html",
"path": "/e"
},
{
"file": "pages/help.html",
"path": "/help"
},
{
"file": "pages/params.html",
"path": "/params"
},
{
"file": "pages/trace.html",
"path": "/trace"
}
],
"presets": [
{
"cost": "无代价：全部回到 d/config.yaml 的 default",
"id": "reset",
"name": "出厂值（推荐先跑这个）",
"values": {},
"who": "第一次用、或改乱了想回退"
},
{
"cost": "信号更少、仓位更轻，可能错过一部分机会",
"id": "safe",
"name": "稳妥 · 少动手",
"values": {
"anomaly.cusum_h": 5.0,
"anomaly.drift_threshold": 3.5,
"anomaly.z_threshold": 3.5,
"chain.cash_budget": 0.8,
"chain.top_n": 5,
"signal.min_history": 60,
"signal.momentum_window": 30
},
"who": "看不懂参数、只想别乱开仓"
},
{
"cost": "不改行为，只把散落的临时改动收回到一组一致值",
"id": "balanced",
"name": "均衡 · 当前值",
"values": {
"anomaly.cusum_h": 4.0,
"anomaly.drift_threshold": 3.0,
"anomaly.z_threshold": 3.0,
"chain.cash_budget": 1.0,
"chain.top_n": 5,
"signal.min_history": 21,
"signal.momentum_window": 20
},
"who": "已经跑过一段时间、想保持现有手感"
},
{
"cost": "报警变多、调仓变频繁，佣金与滑点吃掉更多收益",
"id": "sensitive",
"name": "敏感 · 多信号",
"values": {
"anomaly.cusum_h": 3.0,
"anomaly.drift_threshold": 2.0,
"anomaly.z_threshold": 2.0,
"chain.cash_budget": 1.0,
"chain.top_n": 8,
"signal.min_history": 21,
"signal.momentum_window": 10
},
"who": "盯盘强度高、愿意人工筛掉噪音"
}
],
"sections": [
{
"items": [
{
"decision_basis": {
"decision_ref": "W-1",
"label": "裁定",
"quote": "定夺（W-1）：t_low 是准入门槛",
"rationale": "P-D §五 定夺 W-1 明确 t_low 与 H 折减职责不同、折减后不再判第二次；0.26 取自该定夺；裁定原文：「定夺（W-1）：t_low 是准入门槛」",
"recorded": true,
"sources": [
"state/params_lineage.json",
"accept/params.yaml"
],
"status": "ruling"
},
"desc": "准入门槛（0–1 存储，UI 显示 26）。第 6 步只在乘 H 之前判一次；折减后不再判第二次（W-1 定夺）。改 value 需重走 P0",
"disp": "0.26",
"editable": false,
"flags": [],
"impact": {
"inferred": false,
"lower": "更多标的进入指令表，分散度上升但噪音也随之进来",
"raise": "更多标的被挡在第 6 步之前，指令表条数下降、单笔金额上升（能过门槛的不多）",
"result": "锁定 0.26，改它需重走 P0；控制台不会允许你点",
"src": "d/config.yaml#chain.t_low + d/gate/score.py"
},
"key": "t_low",
"kind": "structural",
"kind_label": "结构参数",
"line": 38,
"locked": true,
"locked_value": 0.26,
"path": "chain.t_low",
"range": [
0.2,
0.35
],
"section": "chain",
"tier": "locked",
"tier_label": "锁定",
"value": 0.26
},
{
"decision_basis": {
"decision_ref": "39-参数主表 #max_symbol_pos（05-提示词/P0-公共宪法.md；现行值 0.20（20%））",
"label": "真源口径说明",
"quote": "39-参数主表 #max_symbol_pos（05-提示词/P0-公共宪法.md；现行值 0.20（20%））",
"rationale": "真源取值口径说明（非 HR/DR/W 裁定）——取值口径：单标的权重上限【v2.8.29 / HR-110 派生值】。运行时由 exposure.effective_limits 按 base×λ÷N 覆盖；此处 default 是未开启档位时的兜底上限。老板授权改宪法：原；依据契约条款：39-参数主表 #max_symbol_pos（05-提示词/P0-公共宪法.md；现行值 0.20（20%））；依据分类：master（params_six_fields.json 真源）",
"recorded": true,
"sources": [
"state/params_lineage.json",
"accept/params.yaml",
"state/params_six_fields.json"
],
"status": "documented"
},
"desc": "单标的权重上限【v2.8.29 / HR-110 派生值】。运行时由 exposure.effective_limits 按 base×λ÷N 覆盖；此处 default 是未开启档位时的兜底上限。老板授权改宪法：原 locked=0.20 / range[0.15,0.25] 已废。",
"disp": "0.5",
"editable": true,
"flags": [],
"impact": {
"inferred": false,
"lower": "更分散，但 top_n 内可能出现「有分数却被上限压住买不满」",
"raise": "单只最多 2 万 → 3 万，集中度上升，Top-5 之外的标的更难挤进来",
"result": "硬顶在 w_capped，第 7 步生效；锁定值 0.20",
"src": "d/gate/score.py 宪法锁定值"
},
"key": "max_symbol_pos",
"kind": "structural",
"kind_label": "结构参数",
"line": 45,
"locked": false,
"locked_value": null,
"path": "chain.max_symbol_pos",
"range": [
0.05,
1.0
],
"section": "chain",
"tier": "struct",
"tier_label": "结构",
"value": 0.5
},
{
"decision_basis": {
"decision_ref": "desc:d/config.yaml",
"label": "真源口径说明",
"quote": "desc:d/config.yaml",
"rationale": "真源取值口径说明（非 HR/DR/W 裁定）——取值口径：持仓只数 N【v2.8.29 / HR-110 老板要求控制台可调】。单票上限 = 满仓基准 × 档位系数 ÷ N；N=2 满仓→50%，N=4 满仓→25%。；依据真源文件：d/config.yaml 的 desc；依据分类：doc（params_six_fields.json 真源）",
"recorded": true,
"sources": [
"state/params_lineage.json",
"accept/params.yaml",
"state/params_six_fields.json"
],
"status": "documented"
},
"desc": "持仓只数 N【v2.8.29 / HR-110 老板要求控制台可调】。单票上限 = 满仓基准 × 档位系数 ÷ N；N=2 满仓→50%，N=4 满仓→25%。",
"disp": "4",
"editable": true,
"flags": [],
"impact": {
"inferred": true,
"lower": "",
"raise": "",
"result": "",
"src": "d/config.yaml#chain.holdings_n"
},
"key": "holdings_n",
"kind": "structural",
"kind_label": "结构参数",
"line": 51,
"locked": false,
"locked_value": null,
"path": "chain.holdings_n",
"range": [
1,
20
],
"section": "chain",
"tier": "struct",
"tier_label": "结构",
"value": 4
},
{
"decision_basis": {
"decision_ref": "desc:d/config.yaml",
"label": "真源口径说明",
"quote": "desc:d/config.yaml",
"rationale": "真源取值口径说明（非 HR/DR/W 裁定）——取值口径：满仓基准【v2.8.29 / HR-106 老板声明账户最多可用 100% 资金】。档位系数 λ 是相对该基准的百分比，1.0 = 100%。；依据真源文件：d/config.yaml 的 desc；依据分类：doc（params_six_fields.json 真源）",
"recorded": true,
"sources": [
"state/params_lineage.json",
"accept/params.yaml",
"state/params_six_fields.json"
],
"status": "documented"
},
"desc": "满仓基准【v2.8.29 / HR-106 老板声明账户最多可用 100% 资金】。档位系数 λ 是相对该基准的百分比，1.0 = 100%。",
"disp": "1",
"editable": true,
"flags": [],
"impact": {
"inferred": true,
"lower": "",
"raise": "",
"result": "",
"src": "d/config.yaml#chain.full_exposure_base"
},
"key": "full_exposure_base",
"kind": "structural",
"kind_label": "结构参数",
"line": 56,
"locked": false,
"locked_value": null,
"path": "chain.full_exposure_base",
"range": [
0.1,
1.0
],
"section": "chain",
"tier": "struct",
"tier_label": "结构",
"value": 1.0
},
{
"decision_basis": {
"decision_ref": "契约·P0 第 10 项",
"label": "契约锁定",
"quote": "39-参数主表 #min_order_amount（05-提示词/P0-公共宪法.md；现行值 2000 元）；P0-公共宪法 §2 第 10 项；分水岭 F5",
"rationale": "值由契约钉死（39-参数主表 #min_order_amount（05-提示词/P0-公共宪法.md；现行值 2000 元）；P0-公共宪法 §2 第 10 项；分水岭 F5）；契约条款 P0 第 10 项 + d/config.yaml locked=true；改这个值不是调参，是改契约口径：须先改契约条款并重走评审，台账才会跟着变",
"recorded": true,
"sources": [
"state/params_lineage.json",
"accept/params.yaml"
],
"status": "contract"
},
"desc": "碎单过滤门槛（元）。只过滤碎单，**不是**仓位地板；小仓位照常发单（P0 第 10 项，F5 分水岭）",
"disp": "2000",
"editable": false,
"flags": [],
"impact": {
"inferred": false,
"lower": "更多小单放行；但过小会让调仓变成频繁碎单，成本被佣金吃掉",
"raise": "低于门槛的碎单被记 suppressed（below_min_order_amount 计数上升）",
"result": "只过滤碎单，不是仓位地板；2000 元以下的小仓照常发单",
"src": "d/gate/orders.py"
},
"key": "min_order_amount",
"kind": "structural",
"kind_label": "结构参数",
"line": 61,
"locked": true,
"locked_value": 2000,
"path": "chain.min_order_amount",
"range": [
1000,
5000
],
"section": "chain",
"tier": "locked",
"tier_label": "锁定",
"value": 2000
},
{
"decision_basis": {
"decision_ref": "39-参数主表 #lot_size（09-契约-统一Schema.md；现行值 100 份/手（ETF））",
"label": "真源口径说明",
"quote": "39-参数主表 #lot_size（09-契约-统一Schema.md；现行值 100 份/手（ETF））",
"rationale": "真源取值口径说明（非 HR/DR/W 裁定）——取值口径：最小交易单位（份）。ETF 一级申赎 100 份起，场内交易 1 份起，下单按 100 份对齐；依据契约条款：39-参数主表 #lot_size（09-契约-统一Schema.md；现行值 100 份/手（ETF））；依据分类：master（params_six_fields.json 真源）",
"recorded": true,
"sources": [
"state/params_lineage.json",
"accept/params.yaml",
"state/params_six_fields.json"
],
"status": "documented"
},
"desc": "最小交易单位（份）。ETF 一级申赎 100 份起，场内交易 1 份起，下单按 100 份对齐",
"disp": "100",
"editable": true,
"flags": [],
"impact": {
"inferred": false,
"lower": "对齐更细，成交更贴近目标权重",
"raise": "对齐单位变大（100 → 500 份），小仓位更容易被对齐成 0 手",
"result": "ETF 场内 1 份起，但仍按 lot 对齐下单",
"src": "d/config.yaml#chain.lot"
},
"key": "lot",
"kind": "structural",
"kind_label": "结构参数",
"line": 68,
"locked": false,
"locked_value": null,
"path": "chain.lot",
"range": [
1,
1000
],
"section": "chain",
"tier": "struct",
"tier_label": "结构",
"value": 100
},
{
"decision_basis": {
"decision_ref": "P0-公共宪法 §1",
"label": "真源口径说明",
"quote": "P0-公共宪法 §1",
"rationale": "真源取值口径说明（非 HR/DR/W 裁定）——取值口径：账户总资产（元）。本金 10 万（P0 §1）；依据契约条款：P0-公共宪法 §1；依据分类：constitution（params_six_fields.json 真源）",
"recorded": true,
"sources": [
"state/params_lineage.json",
"accept/params.yaml",
"state/params_six_fields.json"
],
"status": "documented"
},
"desc": "账户总资产（元）。本金 10 万（P0 §1）",
"disp": "100000",
"editable": true,
"flags": [],
"impact": {
"inferred": false,
"lower": "单笔金额缩小，碎单过滤开始频繁命中",
"raise": "单标的金额上限随之放大（= total_asset × max_symbol_pos）",
"result": "本金 10 万（P0 §1）",
"src": "d/config.yaml#chain.total_asset"
},
"key": "total_asset",
"kind": "structural",
"kind_label": "结构参数",
"line": 73,
"locked": false,
"locked_value": null,
"path": "chain.total_asset",
"range": [
10000,
100000000
],
"section": "chain",
"tier": "struct",
"tier_label": "结构",
"value": 100000
},
{
"decision_basis": {
"decision_ref": "desc:d/config.yaml",
"label": "真源口径说明",
"quote": "desc:d/config.yaml",
"rationale": "真源取值口径说明（非 HR/DR/W 裁定）——取值口径：第 7 步「账户剩余」预算上限占总资产比例。1.0 = 允许满仓；依据真源文件：d/config.yaml 的 desc；依据分类：doc（params_six_fields.json 真源）",
"recorded": true,
"sources": [
"state/params_lineage.json",
"accept/params.yaml",
"state/params_six_fields.json"
],
"status": "documented"
},
"desc": "第 7 步「账户剩余」预算上限占总资产比例。1.0 = 允许满仓",
"disp": "1",
"editable": true,
"flags": [],
"impact": {
"inferred": false,
"lower": "强制留现金，收益与回撤同时下降",
"raise": "允许更满仓，资金利用率上升，回撤弹性也变大",
"result": "1.0 = 允许满仓；第 7 步「账户剩余」上限",
"src": "d/config.yaml#chain.cash_budget"
},
"key": "cash_budget",
"kind": "structural",
"kind_label": "结构参数",
"line": 78,
"locked": false,
"locked_value": null,
"path": "chain.cash_budget",
"range": [
0.0,
1.0
],
"section": "chain",
"tier": "struct",
"tier_label": "结构",
"value": 1.0
},
{
"decision_basis": {
"decision_ref": "desc:d/config.yaml",
"label": "真源口径说明",
"quote": "desc:d/config.yaml",
"rationale": "真源取值口径说明（非 HR/DR/W 裁定）——取值口径：行业上限（第 7 步 min 的第 3 项）。一期 ETF 无行业分类字段（etf_list 只有 category=股票/债券/商品），取 1.0 = 不启用；启用需先有权威行业分类源；依据真源文件：d/config.yaml 的 desc；依据分类：doc（params_six_fields.json 真源）",
"recorded": true,
"sources": [
"state/params_lineage.json",
"accept/params.yaml",
"state/params_six_fields.json"
],
"status": "documented"
},
"desc": "行业上限（第 7 步 min 的第 3 项）。一期 ETF 无行业分类字段（etf_list 只有 category=股票/债券/商品），取 1.0 = 不启用；启用需先有权威行业分类源",
"disp": "1",
"editable": true,
"flags": [],
"impact": {
"inferred": true,
"lower": "",
"raise": "",
"result": "",
"src": "d/config.yaml#chain.industry_cap"
},
"key": "industry_cap",
"kind": "structural",
"kind_label": "结构参数",
"line": 83,
"locked": false,
"locked_value": null,
"path": "chain.industry_cap",
"range": [
0.1,
1.0
],
"section": "chain",
"tier": "struct",
"tier_label": "结构",
"value": 1.0
},
{
"decision_basis": {
"decision_ref": "desc:d/config.yaml",
"label": "真源口径说明",
"quote": "desc:d/config.yaml",
"rationale": "真源取值口径说明（非 HR/DR/W 裁定）——取值口径：组合总仓位上限（M2 / R18-01，06-契约-D网关-v3 §9.4）。持仓市值/账户权益超过该值即拒单；1.0 = 不允许加杠杆；依据真源文件：d/config.yaml 的 desc；依据分类：doc（params_six_fields.json 真源）",
"recorded": true,
"sources": [
"state/params_lineage.json",
"accept/params.yaml",
"state/params_six_fields.json"
],
"status": "documented"
},
"desc": "组合总仓位上限（M2 / R18-01，06-契约-D网关-v3 §9.4）。持仓市值/账户权益超过该值即拒单；1.0 = 不允许加杠杆",
"disp": "1",
"editable": true,
"flags": [],
"impact": {
"inferred": true,
"lower": "",
"raise": "",
"result": "",
"src": "d/config.yaml#chain.max_total_pos"
},
"key": "max_total_pos",
"kind": "structural",
"kind_label": "结构参数",
"line": 88,
"locked": false,
"locked_value": null,
"path": "chain.max_total_pos",
"range": [
0.2,
1.0
],
"section": "chain",
"tier": "struct",
"tier_label": "结构",
"value": 1.0
},
{
"decision_basis": {
"decision_ref": "desc:d/config.yaml",
"label": "真源口径说明",
"quote": "desc:d/config.yaml",
"rationale": "真源取值口径说明（非 HR/DR/W 裁定）——取值口径：单行业仓位上限（M2 / R18-01，06-契约-D网关-v3 §9.4）。同一行业持仓权重之和超过该值即拒单；默认 40%，行业口径见 d/gate/limits.py；依据真源文件：d/config.yaml 的 desc；依据分类：doc（params_six_fields.json 真源）",
"recorded": true,
"sources": [
"state/params_lineage.json",
"accept/params.yaml",
"state/params_six_fields.json"
],
"status": "documented"
},
"desc": "单行业仓位上限（M2 / R18-01，06-契约-D网关-v3 §9.4）。同一行业持仓权重之和超过该值即拒单；默认 40%，行业口径见 d/gate/limits.py",
"disp": "0.4",
"editable": true,
"flags": [],
"impact": {
"inferred": true,
"lower": "",
"raise": "",
"result": "",
"src": "d/config.yaml#chain.max_industry_pos"
},
"key": "max_industry_pos",
"kind": "structural",
"kind_label": "结构参数",
"line": 93,
"locked": false,
"locked_value": null,
"path": "chain.max_industry_pos",
"range": [
0.1,
1.0
],
"section": "chain",
"tier": "struct",
"tier_label": "结构",
"value": 0.4
},
{
"decision_basis": {
"decision_ref": "desc:d/config.yaml",
"label": "真源口径说明",
"quote": "desc:d/config.yaml",
"rationale": "真源取值口径说明（非 HR/DR/W 裁定）——取值口径：指令表最多 N 条（第 9 步与 Top-5 调仓粒度对齐）。按 w_capped 降序截断，被截断的记 suppressed_reason=out_of_top_n；依据真源文件：d/config.yaml 的 desc；依据分类：doc（params_six_fields.json 真源）",
"recorded": true,
"sources": [
"state/params_lineage.json",
"accept/params.yaml",
"state/params_six_fields.json"
],
"status": "documented"
},
"desc": "指令表最多 N 条（第 9 步与 Top-5 调仓粒度对齐）。按 w_capped 降序截断，被截断的记 suppressed_reason=out_of_top_n",
"disp": "5",
"editable": true,
"flags": [],
"impact": {
"inferred": false,
"lower": "更集中，被截断的记 out_of_top_n",
"raise": "指令表条数上限抬高，持仓更分散、单笔更小",
"result": "按 w_capped 降序截断，与 Top-5 调仓粒度对齐",
"src": "d/config.yaml#chain.top_n"
},
"key": "top_n",
"kind": "structural",
"kind_label": "结构参数",
"line": 98,
"locked": false,
"locked_value": null,
"path": "chain.top_n",
"range": [
1,
20
],
"section": "chain",
"tier": "struct",
"tier_label": "结构",
"value": 5
}
],
"key": "chain",
"title": "一、传导链（第 5–9 步）"
},
{
"items": [
{
"decision_basis": {
"decision_ref": "契约·P0 第 25 项",
"label": "契约锁定",
"quote": "39-参数主表 #F_total（05-提示词/P-D-风控网关.md；现行值 min(所有启用的 F_i)，dry 期强制 1.0）",
"rationale": "值由契约钉死（39-参数主表 #F_total（05-提示词/P-D-风控网关.md；现行值 min(所有启用的 F_i)，dry 期强制 1.0））；契约条款 P0 第 25 项 + d/config.yaml locked=true；改这个值不是调参，是改契约口径：须先改契约条款并重走评审，台账才会跟着变",
"recorded": true,
"sources": [
"state/params_lineage.json",
"accept/params.yaml"
],
"status": "contract"
},
"desc": "F 因子 dry 期【v2.8.29 / HR-111 老板 2026-12-02 裁定解除】。false → f_total 取 d/out/f_daily.parquet 真实合成值。⚠ 本系统不存在券商下单通道：orders.py 只算数量、run_day 终点是本地 orders_*.csv、note='已发单（人工执行）'，解除 dry 不会碰真钱。",
"disp": "关",
"editable": false,
"flags": [],
"impact": {
"inferred": true,
"lower": "",
"raise": "",
"result": "",
"src": "d/config.yaml#dry.f_dry_run"
},
"key": "f_dry_run",
"kind": "structural",
"kind_label": "结构参数",
"line": 106,
"locked": true,
"locked_value": false,
"path": "dry.f_dry_run",
"range": [
true,
false
],
"section": "dry",
"tier": "locked",
"tier_label": "锁定",
"value": false
},
{
"decision_basis": {
"decision_ref": "desc:d/config.yaml",
"label": "真源口径说明",
"quote": "desc:d/config.yaml",
"rationale": "真源取值口径说明（非 HR/DR/W 裁定）——取值口径：F 折减乘在哪一层。score=旧口径，F 乘进 S_final（会连带影响 t_low 准入）； post_cap=新口径，S_final 只含 alpha，F 在单票/总敞口截断**之后**乘到；依据真源文件：d/config.yaml 的 desc；依据分类：doc（params_six_fields.json 真源）",
"recorded": true,
"sources": [
"state/params_lineage.json",
"accept/params.yaml",
"state/params_six_fields.json"
],
"status": "documented"
},
"desc": ">-",
"disp": "post_cap",
"editable": true,
"flags": [],
"impact": {
"inferred": true,
"lower": "",
"raise": "",
"result": "",
"src": "d/config.yaml#dry.f_apply_mode"
},
"key": "f_apply_mode",
"kind": "structural",
"kind_label": "结构参数",
"line": 114,
"locked": false,
"locked_value": null,
"path": "dry.f_apply_mode",
"range": [
"score",
"post_cap"
],
"section": "dry",
"tier": "struct",
"tier_label": "结构",
"value": "post_cap"
}
],
"key": "dry",
"title": "二、dry 期"
},
{
"items": [
{
"decision_basis": {
"decision_ref": "契约·P0 第 8 项",
"label": "契约锁定",
"quote": "39-参数主表 #W_L0_L3（05-提示词/P0-公共宪法.md；现行值 0.80 / 0.40 / 0.20 / 0.10）",
"rationale": "值由契约钉死（39-参数主表 #W_L0_L3（05-提示词/P0-公共宪法.md；现行值 0.80 / 0.40 / 0.20 / 0.10））；契约条款 P0 第 8 项 + d/config.yaml locked=true；改这个值不是调参，是改契约口径：须先改契约条款并重走评审，台账才会跟着变",
"recorded": true,
"sources": [
"state/params_lineage.json",
"accept/params.yaml"
],
"status": "contract"
},
"desc": "L0 层级折减上限（W_Lx 是层级折减上限，不是加成）",
"disp": "0.8",
"editable": false,
"flags": [],
"impact": {
"inferred": false,
"lower": "系统级事件被压得更狠",
"raise": "系统级事件的影响上限抬高（W_Lx 是折减上限，不是加成）",
"result": "必须 W_L0 ≥ W_L1 ≥ W_L2 ≥ W_L3，倒挂直接拒绝启动",
"src": "d/config.yaml#levels + d/events/resolve.py 镜像校验"
},
"key": "W_L0",
"kind": "structural",
"kind_label": "结构参数",
"line": 130,
"locked": true,
"locked_value": 0.8,
"path": "levels.W_L0",
"range": [
0.0,
1.0
],
"section": "levels",
"tier": "locked",
"tier_label": "锁定",
"value": 0.8
},
{
"decision_basis": {
"decision_ref": "契约·P0 第 8 项",
"label": "契约锁定",
"quote": "39-参数主表 #W_L0_L3（05-提示词/P0-公共宪法.md；现行值 0.80 / 0.40 / 0.20 / 0.10）",
"rationale": "值由契约钉死（39-参数主表 #W_L0_L3（05-提示词/P0-公共宪法.md；现行值 0.80 / 0.40 / 0.20 / 0.10））；契约条款 P0 第 8 项 + d/config.yaml locked=true；改这个值不是调参，是改契约口径：须先改契约条款并重走评审，台账才会跟着变",
"recorded": true,
"sources": [
"state/params_lineage.json",
"accept/params.yaml"
],
"status": "contract"
},
"desc": "L1 层级折减上限",
"disp": "0.4",
"editable": false,
"flags": [],
"impact": {
"inferred": true,
"lower": "",
"raise": "",
"result": "",
"src": "d/config.yaml#levels.W_L1"
},
"key": "W_L1",
"kind": "structural",
"kind_label": "结构参数",
"line": 137,
"locked": true,
"locked_value": 0.4,
"path": "levels.W_L1",
"range": [
0.0,
1.0
],
"section": "levels",
"tier": "locked",
"tier_label": "锁定",
"value": 0.4
},
{
"decision_basis": {
"decision_ref": "契约·P0 第 8 项",
"label": "契约锁定",
"quote": "39-参数主表 #W_L0_L3（05-提示词/P0-公共宪法.md；现行值 0.80 / 0.40 / 0.20 / 0.10）",
"rationale": "值由契约钉死（39-参数主表 #W_L0_L3（05-提示词/P0-公共宪法.md；现行值 0.80 / 0.40 / 0.20 / 0.10））；契约条款 P0 第 8 项 + d/config.yaml locked=true；改这个值不是调参，是改契约口径：须先改契约条款并重走评审，台账才会跟着变",
"recorded": true,
"sources": [
"state/params_lineage.json",
"accept/params.yaml"
],
"status": "contract"
},
"desc": "L2 层级折减上限",
"disp": "0.2",
"editable": false,
"flags": [],
"impact": {
"inferred": true,
"lower": "",
"raise": "",
"result": "",
"src": "d/config.yaml#levels.W_L2"
},
"key": "W_L2",
"kind": "structural",
"kind_label": "结构参数",
"line": 144,
"locked": true,
"locked_value": 0.2,
"path": "levels.W_L2",
"range": [
0.0,
1.0
],
"section": "levels",
"tier": "locked",
"tier_label": "锁定",
"value": 0.2
},
{
"decision_basis": {
"decision_ref": "契约·P0 第 8 项",
"label": "契约锁定",
"quote": "39-参数主表 #W_L0_L3（05-提示词/P0-公共宪法.md；现行值 0.80 / 0.40 / 0.20 / 0.10）",
"rationale": "值由契约钉死（39-参数主表 #W_L0_L3（05-提示词/P0-公共宪法.md；现行值 0.80 / 0.40 / 0.20 / 0.10））；契约条款 P0 第 8 项 + d/config.yaml locked=true；改这个值不是调参，是改契约口径：须先改契约条款并重走评审，台账才会跟着变",
"recorded": true,
"sources": [
"state/params_lineage.json",
"accept/params.yaml"
],
"status": "contract"
},
"desc": "L3 层级折减上限",
"disp": "0.1",
"editable": false,
"flags": [],
"impact": {
"inferred": false,
"lower": "个券级事件近乎被忽略",
"raise": "个券级事件影响放大，单票波动更依赖自身新闻",
"result": "同上，层级权重倒挂即加载报错",
"src": "d/config.yaml#levels.W_L3"
},
"key": "W_L3",
"kind": "structural",
"kind_label": "结构参数",
"line": 151,
"locked": true,
"locked_value": 0.1,
"path": "levels.W_L3",
"range": [
0.0,
1.0
],
"section": "levels",
"tier": "locked",
"tier_label": "锁定",
"value": 0.1
},
{
"decision_basis": {
"decision_ref": "HR-15",
"label": "裁定",
"quote": "enforce_monotone 改为 True 才校验",
"rationale": "HR-15 裁定开关语义改为「True 才校验」，默认 False 由此而来；裁定原文：「enforce_monotone 改为 True 才校验」",
"recorded": true,
"sources": [
"state/params_lineage.json",
"accept/params.yaml"
],
"status": "ruling"
},
"desc": "必须 W_L0 ≥ W_L1 ≥ W_L2 ≥ W_L3；倒挂即加载报错拒绝启动（P-D §九 最后一条）",
"disp": "开",
"editable": true,
"flags": [],
"impact": {
"inferred": true,
"lower": "",
"raise": "",
"result": "",
"src": "d/config.yaml#levels.enforce_monotone"
},
"key": "enforce_monotone",
"kind": "structural",
"kind_label": "结构参数",
"line": 158,
"locked": false,
"locked_value": null,
"path": "levels.enforce_monotone",
"range": [
true,
false
],
"section": "levels",
"tier": "struct",
"tier_label": "结构",
"value": true
}
],
"key": "levels",
"title": "三、层级权重"
},
{
"items": [
{
"decision_basis": {
"decision_ref": "desc:d/config.yaml",
"label": "真源口径说明",
"quote": "desc:d/config.yaml",
"rationale": "真源取值口径说明（非 HR/DR/W 裁定）——取值口径：衰减天数口径。natural_day = 自然日（含周末长假，国庆后首日 0.9^7≈0.478）；与 events/resolve.py 一致；依据真源文件：d/config.yaml 的 desc；依据分类：doc（params_six_fields.json 真源）",
"recorded": true,
"sources": [
"state/params_lineage.json",
"accept/params.yaml",
"state/params_six_fields.json"
],
"status": "documented"
},
"desc": "衰减天数口径。natural_day = 自然日（含周末长假，国庆后首日 0.9^7≈0.478）；与 events/resolve.py 一致",
"disp": "natural_day",
"editable": true,
"flags": [],
"impact": {
"inferred": true,
"lower": "",
"raise": "",
"result": "",
"src": "d/config.yaml#events.decay_unit"
},
"key": "decay_unit",
"kind": "structural",
"kind_label": "结构参数",
"line": 166,
"locked": false,
"locked_value": null,
"path": "events.decay_unit",
"range": [
"natural_day",
"trading_day"
],
"section": "events",
"tier": "struct",
"tier_label": "结构",
"value": "natural_day"
},
{
"decision_basis": {
"decision_ref": "契约·P0 第 18 项",
"label": "契约锁定",
"quote": "P0-公共宪法 §2 第 18 项",
"rationale": "值由契约钉死（P0-公共宪法 §2 第 18 项）；契约条款 P0 第 18 项 + d/config.yaml locked=true；改这个值不是调参，是改契约口径：须先改契约条款并重走评审，台账才会跟着变",
"recorded": true,
"sources": [
"state/params_lineage.json",
"accept/params.yaml"
],
"status": "contract"
},
"desc": "**公式常数**：单主题折减封顶 = W_Lx × 此值（P0 第 18 项）。改了等于换公式，历史 E_score 全部不可比",
"disp": "1.2",
"editable": false,
"flags": [],
"impact": {
"inferred": false,
"lower": "主线被压平，主题间差异变小",
"raise": "单主题折减封顶抬高（W_Lx × 1.2 → ×1.5），主线能拿到更多权重",
"result": "公式常数，改了历史 E_score 全部不可比 → 锁定",
"src": "d/config.yaml#events.cap_ratio（P0 第 18 项）"
},
"key": "cap_ratio",
"kind": "formula_constant",
"kind_label": "公式常数",
"line": 171,
"locked": true,
"locked_value": 1.2,
"path": "events.cap_ratio",
"range": [
1.0,
2.0
],
"section": "events",
"tier": "locked",
"tier_label": "锁定",
"value": 1.2
},
{
"decision_basis": {
"decision_ref": "契约·P0 第 18 项",
"label": "契约锁定",
"quote": "desc:d/config.yaml",
"rationale": "值由契约钉死（desc:d/config.yaml）；契约条款 P0 第 18 项 + d/config.yaml locked=true；改这个值不是调参，是改契约口径：须先改契约条款并重走评审，台账才会跟着变",
"recorded": true,
"sources": [
"state/params_lineage.json",
"accept/params.yaml"
],
"status": "contract"
},
"desc": "**公式常数**：同一 theme 复发衰减底数 0.8^(n−1)，第 1 次 1.0、第 2 次 0.8…。改它 = 换公式",
"disp": "0.8",
"editable": false,
"flags": [],
"impact": {
"inferred": false,
"lower": "第二次出现就近乎清零",
"raise": "复发衰减更慢（0.8 → 0.9），重复事件保留更多权重",
"result": "0.8^(n−1)：第 1 次 1.0、第 2 次 0.8。公式常数",
"src": "d/config.yaml#events.recur_base"
},
"key": "recur_base",
"kind": "formula_constant",
"kind_label": "公式常数",
"line": 178,
"locked": true,
"locked_value": 0.8,
"path": "events.recur_base",
"range": [
0.5,
1.0
],
"section": "events",
"tier": "locked",
"tier_label": "锁定",
"value": 0.8
},
{
"decision_basis": {
"decision_ref": "契约·P0 第 18 项",
"label": "契约锁定",
"quote": "desc:d/config.yaml",
"rationale": "值由契约钉死（desc:d/config.yaml）；契约条款 P0 第 18 项 + d/config.yaml locked=true；改这个值不是调参，是改契约口径：须先改契约条款并重走评审，台账才会跟着变",
"recorded": true,
"sources": [
"state/params_lineage.json",
"accept/params.yaml"
],
"status": "contract"
},
"desc": "**公式常数**：距最后一次出现的日衰减底数 0.9^days，从最后一次出现起算。改它 = 换公式",
"disp": "0.9",
"editable": false,
"flags": [],
"impact": {
"inferred": false,
"lower": "过期更快，只有当天新闻有分",
"raise": "事件存活更久（0.9 → 0.95），旧闻仍有余温",
"result": "0.9^days，从最后一次出现起算。公式常数",
"src": "d/config.yaml#events.daily_base"
},
"key": "daily_base",
"kind": "formula_constant",
"kind_label": "公式常数",
"line": 185,
"locked": true,
"locked_value": 0.9,
"path": "events.daily_base",
"range": [
0.5,
1.0
],
"section": "events",
"tier": "locked",
"tier_label": "锁定",
"value": 0.9
},
{
"decision_basis": {
"decision_ref": "HR-15",
"label": "裁定",
"quote": "events.w_min 在事件权重计算后加下限钳制",
"rationale": "HR-15 裁定 w_min 的语义是「计算后钳制 max(w,w_min)」，值随该语义落地；裁定原文：「events.w_min 在事件权重计算后加下限钳制」",
"recorded": true,
"sources": [
"state/params_lineage.json",
"accept/params.yaml"
],
"status": "ruling"
},
"desc": "层内单个事件的 wᵢ 下限（06 §11.2）。0.0 = **未设置（unset）**：事件层不额外裁剪 w_base；06 给出权威值后填入。注意它是层内下限，不参与跨层比较",
"disp": "0",
"editable": true,
"flags": [
"unset"
],
"impact": {
"inferred": false,
"lower": "层内弱事件被裁掉，只有强事件参与合成",
"raise": "层内弱事件被抬到底线以上，等于强行放大噪音（不建议）",
"result": "当前 0.0 = 未设置（unset），06 给出权威值后填入",
"src": "d/config.yaml#events.w_min"
},
"key": "w_min",
"kind": "threshold",
"kind_label": "触发阈值",
"line": 192,
"locked": false,
"locked_value": null,
"path": "events.w_min",
"range": [
0.0,
1.0
],
"section": "events",
"tier": "tunable",
"tier_label": "可校准",
"value": 0.0
}
],
"key": "events",
"title": "四、事件衰减"
},
{
"items": [
{
"decision_basis": {
"decision_ref": "desc:d/config.yaml",
"label": "真源口径说明",
"quote": "desc:d/config.yaml",
"rationale": "真源取值口径说明（非 HR/DR/W 裁定）——取值口径：S₀ 来源。upstream = 读 A/B/C 信号表（scores.csv）；proxy_momentum_rank = 用动量横截面分位占位。占位会写进 scores 的 s0_source；依据真源文件：d/config.yaml 的 desc；依据分类：doc（params_six_fields.json 真源）",
"recorded": true,
"sources": [
"state/params_lineage.json",
"accept/params.yaml",
"state/params_six_fields.json"
],
"status": "documented"
},
"desc": "S₀ 来源。upstream = 读 A/B/C 信号表（scores.csv）；proxy_momentum_rank = 用动量横截面分位占位。占位会写进 scores 的 s0_source 列，上游接管后必须切走",
"disp": "proxy_momentum_rank",
"editable": true,
"flags": [],
"impact": {
"inferred": true,
"lower": "",
"raise": "",
"result": "",
"src": "d/config.yaml#signal.source"
},
"key": "source",
"kind": "structural",
"kind_label": "结构参数",
"line": 201,
"locked": false,
"locked_value": null,
"path": "signal.source",
"range": [
"upstream",
"proxy_momentum_rank"
],
"section": "signal",
"tier": "struct",
"tier_label": "结构",
"value": "proxy_momentum_rank"
},
{
"decision_basis": {
"decision_ref": "desc:d/config.yaml",
"label": "真源口径说明",
"quote": "desc:d/config.yaml",
"rationale": "真源取值口径说明（非 HR/DR/W 裁定）——取值口径：占位 S₀ 的动量窗口（交易日）：adj_close_t / adj_close_(t-N) − 1 的横截面百分位；依据真源文件：d/config.yaml 的 desc；依据分类：doc（params_six_fields.json 真源）",
"recorded": true,
"sources": [
"state/params_lineage.json",
"accept/params.yaml",
"state/params_six_fields.json"
],
"status": "documented"
},
"desc": "占位 S₀ 的动量窗口（交易日）：adj_close_t / adj_close_(t-N) − 1 的横截面百分位",
"disp": "20",
"editable": true,
"flags": [],
"impact": {
"inferred": false,
"lower": "更灵敏，但横截面排名更容易天天翻",
"raise": "占位 S₀ 更平滑，换手降低、信号更慢",
"result": "proxy 占位法：adj_close_t / adj_close_(t−N) − 1 的横截面百分位",
"src": "d/config.yaml#signal.momentum_window"
},
"key": "momentum_window",
"kind": "threshold",
"kind_label": "触发阈值",
"line": 206,
"locked": false,
"locked_value": null,
"path": "signal.momentum_window",
"range": [
5,
120
],
"section": "signal",
"tier": "tunable",
"tier_label": "可校准",
"value": 20
},
{
"decision_basis": {
"decision_ref": "P0-公共宪法 §2 第 16 项",
"label": "真源口径说明",
"quote": "P0-公共宪法 §2 第 16 项",
"rationale": "真源取值口径说明（非 HR/DR/W 裁定）——取值口径：ETF 池类别过滤（P0 第 16 项：宽基 + 行业主题）。跨境/QDII 已从 data/etf_list.parquet 删行，不设开关（老板 HR-07：不是过滤，是不碰）；依据契约条款：P0-公共宪法 §2 第 16 项；依据分类：constitution（params_six_fields.json 真源）",
"recorded": true,
"sources": [
"state/params_lineage.json",
"accept/params.yaml",
"state/params_six_fields.json"
],
"status": "documented"
},
"desc": "ETF 池类别过滤（P0 第 16 项：宽基 + 行业主题）。跨境/QDII 已从 data/etf_list.parquet 删行，不设开关（老板 HR-07：不是过滤，是不碰）",
"disp": "股票",
"editable": true,
"flags": [],
"impact": {
"inferred": true,
"lower": "",
"raise": "",
"result": "",
"src": "d/config.yaml#signal.pool_category"
},
"key": "pool_category",
"kind": "structural",
"kind_label": "结构参数",
"line": 211,
"locked": false,
"locked_value": null,
"path": "signal.pool_category",
"range": [
"股票",
"全部"
],
"section": "signal",
"tier": "struct",
"tier_label": "结构",
"value": "股票"
},
{
"decision_basis": {
"decision_ref": "desc:d/config.yaml",
"label": "真源口径说明",
"quote": "desc:d/config.yaml",
"rationale": "真源取值口径说明（非 HR/DR/W 裁定）——取值口径：计算占位 S₀ 所需最小历史条数；不足 → S₀=NULL 并从池中剔除（不编造）；依据真源文件：d/config.yaml 的 desc；依据分类：doc（params_six_fields.json 真源）",
"recorded": true,
"sources": [
"state/params_lineage.json",
"accept/params.yaml",
"state/params_six_fields.json"
],
"status": "documented"
},
"desc": "计算占位 S₀ 所需最小历史条数；不足 → S₀=NULL 并从池中剔除（不编造）",
"disp": "21",
"editable": true,
"flags": [],
"impact": {
"inferred": false,
"lower": "池变大，但短历史标的的 S₀ 稳定性下降",
"raise": "池内标的更多被剔除（S₀=NULL），池变小但每个都算得准",
"result": "不足则 S₀ 置空并从池中剔除，不编造",
"src": "d/config.yaml#signal.min_history"
},
"key": "min_history",
"kind": "threshold",
"kind_label": "触发阈值",
"line": 216,
"locked": false,
"locked_value": null,
"path": "signal.min_history",
"range": [
5,
260
],
"section": "signal",
"tier": "tunable",
"tier_label": "可校准",
"value": 21
}
],
"key": "signal",
"title": "五、S₀ 与池"
},
{
"items": [
{
"decision_basis": {
"decision_ref": "desc:d/config.yaml",
"label": "真源口径说明",
"quote": "desc:d/config.yaml",
"rationale": "真源取值口径说明（非 HR/DR/W 裁定）——取值口径：观察名单来源。none = 无名单 → watch=1.0、block_buy=false（黑名单永不清仓）；依据真源文件：d/config.yaml 的 desc；依据分类：doc（params_six_fields.json 真源）",
"recorded": true,
"sources": [
"state/params_lineage.json",
"accept/params.yaml",
"state/params_six_fields.json"
],
"status": "documented"
},
"desc": "观察名单来源。none = 无名单 → watch=1.0、block_buy=false（黑名单永不清仓）",
"disp": "none",
"editable": true,
"flags": [],
"impact": {
"inferred": true,
"lower": "",
"raise": "",
"result": "",
"src": "d/config.yaml#watchlist.source"
},
"key": "source",
"kind": "structural",
"kind_label": "结构参数",
"line": 224,
"locked": false,
"locked_value": null,
"path": "watchlist.source",
"range": [
"none",
"d/out/watchlist.csv"
],
"section": "watchlist",
"tier": "struct",
"tier_label": "结构",
"value": "none"
},
{
"decision_basis": {
"decision_ref": "desc:d/config.yaml",
"label": "真源口径说明",
"quote": "desc:d/config.yaml",
"rationale": "真源取值口径说明（非 HR/DR/W 裁定）——取值口径：观察名单折减系数（第 3 步 WatchList_coeff，1.0 / 0.5）。黑名单走 blacklist_block_buy，不折减分数；依据真源文件：d/config.yaml 的 desc；依据分类：doc（params_six_fields.json 真源）",
"recorded": true,
"sources": [
"state/params_lineage.json",
"accept/params.yaml",
"state/params_six_fields.json"
],
"status": "documented"
},
"desc": "观察名单折减系数（第 3 步 WatchList_coeff，1.0 / 0.5）。黑名单走 blacklist_block_buy，不折减分数",
"disp": "0.5",
"editable": true,
"flags": [],
"impact": {
"inferred": false,
"lower": "折减更狠，等于接近禁买（但不清仓）",
"raise": "观察名单折减变轻（0.5 → 0.8），被观察标的仍能买到",
"result": "只折减分数；黑名单走 block_buy，不用分数表达",
"src": "d/config.yaml#watchlist.watch_coeff"
},
"key": "watch_coeff",
"kind": "structural",
"kind_label": "结构参数",
"line": 229,
"locked": false,
"locked_value": null,
"path": "watchlist.watch_coeff",
"range": [
0.0,
1.0
],
"section": "watchlist",
"tier": "struct",
"tier_label": "结构",
"value": 0.5
},
{
"decision_basis": {
"decision_ref": "HR-15",
"label": "裁定",
"quote": "改为读 cfg['watchlist']['blacklist_block_buy'|'blacklist_force_liquidate']['default']",
"rationale": "HR-15 裁定该开关不再写死、改读 config 默认值；裁定原文：「改为读 cfg['watchlist']['blacklist_block_buy'|'blacklist_force_liquidate']['default']」",
"recorded": true,
"sources": [
"state/params_lineage.json",
"accept/params.yaml"
],
"status": "ruling"
},
"desc": "黑名单是否禁止买入（§七 禁止项 7：用 block_buy 表达，**不能用分数表达**）。只禁买，不清仓",
"disp": "开",
"editable": true,
"flags": [],
"impact": {
"inferred": true,
"lower": "",
"raise": "",
"result": "",
"src": "d/config.yaml#watchlist.blacklist_block_buy"
},
"key": "blacklist_block_buy",
"kind": "structural",
"kind_label": "结构参数",
"line": 234,
"locked": false,
"locked_value": null,
"path": "watchlist.blacklist_block_buy",
"range": [
true,
false
],
"section": "watchlist",
"tier": "struct",
"tier_label": "结构",
"value": true
},
{
"decision_basis": {
"decision_ref": "HR-15",
"label": "裁定",
"quote": "改为读 cfg['watchlist']['blacklist_block_buy'|'blacklist_force_liquidate']['default']",
"rationale": "HR-15 裁定该开关不再写死、改读 config 默认值（HR-30 只推迟了它的验证，不改取值）；裁定原文：「改为读 cfg['watchlist']['blacklist_block_buy'|'blacklist_force_liquidate']['default']」",
"recorded": true,
"sources": [
"state/params_lineage.json",
"accept/params.yaml"
],
"status": "ruling"
},
"desc": "黑名单是否强制清仓（§七 禁止项 7 点名字段）。默认 false = 永不清仓；置 true 属人工勾选的极端操作，须单独留痕",
"disp": "关",
"editable": true,
"flags": [],
"impact": {
"inferred": true,
"lower": "",
"raise": "",
"result": "",
"src": "d/config.yaml#watchlist.blacklist_force_liquidate"
},
"key": "blacklist_force_liquidate",
"kind": "structural",
"kind_label": "结构参数",
"line": 239,
"locked": false,
"locked_value": null,
"path": "watchlist.blacklist_force_liquidate",
"range": [
true,
false
],
"section": "watchlist",
"tier": "struct",
"tier_label": "结构",
"value": false
}
],
"key": "watchlist",
"title": "六、观察名单"
},
{
"items": [
{
"decision_basis": {
"decision_ref": "desc:d/config.yaml",
"label": "真源口径说明",
"quote": "desc:d/config.yaml",
"rationale": "真源取值口径说明（非 HR/DR/W 裁定）——取值口径：策略健康度 H_strategy（第 6b 步乘入，**不进 S_final**）。W6 策略健康度未接，1.0 = 中性不折减；接上后按 W6 证据下调，禁止拍脑袋；依据真源文件：d/config.yaml 的 desc；依据分类：doc（params_six_fields.json 真源）",
"recorded": true,
"sources": [
"state/params_lineage.json",
"accept/params.yaml",
"state/params_six_fields.json"
],
"status": "documented"
},
"desc": "策略健康度 H_strategy（第 6b 步乘入，**不进 S_final**）。W6 策略健康度未接，1.0 = 中性不折减；接上后按 W6 证据下调，禁止拍脑袋",
"disp": "1",
"editable": true,
"flags": [
"placeholder"
],
"impact": {
"inferred": false,
"lower": "策略病重时自动缩仓，收益与风险同时下降",
"raise": "策略健康度中性偏好，回撤中的策略仍被允许满仓",
"result": "当前 1.0 是占位（W6 未接），接上后按证据下调，禁止拍脑袋",
"src": "d/config.yaml#health.h_strategy"
},
"key": "h_strategy",
"kind": "structural",
"kind_label": "结构参数",
"line": 247,
"locked": false,
"locked_value": null,
"path": "health.h_strategy",
"range": [
0.0,
1.0
],
"section": "health",
"tier": "struct",
"tier_label": "结构",
"value": 1.0
},
{
"decision_basis": {
"decision_ref": "desc:d/config.yaml",
"label": "真源口径说明",
"quote": "desc:d/config.yaml",
"rationale": "真源取值口径说明（非 HR/DR/W 裁定）——取值口径：择时健康度 H_regime（第 6b 步乘入）。W6 未接，1.0 = 中性占位；依据真源文件：d/config.yaml 的 desc；依据分类：doc（params_six_fields.json 真源）",
"recorded": true,
"sources": [
"state/params_lineage.json",
"accept/params.yaml",
"state/params_six_fields.json"
],
"status": "documented"
},
"desc": "择时健康度 H_regime（第 6b 步乘入）。W6 未接，1.0 = 中性占位",
"disp": "1",
"editable": true,
"flags": [
"placeholder"
],
"impact": {
"inferred": true,
"lower": "",
"raise": "",
"result": "",
"src": "d/config.yaml#health.h_regime"
},
"key": "h_regime",
"kind": "structural",
"kind_label": "结构参数",
"line": 253,
"locked": false,
"locked_value": null,
"path": "health.h_regime",
"range": [
0.0,
1.0
],
"section": "health",
"tier": "struct",
"tier_label": "结构",
"value": 1.0
}
],
"key": "health",
"title": "七、健康度"
},
{
"items": [
{
"decision_basis": {
"decision_ref": "39-参数主表 #F_total（05-提示词/P-D-风控网关.md；现行值 min(所有启用的 F_i)，dry 期强制 1.0）；P-D-风控网关 §八；契约 §八",
"label": "真源口径说明",
"quote": "39-参数主表 #F_total（05-提示词/P-D-风控网关.md；现行值 min(所有启用的 F_i)，dry 期强制 1.0）；P-D-风控网关 §八；契约 §八",
"rationale": "真源取值口径说明（非 HR/DR/W 裁定）——取值口径：F_total 合成规则。**硬锁 min**，禁止连乘、禁止按顺序截断、禁止设下限（P-D §八 第 2 条）；依据契约条款：39-参数主表 #F_total（05-提示词/P-D-风控网关.md；现行值 min(所有启用的 F_i)，dry 期强制 1.0）；P-D-风控网关 §八；契约 §八；依据分类：master（params_six_fields.json 真源）",
"recorded": true,
"sources": [
"state/params_lineage.json",
"accept/params.yaml",
"state/params_six_fields.json"
],
"status": "documented"
},
"desc": "F_total 合成规则。**硬锁 min**，禁止连乘、禁止按顺序截断、禁止设下限（P-D §八 第 2 条）",
"disp": "min",
"editable": true,
"flags": [],
"impact": {
"inferred": true,
"lower": "",
"raise": "",
"result": "",
"src": "d/config.yaml#f_factors.total_rule"
},
"key": "total_rule",
"kind": "structural",
"kind_label": "结构参数",
"line": 262,
"locked": false,
"locked_value": null,
"path": "f_factors.total_rule",
"range": [
"min"
],
"section": "f_factors",
"tier": "struct",
"tier_label": "结构",
"value": "min"
},
{
"decision_basis": {
"decision_ref": "desc:d/config.yaml",
"label": "真源口径说明",
"quote": "desc:d/config.yaml",
"rationale": "真源取值口径说明（非 HR/DR/W 裁定）——取值口径：F 因子每日结果路径（compute.py 产出），scores 从这里取当日 f_total / f_raw；依据真源文件：d/config.yaml 的 desc；依据分类：doc（params_six_fields.json 真源）",
"recorded": true,
"sources": [
"state/params_lineage.json",
"accept/params.yaml",
"state/params_six_fields.json"
],
"status": "documented"
},
"desc": "F 因子每日结果路径（compute.py 产出），scores 从这里取当日 f_total / f_raw",
"disp": "d/out/f_daily.parquet",
"editable": true,
"flags": [],
"impact": {
"inferred": true,
"lower": "",
"raise": "",
"result": "",
"src": "d/config.yaml#f_factors.f_daily_path"
},
"key": "f_daily_path",
"kind": "structural",
"kind_label": "结构参数",
"line": 267,
"locked": false,
"locked_value": null,
"path": "f_factors.f_daily_path",
"range": [
"d/out/f_daily.parquet"
],
"section": "f_factors",
"tier": "struct",
"tier_label": "结构",
"value": "d/out/f_daily.parquet"
},
{
"decision_basis": {
"decision_ref": "desc:d/config.yaml",
"label": "真源口径说明",
"quote": "desc:d/config.yaml",
"rationale": "真源取值口径说明（非 HR/DR/W 裁定）——取值口径：f_daily 输出多少交易日。**临时值 300**（够 250 日分位 + 50 缓冲）；全历史（约 1900 日）另行作为独立后台任务，不应改这里来跑全量；依据真源文件：d/config.yaml 的 desc；依据分类：doc（params_six_fields.json 真源）",
"recorded": true,
"sources": [
"state/params_lineage.json",
"accept/params.yaml",
"state/params_six_fields.json"
],
"status": "documented"
},
"desc": "f_daily 输出多少交易日。**临时值 300**（够 250 日分位 + 50 缓冲）；全历史（约 1900 日）另行作为独立后台任务，不应改这里来跑全量",
"disp": "300",
"editable": true,
"flags": [
"temporary"
],
"impact": {
"inferred": false,
"lower": "窗口不够会让分位长期不可用（250 日不足）",
"raise": "f_daily 覆盖更多交易日，250 日分位更稳，但跑批更久",
"result": "临时值 300（够 250 日分位 + 50 缓冲）；全历史另跑后台任务",
"src": "d/config.yaml#f_factors.daily_days"
},
"key": "daily_days",
"kind": "structural",
"kind_label": "结构参数",
"line": 272,
"locked": false,
"locked_value": null,
"path": "f_factors.daily_days",
"range": [
60,
3000
],
"section": "f_factors",
"tier": "struct",
"tier_label": "结构",
"value": 300
}
],
"key": "f_factors",
"title": "八、F 因子落盘"
},
{
"items": [
{
"decision_basis": {
"decision_ref": "契约·P-D §五",
"label": "契约锁定",
"quote": "desc:d/config.yaml",
"rationale": "值由契约钉死（desc:d/config.yaml）；契约条款 P-D §五 + d/config.yaml locked=true；改这个值不是调参，是改契约口径：须先改契约条款并重走评审，台账才会跟着变",
"recorded": true,
"sources": [
"state/params_lineage.json",
"accept/params.yaml"
],
"status": "contract"
},
"desc": "**公式常数**：单日 z = (x − μ60) / σ60 的 μ/σ 窗口（天）。改它 = 换公式",
"disp": "60",
"editable": false,
"flags": [],
"impact": {
"inferred": true,
"lower": "",
"raise": "",
"result": "",
"src": "d/config.yaml#anomaly.z_window"
},
"key": "z_window",
"kind": "formula_constant",
"kind_label": "公式常数",
"line": 281,
"locked": true,
"locked_value": 60,
"path": "anomaly.z_window",
"range": [
20,
250
],
"section": "anomaly",
"tier": "locked",
"tier_label": "锁定",
"value": 60
},
{
"decision_basis": {
"decision_ref": "desc:d/config.yaml",
"label": "真源口径说明",
"quote": "desc:d/config.yaml",
"rationale": "真源取值口径说明（非 HR/DR/W 裁定）——取值口径：|z| ≥ 此值 → 触发 single（单日突变）。**触发阈值**：dry 期可用真实序列校准误报率；依据真源文件：d/config.yaml 的 desc；依据分类：doc（params_six_fields.json 真源）",
"recorded": true,
"sources": [
"state/params_lineage.json",
"accept/params.yaml",
"state/params_six_fields.json"
],
"status": "documented"
},
"desc": "|z| ≥ 此值 → 触发 single（单日突变）。**触发阈值**：dry 期可用真实序列校准误报率",
"disp": "3",
"editable": true,
"flags": [],
"impact": {
"inferred": false,
"lower": "更敏感，dry 期会被大量假信号淹没",
"raise": "单日突变更难触发，误报下降、漏报上升",
"result": "|z| ≥ 此值触发 single；dry 期可用真实序列校准误报率",
"src": "d/config.yaml#anomaly.z_threshold"
},
"key": "z_threshold",
"kind": "threshold",
"kind_label": "触发阈值",
"line": 288,
"locked": false,
"locked_value": null,
"path": "anomaly.z_threshold",
"range": [
1.5,
10.0
],
"section": "anomaly",
"tier": "tunable",
"tier_label": "可校准",
"value": 3.0
},
{
"decision_basis": {
"decision_ref": "契约·P-D §五",
"label": "契约锁定",
"quote": "desc:d/config.yaml",
"rationale": "值由契约钉死（desc:d/config.yaml）；契约条款 P-D §五 + d/config.yaml locked=true；改这个值不是调参，是改契约口径：须先改契约条款并重走评审，台账才会跟着变",
"recorded": true,
"sources": [
"state/params_lineage.json",
"accept/params.yaml"
],
"status": "contract"
},
"desc": "**公式常数**：CUSUM 参考值 k，CUSUM_t = max(0, CUSUM_(t−1) + z_t − 0.5)。改它 = 换公式",
"disp": "0.5",
"editable": false,
"flags": [],
"impact": {
"inferred": true,
"lower": "",
"raise": "",
"result": "",
"src": "d/config.yaml#anomaly.cusum_k"
},
"key": "cusum_k",
"kind": "formula_constant",
"kind_label": "公式常数",
"line": 293,
"locked": true,
"locked_value": 0.5,
"path": "anomaly.cusum_k",
"range": [
0.0,
3.0
],
"section": "anomaly",
"tier": "locked",
"tier_label": "锁定",
"value": 0.5
},
{
"decision_basis": {
"decision_ref": "desc:d/config.yaml",
"label": "真源口径说明",
"quote": "desc:d/config.yaml",
"rationale": "真源取值口径说明（非 HR/DR/W 裁定）——取值口径：CUSUM ≥ 此值 → 触发 cusum（持续漂移）。**触发阈值**（公式原值），dry 期可校准；依据真源文件：d/config.yaml 的 desc；依据分类：doc（params_six_fields.json 真源）",
"recorded": true,
"sources": [
"state/params_lineage.json",
"accept/params.yaml",
"state/params_six_fields.json"
],
"status": "documented"
},
"desc": "CUSUM ≥ 此值 → 触发 cusum（持续漂移）。**触发阈值**（公式原值），dry 期可校准",
"disp": "4",
"editable": true,
"flags": [],
"impact": {
"inferred": false,
"lower": "轻微漂移就报警，噪音上升",
"raise": "持续漂移更难触发（要累积更久）",
"result": "CUSUM ≥ 此值触发 cusum；触发阈值，dry 期可校准",
"src": "d/config.yaml#anomaly.cusum_h"
},
"key": "cusum_h",
"kind": "threshold",
"kind_label": "触发阈值",
"line": 300,
"locked": false,
"locked_value": null,
"path": "anomaly.cusum_h",
"range": [
1.0,
20.0
],
"section": "anomaly",
"tier": "tunable",
"tier_label": "可校准",
"value": 4.0
},
{
"decision_basis": {
"decision_ref": "契约·P-D §五",
"label": "契约锁定",
"quote": "desc:d/config.yaml",
"rationale": "值由契约钉死（desc:d/config.yaml）；契约条款 P-D §五 + d/config.yaml locked=true；改这个值不是调参，是改契约口径：须先改契约条款并重走评审，台账才会跟着变",
"recorded": true,
"sources": [
"state/params_lineage.json",
"accept/params.yaml"
],
"status": "contract"
},
"desc": "**公式常数**：N 日累积的 N（(x_t/x_(t−N) − 1)/(σ_daily·√N)）。任务卡 §5.1 只写「N 日累积」未给 N，此值按 §5.2 极慢档 20 取，标 assumed",
"disp": "20",
"editable": false,
"flags": [
"assumed"
],
"impact": {
"inferred": true,
"lower": "",
"raise": "",
"result": "",
"src": "d/config.yaml#anomaly.drift_n"
},
"key": "drift_n",
"kind": "formula_constant",
"kind_label": "公式常数",
"line": 305,
"locked": true,
"locked_value": 20,
"path": "anomaly.drift_n",
"range": [
5,
120
],
"section": "anomaly",
"tier": "locked",
"tier_label": "锁定",
"value": 20
},
{
"decision_basis": {
"decision_ref": "desc:d/config.yaml",
"label": "真源口径说明",
"quote": "desc:d/config.yaml",
"rationale": "真源取值口径说明（非 HR/DR/W 裁定）——取值口径：N 日累积 ≥ 此值 → 触发 drift。**触发阈值**，dry 期可校准；依据真源文件：d/config.yaml 的 desc；依据分类：doc（params_six_fields.json 真源）",
"recorded": true,
"sources": [
"state/params_lineage.json",
"accept/params.yaml",
"state/params_six_fields.json"
],
"status": "documented"
},
"desc": "N 日累积 ≥ 此值 → 触发 drift。**触发阈值**，dry 期可校准",
"disp": "3",
"editable": true,
"flags": [],
"impact": {
"inferred": false,
"lower": "慢漂移也报警",
"raise": "N 日累积更难触发",
"result": "N 日累积 ≥ 此值触发 drift",
"src": "d/config.yaml#anomaly.drift_threshold"
},
"key": "drift_threshold",
"kind": "threshold",
"kind_label": "触发阈值",
"line": 313,
"locked": false,
"locked_value": null,
"path": "anomaly.drift_threshold",
"range": [
1.5,
10.0
],
"section": "anomaly",
"tier": "tunable",
"tier_label": "可校准",
"value": 3.0
},
{
"decision_basis": {
"decision_ref": "P0-公共宪法 §2 第 22 项",
"label": "真源口径说明",
"quote": "P0-公共宪法 §2 第 22 项",
"rationale": "真源取值口径说明（非 HR/DR/W 裁定）——取值口径：快档 tracking 天数（P0 第 22 项）：原油/商品期货、北向、涨跌家数、热点情绪、全市场成交额；依据契约条款：P0-公共宪法 §2 第 22 项；依据分类：constitution（params_six_fields.json 真源）",
"recorded": true,
"sources": [
"state/params_lineage.json",
"accept/params.yaml",
"state/params_six_fields.json"
],
"status": "documented"
},
"desc": "快档 tracking 天数（P0 第 22 项）：原油/商品期货、北向、涨跌家数、热点情绪、全市场成交额",
"disp": "3",
"editable": true,
"flags": [],
"impact": {
"inferred": true,
"lower": "",
"raise": "",
"result": "",
"src": "d/config.yaml#anomaly.tracking_fast"
},
"key": "tracking_fast",
"kind": "structural",
"kind_label": "结构参数",
"line": 318,
"locked": false,
"locked_value": null,
"path": "anomaly.tracking_fast",
"range": [
1,
60
],
"section": "anomaly",
"tier": "struct",
"tier_label": "结构",
"value": 3
},
{
"decision_basis": {
"decision_ref": "desc:d/config.yaml",
"label": "真源口径说明",
"quote": "desc:d/config.yaml",
"rationale": "真源取值口径说明（非 HR/DR/W 裁定）——取值口径：中档 tracking 天数：VIX/期权 IV、新闻密度、ETF 份额、基差、ETF 成交额；依据真源文件：d/config.yaml 的 desc；依据分类：doc（params_six_fields.json 真源）",
"recorded": true,
"sources": [
"state/params_lineage.json",
"accept/params.yaml",
"state/params_six_fields.json"
],
"status": "documented"
},
"desc": "中档 tracking 天数：VIX/期权 IV、新闻密度、ETF 份额、基差、ETF 成交额",
"disp": "5",
"editable": true,
"flags": [],
"impact": {
"inferred": true,
"lower": "",
"raise": "",
"result": "",
"src": "d/config.yaml#anomaly.tracking_mid"
},
"key": "tracking_mid",
"kind": "structural",
"kind_label": "结构参数",
"line": 323,
"locked": false,
"locked_value": null,
"path": "anomaly.tracking_mid",
"range": [
1,
60
],
"section": "anomaly",
"tier": "struct",
"tier_label": "结构",
"value": 5
},
{
"decision_basis": {
"decision_ref": "desc:d/config.yaml",
"label": "真源口径说明",
"quote": "desc:d/config.yaml",
"rationale": "真源取值口径说明（非 HR/DR/W 裁定）——取值口径：慢档 tracking 天数：汇率、10Y 国债、DR007、信用利差、指数估值；依据真源文件：d/config.yaml 的 desc；依据分类：doc（params_six_fields.json 真源）",
"recorded": true,
"sources": [
"state/params_lineage.json",
"accept/params.yaml",
"state/params_six_fields.json"
],
"status": "documented"
},
"desc": "慢档 tracking 天数：汇率、10Y 国债、DR007、信用利差、指数估值",
"disp": "10",
"editable": true,
"flags": [],
"impact": {
"inferred": true,
"lower": "",
"raise": "",
"result": "",
"src": "d/config.yaml#anomaly.tracking_slow"
},
"key": "tracking_slow",
"kind": "structural",
"kind_label": "结构参数",
"line": 328,
"locked": false,
"locked_value": null,
"path": "anomaly.tracking_slow",
"range": [
1,
60
],
"section": "anomaly",
"tier": "struct",
"tier_label": "结构",
"value": 10
},
{
"decision_basis": {
"decision_ref": "desc:d/config.yaml",
"label": "真源口径说明",
"quote": "desc:d/config.yaml",
"rationale": "真源取值口径说明（非 HR/DR/W 裁定）——取值口径：极慢档 tracking 天数：社融、PMI、LPR、季报；依据真源文件：d/config.yaml 的 desc；依据分类：doc（params_six_fields.json 真源）",
"recorded": true,
"sources": [
"state/params_lineage.json",
"accept/params.yaml",
"state/params_six_fields.json"
],
"status": "documented"
},
"desc": "极慢档 tracking 天数：社融、PMI、LPR、季报",
"disp": "20",
"editable": true,
"flags": [],
"impact": {
"inferred": true,
"lower": "",
"raise": "",
"result": "",
"src": "d/config.yaml#anomaly.tracking_very_slow"
},
"key": "tracking_very_slow",
"kind": "structural",
"kind_label": "结构参数",
"line": 333,
"locked": false,
"locked_value": null,
"path": "anomaly.tracking_very_slow",
"range": [
1,
60
],
"section": "anomaly",
"tier": "struct",
"tier_label": "结构",
"value": 20
},
{
"decision_basis": {
"decision_ref": "HR-15",
"label": "裁定",
"quote": "anomaly.sources_registry 改读 config（默认 34 源 vs 指到探测文件 1 源）",
"rationale": "HR-15 裁定改读 config，34 源是裁定里写明的默认值；裁定原文：「anomaly.sources_registry 改读 config（默认 34 源 vs 指到探测文件 1 源）」",
"recorded": true,
"sources": [
"state/params_lineage.json",
"accept/params.yaml"
],
"status": "ruling"
},
"desc": "34 源登记表（每源 tracking_days 已写在这里，anomaly 只读不改）",
"disp": "d/sources/registry.yaml",
"editable": true,
"flags": [],
"impact": {
"inferred": true,
"lower": "",
"raise": "",
"result": "",
"src": "d/config.yaml#anomaly.sources_registry"
},
"key": "sources_registry",
"kind": "structural",
"kind_label": "结构参数",
"line": 338,
"locked": false,
"locked_value": null,
"path": "anomaly.sources_registry",
"range": [
"d/sources/registry.yaml"
],
"section": "anomaly",
"tier": "struct",
"tier_label": "结构",
"value": "d/sources/registry.yaml"
}
],
"key": "anomaly",
"title": "九、突变检测"
},
{
"items": [
{
"decision_basis": {
"decision_ref": "desc:d/config.yaml",
"label": "真源口径说明",
"quote": "desc:d/config.yaml",
"rationale": "真源取值口径说明（非 HR/DR/W 裁定）——取值口径：ETF 日线数据源（基础）。正式集到 2023-12-29（712,503 行）；as_of 超出时 trading_dates 自动切 full_archive（到 2026-11-13），当日仍缺再由；依据真源文件：d/config.yaml 的 desc；依据分类：doc（params_six_fields.json 真源）",
"recorded": true,
"sources": [
"state/params_lineage.json",
"accept/params.yaml",
"state/params_six_fields.json"
],
"status": "documented"
},
"desc": "ETF 日线数据源（基础）。正式集到 2023-12-29（712,503 行）；as_of 超出时 trading_dates 自动切 full_archive（到 2026-11-13），当日仍缺再由 fetch_day 补到 d/data/daily_ext/。补行**绝不写回** data/etf_daily*.parquet（sha256 已冻结）",
"disp": "data/etf_daily.parquet",
"editable": true,
"flags": [],
"impact": {
"inferred": true,
"lower": "",
"raise": "",
"result": "",
"src": "d/config.yaml#data.etf_daily_path"
},
"key": "etf_daily_path",
"kind": "structural",
"kind_label": "结构参数",
"line": 346,
"locked": false,
"locked_value": null,
"path": "data.etf_daily_path",
"range": [
"data/etf_daily.parquet",
"data/etf_daily_full_archive.parquet"
],
"section": "data",
"tier": "struct",
"tier_label": "结构",
"value": "data/etf_daily.parquet"
}
],
"key": "data",
"title": "十、数据源"
},
{
"items": [
{
"decision_basis": {
"decision_ref": "P0-公共宪法 §0",
"label": "真源口径说明",
"quote": "P0-公共宪法 §0",
"rationale": "真源取值口径说明（非 HR/DR/W 裁定）——取值口径：产物目录（相对 quant/）。所有产物必须写在工作根内（P0 §0 第 4 条）；依据契约条款：P0-公共宪法 §0；依据分类：constitution（params_six_fields.json 真源）",
"recorded": true,
"sources": [
"state/params_lineage.json",
"accept/params.yaml",
"state/params_six_fields.json"
],
"status": "documented"
},
"desc": "产物目录（相对 quant/）。所有产物必须写在工作根内（P0 §0 第 4 条）",
"disp": "d/out",
"editable": true,
"flags": [],
"impact": {
"inferred": true,
"lower": "",
"raise": "",
"result": "",
"src": "d/config.yaml#io.out_dir"
},
"key": "out_dir",
"kind": "structural",
"kind_label": "结构参数",
"line": 354,
"locked": false,
"locked_value": null,
"path": "io.out_dir",
"range": [
"d/out"
],
"section": "io",
"tier": "struct",
"tier_label": "结构",
"value": "d/out"
},
{
"decision_basis": {
"decision_ref": "desc:d/config.yaml",
"label": "真源口径说明",
"quote": "desc:d/config.yaml",
"rationale": "真源取值口径说明（非 HR/DR/W 裁定）——取值口径：分值文件前缀 → scores_YYYYMMDD.parquet；依据真源文件：d/config.yaml 的 desc；依据分类：doc（params_six_fields.json 真源）",
"recorded": true,
"sources": [
"state/params_lineage.json",
"accept/params.yaml",
"state/params_six_fields.json"
],
"status": "documented"
},
"desc": "分值文件前缀 → scores_YYYYMMDD.parquet",
"disp": "scores_",
"editable": true,
"flags": [],
"impact": {
"inferred": true,
"lower": "",
"raise": "",
"result": "",
"src": "d/config.yaml#io.scores_prefix"
},
"key": "scores_prefix",
"kind": "structural",
"kind_label": "结构参数",
"line": 359,
"locked": false,
"locked_value": null,
"path": "io.scores_prefix",
"range": [
"scores_"
],
"section": "io",
"tier": "struct",
"tier_label": "结构",
"value": "scores_"
},
{
"decision_basis": {
"decision_ref": "desc:d/config.yaml",
"label": "真源口径说明",
"quote": "desc:d/config.yaml",
"rationale": "真源取值口径说明（非 HR/DR/W 裁定）——取值口径：指令表前缀 → orders_YYYYMMDD.csv；依据真源文件：d/config.yaml 的 desc；依据分类：doc（params_six_fields.json 真源）",
"recorded": true,
"sources": [
"state/params_lineage.json",
"accept/params.yaml",
"state/params_six_fields.json"
],
"status": "documented"
},
"desc": "指令表前缀 → orders_YYYYMMDD.csv",
"disp": "orders_",
"editable": true,
"flags": [],
"impact": {
"inferred": true,
"lower": "",
"raise": "",
"result": "",
"src": "d/config.yaml#io.orders_prefix"
},
"key": "orders_prefix",
"kind": "structural",
"kind_label": "结构参数",
"line": 364,
"locked": false,
"locked_value": null,
"path": "io.orders_prefix",
"range": [
"orders_"
],
"section": "io",
"tier": "struct",
"tier_label": "结构",
"value": "orders_"
},
{
"decision_basis": {
"decision_ref": "desc:d/config.yaml",
"label": "真源口径说明",
"quote": "desc:d/config.yaml",
"rationale": "真源取值口径说明（非 HR/DR/W 裁定）——取值口径：告警文件前缀 → alerts_YYYYMMDD.json；依据真源文件：d/config.yaml 的 desc；依据分类：doc（params_six_fields.json 真源）",
"recorded": true,
"sources": [
"state/params_lineage.json",
"accept/params.yaml",
"state/params_six_fields.json"
],
"status": "documented"
},
"desc": "告警文件前缀 → alerts_YYYYMMDD.json",
"disp": "alerts_",
"editable": true,
"flags": [],
"impact": {
"inferred": true,
"lower": "",
"raise": "",
"result": "",
"src": "d/config.yaml#io.alerts_prefix"
},
"key": "alerts_prefix",
"kind": "structural",
"kind_label": "结构参数",
"line": 369,
"locked": false,
"locked_value": null,
"path": "io.alerts_prefix",
"range": [
"alerts_"
],
"section": "io",
"tier": "struct",
"tier_label": "结构",
"value": "alerts_"
}
],
"key": "io",
"title": "十一、产物路径"
},
{
"items": [
{
"decision_basis": {
"decision_ref": "契约·P0（参数表 desc 提到 P0，未标具体项号）",
"label": "契约锁定",
"quote": "desc:d/config.yaml",
"rationale": "值由契约钉死（desc:d/config.yaml）；契约条款 P0（参数表 desc 提到 P0，未标具体项号） + d/config.yaml locked=true；改这个值不是调参，是改契约口径：须先改契约条款并重走评审，台账才会跟着变",
"recorded": true,
"sources": [
"state/params_lineage.json",
"accept/params.yaml"
],
"status": "contract"
},
"desc": "双边佣金费率（成交额 × 此值，与券商最低佣金取大）。改它 = 改所有历史回测的净收益，需重走 P0",
"disp": "0.0003",
"editable": false,
"flags": [],
"impact": {
"inferred": true,
"lower": "",
"raise": "",
"result": "",
"src": "d/config.yaml#cost.COMMISSION_RATE"
},
"key": "COMMISSION_RATE",
"kind": "structural",
"kind_label": "结构参数",
"line": 379,
"locked": true,
"locked_value": 0.0003,
"path": "cost.COMMISSION_RATE",
"range": [
0.0,
0.01
],
"section": "cost",
"tier": "locked",
"tier_label": "锁定",
"value": 0.0003
},
{
"decision_basis": {
"decision_ref": "契约·P0（参数表 desc 提到 P0，未标具体项号）",
"label": "契约锁定",
"quote": "desc:d/config.yaml",
"rationale": "值由契约钉死（desc:d/config.yaml）；契约条款 P0（参数表 desc 提到 P0，未标具体项号） + d/config.yaml locked=true；改这个值不是调参，是改契约口径：须先改契约条款并重走评审，台账才会跟着变",
"recorded": true,
"sources": [
"state/params_lineage.json",
"accept/params.yaml"
],
"status": "contract"
},
"desc": "滑点（tick 数，买入上滑 / 卖出下滑）。1 tick = 0.001 元。改它 = 改所有成交价，需重走 P0",
"disp": "1",
"editable": false,
"flags": [],
"impact": {
"inferred": true,
"lower": "",
"raise": "",
"result": "",
"src": "d/config.yaml#cost.SLIPPAGE_TICKS"
},
"key": "SLIPPAGE_TICKS",
"kind": "structural",
"kind_label": "结构参数",
"line": 386,
"locked": true,
"locked_value": 1,
"path": "cost.SLIPPAGE_TICKS",
"range": [
0,
10
],
"section": "cost",
"tier": "locked",
"tier_label": "锁定",
"value": 1
},
{
"decision_basis": {
"decision_ref": "契约·P0（参数表 desc 提到 P0，未标具体项号）",
"label": "契约锁定",
"quote": "desc:d/config.yaml",
"rationale": "值由契约钉死（desc:d/config.yaml）；契约条款 P0（参数表 desc 提到 P0，未标具体项号） + d/config.yaml locked=true；改这个值不是调参，是改契约口径：须先改契约条款并重走评审，台账才会跟着变",
"recorded": true,
"sources": [
"state/params_lineage.json",
"accept/params.yaml"
],
"status": "contract"
},
"desc": "券商最低佣金（元/笔，佣金不足此值按此值收）。改它 = 改小单成本，需重走 P0",
"disp": "5",
"editable": false,
"flags": [],
"impact": {
"inferred": true,
"lower": "",
"raise": "",
"result": "",
"src": "d/config.yaml#cost.MIN_COMMISSION"
},
"key": "MIN_COMMISSION",
"kind": "structural",
"kind_label": "结构参数",
"line": 393,
"locked": true,
"locked_value": 5.0,
"path": "cost.MIN_COMMISSION",
"range": [
0.0,
50.0
],
"section": "cost",
"tier": "locked",
"tier_label": "锁定",
"value": 5.0
},
{
"decision_basis": {
"decision_ref": "契约·P0（参数表 desc 提到 P0，未标具体项号）",
"label": "契约锁定",
"quote": "契约 §五",
"rationale": "值由契约钉死（契约 §五）；契约条款 P0（参数表 desc 提到 P0，未标具体项号） + d/config.yaml locked=true；改这个值不是调参，是改契约口径：须先改契约条款并重走评审，台账才会跟着变",
"recorded": true,
"sources": [
"state/params_lineage.json",
"accept/params.yaml"
],
"status": "contract"
},
"desc": "纸面记账初始本金（元，P-E §五）。与 chain.total_asset 同值；改它 = 改所有收益率分母，需重走 P0",
"disp": "100000",
"editable": false,
"flags": [],
"impact": {
"inferred": true,
"lower": "",
"raise": "",
"result": "",
"src": "d/config.yaml#cost.INIT_CAPITAL"
},
"key": "INIT_CAPITAL",
"kind": "structural",
"kind_label": "结构参数",
"line": 400,
"locked": true,
"locked_value": 100000.0,
"path": "cost.INIT_CAPITAL",
"range": [
10000.0,
100000000.0
],
"section": "cost",
"tier": "locked",
"tier_label": "锁定",
"value": 100000.0
}
],
"key": "cost",
"title": "十二、执行成本（硬锁·只读）"
}
],
"source": {
"age_hours": 0.0,
"error": null,
"mtime": "2026-12-04T15:44:18+08:00",
"path": "d/config.yaml",
"warning_count": 8,
"warnings": [
"第 119 行无法解析：F 折减乘在哪一层。score=旧口径，F 乘进 S_final（会连带影响 t_low 准入）；",
"第 120 行无法解析：post_cap=新口径，S_final 只含 alpha，F 在单票/总敞口截断**之后**乘到 w_capped 上",
"第 121 行无法解析：为什么需要它：2026-12-02 实测（scripts/shadow_f_compare.py，7 个交易日），",
"第 122 行无法解析：score 口径下 F 从 1.0 打到 0.70 对实际发单**零影响**——因为入选票的 s_final 中位数 0",
"第 123 行无法解析：乘完仍远高于 t_low(0.26) 与单票上限(0.20)，乘数全被 min() 吃掉；被折减踢掉的只是",
"第 124 行无法解析：s_final∈[0.26,0.26/F) 的边缘票，而它们本来就排在 300 名开外、被总敞口门挡住。",
"第 125 行无法解析：post_cap 实测：F=0.90 → 占用资金 −9.8%，F=0.70 → −30%，连续可调、名单不变。",
"第 126 行无法解析：默认 score = **行为零变化**（dry 期 f_total=1.0，两种口径完全等价），切换需人工审批。"
]
},
"summary": {
"editable": 40,
"formula": 6,
"locked": 17,
"placeholder": 2,
"total": 57,
"unset": 1,
"verdict": "读自 d/config.yaml（唯一真源）"
}
},
"endpoint": "admin/params",
"job_id": null,
"job_started_at": null,
"method": "GET",
"ok": true,
"source": "real",
"ts": "2026-12-04 15:47:17"
},
"/api/admin/pipeline": {
"data": {
"as_of": "2026-12-04T15:47:17+08:00",
"chain": "S₀ → 事件 → 名单 → F → 宽度 → 资金流 → S_final → 准入门槛 → 指令表",
"daily_gaps": {
"accepted_days": 6,
"accepted_list": [
"2026-11-20",
"2026-11-26",
"2026-11-27",
"2026-11-28",
"2026-12-03",
"2026-12-04"
],
"checked_days": 10,
"current_streak_ok": 0,
"gap_day_list": [
"2026-11-20",
"2026-11-26",
"2026-11-27",
"2026-11-28",
"2026-12-03",
"2026-12-04"
],
"historical_gap_days": 6,
"note": "历史缺口 6 天（其中已登记接受 6 天）/ 当前连续 0 天九步全 ok；检查 10 个交易日 state。未登记缺口的 0 天（无）。注意：「已登记接受」表示原因可追溯，**不等于缺口不存在**——别把这一行读成「历史是干净的」。",
"src": "state/pipeline/_integrity.json",
"unregistered_gap_days": []
},
"endpoint_summary": {
"partial": 0,
"real": 75,
"stub": 0,
"total": 75
},
"endpoints": [
{
"handler": "post_a_finalize",
"key": "a/finalize",
"method": "POST",
"path": "/api/a/finalize",
"state": "real",
"state_note": "ADAPTERS 已注册"
},
{
"handler": "get_a_form",
"key": "a/form",
"method": "GET",
"path": "/api/a/form",
"state": "real",
"state_note": "ADAPTERS 已注册"
},
{
"handler": "get_a_round",
"key": "a/round",
"method": "GET",
"path": "/api/a/round",
"state": "real",
"state_note": "ADAPTERS 已注册"
},
{
"handler": "post_a_run",
"key": "a/run",
"method": "POST",
"path": "/api/a/run",
"state": "real",
"state_note": "ADAPTERS 已注册"
},
{
"handler": "post_a_stop",
"key": "a/stop",
"method": "POST",
"path": "/api/a/stop",
"state": "real",
"state_note": "ADAPTERS 已注册"
},
{
"handler": "post_a_task",
"key": "a/task",
"method": "POST",
"path": "/api/a/task",
"state": "real",
"state_note": "ADAPTERS 已注册"
},
{
"handler": "get_a_tasks",
"key": "a/tasks",
"method": "GET",
"path": "/api/a/tasks",
"state": "real",
"state_note": "ADAPTERS 已注册"
},
{
"handler": "preflight_all",
"key": "actions/preflight",
"method": "GET",
"path": "/api/actions/preflight",
"state": "real",
"state_note": "ADAPTERS 已注册"
},
{
"handler": "adapt_inspect",
"key": "admin/inspect",
"method": "GET",
"path": "/api/admin/inspect",
"state": "real",
"state_note": "ADAPTERS 已注册"
},
{
"handler": "adapt_params",
"key": "admin/params",
"method": "GET",
"path": "/api/admin/params",
"state": "real",
"state_note": "ADAPTERS 已注册"
},
{
"handler": "apply_preset",
"key": "admin/params/apply",
"method": "POST",
"path": "/api/admin/params/apply",
"state": "real",
"state_note": "ADAPTERS 已注册"
},
{
"handler": "adapt_pipeline",
"key": "admin/pipeline",
"method": "GET",
"path": "/api/admin/pipeline",
"state": "real",
"state_note": "ADAPTERS 已注册"
},
{
"handler": "<lambda>",
"key": "ask",
"method": "GET",
"path": "/api/ask",
"state": "real",
"state_note": "ADAPTERS 已注册"
},
{
"handler": "handle_create",
"key": "ask_create",
"method": "POST",
"path": "/api/ask",
"state": "real",
"state_note": "ADAPTERS 已注册"
},
{
"handler": "post_b_grid",
"key": "b/grid",
"method": "POST",
"path": "/api/b/grid",
"state": "real",
"state_note": "ADAPTERS 已注册"
},
{
"handler": "post_b_package",
"key": "b/package",
"method": "POST",
"path": "/api/b/package",
"state": "real",
"state_note": "ADAPTERS 已注册"
},
{
"handler": "post_b_parse",
"key": "b/parse",
"method": "POST",
"path": "/api/b/parse",
"state": "real",
"state_note": "ADAPTERS 已注册"
},
{
"handler": "get_b_report",
"key": "b/report",
"method": "GET",
"path": "/api/b/report",
"state": "real",
"state_note": "ADAPTERS 已注册"
},
{
"handler": "post_b_translate",
"key": "b/translate",
"method": "POST",
"path": "/api/b/translate",
"state": "real",
"state_note": "ADAPTERS 已注册"
},
{
"handler": "post_b_verify",
"key": "b/verify",
"method": "POST",
"path": "/api/b/verify",
"state": "real",
"state_note": "ADAPTERS 已注册"
},
{
"handler": "post_c_answer",
"key": "c/answer",
"method": "POST",
"path": "/api/c/answer",
"state": "real",
"state_note": "ADAPTERS 已注册"
},
{
"handler": "post_c_draft",
"key": "c/draft",
"method": "POST",
"path": "/api/c/draft",
"state": "real",
"state_note": "ADAPTERS 已注册"
},
{
"handler": "post_c_finalize",
"key": "c/finalize",
"method": "POST",
"path": "/api/c/finalize",
"state": "real",
"state_note": "ADAPTERS 已注册"
},
{
"handler": "post_freeform",
"key": "c/freeform",
"method": "POST",
"path": "/api/c/freeform",
"state": "real",
"state_note": "ADAPTERS 已注册"
},
{
"handler": "post_confirm",
"key": "c/freeform/confirm",
"method": "POST",
"path": "/api/c/freeform/confirm",
"state": "real",
"state_note": "ADAPTERS 已注册"
},
{
"handler": "post_materialize",
"key": "c/freeform/materialize",
"method": "POST",
"path": "/api/c/freeform/materialize",
"state": "real",
"state_note": "ADAPTERS 已注册"
},
{
"handler": "get_methods",
"key": "c/methods",
"method": "GET",
"path": "/api/c/methods",
"state": "real",
"state_note": "ADAPTERS 已注册"
},
{
"handler": "post_c_mode",
"key": "c/mode",
"method": "POST",
"path": "/api/c/mode",
"state": "real",
"state_note": "ADAPTERS 已注册"
},
{
"handler": "get_c_preview",
"key": "c/preview",
"method": "GET",
"path": "/api/c/preview",
"state": "real",
"state_note": "ADAPTERS 已注册"
},
{
"handler": "get_c_template",
"key": "c/template",
"method": "GET",
"path": "/api/c/template",
"state": "real",
"state_note": "ADAPTERS 已注册"
},
{
"handler": "get_c_types",
"key": "c/types",
"method": "GET",
"path": "/api/c/types",
"state": "real",
"state_note": "ADAPTERS 已注册"
},
{
"handler": "get_d_config",
"key": "d/config",
"method": "GET",
"path": "/api/d/config",
"state": "real",
"state_note": "ADAPTERS 已注册"
},
{
"handler": "post_d_config",
"key": "d/config_save",
"method": "POST",
"path": "/api/d/config",
"state": "real",
"state_note": "ADAPTERS 已注册"
},
{
"handler": "get_d_conflicts",
"key": "d/conflicts",
"method": "GET",
"path": "/api/d/conflicts",
"state": "real",
"state_note": "ADAPTERS 已注册"
},
{
"handler": "post_d_liquidate",
"key": "d/liquidate",
"method": "POST",
"path": "/api/d/liquidate",
"state": "real",
"state_note": "ADAPTERS 已注册"
},
{
"handler": "get_d_orders",
"key": "d/orders",
"method": "GET",
"path": "/api/d/orders",
"state": "real",
"state_note": "ADAPTERS 已注册"
},
{
"handler": "post_d_preview",
"key": "d/preview",
"method": "POST",
"path": "/api/d/preview",
"state": "real",
"state_note": "ADAPTERS 已注册"
},
{
"handler": "post_e_approve",
"key": "e/approve",
"method": "POST",
"path": "/api/e/approve",
"state": "real",
"state_note": "ADAPTERS 已注册"
},
{
"handler": "post_e_import",
"key": "e/import",
"method": "POST",
"path": "/api/e/import",
"state": "real",
"state_note": "ADAPTERS 已注册"
},
{
"handler": "get_e_interventions",
"key": "e/interventions",
"method": "GET",
"path": "/api/e/interventions",
"state": "real",
"state_note": "ADAPTERS 已注册"
},
{
"handler": "post_e_lock",
"key": "e/lock",
"method": "POST",
"path": "/api/e/lock",
"state": "real",
"state_note": "ADAPTERS 已注册"
},
{
"handler": "get_e_report",
"key": "e/report",
"method": "GET",
"path": "/api/e/report",
"state": "real",
"state_note": "ADAPTERS 已注册"
},
{
"handler": "chain",
"key": "exposure/chain",
"method": "GET",
"path": "/api/exposure/chain",
"state": "real",
"state_note": "ADAPTERS 已注册"
},
{
"handler": "get_levels",
"key": "exposure/levels",
"method": "GET",
"path": "/api/exposure/levels",
"state": "real",
"state_note": "ADAPTERS 已注册"
},
{
"handler": "analyze",
"key": "factor/analyze",
"method": "GET",
"path": "/api/factor/analyze",
"state": "real",
"state_note": "ADAPTERS 已注册"
},
{
"handler": "series",
"key": "factor/series",
"method": "GET",
"path": "/api/factor/series",
"state": "real",
"state_note": "ADAPTERS 已注册"
},
{
"handler": "api_job_list",
"key": "job",
"method": "GET",
"path": "/api/job",
"state": "real",
"state_note": "ADAPTERS 已注册"
},
{
"handler": "api_job_submit_missing",
"key": "job",
"method": "POST",
"path": "/api/job",
"state": "real",
"state_note": "ADAPTERS 已注册"
},
{
"handler": "get_quality",
"key": "loop/quality",
"method": "GET",
"path": "/api/loop/quality",
"state": "real",
"state_note": "ADAPTERS 已注册"
},
{
"handler": "get_meta_enums",
"key": "meta/enums",
"method": "GET",
"path": "/api/meta/enums",
"state": "real",
"state_note": "ADAPTERS 已注册"
},
{
"handler": "get_meta_health",
"key": "meta/health",
"method": "GET",
"path": "/api/meta/health",
"state": "real",
"state_note": "ADAPTERS 已注册"
},
{
"handler": "get_meta_enums",
"key": "meta/not_wired",
"method": "GET",
"path": "/api/meta/not_wired",
"state": "real",
"state_note": "ADAPTERS 已注册"
},
{
"handler": "get_pipeline",
"key": "mining/pipeline",
"method": "GET",
"path": "/api/mining/pipeline",
"state": "real",
"state_note": "ADAPTERS 已注册"
},
{
"handler": "get_tools",
"key": "mining/tools",
"method": "GET",
"path": "/api/mining/tools",
"state": "real",
"state_note": "ADAPTERS 已注册"
},
{
"handler": "get_overview",
"key": "overview",
"method": "GET",
"path": "/api/overview",
"state": "real",
"state_note": "ADAPTERS 已注册"
},
{
"handler": "get_overview",
"key": "overview/analysis",
"method": "GET",
"path": "/api/overview/analysis",
"state": "real",
"state_note": "ADAPTERS 已注册"
},
{
"handler": "get_overview",
"key": "overview/analysis/request",
"method": "POST",
"path": "/api/overview/analysis/request",
"state": "real",
"state_note": "ADAPTERS 已注册"
},
{
"handler": "post_apply",
"key": "params/apply",
"method": "POST",
"path": "/api/params/apply",
"state": "real",
"state_note": "ADAPTERS 已注册"
},
{
"handler": "post_approve",
"key": "params/approve",
"method": "POST",
"path": "/api/params/approve",
"state": "real",
"state_note": "ADAPTERS 已注册"
},
{
"handler": "get_audit",
"key": "params/audit",
"method": "GET",
"path": "/api/params/audit",
"state": "real",
"state_note": "ADAPTERS 已注册"
},
{
"handler": "get_cutover",
"key": "params/cutover",
"method": "GET",
"path": "/api/params/cutover",
"state": "real",
"state_note": "ADAPTERS 已注册"
},
{
"handler": "post_cutover",
"key": "params/cutover",
"method": "POST",
"path": "/api/params/cutover",
"state": "real",
"state_note": "ADAPTERS 已注册"
},
{
"handler": "get_explain",
"key": "params/explain",
"method": "GET",
"path": "/api/params/explain",
"state": "real",
"state_note": "ADAPTERS 已注册"
},
{
"handler": "get_graph",
"key": "params/graph",
"method": "GET",
"path": "/api/params/graph",
"state": "real",
"state_note": "ADAPTERS 已注册"
},
{
"handler": "post_report",
"key": "params/report",
"method": "POST",
"path": "/api/params/report",
"state": "real",
"state_note": "ADAPTERS 已注册"
},
{
"handler": "get_six",
"key": "params/six",
"method": "GET",
"path": "/api/params/six",
"state": "real",
"state_note": "ADAPTERS 已注册"
},
{
"handler": "get_tiers",
"key": "params/tiers",
"method": "GET",
"path": "/api/params/tiers",
"state": "real",
"state_note": "ADAPTERS 已注册"
},
{
"handler": "get_meta_enums",
"key": "pref",
"method": "GET",
"path": "/api/pref",
"state": "real",
"state_note": "ADAPTERS 已注册"
},
{
"handler": "get_meta_enums",
"key": "pref",
"method": "POST",
"path": "/api/pref",
"state": "real",
"state_note": "ADAPTERS 已注册"
},
{
"handler": "get_latest",
"key": "probes/latest",
"method": "GET",
"path": "/api/probes/latest",
"state": "real",
"state_note": "ADAPTERS 已注册"
},
{
"handler": "fallback_provenance",
"key": "provenance",
"method": "GET",
"path": "/api/provenance",
"state": "real",
"state_note": "ADAPTERS 已注册"
},
{
"handler": "adapt_runs",
"key": "runs",
"method": "GET",
"path": "/api/runs",
"state": "real",
"state_note": "ADAPTERS 已注册"
},
{
"handler": "get_meta_enums",
"key": "theme/list",
"method": "GET",
"path": "/api/theme/list",
"state": "real",
"state_note": "ADAPTERS 已注册"
},
{
"handler": "get_trace",
"key": "trace",
"method": "GET",
"path": "/api/trace",
"state": "real",
"state_note": "ADAPTERS 已注册"
},
{
"handler": "get_runs",
"key": "trace/runs",
"method": "GET",
"path": "/api/trace/runs",
"state": "real",
"state_note": "ADAPTERS 已注册"
}
],
"gap_summary": {
"P0": 0,
"P1": 0,
"P2": 0
},
"gaps": [],
"pages": [
{
"file": "pages/overview.html",
"path": "/"
},
{
"file": "pages/mining.html",
"path": "/a"
},
{
"file": "pages/admin.html",
"path": "/admin"
},
{
"file": "pages/convert.html",
"path": "/b"
},
{
"file": "pages/pitch.html",
"path": "/c"
},
{
"file": "pages/risk.html",
"path": "/d"
},
{
"file": "pages/review.html",
"path": "/e"
},
{
"file": "pages/help.html",
"path": "/help"
},
{
"file": "pages/params.html",
"path": "/params"
},
{
"file": "pages/trace.html",
"path": "/trace"
}
],
"steps": [
{
"checks": [
{
"age_hours": 0.0,
"counts": {},
"exists": true,
"files": null,
"fresh_hours": 720,
"kind": "file",
"label": "信号源配置",
"mtime": "2026-12-04T15:44:18+08:00",
"note": "",
"path": "d/config.yaml",
"rows": null,
"rows_unit": "",
"size_kb": 17.4,
"state": "fresh"
}
],
"headline": "d/config.yaml",
"how": "A/B/C 信号表 或 动量横截面分位占位（config.signal.source）",
"n": 1,
"name": "S₀ 上游信号",
"note": "S₀ 目前写进 scores 的 s0 列，无独立产物文件；source=proxy_momentum_rank 表示仍是占位",
"optional": false,
"state": "ok"
},
{
"checks": [
{
"age_hours": 6.2,
"counts": {},
"exists": true,
"files": 7,
"fresh_hours": 24,
"kind": "newest_parquet",
"label": "事件结果",
"mtime": "2026-12-04T09:35:44+08:00",
"note": "最新 events_20261204.parquet（共 7 个）",
"path": "d/out",
"rows": 20,
"rows_unit": "行",
"size_kb": 16.2,
"state": "fresh"
},
{
"age_hours": 411.8,
"counts": {},
"exists": true,
"files": null,
"fresh_hours": 720,
"kind": "csv",
"label": "人工归簇表",
"mtime": "2026-11-17T11:58:55+08:00",
"note": "",
"path": "d/events/manual.csv",
"rows": 0,
"rows_unit": "行",
"size_kb": 0.1,
"state": "fresh"
}
],
"headline": "20 行 · 最新 events_20261204.parquet（共 7 个）",
"how": "抓取 → 归簇 → 主题折减（cap_ratio / recur_base / daily_base）",
"n": 2,
"name": "事件层 E_score",
"note": "resolve 只读 manual.csv；它为 0 行时 E_score 恒 1.0，这不是 bug 是没喂料",
"optional": false,
"state": "ok"
},
{
"checks": [
{
"age_hours": null,
"counts": {},
"exists": false,
"files": null,
"fresh_hours": 720,
"kind": "csv",
"label": "名单源",
"mtime": null,
"note": "文件不存在",
"path": "d/out/watchlist.csv",
"rows": null,
"rows_unit": "",
"size_kb": null,
"state": "missing"
}
],
"headline": "文件不存在",
"how": "watch_coeff 0.5 折减 / 黑名单 block_buy",
"n": 3,
"name": "观察名单",
"note": "config.watchlist.source=none → watch=1.0、block_buy=false（黑名单永不清仓）",
"optional": true,
"state": "optional"
},
{
"checks": [
{
"age_hours": 6.5,
"counts": {},
"exists": true,
"files": null,
"fresh_hours": 48,
"kind": "parquet",
"label": "因子日频",
"mtime": "2026-12-04T09:15:35+08:00",
"note": "",
"path": "d/out/f_daily.parquet",
"rows": 313,
"rows_unit": "行",
"size_kb": 13.6,
"state": "fresh"
},
{
"age_hours": 0.5,
"counts": {},
"exists": true,
"files": null,
"fresh_hours": 720,
"kind": "file",
"label": "因子注册表",
"mtime": "2026-12-04T15:20:01+08:00",
"note": "",
"path": "d/f/registry.yaml",
"rows": null,
"rows_unit": "",
"size_kb": 9.8,
"state": "fresh"
}
],
"headline": "313 行 · d/out/f_daily.parquet",
"how": "min(启用因子)；dry 期强制 1.0",
"n": 4,
"name": "F_total 因子",
"note": "f_dry_run=true → f_raw 真实值保留，写入 S_final 前被覆盖为 1.0",
"optional": false,
"state": "ok"
},
{
"checks": [
{
"age_hours": 6.7,
"counts": {},
"exists": true,
"files": null,
"fresh_hours": 48,
"kind": "parquet",
"label": "宽度日频",
"mtime": "2026-12-04T09:06:50+08:00",
"note": "",
"path": "d/out/breadth_daily.parquet",
"rows": 331,
"rows_unit": "行",
"size_kb": 12.8,
"state": "fresh"
}
],
"headline": "331 行 · d/out/breadth_daily.parquet",
"how": "涨跌家数、涨跌停、赚钱率（F_breadth / F_limit 的输入）",
"n": 5,
"name": "宽度与情绪",
"note": "",
"optional": false,
"state": "ok"
},
{
"checks": [
{
"age_hours": 6.2,
"counts": {},
"exists": true,
"files": 7,
"fresh_hours": 24,
"kind": "newest_parquet",
"label": "资金流",
"mtime": "2026-12-04T09:35:44+08:00",
"note": "最新 flow_20261204.parquet（共 7 个）",
"path": "d/out",
"rows": 305,
"rows_unit": "行",
"size_kb": 17.2,
"state": "fresh"
}
],
"headline": "305 行 · 最新 flow_20261204.parquet（共 7 个）",
"how": "板块/个股资金流向，供 F_volume 与事件强度参考",
"n": 6,
"name": "资金流",
"note": "",
"optional": false,
"state": "ok"
},
{
"checks": [
{
"age_hours": 6.5,
"counts": {},
"exists": true,
"files": 10,
"fresh_hours": 24,
"kind": "newest_parquet",
"label": "分值表",
"mtime": "2026-12-04T09:16:02+08:00",
"note": "最新 scores_20261203.parquet（共 10 个）",
"path": "d/out",
"rows": 434,
"rows_unit": "行",
"size_kb": 47.4,
"state": "fresh"
}
],
"headline": "434 行 · 最新 scores_20261203.parquet（共 10 个）",
"how": "S₀ × 事件 × 名单 × F → 分值表",
"n": 7,
"name": "S_final 合成",
"note": "控制台只报行数与时间；逐标的分数请到 D 屏看",
"optional": false,
"state": "ok"
},
{
"checks": [
{
"age_hours": 0.1,
"counts": {},
"exists": true,
"files": null,
"fresh_hours": 48,
"kind": "file",
"label": "健康度（进入 6b）",
"mtime": "2026-12-04T15:41:35+08:00",
"note": "",
"path": "e/out/health_report.json",
"rows": null,
"rows_unit": "",
"size_kb": 2.3,
"state": "fresh"
},
{
"age_hours": 0.0,
"counts": {},
"exists": true,
"files": null,
"fresh_hours": 720,
"kind": "file",
"label": "参数",
"mtime": "2026-12-04T15:44:18+08:00",
"note": "",
"path": "d/config.yaml",
"rows": null,
"rows_unit": "",
"size_kb": 17.4,
"state": "fresh"
}
],
"headline": "e/out/health_report.json",
"how": "第 6/6b/7 步：过门槛 → 乘 H → min(max_symbol_pos, 预算)",
"n": 8,
"name": "t_low 准入 + 健康度 + 仓位上限",
"note": "h_strategy / h_regime 当前均 1.0（占位，W6 未接）；t_low=0.26 锁定",
"optional": false,
"state": "ok"
},
{
"checks": [
{
"age_hours": 6.5,
"counts": {
"emitted": 2
},
"exists": true,
"files": 12,
"fresh_hours": 24,
"kind": "newest_csv",
"label": "指令表",
"mtime": "2026-12-04T09:16:02+08:00",
"note": "最新 orders_20261203.csv（共 12 个）",
"path": "d/out",
"rows": 434,
"rows_unit": "行",
"size_kb": 94.6,
"state": "fresh"
}
],
"headline": "434 行 · emitted=2 · 最新 orders_20261203.csv（共 12 个）",
"how": "Top-N 截断 → lot 对齐 → min_order_amount 过滤",
"n": 9,
"name": "指令表",
"note": "",
"optional": false,
"state": "ok"
}
],
"summary": {
"missing": 0,
"ok": 8,
"optional_skipped": 1,
"required": 8,
"stale": 0,
"steps": 9,
"verdict": "九步全部就绪"
}
},
"endpoint": "admin/pipeline",
"job_id": null,
"job_started_at": null,
"method": "GET",
"ok": true,
"source": "real",
"ts": "2026-12-04 15:47:17"
},
"/api/ask": {
"data": {
"intents": [
{
"intent": "overview",
"mode": "deep",
"skill": "brief",
"why": "总览研判要把一堆数字翻成能当天做决定的判断"
},
{
"intent": "risk",
"mode": "fast",
"skill": "ask",
"why": "风控页问的是『这笔能不能过/为什么被拦』，迟到的答案没有价值"
},
{
"intent": "review",
"mode": "standard",
"skill": "ask",
"why": "复盘归因要证据链，但不需要全量推演"
},
{
"intent": "params",
"mode": "deep",
"skill": "ask",
"why": "参数是连锁的，改一个动一串，快答等于害人"
},
{
"intent": "mining",
"mode": "deep",
"skill": "hypothesize",
"why": "因子挖掘要发散后收敛，必须给足思考和轮次"
},
{
"intent": "convert",
"mode": "fast",
"skill": "tdx2dsl",
"why": "公式翻译零发散，想得越久越容易自由发挥"
},
{
"intent": "pitch",
"mode": "standard",
"skill": "nl2strategy",
"why": "转译要读真源、给风险，但不必推演全市场"
},
{
"intent": "admin",
"mode": "fast",
"skill": "ask",
"why": "控制台是排障第一站，要快"
},
{
"intent": "help",
"mode": "fast",
"skill": "ask",
"why": "术语解释不需要翻文件，慢就是错"
}
],
"items": [
{
"client_id": "t-mx8ahnsxs8dj",
"context": {
"filters": {},
"history_total": 3,
"mode": "fast",
"page": "/params",
"session_id": "s-mx3xb9udcewb",
"title": "参数台",
"turn": 4
},
"created_at": "2026-12-04T09:12:56",
"expects": "结论 + 最多 3 条依据；不列备选，不铺陈背景",
"history_turns": 3,
"id": "20261204-091256-d902",
"intent": "params",
"mode": "fast",
"mode_label": "快判",
"profile": {
"depth": 1,
"emphasis": "档位=快判：只给结论 + 最多 3 条依据（文件路径/字段/命令输出）。不列备选、不做长篇推演、不铺陈背景；拿不准就直接说拿不准。",
"maxTurns": 6,
"model": "",
"timeoutMs": 60000
},
"question": "【会话上下文】（会话 s-mx3xb9udcewb · 第 4 轮）\n\n第1轮 问：123e\n第1轮 答：(agent 没有产出文本，可能被中断)\n第2轮 问：1\n第2轮 答：(agent 没有产出文本，可能被中断)\n第3轮 问：1\n第3轮 答：(agent 没有产出文本，可能被中断)\n\n【当前问题】\n介绍一下项目",
"question_raw": "介绍一下项目",
"session_id": "s-mx3xb9udcewb",
"skill": "ask",
"status": "done",
"turn": 4
},
{
"client_id": "t-mx45nojcbvxx",
"context": {
"filters": {},
"history_total": 2,
"mode": "fast",
"page": "/d",
"session_id": "s-mx3xb9udcewb",
"title": "风控网关 · 纳佳量化工作台",
"turn": 3
},
"created_at": "2026-12-01T11:46:34",
"expects": "结论 + 最多 3 条依据；不列备选，不铺陈背景",
"history_turns": 2,
"id": "20261201-114634-4aaa",
"intent": "risk",
"mode": "fast",
"mode_label": "快判",
"profile": {
"depth": 1,
"emphasis": "档位=快判：只给结论 + 最多 3 条依据（文件路径/字段/命令输出）。不列备选、不做长篇推演、不铺陈背景；拿不准就直接说拿不准。",
"maxTurns": 6,
"model": "",
"timeoutMs": 60000
},
"question": "【会话上下文】（会话 s-mx3xb9udcewb · 第 3 轮）\n\n第1轮 问：123e\n第1轮 答：(agent 没有产出文本，可能被中断)\n第2轮 问：1\n第2轮 答：(agent 没有产出文本，可能被中断)\n\n【当前问题】\n1",
"question_raw": "1",
"session_id": "s-mx3xb9udcewb",
"skill": "hypothesize",
"status": "done",
"turn": 3
},
{
"client_id": "t-mx45nhkz8guc",
"context": {
"filters": {},
"history_total": 1,
"mode": "fast",
"page": "/d",
"session_id": "s-mx3xb9udcewb",
"title": "风控网关 · 纳佳量化工作台",
"turn": 2
},
"created_at": "2026-12-01T11:46:25",
"expects": "结论 + 最多 3 条依据；不列备选，不铺陈背景",
"history_turns": 1,
"id": "20261201-114625-ec5c",
"intent": "risk",
"mode": "fast",
"mode_label": "快判",
"profile": {
"depth": 1,
"emphasis": "档位=快判：只给结论 + 最多 3 条依据（文件路径/字段/命令输出）。不列备选、不做长篇推演、不铺陈背景；拿不准就直接说拿不准。",
"maxTurns": 6,
"model": "",
"timeoutMs": 60000
},
"question": "【会话上下文】（会话 s-mx3xb9udcewb · 第 2 轮）\n\n第1轮 问：123e\n第1轮 答：(agent 没有产出文本，可能被中断)\n\n【当前问题】\n1",
"question_raw": "1",
"session_id": "s-mx3xb9udcewb",
"skill": "ask",
"status": "done",
"turn": 2
},
{
"client_id": "t-mx3xbdtvfzj8",
"context": {
"filters": {},
"history_total": 0,
"mode": "fast",
"page": "/a",
"session_id": "s-mx3xb9udcewb",
"title": "因子挖掘 · 纳佳量化工作台",
"turn": 1
},
"created_at": "2026-12-01T11:46:05",
"expects": "结论 + 最多 3 条依据；不列备选，不铺陈背景",
"history_turns": 0,
"id": "20261201-114605-1168",
"intent": "mining",
"mode": "fast",
"mode_label": "快判",
"profile": {
"depth": 1,
"emphasis": "档位=快判：只给结论 + 最多 3 条依据（文件路径/字段/命令输出）。不列备选、不做长篇推演、不铺陈背景；拿不准就直接说拿不准。",
"maxTurns": 6,
"model": "",
"timeoutMs": 60000
},
"question": "123e",
"question_raw": "123e",
"session_id": "s-mx3xb9udcewb",
"skill": "ask",
"status": "done",
"turn": 1
},
{
"context": {
"as_of": "2026-11-16",
"snapshot": {
"as_of": "2026-11-16",
"events": {
"escore": null,
"funnel": {
"candidates": 20,
"clustered": 0,
"themes": 0
},
"items": [
{
"at": "17:31",
"source": "cls",
"title": "财联社11月30日电，据报道，Anthropic正洽谈租赁高盛在韩国的AI数据中心。"
},
{
"at": "17:30",
"source": "cls",
"title": "财联社11月30日电，英国10月M4货币供应年率为4.2%，前值3.9%。"
},
{
"at": "17:27",
"source": "cls",
"title": "潞安环能：控股股东拟增持5000万元至1亿元股份"
},
{
"at": "17:26",
"source": "cls",
"title": "财联社11月30日电，香港交易所信息显示，摩根大通在中际旭创H股的持股比例于11月25日从14.37%降至13.33%。"
},
{
"at": "17:26",
"source": "cls",
"title": "财联社11月30日电，香港交易所信息显示，摩根大通在哔哩哔哩-WH股的持股比例于11月25日从15.14%降至14.77…"
},
{
"at": "17:21",
"source": "cls",
"title": "沪电股份：截至11月30日 已回购3387.9万元公司股份"
},
{
"at": "17:21",
"source": "cls",
"title": "当升科技：拟投资3.04亿元建设年产2000吨固态电解质项目"
},
{
"at": "17:19",
"source": "cls",
"title": "广发证券彦建宇：算力已成为与土地、资本、劳动力并列的通用生产要素"
},
{
"at": "17:18",
"source": "cls",
"title": "财联社11月30日电，肯尼亚11月消费者价格指数同比上涨7.6%，符合市场预期。"
},
{
"at": "17:17",
"source": "cls",
"title": "旧金山联储：美国长期通胀预期趋稳 美联储或无需急于加息应对油价上涨"
},
{
"at": "17:16",
"source": "cls",
"title": "财联社11月30日电，法国10年期国债收益率下跌5个基点至4.65%，为9月25日以来最低水平。"
},
{
"at": "17:16",
"source": "cls",
"title": "【电报解读】工信部等四部门发布生物制造产业发展“十五五”规划！机构预计2030-2040年间合成生物学每年将带来1.8至…"
},
{
"at": "17:15",
"source": "cls",
"title": "海南人工智能产业生态联合创新中心揭牌"
},
{
"at": "17:15",
"source": "cls",
"title": "财联社11月30日电，俄罗斯考虑为数据中心投资者提供税收优惠。"
},
{
"at": "17:13",
"source": "cls",
"title": "财联社11月30日电，俄罗斯正考虑为Yandex和VK提供税收递延政策。"
},
{
"at": "17:12",
"source": "cls",
"title": "韩国国会财政委员会批准电动汽车国产税收抵免法案"
},
{
"at": "17:10",
"source": "cls",
"title": "【风口研报·公司】AI用电+能效升级共振，这家公司非晶带材适配AI数据中心使用场景，同步受益AI芯片电感与固态变压器需求…"
},
{
"at": "17:10",
"source": "cls",
"title": "财联社11月30日电，小米将其在金山软件的持股比例从8.69%提高至10.69%。"
},
{
"at": "17:10",
"source": "cls",
"title": "中国神华：博州项目1号机组通过168小时试运行"
},
{
"at": "17:08",
"source": "cls",
"title": "财联社11月30日电，伦敦金属交易所（LME）数据显示，铝库存减少600吨，铜库存增加7850吨，锌库存减少575吨，锡…"
}
],
"levels": [],
"mode": "candidate_only",
"not_for_escore": true,
"reason": "候选 20 条，人工归簇 0 条 → 无主题参与 E_score（抓取层按设计不猜归簇）（今日无新文件，用 20261130 的产物）；事件层计算失败（ValueError: Invalid isoformat string: '2026--1-1-'）",
"status": "ok"
},
"flow": {
"date_source": "源未提供日期",
"items": [
{
"title": "沪股通 最新 -9.28（15:00，源未标注）"
},
{
"title": "深股通 最新 379.75（09:44，源未标注）"
},
{
"title": "龙虎榜 金螳螂 2.78亿"
},
{
"title": "龙虎榜 利君股份 -7729.88万"
},
{
"title": "龙虎榜 青岛食品 -1112.96万"
},
{
"title": "上证指数 10948.20亿 元"
},
{
"title": "深证综指 12289.24亿 元"
},
{
"title": "两市成交额合计 23237.44亿 元"
}
],
"not_for_escore": false,
"reason": "北向分钟序列按 series 取最新时点、龙虎榜取前 3、成交额全量；共 8 条聚合（今日无新文件，用 20261130 的产物）",
"status": "ok"
},
"freshness": {
"calendar_end": "2026-11-30",
"calendar_expired": false,
"calendar_lag_days": 0,
"calendar_source": "trade_cal",
"checked_at": "2026-11-30T19:56:09",
"evidence": {
"daily_ext": "2026-11-30",
"scores": "2026-11-30",
"strategy": "2026-11-30"
},
"lag_trading_days": 0,
"last_trade_date": "2026-11-30",
"latest_available": "2026-11-30",
"latest_source": "strategy_product",
"message": "可用于当日决策",
"rejects_available": true,
"rejects_count": 0,
"sla_hours": 17,
"status": "ok"
},
"gate": {
"cross_check_checked": 20,
"cross_check_dropped": 0,
"cross_check_fields": [
"close"
],
"cross_check_route": "kline_close_only",
"cross_check_status": "ok",
"data_source": "archive+tdx_today",
"emitted_known": true,
"n_alerts": 8,
"n_orders": 5,
"n_series": 3,
"orders_rows": 437,
"pool_size": 437,
"suspended_removed": 0
},
"market": {
"as_of": "2026-11-30",
"breadth": {
"down": 525,
"flat": 123,
"limit_up": 252,
"total": 5608,
"up": 4960,
"up_ratio": 0.884450784593438,
"zhaban": 65,
"zhaban_ratio": 0.20504731861198738
},
"degraded": [
"F_oil",
"F_fx",
"F_rate",
"F_credit",
"F_vix",
"F_commodity",
"F_north",
"F_margin",
"F_news",
"F_liquid",
"F_share",
"F_valuation",
"F_basis"
],
"f_dry_run": true,
"f_factors": {
"covered": 3,
"items": [
{
"key": "F_volume",
"value": 1.0
},
{
"key": "F_breadth",
"value": 1.0
},
{
"key": "F_limit",
"value": 1.0
}
],
"universe": 16
},
"f_raw": 1.0,
"f_total": 1.0,
"reason": "取自 d/out/breadth_daily.parquet 与 f_daily.parquet 最新行（2026-11-30）",
"status": "ok"
},
"pnl": {
"live": {
"amount": -110.4,
"as_of": "2026-11-16",
"cum_amount": -162.8,
"cum_pct": -0.0016280000000000738,
"equity": 99837.2,
"fee": 70.0,
"init_capital": 100000.0,
"pct": -0.0011045787992909157,
"stale_days": 14,
"trading_days": 4,
"valuation": "mark_to_last"
},
"note": "按最后成交价估值（mark_to_last），非收盘价；无成交日不建净值点",
"reason": "取自 e/e.db 账本复算，最新交易日 2026-11-19（按最后成交价估值）",
"sim": {
"amount": 163.08,
"as_of": "2026-11-19",
"cum_amount": 1740.85,
"cum_pct": 0.01740850000000016,
"equity": 101740.85,
"fee": 1089.35,
"init_capital": 100000.0,
"pct": 0.001605469385673674,
"stale_days": 11,
"trading_days": 69,
"valuation": "mark_to_last"
},
"status": "ok"
},
"strategy": {
"attention": [
{
"account": "sim",
"reasons": [
"已于 2026-11-30T11:03:02+00:00 判 broken，需人工恢复（写 operator 执行 resume）后才回升"
],
"strategy_id": "P20260803-A-0004",
"verdict": "broken"
},
{
"account": "sim",
"reasons": [
"连亏2笔"
],
"strategy_id": "P20260803-B-0002",
"verdict": "watch"
},
{
"account": "sim",
"reasons": [
"连亏4笔"
],
"strategy_id": "P20260803-C-0003",
"verdict": "degraded"
}
],
"live": {
"as_of": "2026-11-16",
"by_verdict": {
"warmup": 2
},
"exposure": 0.0229,
"mdd": -0.001596,
"total": 2
},
"reason": "取自 e/out/health_report.json 与 health_report_live.json",
"sim": {
"as_of": "2026-11-16",
"by_verdict": {
"broken": 1,
"degraded": 1,
"healthy": 1,
"warmup": 2,
"watch": 1
},
"exposure": 0.0225,
"mdd": -0.004492,
"total": 6
},
"status": "ok"
}
},
"snapshot_sha256": "08ff6a1df4a68012",
"source": "overview_brief",
"want_format": [
"verdict",
"risks",
"chances",
"actions",
"confidence",
"missing_data"
]
},
"created_at": "2026-11-30T19:56:09",
"expects": "一段中文分析，结论在前、证据在后；涉及数字必须注明来源字段",
"id": "20261130-195609-aac4",
"intent": "",
"mode": "",
"mode_label": "跟随技能默认",
"profile": null,
"question": "对 2026-11-16 做当日研判。快照数据在 context.snapshot（含 pnl / strategy / market / events / flow / freshness / gate）。\n\n【数据完整性】缺失字段：无\n\n【硬约束】\n1. 数字只许引用快照，不许估算、不许补充快照里没有的数。\n2. 顺序固定：**先说风险**，再说机会。\n3. 以下信号必须写进 risks，一条都不许略过：\n   - freshness.lag_trading_days > 0（数据滞后）\n   - gate.cross_check_status 不是 ok，或 gate.cross_check_dropped > 0\n   - gate.suspended_removed > 0（有标的因停牌被剔除）\n   - gate.cross_check_fields 不含 amount（成交额未对拍）\n4. confidence：缺失字段非空、或数据滞后 >0 时，最高只能给 medium。\n5. missing_data：复述上面缺失字段；没有就空数组。不许为了好看填 high。\n\n【输出】只输出一个 JSON 对象，不要 markdown 代码块、不要前后解释：\n{\"verdict\":\"≤40字结论\",\"risks\":[{\"level\":\"高|中|低\",\"text\":\"...\"}],\"chances\":[{\"level\":\"高|中|低\",\"text\":\"...\"}],\"actions\":[\"...\"],\"confidence\":\"high|medium|low\",\"missing_data\":[]}",
"skill": "brief",
"status": "done"
},
{
"context": {
"as_of": "2026-11-19",
"snapshot": {
"as_of": "2026-11-19",
"events": {
"escore": null,
"funnel": {
"candidates": 20,
"clustered": 0,
"themes": 0
},
"items": [
{
"at": "14:48",
"source": "cls",
"title": "财联社11月19日电，中国台湾地区金管会发布声明，将扩大股市放空限制以稳定股市，11月20日起生效。小财注：台交所加权股…"
},
{
"at": "14:40",
"source": "cls",
"title": "马斯克：此次中国之行还将到访特斯拉上海工厂"
},
{
"at": "14:36",
"source": "cls",
"title": "先锋精科游利：陶瓷加热器将实现量产爬坡 在手订单处于高增长状态"
},
{
"at": "14:35",
"source": "cls",
"title": "中美元首会见结束"
},
{
"at": "14:35",
"source": "cls",
"title": "美股期货短线走高 纳斯达克100指数期货涨1.6%"
},
{
"at": "14:33",
"source": "cls",
"title": "安纳智芯完成新一轮亿元级融资"
},
{
"at": "14:31",
"source": "cls",
"title": "财联社11月19日电，日经225指数收涨0.71%报59444.21点。"
},
{
"at": "14:30",
"source": "cls",
"title": "阿玛尼股权重组：欧莱雅瞄准10%股份 依视路陆逊梯卡同样入局"
},
{
"at": "14:30",
"source": "cls",
"title": "财联社11月19日电，巴克莱将欧洲奢侈品板块评级下调至“减配”评级。"
},
{
"at": "14:30",
"source": "cls",
"title": "财联社11月19日电，巴克莱银行预计，到2027年底，欧洲斯托克600指数将达到725点。"
},
{
"at": "14:27",
"source": "cls",
"title": "11月19日全国农产品批发市场猪肉平均价格为14.71元/公斤 比昨天下降0.9%"
},
{
"at": "14:23",
"source": "cls",
"title": "主力资金监控：计算机板块净流出超51亿"
},
{
"at": "14:23",
"source": "cls",
"title": "纳斯达克100指数期货涨幅一度达到1.5% 至盘中高点"
},
{
"at": "14:22",
"source": "cls",
"title": "【盘中宝】今年来行业涨价潮此起彼伏，全球供给缺口持续拉大，这家公司细分领域形成了自主知识产权核心技术"
},
{
"at": "14:17",
"source": "cls",
"title": "吉林：统筹布局算力基础设施 科学谋划算力设施建设"
},
{
"at": "14:16",
"source": "cls",
"title": "大摩：维持腾讯控股目标价550港元及“增持”评级"
},
{
"at": "14:14",
"source": "cls",
"title": "俄罗斯总统普京：同亚太经济体开展建设性伙伴合作 是俄罗斯的战略方针"
},
{
"at": "14:13",
"source": "cls",
"title": "腾讯控股跌幅扩大至7%"
},
{
"at": "14:10",
"source": "cls",
"title": "财联社11月19日电，日本40年期国债收益率下跌5.0个基点至4.180%。"
},
{
"at": "14:10",
"source": "cls",
"title": "网络安全概念局部异动 国安股份直线涨停"
}
],
"levels": [],
"mode": "candidate_only",
"not_for_escore": true,
"reason": "候选 20 条，人工归簇 0 条 → 无主题参与 E_score（抓取层按设计不猜归簇）（今日无新文件，用 20261119 的产物）；事件层计算失败（ValueError: Invalid isoformat string: '2026--1-1-'）",
"status": "ok"
},
"flow": {
"date_source": "源未提供日期",
"items": [
{
"title": "沪股通 最新 -9.28（15:00，源未标注）"
},
{
"title": "深股通 最新 379.75（09:44，源未标注）"
},
{
"title": "龙虎榜 贝特利 6568.96万"
},
{
"title": "龙虎榜 卡莱特 -3655.70万"
},
{
"title": "龙虎榜 辰奕智能 -2593.44万"
},
{
"title": "上证指数 5928.02亿 元"
},
{
"title": "深证综指 6293.12亿 元"
},
{
"title": "两市成交额合计 12221.13亿 元"
}
],
"not_for_escore": false,
"reason": "北向分钟序列按 series 取最新时点、龙虎榜取前 3、成交额全量；共 8 条聚合（今日无新文件，用 20261119 的产物）",
"status": "ok"
},
"freshness": {
"calendar_source": "trade_cal",
"checked_at": "2026-11-20T16:16:12",
"evidence": {
"daily_ext": "2026-11-19",
"scores": "2026-11-18"
},
"lag_trading_days": 0,
"last_trade_date": "2026-11-19",
"latest_available": "2026-11-19",
"message": "可用于当日决策",
"rejects_available": true,
"rejects_count": 0,
"sla_hours": 17,
"status": "ok"
},
"gate": null,
"market": {
"as_of": "2026-11-18",
"breadth": {
"down": 4136,
"flat": 152,
"limit_up": 47,
"total": 5606,
"up": 1318,
"up_ratio": 0.23510524438102035,
"zhaban": 34,
"zhaban_ratio": 0.41975308641975306
},
"degraded": [
"F_oil",
"F_fx",
"F_rate",
"F_credit",
"F_vix",
"F_commodity",
"F_north",
"F_margin",
"F_news",
"F_liquid",
"F_share",
"F_valuation",
"F_basis"
],
"f_dry_run": true,
"f_factors": {
"covered": 3,
"items": [
{
"key": "F_volume",
"value": 0.9
},
{
"key": "F_breadth",
"value": 0.85
},
{
"key": "F_limit",
"value": 0.9
}
],
"universe": 16
},
"f_raw": 0.85,
"f_total": 1.0,
"reason": "取自 d/out/breadth_daily.parquet 与 f_daily.parquet 最新行（2026-11-18）",
"status": "ok"
},
"pnl": {
"live": {
"amount": -110.4,
"as_of": "2026-11-16",
"cum_amount": -162.8,
"cum_pct": -0.0016280000000000738,
"equity": 99837.2,
"fee": 70.0,
"init_capital": 100000.0,
"pct": -0.0011045787992909157,
"stale_days": 4,
"trading_days": 4,
"valuation": "mark_to_last"
},
"note": "按最后成交价估值（mark_to_last），非收盘价；无成交日不建净值点",
"reason": "取自 e/e.db 账本复算，最新交易日 2026-11-17（按最后成交价估值）",
"sim": {
"amount": -29.89,
"as_of": "2026-11-17",
"cum_amount": 1577.77,
"cum_pct": 0.015777700000000117,
"equity": 101577.77,
"fee": 1059.43,
"init_capital": 100000.0,
"pct": -0.0002941707347654637,
"stale_days": 3,
"trading_days": 68,
"valuation": "mark_to_last"
},
"status": "ok"
},
"strategy": {
"attention": [
{
"account": "sim",
"reasons": [
"已于 2026-11-17T06:58:08+00:00 判 broken，需人工恢复（写 operator 执行 resume）后才回升"
],
"strategy_id": "P20260803-A-0004",
"verdict": "broken"
},
{
"account": "sim",
"reasons": [
"连亏2笔"
],
"strategy_id": "P20260803-B-0002",
"verdict": "watch"
},
{
"account": "sim",
"reasons": [
"连亏4笔"
],
"strategy_id": "P20260803-C-0003",
"verdict": "degraded"
}
],
"live": {
"as_of": "2026-11-16",
"by_verdict": {
"warmup": 2
},
"exposure": 0.0229,
"mdd": -0.001596,
"total": 2
},
"reason": "取自 e/out/health_report.json 与 health_report_live.json",
"sim": {
"as_of": "2026-11-19",
"by_verdict": {
"broken": 1,
"degraded": 1,
"healthy": 2,
"warmup": 2,
"watch": 1
},
"exposure": 1.9722,
"mdd": -0.004786,
"total": 7
},
"status": "ok"
}
},
"snapshot_sha256": "e56b37da51e834dc",
"source": "overview_brief",
"want_format": [
"verdict",
"risks",
"chances",
"actions",
"confidence",
"missing_data"
]
},
"created_at": "2026-11-20T16:16:12",
"expects": "一段中文分析，结论在前、证据在后；涉及数字必须注明来源字段",
"id": "20261120-161612-d412",
"intent": "",
"mode": "",
"mode_label": "跟随技能默认",
"profile": null,
"question": "对 2026-11-19 做当日研判。快照数据在 context.snapshot（含 pnl / strategy / market / events / flow / freshness / gate）。\n\n【数据完整性】缺失字段：gate\n\n【硬约束】\n1. 数字只许引用快照，不许估算、不许补充快照里没有的数。\n2. 顺序固定：**先说风险**，再说机会。\n3. 以下信号必须写进 risks，一条都不许略过：\n   - freshness.lag_trading_days > 0（数据滞后）\n   - gate.cross_check_status 不是 ok，或 gate.cross_check_dropped > 0\n   - gate.suspended_removed > 0（有标的因停牌被剔除）\n   - gate.cross_check_fields 不含 amount（成交额未对拍）\n4. confidence：缺失字段非空、或数据滞后 >0 时，最高只能给 medium。\n5. missing_data：复述上面缺失字段；没有就空数组。不许为了好看填 high。\n\n【输出】只输出一个 JSON 对象，不要 markdown 代码块、不要前后解释：\n{\"verdict\":\"≤40字结论\",\"risks\":[{\"level\":\"高|中|低\",\"text\":\"...\"}],\"chances\":[{\"level\":\"高|中|低\",\"text\":\"...\"}],\"actions\":[\"...\"],\"confidence\":\"high|medium|low\",\"missing_data\":[]}",
"skill": "brief",
"status": "done"
},
{
"context": {
"filters": {},
"mode": "fast",
"page": "/",
"title": "总览 · 纳佳量化工作台"
},
"created_at": "2026-11-19T17:28:13",
"expects": "结论 + 最多 3 条依据；不列备选，不铺陈背景",
"id": "20261119-172813-4f19",
"intent": "overview",
"mode": "fast",
"mode_label": "快判",
"profile": {
"depth": 1,
"emphasis": "档位=快判：只给结论 + 最多 3 条依据（文件路径/字段/命令输出）。不列备选、不做长篇推演、不铺陈背景；拿不准就直接说拿不准。",
"maxTurns": 6,
"model": "",
"timeoutMs": 60000
},
"question": "介绍下项目",
"skill": "ask",
"status": "done"
},
{
"context": {
"as_of": "2026-11-18",
"snapshot": {
"as_of": "2026-11-18",
"events": {
"escore": null,
"funnel": {
"candidates": 20,
"clustered": 0,
"themes": 0
},
"items": [
{
"at": "14:48",
"source": "cls",
"title": "财联社11月19日电，中国台湾地区金管会发布声明，将扩大股市放空限制以稳定股市，11月20日起生效。小财注：台交所加权股…"
},
{
"at": "14:40",
"source": "cls",
"title": "马斯克：此次中国之行还将到访特斯拉上海工厂"
},
{
"at": "14:36",
"source": "cls",
"title": "先锋精科游利：陶瓷加热器将实现量产爬坡 在手订单处于高增长状态"
},
{
"at": "14:35",
"source": "cls",
"title": "中美元首会见结束"
},
{
"at": "14:35",
"source": "cls",
"title": "美股期货短线走高 纳斯达克100指数期货涨1.6%"
},
{
"at": "14:33",
"source": "cls",
"title": "安纳智芯完成新一轮亿元级融资"
},
{
"at": "14:31",
"source": "cls",
"title": "财联社11月19日电，日经225指数收涨0.71%报59444.21点。"
},
{
"at": "14:30",
"source": "cls",
"title": "阿玛尼股权重组：欧莱雅瞄准10%股份 依视路陆逊梯卡同样入局"
},
{
"at": "14:30",
"source": "cls",
"title": "财联社11月19日电，巴克莱将欧洲奢侈品板块评级下调至“减配”评级。"
},
{
"at": "14:30",
"source": "cls",
"title": "财联社11月19日电，巴克莱银行预计，到2027年底，欧洲斯托克600指数将达到725点。"
},
{
"at": "14:27",
"source": "cls",
"title": "11月19日全国农产品批发市场猪肉平均价格为14.71元/公斤 比昨天下降0.9%"
},
{
"at": "14:23",
"source": "cls",
"title": "主力资金监控：计算机板块净流出超51亿"
},
{
"at": "14:23",
"source": "cls",
"title": "纳斯达克100指数期货涨幅一度达到1.5% 至盘中高点"
},
{
"at": "14:22",
"source": "cls",
"title": "【盘中宝】今年来行业涨价潮此起彼伏，全球供给缺口持续拉大，这家公司细分领域形成了自主知识产权核心技术"
},
{
"at": "14:17",
"source": "cls",
"title": "吉林：统筹布局算力基础设施 科学谋划算力设施建设"
},
{
"at": "14:16",
"source": "cls",
"title": "大摩：维持腾讯控股目标价550港元及“增持”评级"
},
{
"at": "14:14",
"source": "cls",
"title": "俄罗斯总统普京：同亚太经济体开展建设性伙伴合作 是俄罗斯的战略方针"
},
{
"at": "14:13",
"source": "cls",
"title": "腾讯控股跌幅扩大至7%"
},
{
"at": "14:10",
"source": "cls",
"title": "财联社11月19日电，日本40年期国债收益率下跌5.0个基点至4.180%。"
},
{
"at": "14:10",
"source": "cls",
"title": "网络安全概念局部异动 国安股份直线涨停"
}
],
"levels": [],
"mode": "candidate_only",
"not_for_escore": true,
"reason": "候选 20 条，人工归簇 0 条 → 无主题参与 E_score（抓取层按设计不猜归簇）（今日无新文件，用 20261119 的产物）；事件层计算失败（ValueError: Invalid isoformat string: '2026--1-1-'）",
"status": "ok"
},
"flow": {
"date_source": "源未提供日期",
"items": [
{
"title": "沪股通 最新 -9.28（15:00，源未标注）"
},
{
"title": "深股通 最新 379.75（09:44，源未标注）"
},
{
"title": "龙虎榜 贝特利 6568.96万"
},
{
"title": "龙虎榜 卡莱特 -3655.70万"
},
{
"title": "龙虎榜 辰奕智能 -2593.44万"
},
{
"title": "上证指数 5928.02亿 元"
},
{
"title": "深证综指 6293.12亿 元"
},
{
"title": "两市成交额合计 12221.13亿 元"
}
],
"not_for_escore": false,
"reason": "北向分钟序列按 series 取最新时点、龙虎榜取前 3、成交额全量；共 8 条聚合（今日无新文件，用 20261119 的产物）",
"status": "ok"
},
"freshness": {
"calendar_source": "trade_cal",
"checked_at": "2026-11-19T14:59:01",
"evidence": {
"daily_ext": "2026-11-18",
"scores": "2026-11-18"
},
"lag_trading_days": 0,
"last_trade_date": "2026-11-18",
"latest_available": "2026-11-18",
"message": "可用于当日决策",
"rejects_available": true,
"rejects_count": 0,
"sla_hours": 17,
"status": "ok"
},
"gate": {
"cross_check_checked": 20,
"cross_check_dropped": 0,
"cross_check_fields": [
"close"
],
"cross_check_route": "kline_close_only",
"cross_check_status": "ok",
"data_source": "archive+tdx_today",
"emitted_known": true,
"n_alerts": 8,
"n_orders": 5,
"n_series": 3,
"orders_rows": 436,
"pool_size": 436,
"suspended_removed": 1
},
"market": {
"as_of": "2026-11-18",
"breadth": {
"down": 4136,
"flat": 152,
"limit_up": 47,
"total": 5606,
"up": 1318,
"up_ratio": 0.23510524438102035,
"zhaban": 34,
"zhaban_ratio": 0.41975308641975306
},
"degraded": [
"F_oil",
"F_fx",
"F_rate",
"F_credit",
"F_vix",
"F_commodity",
"F_north",
"F_margin",
"F_news",
"F_liquid",
"F_share",
"F_valuation",
"F_basis"
],
"f_dry_run": true,
"f_factors": {
"covered": 3,
"items": [
{
"key": "F_volume",
"value": 0.9
},
{
"key": "F_breadth",
"value": 0.85
},
{
"key": "F_limit",
"value": 0.9
}
],
"universe": 16
},
"f_raw": 0.85,
"f_total": 1.0,
"reason": "取自 d/out/breadth_daily.parquet 与 f_daily.parquet 最新行（2026-11-18）",
"status": "ok"
},
"pnl": {
"live": {
"amount": -110.4,
"as_of": "2026-11-16",
"cum_amount": -162.8,
"cum_pct": -0.0016280000000000738,
"equity": 99837.2,
"fee": 70.0,
"init_capital": 100000.0,
"pct": -0.0011045787992909157,
"stale_days": 3,
"trading_days": 4,
"valuation": "mark_to_last"
},
"note": "按最后成交价估值（mark_to_last），非收盘价；无成交日不建净值点",
"reason": "取自 e/e.db 账本复算，最新交易日 2026-11-16（按最后成交价估值）",
"sim": {
"amount": -250.4,
"as_of": "2026-11-16",
"cum_amount": 1637.2,
"cum_pct": 0.016372000000000053,
"equity": 101637.2,
"fee": 1000.0,
"init_capital": 100000.0,
"pct": -0.002457610150793705,
"stale_days": 3,
"trading_days": 66,
"valuation": "mark_to_last"
},
"status": "ok"
},
"strategy": {
"attention": [
{
"account": "sim",
"reasons": [
"连亏7笔 ≥7"
],
"strategy_id": "P20260803-A-0004",
"verdict": "broken"
},
{
"account": "sim",
"reasons": [
"连亏2笔"
],
"strategy_id": "P20260803-B-0002",
"verdict": "watch"
},
{
"account": "sim",
"reasons": [
"连亏4笔"
],
"strategy_id": "P20260803-C-0003",
"verdict": "degraded"
}
],
"live": {
"as_of": "2026-11-16",
"by_verdict": {
"warmup": 2
},
"exposure": 0.0229,
"mdd": -0.001596,
"total": 2
},
"reason": "取自 e/out/health_report.json 与 health_report_live.json",
"sim": {
"as_of": "2026-11-16",
"by_verdict": {
"broken": 1,
"degraded": 1,
"healthy": 1,
"warmup": 2,
"watch": 1
},
"exposure": 0.0225,
"mdd": -0.004492,
"total": 6
},
"status": "ok"
}
},
"snapshot_sha256": "9e0e829c0e09b08b",
"source": "overview_brief",
"want_format": [
"verdict",
"risks",
"chances",
"actions",
"confidence",
"missing_data"
]
},
"created_at": "2026-11-19T14:59:01",
"expects": "一段中文分析，结论在前、证据在后；涉及数字必须注明来源字段",
"id": "20261119-145901-4b2d",
"question": "对 2026-11-18 做当日研判。快照数据在 context.snapshot（含 pnl / strategy / market / events / flow / freshness / gate）。\n\n【数据完整性】缺失字段：无\n\n【硬约束】\n1. 数字只许引用快照，不许估算、不许补充快照里没有的数。\n2. 顺序固定：**先说风险**，再说机会。\n3. 以下信号必须写进 risks，一条都不许略过：\n   - freshness.lag_trading_days > 0（数据滞后）\n   - gate.cross_check_status 不是 ok，或 gate.cross_check_dropped > 0\n   - gate.suspended_removed > 0（有标的因停牌被剔除）\n   - gate.cross_check_fields 不含 amount（成交额未对拍）\n4. confidence：缺失字段非空、或数据滞后 >0 时，最高只能给 medium。\n5. missing_data：复述上面缺失字段；没有就空数组。不许为了好看填 high。\n\n【输出】只输出一个 JSON 对象，不要 markdown 代码块、不要前后解释：\n{\"verdict\":\"≤40字结论\",\"risks\":[{\"level\":\"高|中|低\",\"text\":\"...\"}],\"chances\":[{\"level\":\"高|中|低\",\"text\":\"...\"}],\"actions\":[\"...\"],\"confidence\":\"high|medium|low\",\"missing_data\":[]}",
"skill": "brief",
"status": "done"
},
{
"context": {
"filters": {},
"page": "/",
"title": "总览 · 纳佳量化工作台"
},
"created_at": "2026-11-19T08:49:26",
"expects": "一段中文分析，结论在前、证据在后；涉及数字必须注明来源字段",
"id": "20261119-084926-e6bd",
"question": "123",
"skill": "ask",
"status": "done"
}
],
"modes": [
{
"depth": 1,
"label": "快判",
"max_turns": 6,
"mode": "fast",
"timeout_ms": 60000
},
{
"depth": 2,
"label": "标准",
"max_turns": 12,
"mode": "standard",
"timeout_ms": 120000
},
{
"depth": 3,
"label": "深推",
"max_turns": 20,
"mode": "deep",
"timeout_ms": 240000
}
],
"summary": {
"channel": "file-ticket",
"consumer": {
"age_s": 3,
"alive": true,
"last_event_at": "2026-12-04T07:43:28.902Z",
"mode": "watch",
"note": "",
"pid": 9568,
"processed": 1
},
"dir": "E:\\Deepseek Harness Project\\纳佳量化工作台\\quant\\state\\ask",
"dir_exists": true,
"note": "消费者在线（watch）",
"pending": 0,
"recent": 9
}
},
"endpoint": "ask",
"job_id": null,
"job_started_at": null,
"method": "GET",
"ok": true,
"source": "real",
"ts": "2026-12-04 15:47:16"
},
"/api/b/report": {
"data": {
"_adapter": "b/work/*/06_compare.json",
"as_of": "2026-12-01 08:07:32",
"by_direction": {
"buy": {
"consistency": 1.0,
"consistency_on_union": 1.0,
"false_pos": 0.0,
"orig_signal_days": 64,
"reason": "双硬约束通过且全样本一致率 ≥ 0.90",
"recall": 1.0,
"strat_signal_days": 64,
"union_days": 64,
"verdict": "OFFICIAL",
"warn": false
},
"sell": {
"consistency": 1.0,
"consistency_on_union": 1.0,
"false_pos": 0.0,
"orig_signal_days": 63,
"reason": "双硬约束通过且全样本一致率 ≥ 0.90",
"recall": 1.0,
"strat_signal_days": 63,
"union_days": 63,
"verdict": "OFFICIAL",
"warn": false
}
},
"consistency": 1.0,
"consistency_on_union": 1.0,
"diff_count": 0,
"diff_count_disp": "0",
"diff_report_md": "# 口径差异报告（P-B §七，四项缺一即 FAIL）\n\n## 1. 复权\n- 差异样本数：0\n- 首个差异日：待填\n- 结论：待填（`dividend_type: front` 与公式所在行情软件是否同口径）\n\n## 2. 停牌\n- 差异日列表：待填\n\n## 3. 涨跌停\n- 被拦笔数：待填\n- 日期：待填\n\n## 4. 序列偏移\n- 生效时点：待填（t 还是 t+1）\n- 原公式触发天数：64\n- 策略触发天数：64\n",
"diffs": [],
"direction": "buy",
"extra_by_strategy": 0,
"false_pos": 0.0,
"gates": {
"false_pos_ok": true,
"orig_days_ok": true,
"recall_ok": true
},
"item_id": "54b6c15c7959",
"items": [
{
"consistency": 1.0,
"false_pos": 0.0,
"fmt": "int",
"key": "buy",
"kh": 64,
"kh_disp": "64",
"label": "买入方向信号天数",
"note": "双硬约束通过且全样本一致率 ≥ 0.90",
"recall": 1.0,
"same": true,
"tdx": 64,
"tdx_disp": "64",
"verdict": "OFFICIAL"
},
{
"consistency": 1.0,
"false_pos": 0.0,
"fmt": "int",
"key": "sell",
"kh": 63,
"kh_disp": "63",
"label": "卖出方向信号天数",
"note": "双硬约束通过且全样本一致率 ≥ 0.90",
"recall": 1.0,
"same": true,
"tdx": 63,
"tdx_disp": "63",
"verdict": "OFFICIAL"
}
],
"missed_by_strategy": 0,
"n_bars": 970,
"note": "读自 b/work/54b6c15c7959/06_compare.json；判定 OFFICIAL：双硬约束通过且全样本一致率 ≥ 0.90",
"packages": [
{
"created_at": "2026-12-01T08:07:32.441457",
"item_id": "54b6c15c7959",
"package_id": "P20261201-B-0002",
"pass_rate": null,
"rank": "official"
}
],
"pass_rate": 1.0,
"pass_rate_disp": "100.00%",
"reason": "双硬约束通过且全样本一致率 ≥ 0.90",
"recall": 1.0,
"result_dir": "C:\\Users\\14997\\AppData\\Local\\khQuant\\backtest_results\\strategy_98cba0dd-899f6e23_20200102_20231229_20261130_223546",
"total": 2,
"union_days": 64,
"verdict": "OFFICIAL"
},
"endpoint": "b/report",
"job_id": null,
"job_started_at": null,
"method": "GET",
"ok": true,
"source": "real",
"ts": "2026-12-04 15:47:16"
},
"/api/c/methods": {
"data": {
"as_of": "2026-12-03 17:50:45",
"count": 7,
"dir": "c/methods",
"files": [
"breakout.yaml",
"chan_theory.yaml",
"elliott_wave.yaml",
"ma_cross.yaml",
"pool_rotation.yaml",
"trend_structure.yaml",
"volume_price.yaml"
],
"files_n": 7,
"invalid": [],
"methods": [
{
"basis": "c/strategy_registry.py::breakout_cfg（已注册，PACKAGE_PLAN 第 3/4/6/8/10/12 条）；\n契约 P-C §4.3 示例二的参数化；\n用途分级 test_scaffold（老板 2026-12-01 00:36 HR-47 澄清）。\n",
"errors": [],
"executable": true,
"fit": "价格在箱子里横了很久，某天放量向上顶出箱顶，你觉得\"这次是真的要走趋势了\"。\n核心是突破\"历史高点\"而不是\"均线交叉\"——触发点与均线法不同，K 线上更早。\n怕的是假突破：冲上去第二天就缩量回到箱里，所以出场锚点要和入场参数解耦。\n",
"id": "breakout",
"name": "突破",
"questions": [
"突破的是前 N 日最高价，还是固定价位？本方法只认前者，后者属于人工挂单。",
"用收盘价突破还是盘中突破？收盘突破信号少但假突破也少。",
"出场用几日均线？必须与入场 N 解耦，否则参数一改出场也跟着飘。",
"滑点按几个最小变动价位算？突破单常在高波动时成交，滑点低估会吃掉收益。"
],
"slots": [
{
"default": 20,
"key": "n",
"meaning": "回看最高价的窗口（交易日）",
"range": "整数，5 <= n <= 120，常用 10/20/25/30/40/55"
},
{
"default": 10,
"key": "exit_ma",
"meaning": "出场均线周期，与 n 解耦",
"range": "整数，5 <= exit_ma < n，常用 5/10/15/20"
},
{
"default": "510500.SH",
"key": "universe",
"meaning": "交易标的（带市场后缀）",
"range": "形如 510500.SH 的场内代码"
},
{
"default": 2,
"key": "slippage_ticks",
"meaning": "滑点跳数",
"range": "非负整数；策略注册表里 breakout 比 ma_cross 多 1 跳"
}
],
"source": "breakout.yaml",
"template": "入场：CLOSE > REF(HHV(CLOSE,{{n}}), 1)\n出场：CLOSE < MA(CLOSE,{{exit_ma}})\n周期：1d；标的：{{universe}}；只做多，满仓；滑点 {{slippage_ticks}} 跳。\n"
},
{
"basis": "老板 2026-12-01 00:36 HR-120 / HR-71：方法论库要覆盖\"量价关系、波浪理论、缠论等\"，\n且新增 yaml 不改代码即可上墙（loader 是 glob 发现，不是白名单）。\n**状态：仅参考（未回测、未注册 strategy_registry、不可出包）**——按元规则 46 标 untested。\n",
"errors": [],
"executable": false,
"fit": "你盯着分时或日线，感觉\"这里是中枢震荡，跌下去就是买点\"，或者说\"这一笔还没走完\"。\n缠论的关键不是背口诀，而是三步机械处理：K 线包含关系 → 分型 → 笔；再由笔构成中枢。\n只有把这三步写成代码，买卖点才有可复现的位置；否则永远是事后画图。\n老板 2026-12-01 要求适配\"缠论\"，属于典型的\"结构型盘感\"。\n",
"id": "chan_theory",
"name": "缠论（分型 · 笔 · 中枢）",
"questions": [
"K 线包含关系怎么处理（向上取高高、向下取低低）？不处理就画不出笔。",
"笔的最小长度是几根 K 线？太短会被噪声打断，太长会漏掉真转折。",
"中枢由几笔构成、区间取哪几笔的重叠？重叠区间才是\"中枢\"，不是最高最低。",
"一买/二买/三买只做哪一种？三种的风险与频率完全不同，混做等于没有规则。"
],
"slots": [
{
"default": 5,
"key": "min_bars_per_bi",
"meaning": "一笔至少包含的合并后 K 线根数",
"range": "整数，3 <= min_bars_per_bi <= 9，常用 5"
},
{
"default": 3,
"key": "zhongshu_bi",
"meaning": "构成一个中枢所需的笔数",
"range": "3 或 5（奇数）"
},
{
"default": "三买",
"key": "buy_point",
"meaning": "只做哪类买点",
"range": "一买 / 二买 / 三买"
},
{
"default": "510500.SH",
"key": "universe",
"meaning": "交易标的（带市场后缀）",
"range": "形如 510500.SH 的场内代码"
}
],
"source": "chan_theory.yaml",
"template": "K 线合并：向上段取高高、向下段取低低；\n分型 → 笔：每笔 ≥ {{min_bars_per_bi}} 根合并 K 线；\n中枢：连续 {{zhongshu_bi}} 笔的重叠区间 [ZD, ZG]；\n入场：{{buy_point}} —— 三买＝离开中枢后回抽不破 ZG；\n出场：跌回中枢（收盘 < ZG）或出现反向分型；\n周期 1d；标的 {{universe}}；只做多。\n"
},
{
"basis": "老板 2026-12-01 00:36 HR-120 / HR-71：要求方法论库适配\"量价关系、波浪理论、缠论等\"，\n并明确\"不是固定几个内容\"，新增 yaml 不改代码即可上墙。\n**状态：仅参考（未回测、未注册 strategy_registry、不可出包）**——按元规则 46，\n未经历史样本检验的打法必须标 untested，不得当卖点陈述。\n",
"errors": [],
"executable": false,
"fit": "你看到一段上涨里明显有三段冲、两段歇，觉得\"现在是第 3 浪，还有一波\"，\n或者\"这是 B 浪反弹，别追\"。核心不是数得准不准，而是**先定一个可证伪的计数规则**：\n哪一段算推动、哪一段算调整、破了哪个价位就说明数错了。\n老板 2026-12-01 原话要求适配\"波浪理论\"，它属于「结构型盘感」，与均线/突破的触发点不同。\n",
"id": "elliott_wave",
"name": "波浪（推动五浪 / 调整三浪）",
"questions": [
"用哪个周期的收盘价画浪？日线还是周线？周期不同，浪的级别完全不同，混用必然自欺。",
"推动浪用\"创新高\"还是\"回撤不破前低\"来确认？前者要求更严、信号更少。",
"铁律怎么机检：第 4 浪不得进入第 1 浪价格区间（这是唯一能写成断言的规则）。",
"数错了怎么办：跌破哪个价位就判\"计数失效\"并强制退出？必须先写死，否则永远数得对。"
],
"slots": [
{
"default": 5,
"key": "swing_n",
"meaning": "摆动点识别窗口（收盘价的前后极值跨度）",
"range": "整数，3 <= swing_n <= 21，常用 5/8/13"
},
{
"default": 0.618,
"key": "retrace_entry",
"meaning": "允许入场的回撤比例（对上一段推动幅度的回撤）",
"range": "0.236 / 0.382 / 0.500 / 0.618 四档，常用 0.618"
},
{
"default": "auto_from_wave1",
"key": "invalidation",
"meaning": "计数失效价（跌破即平仓），一般取第 1 浪高点",
"range": "由 swing 自动推导，或给定固定价"
},
{
"default": "510300.SH",
"key": "universe",
"meaning": "交易标的（带市场后缀）",
"range": "形如 510300.SH 的场内代码"
}
],
"source": "elliott_wave.yaml",
"template": "摆动点：P = ZIG(CLOSE, {{swing_n}}%) 的交替高低点；\n计数：相邻 5 个摆动点构成推动段，第 3 段幅度须 > 第 1 段；\n入场：第 4 段回撤到 {{retrace_entry}} 且未跌破 {{invalidation}}；\n出场：跌破 {{invalidation}} 或第 5 段新高后回落 {{retrace_entry}}；\n周期 1d；标的 {{universe}}；只做多。\n"
},
{
"basis": "c/strategy_registry.py::ma_cross_cfg（已注册，首个 PACKAGE_PLAN 条目）；\n模板 c/templates/registry.yaml 的 single_timing；\n用途分级 test_scaffold（老板 2026-12-01 00:36 HR-47 澄清：已开发但用途是测试）。\n",
"errors": [],
"executable": true,
"fit": "行情走成缓慢的台阶：涨的时候均线一层层翻多，跌的时候一层层翻空，\n中间没有一根 K 线突然跳空。适合\"我不追涨，等趋势确认再上\"的盘感。\n不适合一字板、突发消息、以及日内高频抖动——那些地方均线会反复假交叉。\n",
"id": "ma_cross",
"name": "均线交叉",
"questions": [
"用哪条快线、哪条慢线？快线必须严格短于慢线，否则交叉没有意义。",
"交叉发生在哪个周期上？日线/60 分钟选一个，不许混用。",
"跌破慢线是立刻卖，还是收盘确认后卖？两者成交价不同。",
"标的是 ETF 还是个股？ETF 免印花税，成本口径不同。"
],
"slots": [
{
"default": 5,
"key": "fast",
"meaning": "快线均线周期（交易日）",
"range": "整数，2 <= fast < slow，常用 5/8/10/20"
},
{
"default": 20,
"key": "slow",
"meaning": "慢线均线周期（交易日）",
"range": "整数，slow > fast，常用 20/30/34/60"
},
{
"default": "510300.SH",
"key": "universe",
"meaning": "交易标的（带市场后缀）",
"range": "形如 510300.SH 的场内代码"
},
{
"default": "1d",
"key": "timeframe",
"meaning": "K 线周期",
"range": "1d 或 60m，与 fast/slow 的单位一致"
},
{
"default": true,
"key": "confirm_at_close",
"meaning": "出场是否收盘确认",
"range": "true（收盘价确认）/ false（盘中触发）"
}
],
"source": "ma_cross.yaml",
"template": "入场：CROSS(MA(CLOSE,{{fast}}), MA(CLOSE,{{slow}}))\n出场：CLOSE < MA(CLOSE,{{slow}})   # confirm_at_close=true 时用收盘价\n周期：{{timeframe}}；标的：{{universe}}；只做多，满仓。\n"
},
{
"basis": "尚未在 c/strategy_registry.py 注册 —— method 文档先于实现（未裁定·默认值）；\n单票上限语义参考老板 HR-44 参数台要求（max_symbol_pos）；\n落地前必须先补注册表条目并通过 c/build.py::validate_cfg，不许直接当 production 报出。\n",
"errors": [],
"executable": true,
"fit": "你有一池子标的（比如几只行业 ETF），谁强就拿谁，弱了就换掉。\n赚的是\"相对强弱\"的钱，不是\"预测指数涨跌\"的钱。盘感是\"总有一只在其间领涨\"。\n坑在于换手：轮动太勤会被成本和冲击吃掉，太慢又拿不到强势段。\n",
"id": "pool_rotation",
"name": "池内轮动",
"questions": [
"池子有多大、由谁定？池子本身是配置，不许在信号里临时拼出来。",
"强弱用什么度量？涨幅排名、动量斜率、还是相对基准的超额？必须选一个。",
"多久调一次仓？换手频率和滑点是直接成本，必须写进模板。",
"单票上限和行业上限是多少？轮动最容易把仓位全压在一只上。"
],
"slots": [
{
"default": "510300.SH,510500.SH,159915.SZ",
"key": "universe",
"meaning": "候选池（逗号分隔的代码列表）",
"range": "至少 2 个形如 510300.SH 的场内代码；长度 >= 2"
},
{
"default": 20,
"key": "lookback",
"meaning": "强弱度量回看窗口（交易日）",
"range": "整数，5 <= lookback <= 60"
},
{
"default": 5,
"key": "rebalance_days",
"meaning": "调仓间隔（交易日）",
"range": "整数，>= 1；越大换手越低"
},
{
"default": 1,
"key": "top_k",
"meaning": "每期持有排名前几名",
"range": "整数，1 <= top_k <= 池子大小"
},
{
"default": 0.35,
"key": "max_symbol_pos",
"meaning": "单票仓位上限（比例）",
"range": "0 < x <= 1"
}
],
"source": "pool_rotation.yaml",
"template": "打分：MOM(CLOSE,{{lookback}})  # 按池内横截面降序\n持仓：每 {{rebalance_days}} 日取前 {{top_k}} 名，等权；单票上限 {{max_symbol_pos}}\n换手：只在调仓日发生，其余日不动。\n"
},
{
"basis": "尚未在 c/strategy_registry.py 注册 —— method 文档先于实现（未裁定·默认值）；\n分形摆动点定义沿用常见 CHF/威廉姆斯分形写法，具体窗口未被裁定；\n落地前必须补注册表条目并通过 c/build.py::validate_cfg，不许直接当 production 报出。\n",
"errors": [],
"executable": false,
"fit": "\"高处更高、低点也更高\"就是上升趋势；反过来是下降。\n比起均线交叉，它看的是摆动点的排列结构，反应更慢但不会被一根假阳线骗进去。\n适合你说不清支撑位在哪、但一眼看得出\"走势很顺\"的那种行情。\n",
"id": "trend_structure",
"name": "趋势结构",
"questions": [
"摆动点怎么定义？用分形（左右各 k 根 K 线）还是固定间隔？定义不同结构不同。",
"至少几个点才能确认趋势？两个点只是连线，三个点才成结构。",
"结构破坏的判定是跌破前低，还是连续两次不创新高？两者出场时机不同。",
"震荡市里结构反复失效怎么办？需要一个\"无趋势\"空仓态，不许硬做。"
],
"slots": [
{
"default": 2,
"key": "fractal_k",
"meaning": "摆动点识别的左右各 k 根 K 线",
"range": "整数，1 <= fractal_k <= 10，常用 2/3"
},
{
"default": 3,
"key": "min_points",
"meaning": "确认趋势所需的最少同向摆动点",
"range": "整数，>= 3"
},
{
"default": "break_prior_low",
"key": "break_rule",
"meaning": "结构破坏判定",
"range": "枚举 break_prior_low / two_failed_highs"
},
{
"default": "flat",
"key": "no_trend_action",
"meaning": "无趋势时的动作",
"range": "枚举 flat（空仓）/ hold（保持原仓）；默认 flat"
}
],
"source": "trend_structure.yaml",
"template": "摆动点：FRACTAL(CLOSE,{{fractal_k}})  # 左右各 k 根确认\n上升趋势：连续 {{min_points}} 个 higher-high 且 higher-low\n破坏：{{break_rule}} 成立即平仓；无结构时 {{no_trend_action}}\n"
},
{
"basis": "尚未在 c/strategy_registry.py 注册 —— method 文档先于实现（未裁定·默认值）；\nt_low 属于老板 HR-69 指定的\"20 个高频参数\"之一，参数出处待回填 decision_ref；\n落地前必须补注册表条目与六段式参数文档，不许直接当 production 报出。\n",
"errors": [],
"executable": false,
"fit": "\"缩量回踩不破位\"是很多人的入场点：涨的时候放量、跌的时候缩量，说明抛压不重。\n反过来，\"放量滞涨\"是要跑的信号。这一派不信价格alone，必须把成交量一起看。\n难点在量纲：成交量绝对值不可比，必须先归一化（相对均量）再设阈值。\n",
"id": "volume_price",
"name": "量价关系",
"questions": [
"缩量是相对几日均量？不写清基准，\"缩量\"就是主观词。",
"缩量阈值是多少？0.7 倍还是 0.5 倍？阈值不同信号数量差很多。",
"价格\"不破位\"的锚是什么？前低、均线、还是箱底？",
"量能异常放大时是加仓还是回避？必须写死，不许盘中临时决定。"
],
"slots": [
{
"default": 20,
"key": "vol_ma",
"meaning": "均量基准窗口（交易日）",
"range": "整数，5 <= vol_ma <= 60"
},
{
"default": 0.7,
"key": "t_low",
"meaning": "缩量阈值（当期量 / 均量）",
"range": "0 < t_low < 1，常用 0.5~0.8"
},
{
"default": "ma20",
"key": "price_anchor",
"meaning": "不破位的价格锚",
"range": "枚举 ma20 / prior_low / box_bottom"
},
{
"default": 2.0,
"key": "vol_spike",
"meaning": "放量滞涨的放量倍数阈值",
"range": "浮点数，> 1，常用 2.0"
}
],
"source": "volume_price.yaml",
"template": "入场：VOLUME / MA(VOLUME,{{vol_ma}}) < {{t_low}} 且 CLOSE >= {{price_anchor}}\n出场：VOLUME / MA(VOLUME,{{vol_ma}}) > {{vol_spike}} 且 CLOSE < REF(CLOSE,1)\n量必须先归一化再比阈值，禁止拿绝对成交量做判断。\n"
}
],
"note": "加一种方法论 = 加一个 yaml；invalid 非空表示该 yaml 字段不全（页面会显式标红）"
},
"endpoint": "c/methods",
"job_id": null,
"job_started_at": null,
"method": "GET",
"ok": true,
"source": "real",
"ts": "2026-12-04 15:47:17"
},
"/api/c/preview": {
"data": {
"_adapter": "c/packages/*/package.json",
"as_of": "2026-12-03 15:32:44",
"assumed_count": 0,
"assumed_fields": [],
"cfg_id": "d3ac29c4ea8c",
"code": [
"# coding: utf-8",
"# =============================================================================",
"# 本文件由 quant/c/render/render.py 渲染生成 —— 不要手改。",
"# 改需求请回去改 config.json 再渲染；手改会在下一次渲染时被覆盖，",
"# 而且会破坏「同一份 config 渲染两次字节级一致」（P-C Q11）。",
"#",
"#   strategy_type : pool_rotation",
"#   template      : pool_selection",
"#   cfg_id        : d3ac29c4ea8c",
"# =============================================================================",
"from khQuantImport import *",
"import logging",
"",
"# ================= 内联运行时（语义 == quant/b/parser/funcs.py） =================",
"# 不要改这里的语义。改 funcs.py 时必须同步这里，否则一致率失去意义。",
"import math",
"import numpy as np",
"import pandas as pd",
"",
"",
"def _s(x):",
"    if isinstance(x, pd.Series):",
"        return x.reset_index(drop=True)",
"    if isinstance(x, np.ndarray):",
"        return pd.Series(x)",
"    if isinstance(x, (list, tuple)):",
"        return pd.Series(list(x))",
"    return pd.Series([x] * _N_TOTAL, dtype=float)",
"",
"",
"def _num(x):",
"    return pd.to_numeric(_s(x), errors=\"coerce\").astype(float)",
"",
"",
"def _DIV(a, b):",
"    \"\"\"除零 → NaN。inf 会让后续 >=/< 比较恒真，静默产出假信号。\"\"\"",
"    A, B = _num(a), _num(b)",
"    return A / B.replace(0.0, np.nan)",
"",
"",
"def _int_arg(x):",
"    v = float(np.asarray(x).ravel()[0])",
"    if v != int(v):",
"        raise ValueError(\"窗口参数必须为整数，收到 %r\" % (v,))",
"    return int(v)",
"",
"",
"def _B(x):",
"    \"\"\"布尔归一：NaN/缺失一律 False。必须与 b/parser/funcs.bool_series 逐字同口径。\"\"\"",
"    s = _s(x)",
"    if s.dtype == bool:",
"        return s.fillna(False).astype(bool)",
"    return pd.to_numeric(s, errors=\"coerce\").fillna(0) != 0",
"",
"",
"def _AND(*xs):",
"    out = _B(xs[0])",
"    for x in xs[1:]:",
"        out = out & _B(x)",
"    return out",
"",
"",
"def _OR(*xs):",
"    out = _B(xs[0])",
"    for x in xs[1:]:",
"        out = out | _B(x)",
"    return out",
"",
"",
"def _MA(x, n):",
"    n = _int_arg(n)",
"    return _num(x).rolling(n, min_periods=n).mean()",
"",
"",
"def _EMA(x, n):",
"    n = _int_arg(n)",
"    return _num(x).ewm(span=n, adjust=False).mean()",
"",
"",
"def _SMA(x, n, m):",
"    n, m = _int_arg(n), _int_arg(m)",
"    if n <= 0:",
"        raise ValueError(\"SMA 的 N 必须 > 0\")",
"    return _num(x).ewm(alpha=m / n, adjust=False).mean()",
"",
"",
"def _REF(x, n):",
"    n = _int_arg(n)",
"    if n < 0:",
"        raise ValueError(\"REF 负参 %d = 引用未来数据（Q7 一票否决）\" % n)",
"    return _num(x).shift(n)",
"",
"",
"def _CROSS(a, b):",
"    A, B = _num(a), _num(b)",
"    return (A > B) & (A.shift(1) <= B.shift(1))",
"",
"",
"def _HHV(x, n):",
"    n = _int_arg(n)",
"    return _num(x).rolling(n, min_periods=1).max()",
"",
"",
"def _LLV(x, n):",
"    n = _int_arg(n)",
"    return _num(x).rolling(n, min_periods=1).min()",
"",
"",
"def _STD(x, n):",
"    n = _int_arg(n)",
"    return _num(x).rolling(n, min_periods=n).std(ddof=1)",
"",
"",
"def _STDP(x, n):",
"    n = _int_arg(n)",
"    return _num(x).rolling(n, min_periods=n).std(ddof=0)",
"",
"",
"def _SUM(x, n):",
"    n = _int_arg(n)",
"    s = _num(x)",
"    return s.cumsum() if n == 0 else s.rolling(n, min_periods=n).sum()",
"",
"",
"def _COUNT(x, n):",
"    n = _int_arg(n)",
"    s = _num(_s(x) != 0)",
"    return s.cumsum() if n == 0 else s.rolling(n, min_periods=n).sum()",
"",
"",
"def _BARSLAST(x):",
"    cond = (_s(x) != 0).to_numpy()",
"    out = np.full(len(cond), np.nan)",
"    last = -1",
"    for i, v in enumerate(cond):",
"        if v:",
"            last = i",
"        out[i] = (i - last) if last >= 0 else np.nan",
"    return pd.Series(out)",
"",
"",
"def _IF(cond, a, b):",
"    c = (_s(cond) != 0).to_numpy()",
"    av, bv = _s(a), _s(b)",
"    if av.dtype == bool or bv.dtype == bool:",
"        return pd.Series(np.where(c, av.fillna(False).astype(bool),",
"                                  bv.fillna(False).astype(bool)))",
"    return pd.Series(np.where(c, _num(av), _num(bv)))",
"",
"",
"def _MAX(a, b):",
"    return pd.Series(np.maximum(_num(a), _num(b)))",
"",
"",
"def _MIN(a, b):",
"    return pd.Series(np.minimum(_num(a), _num(b)))",
"",
"",
"def _ABS(x):",
"    return _num(x).abs()",
"",
"",
"def _BARSCOUNT(x):",
"    return _num(x).notna().cumsum().astype(float)",
"",
"",
"def _VALUEWHEN(c, x):",
"    cond = _s(c) != 0",
"    return _num(x).where(cond).ffill()",
"",
"",
"def _FILTER(x, n):",
"    n = _int_arg(n)",
"    cond = (_s(x) != 0).to_numpy()",
"    out = np.zeros(len(cond), dtype=bool)",
"    block = 0",
"    for i, v in enumerate(cond):",
"        if block > 0:",
"            block -= 1",
"            continue",
"        if v:",
"            out[i] = True",
"            block = n",
"    return pd.Series(out)",
"",
"",
"def _BARSLASTCOUNT(x):",
"    cond = (_s(x) != 0).to_numpy()",
"    out = np.zeros(len(cond), dtype=float)",
"    run = 0",
"    for i, v in enumerate(cond):",
"        run = run + 1 if v else 0",
"        out[i] = run",
"    return pd.Series(out)",
"",
"",
"def _INTPART(x):",
"    return pd.Series(np.trunc(_num(x)))",
"# ============================ 内联运行时结束 ============================",
"",
"# ---------------- 条件求值的受限命名空间 ----------------",
"import numpy as np",
"import pandas as pd",
"",
"_TDX_ALIAS = {",
"    \"MA\": \"_MA\", \"EMA\": \"_EMA\", \"SMA\": \"_SMA\", \"REF\": \"_REF\", \"CROSS\": \"_CROSS\",",
"    \"HHV\": \"_HHV\", \"LLV\": \"_LLV\", \"STD\": \"_STD\", \"STDP\": \"_STDP\", \"SUM\": \"_SUM\",",
"    \"COUNT\": \"_COUNT\", \"BARSLAST\": \"_BARSLAST\", \"IF\": \"_IF\", \"MAX\": \"_MAX\",",
"    \"MIN\": \"_MIN\", \"ABS\": \"_ABS\", \"BARSCOUNT\": \"_BARSCOUNT\",",
"    \"VALUEWHEN\": \"_VALUEWHEN\", \"FILTER\": \"_FILTER\",",
"    \"BARSLASTCOUNT\": \"_BARSLASTCOUNT\", \"INTPART\": \"_INTPART\", \"DIV\": \"_DIV\",",
"}",
"_NS = {alias: globals()[impl] for alias, impl in _TDX_ALIAS.items() if impl in globals()}",
"",
"# ---------------- 槽位（Q8 追溯见 package.json 的 q8_trace） ----------------",
"ENTRY_EXPR = \"CROSS(MA(CLOSE,20),MA(CLOSE,60))\"",
"EXIT_EXPR = \"CLOSE<MA(CLOSE,20)\"",
"TIMEFRAME = \"1d\"",
"SIZING = \"full\"",
"DIRECTION = \"only_long\"",
"UNIVERSE = \"510300.SH,510500.SH,159915.SZ\"",
"FILTERS = []",
"TOP_N = 5",
"",
"# ---------------- 运行时 ----------------",
"CFG_ID = 'd3ac29c4ea8c'",
"_N_TOTAL = 0",
"_BUF = {}",
"_LAST = {}",
"",
"",
"def _push(data, sc):",
"    \"\"\"逐根追加历史。条件表达式已被 Q7 约束为无未来函数，故重放等价于全序列计算。\"\"\"",
"    global _N_TOTAL",
"    b = _BUF.setdefault(sc, {\"open\": [], \"high\": [], \"low\": [],",
"                             \"close\": [], \"volume\": [], \"amount\": [], \"preClose\": []})",
"    for f in b:",
"        b[f].append(float(khPrice(data, sc, f)))",
"    _N_TOTAL = len(b[\"close\"])",
"    return {\"OPEN\": np.asarray(b[\"open\"], float), \"HIGH\": np.asarray(b[\"high\"], float),",
"            \"LOW\": np.asarray(b[\"low\"], float), \"CLOSE\": np.asarray(b[\"close\"], float),",
"            \"VOL\": np.asarray(b[\"volume\"], float),",
"            \"AMOUNT\": np.asarray(b[\"amount\"], float),",
"            \"PRECLOSE\": np.asarray(b[\"preClose\"], float)}",
"",
"",
"def _eval(expr, cols):",
"    \"\"\"在受限命名空间里求值一条条件表达式，返回最后一个 bool。",
"",
"    `_NS` 里只有白名单函数与基础列，**没有 `__builtins__`**，所以这段",
"    eval 不可能拿到 open/import/os 之类的东西。表达式本身在入库阶段",
"    已被 `c/slots/schema.py` 用 TDX 解析器校验过（能解析、无未来函数、",
"    全在白名单内）。",
"    \"\"\"",
"    ns = dict(_NS)",
"    ns.update(cols)",
"    v = eval(expr, {\"__builtins__\": {}}, ns)   # noqa: S307  受限命名空间",
"    return bool(v.iloc[-1]) if hasattr(v, \"iloc\") else bool(v)",
"",
"",
"def init(stocks=None, data=None):",
"    logging.info(\"[C:%s] 启动 UNIVERSE=%s TIMEFRAME=%s DIRECTION=%s\",",
"                 CFG_ID, UNIVERSE, TIMEFRAME, DIRECTION)",
"    if DIRECTION != \"only_long\":",
"        logging.warning(\"[C:%s] 本账户类型不支持做空，空头信号将被忽略\", CFG_ID)",
"",
"",
"def khHandlebar(data):",
"    signals = []",
"    for sc in khGet(data, \"stocks\"):",
"        cols = _push(data, sc)",
"        prev = _LAST.get(sc, {\"buy\": False, \"sell\": False})",
"        try:",
"            buy = _eval(ENTRY_EXPR, cols)",
"            sell = _eval(EXIT_EXPR, cols)",
"        except Exception as e:",
"            logging.error(\"[%s] 条件求值失败：%s\", sc, e)",
"            continue",
"",
"        # filters 槽位（D55）：任一条不满足 → 当日不买。",
"        # **只拦买入，不拦卖出**：过滤条件通常是\"标的在长期均线上方才做\"，",
"        # 用它拦卖出会让已开的仓平不掉，回测会变成一直持仓。",
"        if buy and FILTERS:",
"            for _f in FILTERS:",
"                try:",
"                    if not _eval(_f, cols):",
"                        logging.info(\"[%s] 过滤未通过，本日不买：%s\", sc, _f)",
"                        buy = False",
"                        break",
"                except Exception as e:",
"                    logging.error(\"[%s] 过滤求值失败，按不通过处理：%s %s\", sc, _f, e)",
"                    buy = False",
"                    break",
"",
"        # Q12 买卖互斥：同一天同时触发 → 两边都不做并记日志，不许默默选一边",
"        if buy and sell:",
"            logging.warning(\"[%s] Q12 同一天同时触发买与卖，本日跳过\", sc)",
"            _LAST[sc] = {\"buy\": buy, \"sell\": sell}",
"            continue",
"",
"        price = khPrice(data, sc, \"close\")",
"        has = khHas(data, sc)",
"        ratio = 1.0 if SIZING == \"full\" else (0.5 if SIZING == \"half\" else 1.0)",
"        if buy and not prev[\"buy\"] and not has:",
"            signals.extend(generate_signal(data, sc, price, ratio, \"buy\", \"C buy\"))",
"        elif sell and not prev[\"sell\"] and has:",
"            signals.extend(generate_signal(data, sc, price, 1.0, \"sell\", \"C sell\"))",
"        _LAST[sc] = {\"buy\": buy, \"sell\": sell}",
"    return signals"
],
"code_lines": [
{
"n": 1,
"text": "# coding: utf-8"
},
{
"n": 2,
"text": "# ============================================================================="
},
{
"n": 3,
"text": "# 本文件由 quant/c/render/render.py 渲染生成 —— 不要手改。"
},
{
"n": 4,
"text": "# 改需求请回去改 config.json 再渲染；手改会在下一次渲染时被覆盖，"
},
{
"n": 5,
"text": "# 而且会破坏「同一份 config 渲染两次字节级一致」（P-C Q11）。"
},
{
"n": 6,
"text": "#"
},
{
"n": 7,
"text": "#   strategy_type : pool_rotation"
},
{
"n": 8,
"text": "#   template      : pool_selection"
},
{
"n": 9,
"text": "#   cfg_id        : d3ac29c4ea8c"
},
{
"n": 10,
"text": "# ============================================================================="
},
{
"n": 11,
"text": "from khQuantImport import *"
},
{
"n": 12,
"text": "import logging"
},
{
"n": 13,
"text": ""
},
{
"n": 14,
"text": "# ================= 内联运行时（语义 == quant/b/parser/funcs.py） ================="
},
{
"n": 15,
"text": "# 不要改这里的语义。改 funcs.py 时必须同步这里，否则一致率失去意义。"
},
{
"n": 16,
"text": "import math"
},
{
"n": 17,
"text": "import numpy as np"
},
{
"n": 18,
"text": "import pandas as pd"
},
{
"n": 19,
"text": ""
},
{
"n": 20,
"text": ""
},
{
"n": 21,
"text": "def _s(x):"
},
{
"n": 22,
"text": "    if isinstance(x, pd.Series):"
},
{
"n": 23,
"text": "        return x.reset_index(drop=True)"
},
{
"n": 24,
"text": "    if isinstance(x, np.ndarray):"
},
{
"n": 25,
"text": "        return pd.Series(x)"
},
{
"n": 26,
"text": "    if isinstance(x, (list, tuple)):"
},
{
"n": 27,
"text": "        return pd.Series(list(x))"
},
{
"n": 28,
"text": "    return pd.Series([x] * _N_TOTAL, dtype=float)"
},
{
"n": 29,
"text": ""
},
{
"n": 30,
"text": ""
},
{
"n": 31,
"text": "def _num(x):"
},
{
"n": 32,
"text": "    return pd.to_numeric(_s(x), errors=\"coerce\").astype(float)"
},
{
"n": 33,
"text": ""
},
{
"n": 34,
"text": ""
},
{
"n": 35,
"text": "def _DIV(a, b):"
},
{
"n": 36,
"text": "    \"\"\"除零 → NaN。inf 会让后续 >=/< 比较恒真，静默产出假信号。\"\"\""
},
{
"n": 37,
"text": "    A, B = _num(a), _num(b)"
},
{
"n": 38,
"text": "    return A / B.replace(0.0, np.nan)"
},
{
"n": 39,
"text": ""
},
{
"n": 40,
"text": ""
},
{
"n": 41,
"text": "def _int_arg(x):"
},
{
"n": 42,
"text": "    v = float(np.asarray(x).ravel()[0])"
},
{
"n": 43,
"text": "    if v != int(v):"
},
{
"n": 44,
"text": "        raise ValueError(\"窗口参数必须为整数，收到 %r\" % (v,))"
},
{
"n": 45,
"text": "    return int(v)"
},
{
"n": 46,
"text": ""
},
{
"n": 47,
"text": ""
},
{
"n": 48,
"text": "def _B(x):"
},
{
"n": 49,
"text": "    \"\"\"布尔归一：NaN/缺失一律 False。必须与 b/parser/funcs.bool_series 逐字同口径。\"\"\""
},
{
"n": 50,
"text": "    s = _s(x)"
},
{
"n": 51,
"text": "    if s.dtype == bool:"
},
{
"n": 52,
"text": "        return s.fillna(False).astype(bool)"
},
{
"n": 53,
"text": "    return pd.to_numeric(s, errors=\"coerce\").fillna(0) != 0"
},
{
"n": 54,
"text": ""
},
{
"n": 55,
"text": ""
},
{
"n": 56,
"text": "def _AND(*xs):"
},
{
"n": 57,
"text": "    out = _B(xs[0])"
},
{
"n": 58,
"text": "    for x in xs[1:]:"
},
{
"n": 59,
"text": "        out = out & _B(x)"
},
{
"n": 60,
"text": "    return out"
},
{
"n": 61,
"text": ""
},
{
"n": 62,
"text": ""
},
{
"n": 63,
"text": "def _OR(*xs):"
},
{
"n": 64,
"text": "    out = _B(xs[0])"
},
{
"n": 65,
"text": "    for x in xs[1:]:"
},
{
"n": 66,
"text": "        out = out | _B(x)"
},
{
"n": 67,
"text": "    return out"
},
{
"n": 68,
"text": ""
},
{
"n": 69,
"text": ""
},
{
"n": 70,
"text": "def _MA(x, n):"
},
{
"n": 71,
"text": "    n = _int_arg(n)"
},
{
"n": 72,
"text": "    return _num(x).rolling(n, min_periods=n).mean()"
},
{
"n": 73,
"text": ""
},
{
"n": 74,
"text": ""
},
{
"n": 75,
"text": "def _EMA(x, n):"
},
{
"n": 76,
"text": "    n = _int_arg(n)"
},
{
"n": 77,
"text": "    return _num(x).ewm(span=n, adjust=False).mean()"
},
{
"n": 78,
"text": ""
},
{
"n": 79,
"text": ""
},
{
"n": 80,
"text": "def _SMA(x, n, m):"
},
{
"n": 81,
"text": "    n, m = _int_arg(n), _int_arg(m)"
},
{
"n": 82,
"text": "    if n <= 0:"
},
{
"n": 83,
"text": "        raise ValueError(\"SMA 的 N 必须 > 0\")"
},
{
"n": 84,
"text": "    return _num(x).ewm(alpha=m / n, adjust=False).mean()"
},
{
"n": 85,
"text": ""
},
{
"n": 86,
"text": ""
},
{
"n": 87,
"text": "def _REF(x, n):"
},
{
"n": 88,
"text": "    n = _int_arg(n)"
},
{
"n": 89,
"text": "    if n < 0:"
},
{
"n": 90,
"text": "        raise ValueError(\"REF 负参 %d = 引用未来数据（Q7 一票否决）\" % n)"
},
{
"n": 91,
"text": "    return _num(x).shift(n)"
},
{
"n": 92,
"text": ""
},
{
"n": 93,
"text": ""
},
{
"n": 94,
"text": "def _CROSS(a, b):"
},
{
"n": 95,
"text": "    A, B = _num(a), _num(b)"
},
{
"n": 96,
"text": "    return (A > B) & (A.shift(1) <= B.shift(1))"
},
{
"n": 97,
"text": ""
},
{
"n": 98,
"text": ""
},
{
"n": 99,
"text": "def _HHV(x, n):"
},
{
"n": 100,
"text": "    n = _int_arg(n)"
},
{
"n": 101,
"text": "    return _num(x).rolling(n, min_periods=1).max()"
},
{
"n": 102,
"text": ""
},
{
"n": 103,
"text": ""
},
{
"n": 104,
"text": "def _LLV(x, n):"
},
{
"n": 105,
"text": "    n = _int_arg(n)"
},
{
"n": 106,
"text": "    return _num(x).rolling(n, min_periods=1).min()"
},
{
"n": 107,
"text": ""
},
{
"n": 108,
"text": ""
},
{
"n": 109,
"text": "def _STD(x, n):"
},
{
"n": 110,
"text": "    n = _int_arg(n)"
},
{
"n": 111,
"text": "    return _num(x).rolling(n, min_periods=n).std(ddof=1)"
},
{
"n": 112,
"text": ""
},
{
"n": 113,
"text": ""
},
{
"n": 114,
"text": "def _STDP(x, n):"
},
{
"n": 115,
"text": "    n = _int_arg(n)"
},
{
"n": 116,
"text": "    return _num(x).rolling(n, min_periods=n).std(ddof=0)"
},
{
"n": 117,
"text": ""
},
{
"n": 118,
"text": ""
},
{
"n": 119,
"text": "def _SUM(x, n):"
},
{
"n": 120,
"text": "    n = _int_arg(n)"
},
{
"n": 121,
"text": "    s = _num(x)"
},
{
"n": 122,
"text": "    return s.cumsum() if n == 0 else s.rolling(n, min_periods=n).sum()"
},
{
"n": 123,
"text": ""
},
{
"n": 124,
"text": ""
},
{
"n": 125,
"text": "def _COUNT(x, n):"
},
{
"n": 126,
"text": "    n = _int_arg(n)"
},
{
"n": 127,
"text": "    s = _num(_s(x) != 0)"
},
{
"n": 128,
"text": "    return s.cumsum() if n == 0 else s.rolling(n, min_periods=n).sum()"
},
{
"n": 129,
"text": ""
},
{
"n": 130,
"text": ""
},
{
"n": 131,
"text": "def _BARSLAST(x):"
},
{
"n": 132,
"text": "    cond = (_s(x) != 0).to_numpy()"
},
{
"n": 133,
"text": "    out = np.full(len(cond), np.nan)"
},
{
"n": 134,
"text": "    last = -1"
},
{
"n": 135,
"text": "    for i, v in enumerate(cond):"
},
{
"n": 136,
"text": "        if v:"
},
{
"n": 137,
"text": "            last = i"
},
{
"n": 138,
"text": "        out[i] = (i - last) if last >= 0 else np.nan"
},
{
"n": 139,
"text": "    return pd.Series(out)"
},
{
"n": 140,
"text": ""
},
{
"n": 141,
"text": ""
},
{
"n": 142,
"text": "def _IF(cond, a, b):"
},
{
"n": 143,
"text": "    c = (_s(cond) != 0).to_numpy()"
},
{
"n": 144,
"text": "    av, bv = _s(a), _s(b)"
},
{
"n": 145,
"text": "    if av.dtype == bool or bv.dtype == bool:"
},
{
"n": 146,
"text": "        return pd.Series(np.where(c, av.fillna(False).astype(bool),"
},
{
"n": 147,
"text": "                                  bv.fillna(False).astype(bool)))"
},
{
"n": 148,
"text": "    return pd.Series(np.where(c, _num(av), _num(bv)))"
},
{
"n": 149,
"text": ""
},
{
"n": 150,
"text": ""
},
{
"n": 151,
"text": "def _MAX(a, b):"
},
{
"n": 152,
"text": "    return pd.Series(np.maximum(_num(a), _num(b)))"
},
{
"n": 153,
"text": ""
},
{
"n": 154,
"text": ""
},
{
"n": 155,
"text": "def _MIN(a, b):"
},
{
"n": 156,
"text": "    return pd.Series(np.minimum(_num(a), _num(b)))"
},
{
"n": 157,
"text": ""
},
{
"n": 158,
"text": ""
},
{
"n": 159,
"text": "def _ABS(x):"
},
{
"n": 160,
"text": "    return _num(x).abs()"
},
{
"n": 161,
"text": ""
},
{
"n": 162,
"text": ""
},
{
"n": 163,
"text": "def _BARSCOUNT(x):"
},
{
"n": 164,
"text": "    return _num(x).notna().cumsum().astype(float)"
},
{
"n": 165,
"text": ""
},
{
"n": 166,
"text": ""
},
{
"n": 167,
"text": "def _VALUEWHEN(c, x):"
},
{
"n": 168,
"text": "    cond = _s(c) != 0"
},
{
"n": 169,
"text": "    return _num(x).where(cond).ffill()"
},
{
"n": 170,
"text": ""
},
{
"n": 171,
"text": ""
},
{
"n": 172,
"text": "def _FILTER(x, n):"
},
{
"n": 173,
"text": "    n = _int_arg(n)"
},
{
"n": 174,
"text": "    cond = (_s(x) != 0).to_numpy()"
},
{
"n": 175,
"text": "    out = np.zeros(len(cond), dtype=bool)"
},
{
"n": 176,
"text": "    block = 0"
},
{
"n": 177,
"text": "    for i, v in enumerate(cond):"
},
{
"n": 178,
"text": "        if block > 0:"
},
{
"n": 179,
"text": "            block -= 1"
},
{
"n": 180,
"text": "            continue"
},
{
"n": 181,
"text": "        if v:"
},
{
"n": 182,
"text": "            out[i] = True"
},
{
"n": 183,
"text": "            block = n"
},
{
"n": 184,
"text": "    return pd.Series(out)"
},
{
"n": 185,
"text": ""
},
{
"n": 186,
"text": ""
},
{
"n": 187,
"text": "def _BARSLASTCOUNT(x):"
},
{
"n": 188,
"text": "    cond = (_s(x) != 0).to_numpy()"
},
{
"n": 189,
"text": "    out = np.zeros(len(cond), dtype=float)"
},
{
"n": 190,
"text": "    run = 0"
},
{
"n": 191,
"text": "    for i, v in enumerate(cond):"
},
{
"n": 192,
"text": "        run = run + 1 if v else 0"
},
{
"n": 193,
"text": "        out[i] = run"
},
{
"n": 194,
"text": "    return pd.Series(out)"
},
{
"n": 195,
"text": ""
},
{
"n": 196,
"text": ""
},
{
"n": 197,
"text": "def _INTPART(x):"
},
{
"n": 198,
"text": "    return pd.Series(np.trunc(_num(x)))"
},
{
"n": 199,
"text": "# ============================ 内联运行时结束 ============================"
},
{
"n": 200,
"text": ""
},
{
"n": 201,
"text": "# ---------------- 条件求值的受限命名空间 ----------------"
},
{
"n": 202,
"text": "import numpy as np"
},
{
"n": 203,
"text": "import pandas as pd"
},
{
"n": 204,
"text": ""
},
{
"n": 205,
"text": "_TDX_ALIAS = {"
},
{
"n": 206,
"text": "    \"MA\": \"_MA\", \"EMA\": \"_EMA\", \"SMA\": \"_SMA\", \"REF\": \"_REF\", \"CROSS\": \"_CROSS\","
},
{
"n": 207,
"text": "    \"HHV\": \"_HHV\", \"LLV\": \"_LLV\", \"STD\": \"_STD\", \"STDP\": \"_STDP\", \"SUM\": \"_SUM\","
},
{
"n": 208,
"text": "    \"COUNT\": \"_COUNT\", \"BARSLAST\": \"_BARSLAST\", \"IF\": \"_IF\", \"MAX\": \"_MAX\","
},
{
"n": 209,
"text": "    \"MIN\": \"_MIN\", \"ABS\": \"_ABS\", \"BARSCOUNT\": \"_BARSCOUNT\","
},
{
"n": 210,
"text": "    \"VALUEWHEN\": \"_VALUEWHEN\", \"FILTER\": \"_FILTER\","
},
{
"n": 211,
"text": "    \"BARSLASTCOUNT\": \"_BARSLASTCOUNT\", \"INTPART\": \"_INTPART\", \"DIV\": \"_DIV\","
},
{
"n": 212,
"text": "}"
},
{
"n": 213,
"text": "_NS = {alias: globals()[impl] for alias, impl in _TDX_ALIAS.items() if impl in globals()}"
},
{
"n": 214,
"text": ""
},
{
"n": 215,
"text": "# ---------------- 槽位（Q8 追溯见 package.json 的 q8_trace） ----------------"
},
{
"n": 216,
"text": "ENTRY_EXPR = \"CROSS(MA(CLOSE,20),MA(CLOSE,60))\""
},
{
"n": 217,
"text": "EXIT_EXPR = \"CLOSE<MA(CLOSE,20)\""
},
{
"n": 218,
"text": "TIMEFRAME = \"1d\""
},
{
"n": 219,
"text": "SIZING = \"full\""
},
{
"n": 220,
"text": "DIRECTION = \"only_long\""
},
{
"n": 221,
"text": "UNIVERSE = \"510300.SH,510500.SH,159915.SZ\""
},
{
"n": 222,
"text": "FILTERS = []"
},
{
"n": 223,
"text": "TOP_N = 5"
},
{
"n": 224,
"text": ""
},
{
"n": 225,
"text": "# ---------------- 运行时 ----------------"
},
{
"n": 226,
"text": "CFG_ID = 'd3ac29c4ea8c'"
},
{
"n": 227,
"text": "_N_TOTAL = 0"
},
{
"n": 228,
"text": "_BUF = {}"
},
{
"n": 229,
"text": "_LAST = {}"
},
{
"n": 230,
"text": ""
},
{
"n": 231,
"text": ""
},
{
"n": 232,
"text": "def _push(data, sc):"
},
{
"n": 233,
"text": "    \"\"\"逐根追加历史。条件表达式已被 Q7 约束为无未来函数，故重放等价于全序列计算。\"\"\""
},
{
"n": 234,
"text": "    global _N_TOTAL"
},
{
"n": 235,
"text": "    b = _BUF.setdefault(sc, {\"open\": [], \"high\": [], \"low\": [],"
},
{
"n": 236,
"text": "                             \"close\": [], \"volume\": [], \"amount\": [], \"preClose\": []})"
},
{
"n": 237,
"text": "    for f in b:"
},
{
"n": 238,
"text": "        b[f].append(float(khPrice(data, sc, f)))"
},
{
"n": 239,
"text": "    _N_TOTAL = len(b[\"close\"])"
},
{
"n": 240,
"text": "    return {\"OPEN\": np.asarray(b[\"open\"], float), \"HIGH\": np.asarray(b[\"high\"], float),"
},
{
"n": 241,
"text": "            \"LOW\": np.asarray(b[\"low\"], float), \"CLOSE\": np.asarray(b[\"close\"], float),"
},
{
"n": 242,
"text": "            \"VOL\": np.asarray(b[\"volume\"], float),"
},
{
"n": 243,
"text": "            \"AMOUNT\": np.asarray(b[\"amount\"], float),"
},
{
"n": 244,
"text": "            \"PRECLOSE\": np.asarray(b[\"preClose\"], float)}"
},
{
"n": 245,
"text": ""
},
{
"n": 246,
"text": ""
},
{
"n": 247,
"text": "def _eval(expr, cols):"
},
{
"n": 248,
"text": "    \"\"\"在受限命名空间里求值一条条件表达式，返回最后一个 bool。"
},
{
"n": 249,
"text": ""
},
{
"n": 250,
"text": "    `_NS` 里只有白名单函数与基础列，**没有 `__builtins__`**，所以这段"
},
{
"n": 251,
"text": "    eval 不可能拿到 open/import/os 之类的东西。表达式本身在入库阶段"
},
{
"n": 252,
"text": "    已被 `c/slots/schema.py` 用 TDX 解析器校验过（能解析、无未来函数、"
},
{
"n": 253,
"text": "    全在白名单内）。"
},
{
"n": 254,
"text": "    \"\"\""
},
{
"n": 255,
"text": "    ns = dict(_NS)"
},
{
"n": 256,
"text": "    ns.update(cols)"
},
{
"n": 257,
"text": "    v = eval(expr, {\"__builtins__\": {}}, ns)   # noqa: S307  受限命名空间"
},
{
"n": 258,
"text": "    return bool(v.iloc[-1]) if hasattr(v, \"iloc\") else bool(v)"
},
{
"n": 259,
"text": ""
},
{
"n": 260,
"text": ""
},
{
"n": 261,
"text": "def init(stocks=None, data=None):"
},
{
"n": 262,
"text": "    logging.info(\"[C:%s] 启动 UNIVERSE=%s TIMEFRAME=%s DIRECTION=%s\","
},
{
"n": 263,
"text": "                 CFG_ID, UNIVERSE, TIMEFRAME, DIRECTION)"
},
{
"n": 264,
"text": "    if DIRECTION != \"only_long\":"
},
{
"n": 265,
"text": "        logging.warning(\"[C:%s] 本账户类型不支持做空，空头信号将被忽略\", CFG_ID)"
},
{
"n": 266,
"text": ""
},
{
"n": 267,
"text": ""
},
{
"n": 268,
"text": "def khHandlebar(data):"
},
{
"n": 269,
"text": "    signals = []"
},
{
"n": 270,
"text": "    for sc in khGet(data, \"stocks\"):"
},
{
"n": 271,
"text": "        cols = _push(data, sc)"
},
{
"n": 272,
"text": "        prev = _LAST.get(sc, {\"buy\": False, \"sell\": False})"
},
{
"n": 273,
"text": "        try:"
},
{
"n": 274,
"text": "            buy = _eval(ENTRY_EXPR, cols)"
},
{
"n": 275,
"text": "            sell = _eval(EXIT_EXPR, cols)"
},
{
"n": 276,
"text": "        except Exception as e:"
},
{
"n": 277,
"text": "            logging.error(\"[%s] 条件求值失败：%s\", sc, e)"
},
{
"n": 278,
"text": "            continue"
},
{
"n": 279,
"text": ""
},
{
"n": 280,
"text": "        # filters 槽位（D55）：任一条不满足 → 当日不买。"
},
{
"n": 281,
"text": "        # **只拦买入，不拦卖出**：过滤条件通常是\"标的在长期均线上方才做\"，"
},
{
"n": 282,
"text": "        # 用它拦卖出会让已开的仓平不掉，回测会变成一直持仓。"
},
{
"n": 283,
"text": "        if buy and FILTERS:"
},
{
"n": 284,
"text": "            for _f in FILTERS:"
},
{
"n": 285,
"text": "                try:"
},
{
"n": 286,
"text": "                    if not _eval(_f, cols):"
},
{
"n": 287,
"text": "                        logging.info(\"[%s] 过滤未通过，本日不买：%s\", sc, _f)"
},
{
"n": 288,
"text": "                        buy = False"
},
{
"n": 289,
"text": "                        break"
},
{
"n": 290,
"text": "                except Exception as e:"
},
{
"n": 291,
"text": "                    logging.error(\"[%s] 过滤求值失败，按不通过处理：%s %s\", sc, _f, e)"
},
{
"n": 292,
"text": "                    buy = False"
},
{
"n": 293,
"text": "                    break"
},
{
"n": 294,
"text": ""
},
{
"n": 295,
"text": "        # Q12 买卖互斥：同一天同时触发 → 两边都不做并记日志，不许默默选一边"
},
{
"n": 296,
"text": "        if buy and sell:"
},
{
"n": 297,
"text": "            logging.warning(\"[%s] Q12 同一天同时触发买与卖，本日跳过\", sc)"
},
{
"n": 298,
"text": "            _LAST[sc] = {\"buy\": buy, \"sell\": sell}"
},
{
"n": 299,
"text": "            continue"
},
{
"n": 300,
"text": ""
},
{
"n": 301,
"text": "        price = khPrice(data, sc, \"close\")"
},
{
"n": 302,
"text": "        has = khHas(data, sc)"
},
{
"n": 303,
"text": "        ratio = 1.0 if SIZING == \"full\" else (0.5 if SIZING == \"half\" else 1.0)"
},
{
"n": 304,
"text": "        if buy and not prev[\"buy\"] and not has:"
},
{
"n": 305,
"text": "            signals.extend(generate_signal(data, sc, price, ratio, \"buy\", \"C buy\"))"
},
{
"n": 306,
"text": "        elif sell and not prev[\"sell\"] and has:"
},
{
"n": 307,
"text": "            signals.extend(generate_signal(data, sc, price, 1.0, \"sell\", \"C sell\"))"
},
{
"n": 308,
"text": "        _LAST[sc] = {\"buy\": buy, \"sell\": sell}"
},
{
"n": 309,
"text": "    return signals"
}
],
"code_lines_count": 309,
"config_json": {
"slots": {
"costs": {
"quote": "按默认成本",
"value": {
"commission_rate": 0.0003,
"slippage_ticks": 1
}
},
"direction": {
"quote": "只做多",
"value": "only_long"
},
"entry": {
"quote": "20日线上穿60日线就买",
"value": "CROSS(MA(CLOSE,20),MA(CLOSE,60))"
},
"exit": {
"quote": "收盘跌破20日线卖",
"value": "CLOSE<MA(CLOSE,20)"
},
"filters": {
"quote": "不加过滤",
"value": []
},
"sizing": {
"quote": "池内均分（骨架 TOP_N=5 自动均分）",
"value": "full"
},
"timeframe": {
"quote": "看日线",
"value": "1d"
},
"universe": {
"quote": "在沪深300、中证500、创业板三只ETF里挑",
"value": "510300.SH,510500.SH,159915.SZ"
}
},
"strategy_type": "pool_rotation"
},
"config_pretty": "{\n  \"slots\": {\n    \"costs\": {\n      \"quote\": \"按默认成本\",\n      \"value\": {\n        \"commission_rate\": 0.0003,\n        \"slippage_ticks\": 1\n      }\n    },\n    \"direction\": {\n      \"quote\": \"只做多\",\n      \"value\": \"only_long\"\n    },\n    \"entry\": {\n      \"quote\": \"20日线上穿60日线就买\",\n      \"value\": \"CROSS(MA(CLOSE,20),MA(CLOSE,60))\"\n    },\n    \"exit\": {\n      \"quote\": \"收盘跌破20日线卖\",\n      \"value\": \"CLOSE<MA(CLOSE,20)\"\n    },\n    \"filters\": {\n      \"quote\": \"不加过滤\",\n      \"value\": []\n    },\n    \"sizing\": {\n      \"quote\": \"池内均分（骨架 TOP_N=5 自动均分）\",\n      \"value\": \"full\"\n    },\n    \"timeframe\": {\n      \"quote\": \"看日线\",\n      \"value\": \"1d\"\n    },\n    \"universe\": {\n      \"quote\": \"在沪深300、中证500、创业板三只ETF里挑\",\n      \"value\": \"510300.SH,510500.SH,159915.SZ\"\n    }\n  },\n  \"strategy_type\": \"pool_rotation\"\n}",
"config_sha256": null,
"existing_packages": [
{
"created_at": "2026-12-02T09:45:38.762381",
"package_id": "P20261202-C-0005",
"rank": "draft",
"strategy_type": "ma_cross"
},
{
"created_at": "2026-12-03T15:32:31.239803",
"package_id": "P20261203-C-0001",
"rank": "draft",
"strategy_type": "pool_rotation"
},
{
"created_at": "2026-12-03T15:32:31.393775",
"package_id": "P20261203-C-0002",
"rank": "draft",
"strategy_type": "pool_rotation"
},
{
"created_at": "2026-12-03T15:32:31.555225",
"package_id": "P20261203-C-0003",
"rank": "draft",
"strategy_type": "pool_rotation"
},
{
"created_at": "2026-12-03T15:32:31.715716",
"package_id": "P20261203-C-0004",
"rank": "draft",
"strategy_type": "pool_rotation"
}
],
"field_map": [
{
"assumed": false,
"field": "entry.value",
"line": 223,
"slot": "entry",
"source": "20日线上穿60日线就买",
"var": "TOP_N"
},
{
"assumed": false,
"field": "exit.value",
"line": 217,
"slot": "exit",
"source": "收盘跌破20日线卖",
"var": "EXIT_EXPR"
},
{
"assumed": false,
"field": "timeframe.value",
"line": 218,
"slot": "timeframe",
"source": "看日线",
"var": "TIMEFRAME"
},
{
"assumed": false,
"field": "sizing.value",
"line": 219,
"slot": "sizing",
"source": "池内均分（骨架 TOP_N=5 自动均分）",
"var": "SIZING"
},
{
"assumed": false,
"field": "direction.value",
"line": 220,
"slot": "direction",
"source": "只做多",
"var": "DIRECTION"
},
{
"assumed": false,
"field": "universe.value",
"line": 221,
"slot": "universe",
"source": "在沪深300、中证500、创业板三只ETF里挑",
"var": "UNIVERSE"
},
{
"assumed": false,
"field": "filters.value",
"line": 222,
"slot": "filters",
"source": "不加过滤",
"var": "FILTERS"
}
],
"mode": null,
"note": "取 c/work/d3ac29c4ea8c/（config.json + strategy.py 真产物）；packages 为已出包清单",
"packages": [
{
"created_at": "2026-11-30T21:50:17.654812",
"package_id": "P20261130-C-0001",
"rank": "official",
"strategy_type": "ma_cross",
"template_id": "single_timing"
},
{
"created_at": "2026-11-30T21:50:17.709076",
"package_id": "P20261130-C-0002",
"rank": "official",
"strategy_type": "ma_cross",
"template_id": "single_timing"
},
{
"created_at": "2026-11-30T21:50:17.763253",
"package_id": "P20261130-C-0003",
"rank": "official",
"strategy_type": "breakout",
"template_id": "single_timing"
},
{
"created_at": "2026-11-30T21:50:17.822024",
"package_id": "P20261130-C-0004",
"rank": "official",
"strategy_type": "breakout",
"template_id": "single_timing"
},
{
"created_at": "2026-11-30T21:50:17.876565",
"package_id": "P20261130-C-0005",
"rank": "official",
"strategy_type": "ma_cross",
"template_id": "single_timing"
},
{
"created_at": "2026-11-30T21:50:17.933771",
"package_id": "P20261130-C-0006",
"rank": "official",
"strategy_type": "breakout",
"template_id": "single_timing"
},
{
"created_at": "2026-11-30T21:50:17.989074",
"package_id": "P20261130-C-0007",
"rank": "official",
"strategy_type": "ma_cross",
"template_id": "single_timing"
},
{
"created_at": "2026-11-30T21:50:18.045936",
"package_id": "P20261130-C-0008",
"rank": "official",
"strategy_type": "breakout",
"template_id": "single_timing"
},
{
"created_at": "2026-11-30T21:50:18.104089",
"package_id": "P20261130-C-0009",
"rank": "official",
"strategy_type": "ma_cross",
"template_id": "single_timing"
},
{
"created_at": "2026-11-30T21:50:18.159575",
"package_id": "P20261130-C-0010",
"rank": "official",
"strategy_type": "breakout",
"template_id": "single_timing"
},
{
"created_at": "2026-11-30T21:50:18.216217",
"package_id": "P20261130-C-0011",
"rank": "official",
"strategy_type": "ma_cross",
"template_id": "single_timing"
},
{
"created_at": "2026-11-30T21:50:18.277953",
"package_id": "P20261130-C-0012",
"rank": "official",
"strategy_type": "breakout",
"template_id": "single_timing"
},
{
"created_at": "2026-11-30T22:26:28.913373",
"package_id": "P20261130-C-0013",
"rank": "official",
"strategy_type": "ma_cross",
"template_id": "single_timing"
},
{
"created_at": "2026-12-01T04:34:16.052158",
"package_id": "P20261201-C-0001",
"rank": "official",
"strategy_type": "ma_cross",
"template_id": "single_timing"
},
{
"created_at": "2026-12-01T04:34:23.457714",
"package_id": "P20261201-C-0002",
"rank": "draft",
"strategy_type": "ma_cross",
"template_id": "single_timing"
},
{
"created_at": "2026-12-01T04:34:24.412670",
"package_id": "P20261201-C-0003",
"rank": "official",
"strategy_type": "ma_cross",
"template_id": "single_timing"
},
{
"created_at": "2026-12-02T09:45:00.659544",
"package_id": "P20261202-C-0001",
"rank": "draft",
"strategy_type": "ma_cross",
"template_id": "single_timing"
},
{
"created_at": "2026-12-02T09:45:00.744288",
"package_id": "P20261202-C-0002",
"rank": "draft",
"strategy_type": "ma_cross",
"template_id": "single_timing"
},
{
"created_at": "2026-12-02T09:45:38.690456",
"package_id": "P20261202-C-0004",
"rank": "draft",
"strategy_type": "ma_cross",
"template_id": "single_timing"
},
{
"created_at": "2026-12-02T09:45:38.762381",
"package_id": "P20261202-C-0005",
"rank": "draft",
"strategy_type": "ma_cross",
"template_id": "single_timing"
},
{
"created_at": "2026-12-03T15:32:31.239803",
"package_id": "P20261203-C-0001",
"rank": "draft",
"strategy_type": "pool_rotation",
"template_id": "pool_selection"
},
{
"created_at": "2026-12-03T15:32:31.393775",
"package_id": "P20261203-C-0002",
"rank": "draft",
"strategy_type": "pool_rotation",
"template_id": "pool_selection"
},
{
"created_at": "2026-12-03T15:32:31.555225",
"package_id": "P20261203-C-0003",
"rank": "draft",
"strategy_type": "pool_rotation",
"template_id": "pool_selection"
},
{
"created_at": "2026-12-03T15:32:31.715716",
"package_id": "P20261203-C-0004",
"rank": "draft",
"strategy_type": "pool_rotation",
"template_id": "pool_selection"
}
],
"rank": null,
"strategy_sha256": null,
"strategy_type": "pool_rotation",
"template_id": "pool_selection"
},
"endpoint": "c/preview",
"job_id": null,
"job_started_at": null,
"method": "GET",
"ok": true,
"source": "real",
"ts": "2026-12-04 15:47:16"
},
"/api/c/template": {
"data": {
"_adapter": "c/slots/schema.py + c/templates/registry.yaml",
"answers": {},
"index": 0,
"index_disp": "0",
"label": "均线交叉",
"note": "题目按 c/slots/schema.py 的 8 个槽位顺序出；答案落点就是 config.json 的同名槽位",
"progress_disp": "共 8 问 · 第 1 问",
"question": {
"default": null,
"id": "universe",
"kind": "text",
"must_ask": true,
"options": [],
"strategy": "ma_cross",
"text": "你要做哪个标的？给代码，例如 510300.SH",
"typ": "symbol",
"why": "没有默认值：不知道买什么，后面全都白做。**只收代码**——'沪深300ETF' 这种名字进不了 kh 的 stock_list，结果会是 0 笔交易且不报错（D55）"
},
"question_list": [
{
"id": "universe",
"text": "你要做哪个标的？给代码，例如 510300.SH"
},
{
"id": "direction",
"text": "你打算只做多，还是也会做空？"
},
{
"id": "entry",
"text": "你看到什么情况会买？"
},
{
"id": "exit",
"text": "你什么情况下会卖？"
},
{
"id": "sizing",
"text": "每笔用多少仓位？"
},
{
"id": "timeframe",
"text": "看日线还是分钟线？"
},
{
"id": "filters",
"text": "有没有'大盘不好就不做'这类过滤条件？没有就跳过。"
},
{
"id": "costs",
"text": "成本按默认（佣金万 2.5 + 滑点 1 tick）可以吗？"
}
],
"template_id": "single_timing",
"total": 8,
"total_disp": "8",
"type": "ma_cross"
},
"endpoint": "c/template",
"job_id": null,
"job_started_at": null,
"method": "GET",
"ok": true,
"source": "real",
"ts": "2026-12-04 15:47:16"
},
"/api/c/types": {
"data": {
"_adapter": "c/templates/registry.yaml + c/methods/*.yaml",
"as_of": "2026-11-17 11:06:45",
"methods": [
{
"basis": "c/strategy_registry.py::breakout_cfg（已注册，PACKAGE_PLAN 第 3/4/6/8/10/12 条）；\n契约 P-C §4.3 示例二的参数化；\n用途分级 test_scaffold（老板 2026-12-01 00:36 HR-47 澄清）。\n",
"errors": [],
"executable": true,
"fit": "价格在箱子里横了很久，某天放量向上顶出箱顶，你觉得\"这次是真的要走趋势了\"。\n核心是突破\"历史高点\"而不是\"均线交叉\"——触发点与均线法不同，K 线上更早。\n怕的是假突破：冲上去第二天就缩量回到箱里，所以出场锚点要和入场参数解耦。\n",
"id": "breakout",
"name": "突破",
"questions": [
"突破的是前 N 日最高价，还是固定价位？本方法只认前者，后者属于人工挂单。",
"用收盘价突破还是盘中突破？收盘突破信号少但假突破也少。",
"出场用几日均线？必须与入场 N 解耦，否则参数一改出场也跟着飘。",
"滑点按几个最小变动价位算？突破单常在高波动时成交，滑点低估会吃掉收益。"
],
"slots": [
{
"default": 20,
"key": "n",
"meaning": "回看最高价的窗口（交易日）",
"range": "整数，5 <= n <= 120，常用 10/20/25/30/40/55"
},
{
"default": 10,
"key": "exit_ma",
"meaning": "出场均线周期，与 n 解耦",
"range": "整数，5 <= exit_ma < n，常用 5/10/15/20"
},
{
"default": "510500.SH",
"key": "universe",
"meaning": "交易标的（带市场后缀）",
"range": "形如 510500.SH 的场内代码"
},
{
"default": 2,
"key": "slippage_ticks",
"meaning": "滑点跳数",
"range": "非负整数；策略注册表里 breakout 比 ma_cross 多 1 跳"
}
],
"source": "breakout.yaml",
"template": "入场：CLOSE > REF(HHV(CLOSE,{{n}}), 1)\n出场：CLOSE < MA(CLOSE,{{exit_ma}})\n周期：1d；标的：{{universe}}；只做多，满仓；滑点 {{slippage_ticks}} 跳。\n"
},
{
"basis": "老板 2026-12-01 00:36 HR-120 / HR-71：方法论库要覆盖\"量价关系、波浪理论、缠论等\"，\n且新增 yaml 不改代码即可上墙（loader 是 glob 发现，不是白名单）。\n**状态：仅参考（未回测、未注册 strategy_registry、不可出包）**——按元规则 46 标 untested。\n",
"errors": [],
"executable": false,
"fit": "你盯着分时或日线，感觉\"这里是中枢震荡，跌下去就是买点\"，或者说\"这一笔还没走完\"。\n缠论的关键不是背口诀，而是三步机械处理：K 线包含关系 → 分型 → 笔；再由笔构成中枢。\n只有把这三步写成代码，买卖点才有可复现的位置；否则永远是事后画图。\n老板 2026-12-01 要求适配\"缠论\"，属于典型的\"结构型盘感\"。\n",
"id": "chan_theory",
"name": "缠论（分型 · 笔 · 中枢）",
"questions": [
"K 线包含关系怎么处理（向上取高高、向下取低低）？不处理就画不出笔。",
"笔的最小长度是几根 K 线？太短会被噪声打断，太长会漏掉真转折。",
"中枢由几笔构成、区间取哪几笔的重叠？重叠区间才是\"中枢\"，不是最高最低。",
"一买/二买/三买只做哪一种？三种的风险与频率完全不同，混做等于没有规则。"
],
"slots": [
{
"default": 5,
"key": "min_bars_per_bi",
"meaning": "一笔至少包含的合并后 K 线根数",
"range": "整数，3 <= min_bars_per_bi <= 9，常用 5"
},
{
"default": 3,
"key": "zhongshu_bi",
"meaning": "构成一个中枢所需的笔数",
"range": "3 或 5（奇数）"
},
{
"default": "三买",
"key": "buy_point",
"meaning": "只做哪类买点",
"range": "一买 / 二买 / 三买"
},
{
"default": "510500.SH",
"key": "universe",
"meaning": "交易标的（带市场后缀）",
"range": "形如 510500.SH 的场内代码"
}
],
"source": "chan_theory.yaml",
"template": "K 线合并：向上段取高高、向下段取低低；\n分型 → 笔：每笔 ≥ {{min_bars_per_bi}} 根合并 K 线；\n中枢：连续 {{zhongshu_bi}} 笔的重叠区间 [ZD, ZG]；\n入场：{{buy_point}} —— 三买＝离开中枢后回抽不破 ZG；\n出场：跌回中枢（收盘 < ZG）或出现反向分型；\n周期 1d；标的 {{universe}}；只做多。\n"
},
{
"basis": "老板 2026-12-01 00:36 HR-120 / HR-71：要求方法论库适配\"量价关系、波浪理论、缠论等\"，\n并明确\"不是固定几个内容\"，新增 yaml 不改代码即可上墙。\n**状态：仅参考（未回测、未注册 strategy_registry、不可出包）**——按元规则 46，\n未经历史样本检验的打法必须标 untested，不得当卖点陈述。\n",
"errors": [],
"executable": false,
"fit": "你看到一段上涨里明显有三段冲、两段歇，觉得\"现在是第 3 浪，还有一波\"，\n或者\"这是 B 浪反弹，别追\"。核心不是数得准不准，而是**先定一个可证伪的计数规则**：\n哪一段算推动、哪一段算调整、破了哪个价位就说明数错了。\n老板 2026-12-01 原话要求适配\"波浪理论\"，它属于「结构型盘感」，与均线/突破的触发点不同。\n",
"id": "elliott_wave",
"name": "波浪（推动五浪 / 调整三浪）",
"questions": [
"用哪个周期的收盘价画浪？日线还是周线？周期不同，浪的级别完全不同，混用必然自欺。",
"推动浪用\"创新高\"还是\"回撤不破前低\"来确认？前者要求更严、信号更少。",
"铁律怎么机检：第 4 浪不得进入第 1 浪价格区间（这是唯一能写成断言的规则）。",
"数错了怎么办：跌破哪个价位就判\"计数失效\"并强制退出？必须先写死，否则永远数得对。"
],
"slots": [
{
"default": 5,
"key": "swing_n",
"meaning": "摆动点识别窗口（收盘价的前后极值跨度）",
"range": "整数，3 <= swing_n <= 21，常用 5/8/13"
},
{
"default": 0.618,
"key": "retrace_entry",
"meaning": "允许入场的回撤比例（对上一段推动幅度的回撤）",
"range": "0.236 / 0.382 / 0.500 / 0.618 四档，常用 0.618"
},
{
"default": "auto_from_wave1",
"key": "invalidation",
"meaning": "计数失效价（跌破即平仓），一般取第 1 浪高点",
"range": "由 swing 自动推导，或给定固定价"
},
{
"default": "510300.SH",
"key": "universe",
"meaning": "交易标的（带市场后缀）",
"range": "形如 510300.SH 的场内代码"
}
],
"source": "elliott_wave.yaml",
"template": "摆动点：P = ZIG(CLOSE, {{swing_n}}%) 的交替高低点；\n计数：相邻 5 个摆动点构成推动段，第 3 段幅度须 > 第 1 段；\n入场：第 4 段回撤到 {{retrace_entry}} 且未跌破 {{invalidation}}；\n出场：跌破 {{invalidation}} 或第 5 段新高后回落 {{retrace_entry}}；\n周期 1d；标的 {{universe}}；只做多。\n"
},
{
"basis": "c/strategy_registry.py::ma_cross_cfg（已注册，首个 PACKAGE_PLAN 条目）；\n模板 c/templates/registry.yaml 的 single_timing；\n用途分级 test_scaffold（老板 2026-12-01 00:36 HR-47 澄清：已开发但用途是测试）。\n",
"errors": [],
"executable": true,
"fit": "行情走成缓慢的台阶：涨的时候均线一层层翻多，跌的时候一层层翻空，\n中间没有一根 K 线突然跳空。适合\"我不追涨，等趋势确认再上\"的盘感。\n不适合一字板、突发消息、以及日内高频抖动——那些地方均线会反复假交叉。\n",
"id": "ma_cross",
"name": "均线交叉",
"questions": [
"用哪条快线、哪条慢线？快线必须严格短于慢线，否则交叉没有意义。",
"交叉发生在哪个周期上？日线/60 分钟选一个，不许混用。",
"跌破慢线是立刻卖，还是收盘确认后卖？两者成交价不同。",
"标的是 ETF 还是个股？ETF 免印花税，成本口径不同。"
],
"slots": [
{
"default": 5,
"key": "fast",
"meaning": "快线均线周期（交易日）",
"range": "整数，2 <= fast < slow，常用 5/8/10/20"
},
{
"default": 20,
"key": "slow",
"meaning": "慢线均线周期（交易日）",
"range": "整数，slow > fast，常用 20/30/34/60"
},
{
"default": "510300.SH",
"key": "universe",
"meaning": "交易标的（带市场后缀）",
"range": "形如 510300.SH 的场内代码"
},
{
"default": "1d",
"key": "timeframe",
"meaning": "K 线周期",
"range": "1d 或 60m，与 fast/slow 的单位一致"
},
{
"default": true,
"key": "confirm_at_close",
"meaning": "出场是否收盘确认",
"range": "true（收盘价确认）/ false（盘中触发）"
}
],
"source": "ma_cross.yaml",
"template": "入场：CROSS(MA(CLOSE,{{fast}}), MA(CLOSE,{{slow}}))\n出场：CLOSE < MA(CLOSE,{{slow}})   # confirm_at_close=true 时用收盘价\n周期：{{timeframe}}；标的：{{universe}}；只做多，满仓。\n"
},
{
"basis": "尚未在 c/strategy_registry.py 注册 —— method 文档先于实现（未裁定·默认值）；\n单票上限语义参考老板 HR-44 参数台要求（max_symbol_pos）；\n落地前必须先补注册表条目并通过 c/build.py::validate_cfg，不许直接当 production 报出。\n",
"errors": [],
"executable": true,
"fit": "你有一池子标的（比如几只行业 ETF），谁强就拿谁，弱了就换掉。\n赚的是\"相对强弱\"的钱，不是\"预测指数涨跌\"的钱。盘感是\"总有一只在其间领涨\"。\n坑在于换手：轮动太勤会被成本和冲击吃掉，太慢又拿不到强势段。\n",
"id": "pool_rotation",
"name": "池内轮动",
"questions": [
"池子有多大、由谁定？池子本身是配置，不许在信号里临时拼出来。",
"强弱用什么度量？涨幅排名、动量斜率、还是相对基准的超额？必须选一个。",
"多久调一次仓？换手频率和滑点是直接成本，必须写进模板。",
"单票上限和行业上限是多少？轮动最容易把仓位全压在一只上。"
],
"slots": [
{
"default": "510300.SH,510500.SH,159915.SZ",
"key": "universe",
"meaning": "候选池（逗号分隔的代码列表）",
"range": "至少 2 个形如 510300.SH 的场内代码；长度 >= 2"
},
{
"default": 20,
"key": "lookback",
"meaning": "强弱度量回看窗口（交易日）",
"range": "整数，5 <= lookback <= 60"
},
{
"default": 5,
"key": "rebalance_days",
"meaning": "调仓间隔（交易日）",
"range": "整数，>= 1；越大换手越低"
},
{
"default": 1,
"key": "top_k",
"meaning": "每期持有排名前几名",
"range": "整数，1 <= top_k <= 池子大小"
},
{
"default": 0.35,
"key": "max_symbol_pos",
"meaning": "单票仓位上限（比例）",
"range": "0 < x <= 1"
}
],
"source": "pool_rotation.yaml",
"template": "打分：MOM(CLOSE,{{lookback}})  # 按池内横截面降序\n持仓：每 {{rebalance_days}} 日取前 {{top_k}} 名，等权；单票上限 {{max_symbol_pos}}\n换手：只在调仓日发生，其余日不动。\n"
},
{
"basis": "尚未在 c/strategy_registry.py 注册 —— method 文档先于实现（未裁定·默认值）；\n分形摆动点定义沿用常见 CHF/威廉姆斯分形写法，具体窗口未被裁定；\n落地前必须补注册表条目并通过 c/build.py::validate_cfg，不许直接当 production 报出。\n",
"errors": [],
"executable": false,
"fit": "\"高处更高、低点也更高\"就是上升趋势；反过来是下降。\n比起均线交叉，它看的是摆动点的排列结构，反应更慢但不会被一根假阳线骗进去。\n适合你说不清支撑位在哪、但一眼看得出\"走势很顺\"的那种行情。\n",
"id": "trend_structure",
"name": "趋势结构",
"questions": [
"摆动点怎么定义？用分形（左右各 k 根 K 线）还是固定间隔？定义不同结构不同。",
"至少几个点才能确认趋势？两个点只是连线，三个点才成结构。",
"结构破坏的判定是跌破前低，还是连续两次不创新高？两者出场时机不同。",
"震荡市里结构反复失效怎么办？需要一个\"无趋势\"空仓态，不许硬做。"
],
"slots": [
{
"default": 2,
"key": "fractal_k",
"meaning": "摆动点识别的左右各 k 根 K 线",
"range": "整数，1 <= fractal_k <= 10，常用 2/3"
},
{
"default": 3,
"key": "min_points",
"meaning": "确认趋势所需的最少同向摆动点",
"range": "整数，>= 3"
},
{
"default": "break_prior_low",
"key": "break_rule",
"meaning": "结构破坏判定",
"range": "枚举 break_prior_low / two_failed_highs"
},
{
"default": "flat",
"key": "no_trend_action",
"meaning": "无趋势时的动作",
"range": "枚举 flat（空仓）/ hold（保持原仓）；默认 flat"
}
],
"source": "trend_structure.yaml",
"template": "摆动点：FRACTAL(CLOSE,{{fractal_k}})  # 左右各 k 根确认\n上升趋势：连续 {{min_points}} 个 higher-high 且 higher-low\n破坏：{{break_rule}} 成立即平仓；无结构时 {{no_trend_action}}\n"
},
{
"basis": "尚未在 c/strategy_registry.py 注册 —— method 文档先于实现（未裁定·默认值）；\nt_low 属于老板 HR-69 指定的\"20 个高频参数\"之一，参数出处待回填 decision_ref；\n落地前必须补注册表条目与六段式参数文档，不许直接当 production 报出。\n",
"errors": [],
"executable": false,
"fit": "\"缩量回踩不破位\"是很多人的入场点：涨的时候放量、跌的时候缩量，说明抛压不重。\n反过来，\"放量滞涨\"是要跑的信号。这一派不信价格alone，必须把成交量一起看。\n难点在量纲：成交量绝对值不可比，必须先归一化（相对均量）再设阈值。\n",
"id": "volume_price",
"name": "量价关系",
"questions": [
"缩量是相对几日均量？不写清基准，\"缩量\"就是主观词。",
"缩量阈值是多少？0.7 倍还是 0.5 倍？阈值不同信号数量差很多。",
"价格\"不破位\"的锚是什么？前低、均线、还是箱底？",
"量能异常放大时是加仓还是回避？必须写死，不许盘中临时决定。"
],
"slots": [
{
"default": 20,
"key": "vol_ma",
"meaning": "均量基准窗口（交易日）",
"range": "整数，5 <= vol_ma <= 60"
},
{
"default": 0.7,
"key": "t_low",
"meaning": "缩量阈值（当期量 / 均量）",
"range": "0 < t_low < 1，常用 0.5~0.8"
},
{
"default": "ma20",
"key": "price_anchor",
"meaning": "不破位的价格锚",
"range": "枚举 ma20 / prior_low / box_bottom"
},
{
"default": 2.0,
"key": "vol_spike",
"meaning": "放量滞涨的放量倍数阈值",
"range": "浮点数，> 1，常用 2.0"
}
],
"source": "volume_price.yaml",
"template": "入场：VOLUME / MA(VOLUME,{{vol_ma}}) < {{t_low}} 且 CLOSE >= {{price_anchor}}\n出场：VOLUME / MA(VOLUME,{{vol_ma}}) > {{vol_spike}} 且 CLOSE < REF(CLOSE,1)\n量必须先归一化再比阈值，禁止拿绝对成交量做判断。\n"
}
],
"methods_note": "方法论库来自 c/methods/*.yaml，新增一种只需加 yaml 不改代码。executable=false 表示尚未登记进 c/templates/registry.yaml：可看原理与必答问题，但不能直接生成策略包——不假装能用。",
"note": "类型来自 C 侧模板登记表；未登记的类型渲染时会直接抛错，所以这里也只列已登记的",
"types": [
{
"desc": "两条均线金叉买、死叉卖（P-C §4.3 示例一）",
"example": "5日线上穿20日线买，跌破20日线卖",
"label": "均线交叉",
"questions": 8,
"skeleton": "single_timing",
"value": "ma_cross"
},
{
"desc": "突破前 N 日高点买、跌破出场条件卖（P-C §4.3 示例二）",
"example": "收盘价突破前20日最高价买，跌回20日线卖",
"label": "突破",
"questions": 8,
"skeleton": "single_timing",
"value": "breakout"
},
{
"desc": "在标的池里按条件筛选，每天买入触发的前 N 只，仓位按持仓数均分",
"example": "在沪深300里挑，5日线上穿20日线就买，最多同时持5只",
"label": "池内轮动",
"questions": 8,
"skeleton": "pool_selection",
"value": "pool_rotation"
}
]
},
"endpoint": "c/types",
"job_id": null,
"job_started_at": null,
"method": "GET",
"ok": true,
"source": "real",
"ts": "2026-12-04 15:47:16"
},
"/api/d/config": {
"data": {
"_adapter": "config_bridge: d/config.yaml + d/f/registry.yaml + e/config.py",
"_docs": {
"doc_entries": 69,
"doc_path": "d\\param_docs.json",
"fields": [
"meaning",
"pairs_with",
"final_effect",
"chain"
]
},
"drift": {
"mismatch": [],
"mismatch_count": 0,
"src_only": [
{
"desc": "CUSUM ≥ 此值 → 触发 cusum（持续漂移）。**触发阈值**（公式原值），dry 期可校准",
"src": "anomaly.cusum_h",
"value": 4.0
},
{
"desc": "**公式常数**：CUSUM 参考值 k，CUSUM_t = max(0, CUSUM_(t−1) + z_t − 0.",
"src": "anomaly.cusum_k",
"value": 0.5
},
{
"desc": "**公式常数**：N 日累积的 N（(x_t/x_(t−N) − 1)/(σ_daily·√N)）。任务卡 §5.1 只",
"src": "anomaly.drift_n",
"value": 20
},
{
"desc": "N 日累积 ≥ 此值 → 触发 drift。**触发阈值**，dry 期可校准",
"src": "anomaly.drift_threshold",
"value": 3.0
},
{
"desc": "34 源登记表（每源 tracking_days 已写在这里，anomaly 只读不改）",
"src": "anomaly.sources_registry",
"value": "d/sources/registry.yaml"
},
{
"desc": "快档 tracking 天数（P0 第 22 项）：原油/商品期货、北向、涨跌家数、热点情绪、全市场成交额",
"src": "anomaly.tracking_fast",
"value": 3
},
{
"desc": "中档 tracking 天数：VIX/期权 IV、新闻密度、ETF 份额、基差、ETF 成交额",
"src": "anomaly.tracking_mid",
"value": 5
},
{
"desc": "慢档 tracking 天数：汇率、10Y 国债、DR007、信用利差、指数估值",
"src": "anomaly.tracking_slow",
"value": 10
},
{
"desc": "极慢档 tracking 天数：社融、PMI、LPR、季报",
"src": "anomaly.tracking_very_slow",
"value": 20
},
{
"desc": "|z| ≥ 此值 → 触发 single（单日突变）。**触发阈值**：dry 期可用真实序列校准误报率",
"src": "anomaly.z_threshold",
"value": 3.0
},
{
"desc": "**公式常数**：单日 z = (x − μ60) / σ60 的 μ/σ 窗口（天）。改它 = 换公式",
"src": "anomaly.z_window",
"value": 60
},
{
"desc": "第 7 步「账户剩余」预算上限占总资产比例。1.0 = 允许满仓",
"src": "chain.cash_budget",
"value": 1.0
},
{
"desc": "满仓基准【v2.8.29 / HR-106 老板声明账户最多可用 100% 资金】。档位系数 λ 是相对该基准的百分比，",
"src": "chain.full_exposure_base",
"value": 1.0
},
{
"desc": "持仓只数 N【v2.8.29 / HR-110 老板要求控制台可调】。单票上限 = 满仓基准 × 档位系数 ÷ N；N=",
"src": "chain.holdings_n",
"value": 4
},
{
"desc": "行业上限（第 7 步 min 的第 3 项）。一期 ETF 无行业分类字段（etf_list 只有 category=股",
"src": "chain.industry_cap",
"value": 1.0
},
{
"desc": "单行业仓位上限（M2 / R18-01，06-契约-D网关-v3 §9.4）。同一行业持仓权重之和超过该值即拒单；默认 ",
"src": "chain.max_industry_pos",
"value": 0.4
},
{
"desc": "组合总仓位上限（M2 / R18-01，06-契约-D网关-v3 §9.4）。持仓市值/账户权益超过该值即拒单；1.0 ",
"src": "chain.max_total_pos",
"value": 1.0
},
{
"desc": "指令表最多 N 条（第 9 步与 Top-5 调仓粒度对齐）。按 w_capped 降序截断，被截断的记 suppres",
"src": "chain.top_n",
"value": 5
},
{
"desc": "账户总资产（元）。本金 10 万（P0 §1）",
"src": "chain.total_asset",
"value": 100000
},
{
"desc": "纸面记账初始本金（元，P-E §五）。与 chain.total_asset 同值；改它 = 改所有收益率分母，需重走 ",
"src": "cost.INIT_CAPITAL",
"value": 100000.0
},
{
"desc": "券商最低佣金（元/笔，佣金不足此值按此值收）。改它 = 改小单成本，需重走 P0",
"src": "cost.MIN_COMMISSION",
"value": 5.0
},
{
"desc": "ETF 日线数据源（基础）。正式集到 2023-12-29（712,503 行）；as_of 超出时 trading_d",
"src": "data.etf_daily_path",
"value": "data/etf_daily.parquet"
},
{
"desc": ">-",
"src": "dry.f_apply_mode",
"value": "post_cap"
},
{
"desc": "双边佣金",
"src": "e.config.COMMISSION_RATE",
"value": 0.0003
},
{
"desc": "券商最低佣金",
"src": "e.config.MIN_COMMISSION",
"value": 5.0
},
{
"desc": "1 tick 滑点（买入上滑 / 卖出下滑）",
"src": "e.config.SLIPPAGE_TICKS",
"value": 1.0
},
{
"desc": "衰减天数口径。natural_day = 自然日（含周末长假，国庆后首日 0.9^7≈0.478）；与 events/r",
"src": "events.decay_unit",
"value": "natural_day"
},
{
"desc": "层内单个事件的 wᵢ 下限（06 §11.2）。0.0 = **未设置（unset）**：事件层不额外裁剪 w_base",
"src": "events.w_min",
"value": 0.0
},
{
"desc": "自身分位低于此值 → 0.70",
"src": "f.F_liquid.L1_pct",
"value": 0.1
},
{
"desc": "当日/20 日均 < 此值 → 0.50",
"src": "f.F_liquid.L2_ratio",
"value": 0.5
},
{
"desc": "当日/池内中位 < 此值 → 0.60",
"src": "f.F_liquid.L3_vs_median",
"value": 0.3
},
{
"desc": "成交额 +20% 且 指数 20 日 < 0 → M3 背离",
"src": "f.F_volume.vol_diverge",
"value": 0.2
},
{
"desc": "M4 的指数 5 日跌幅阈值",
"src": "f.F_volume.vol_panic_drop",
"value": -0.03
},
{
"desc": "分位高于此值 且 指数 5 日 <−3% → M4 极端",
"src": "f.F_volume.vol_panic_pct",
"value": 0.97
},
{
"desc": "f_daily 输出多少交易日。**临时值 300**（够 250 日分位 + 50 缓冲）；全历史（约 1900 日）",
"src": "f_factors.daily_days",
"value": 300
},
{
"desc": "F 因子每日结果路径（compute.py 产出），scores 从这里取当日 f_total / f_raw",
"src": "f_factors.f_daily_path",
"value": "d/out/f_daily.parquet"
},
{
"desc": "F_total 合成规则。**硬锁 min**，禁止连乘、禁止按顺序截断、禁止设下限（P-D §八 第 2 条）",
"src": "f_factors.total_rule",
"value": "min"
},
{
"desc": "择时健康度 H_regime（第 6b 步乘入）。W6 未接，1.0 = 中性占位",
"src": "health.h_regime",
"value": 1.0
},
{
"desc": "策略健康度 H_strategy（第 6b 步乘入，**不进 S_final**）。W6 策略健康度未接，1.0 = 中",
"src": "health.h_strategy",
"value": 1.0
},
{
"desc": "告警文件前缀 → alerts_YYYYMMDD.json",
"src": "io.alerts_prefix",
"value": "alerts_"
},
{
"desc": "指令表前缀 → orders_YYYYMMDD.csv",
"src": "io.orders_prefix",
"value": "orders_"
},
{
"desc": "产物目录（相对 quant/）。所有产物必须写在工作根内（P0 §0 第 4 条）",
"src": "io.out_dir",
"value": "d/out"
},
{
"desc": "分值文件前缀 → scores_YYYYMMDD.parquet",
"src": "io.scores_prefix",
"value": "scores_"
},
{
"desc": "必须 W_L0 ≥ W_L1 ≥ W_L2 ≥ W_L3；倒挂即加载报错拒绝启动（P-D §九 最后一条）",
"src": "levels.enforce_monotone",
"value": true
},
{
"desc": "计算占位 S₀ 所需最小历史条数；不足 → S₀=NULL 并从池中剔除（不编造）",
"src": "signal.min_history",
"value": 21
},
{
"desc": "占位 S₀ 的动量窗口（交易日）：adj_close_t / adj_close_(t-N) − 1 的横截面百分位",
"src": "signal.momentum_window",
"value": 20
},
{
"desc": "ETF 池类别过滤（P0 第 16 项：宽基 + 行业主题）。跨境/QDII 已从 data/etf_list.parq",
"src": "signal.pool_category",
"value": "股票"
},
{
"desc": "S₀ 来源。upstream = 读 A/B/C 信号表（scores.csv）；proxy_momentum_rank",
"src": "signal.source",
"value": "proxy_momentum_rank"
},
{
"desc": "黑名单是否强制清仓（§七 禁止项 7 点名字段）。默认 false = 永不清仓；置 true 属人工勾选的极端操作，须",
"src": "watchlist.blacklist_force_liquidate",
"value": false
},
{
"desc": "观察名单来源。none = 无名单 → watch=1.0、block_buy=false（黑名单永不清仓）",
"src": "watchlist.source",
"value": "none"
},
{
"desc": "观察名单折减系数（第 3 步 WatchList_coeff，1.0 / 0.5）。黑名单走 blacklist_blo",
"src": "watchlist.watch_coeff",
"value": 0.5
}
],
"src_only_count": 51,
"ui_only": [
{
"group": "exec",
"key": "force_liquidate_requires_confirm",
"reason": "UI 交互约束，不是可调参数（params.html::IRREVERSIBLE 声明，无真源文件承载）",
"ui_value": true
}
],
"ui_only_count": 1
},
"f_dry_run": false,
"groups": [
{
"desc": "改这里会同时影响第 3、5、8 步",
"key": "level",
"params": [
{
"_src": "chain.t_low",
"basis_kind": "decision",
"decision_basis": {
"decision_ref": "W-1",
"label": "裁定",
"quote": "定夺（W-1）：t_low 是准入门槛",
"rationale": "P-D §五 定夺 W-1 明确 t_low 与 H 折减职责不同、折减后不再判第二次；0.26 取自该定夺；裁定原文：「定夺（W-1）：t_low 是准入门槛」",
"recorded": true,
"sources": [
"state/params_lineage.json",
"accept/params.yaml"
],
"status": "ruling"
},
"decision_quote": "定夺（W-1）：t_low 是准入门槛",
"decision_ref": "W-1",
"decision_why": "P-D §五 定夺 W-1 明确 t_low 与 H 折减职责不同、折减后不再判第二次；0.26 取自该定夺",
"desc_src": "准入门槛（0–1 存储，UI 显示 26）。第 6 步只在乘 H 之前判一次；折减后不再判第二次（W-1 定夺）。改 value 需重走 P0",
"disp": "26 分",
"drift": false,
"editable": false,
"explain": {
"basis_kind": "decision",
"chain": "①改它会让 scores 里 t_low_pass 列整体翻转，直接影响发单条数；②它属于「结构参数·锁定」，改 value 按原规则需重走 P0；③与 W_Lx 层级折减串联——W_Lx 变小会先压低 S_final，再让更多标的跌破 t_low，两个参数的效果会叠加。",
"decision_basis": {
"decision_ref": "W-1",
"label": "裁定",
"quote": "定夺（W-1）：t_low 是准入门槛",
"rationale": "P-D §五 定夺 W-1 明确 t_low 与 H 折减职责不同、折减后不再判第二次；0.26 取自该定夺；裁定原文：「定夺（W-1）：t_low 是准入门槛」",
"recorded": true,
"sources": [
"state/params_lineage.json",
"accept/params.yaml"
],
"status": "ruling"
},
"decision_quote": "定夺（W-1）：t_low 是准入门槛",
"decision_ref": "W-1",
"decision_why": "P-D §五 定夺 W-1 明确 t_low 与 H 折减职责不同、折减后不再判第二次；0.26 取自该定夺",
"final_effect": "调高 → 候选池迅速收窄，指令表条数变少、可能空表；调低 → 池子变大，但会把分数本来就低的标的也放进来，单只权重被摊薄。实测当前 0.26 下池内 437 只、发单 5 只。",
"lock_reason_ref": "W-1（contract_deciding）",
"meaning": "准入门槛：第 6 步用 S_final 与它比，低于这个分数直接判不建仓（w_target=0）。0–1 存储，界面显示 26 就是 0.26。只判一次——乘上健康度系数 H 之后不再复判第二次。",
"missing": false,
"pairs_with": [
"chain.max_symbol_pos",
"chain.min_order_amount",
"chain.cash_budget"
],
"path": "chain.t_low"
},
"fmt": "score100",
"help": "存储 0–1，界面显示分数；只在乘健康度之前判一次",
"irrev": false,
"key": "t_low",
"label": "t_low 叠加门槛",
"lock_reason": "锁定值，改需重走 P0",
"lock_reason_ref": "W-1（contract_deciding）",
"max": 0.35,
"min": 0.2,
"src_file": "d/config.yaml",
"src_state": "ok",
"step": 0.0015,
"tier": "fixed",
"tier_label": "已定",
"unit": "分",
"value": 0.26
},
{
"_src": "levels.W_L0",
"basis_kind": "contract_only",
"decision_basis": {
"decision_ref": "契约·P0 第 8 项",
"label": "契约锁定",
"quote": "39-参数主表 #W_L0_L3（05-提示词/P0-公共宪法.md；现行值 0.80 / 0.40 / 0.20 / 0.10）",
"rationale": "值由契约钉死（39-参数主表 #W_L0_L3（05-提示词/P0-公共宪法.md；现行值 0.80 / 0.40 / 0.20 / 0.10））；契约条款 P0 第 8 项 + d/config.yaml locked=true；改这个值不是调参，是改契约口径：须先改契约条款并重走评审，台账才会跟着变",
"recorded": true,
"sources": [
"state/params_lineage.json",
"accept/params.yaml"
],
"status": "contract"
},
"decision_ref": "契约·P0 第 8 项",
"decision_why": "无裁定，但 locked=true 且 basis 指契约条款：值由契约钉死，改它须重走契约",
"desc_src": "L0 层级折减上限（W_Lx 是层级折减上限，不是加成）",
"disp": "0.80",
"drift": false,
"editable": false,
"explain": {
"basis_kind": "contract_only",
"chain": "①与 W_L1/W_L2/W_L3 必须保持 W_L0 ≥ W_L1 ≥ W_L2 ≥ W_L3 的单调性，否则加载时直接报错拒绝启动；②改它会同时改变 S_final 分布，导致 t_low 通过率变化；③历史 E_score 不可与新值对比。",
"decision_basis": {
"decision_ref": "契约·P0 第 8 项",
"label": "契约锁定",
"quote": "39-参数主表 #W_L0_L3（05-提示词/P0-公共宪法.md；现行值 0.80 / 0.40 / 0.20 / 0.10）",
"rationale": "值由契约钉死（39-参数主表 #W_L0_L3（05-提示词/P0-公共宪法.md；现行值 0.80 / 0.40 / 0.20 / 0.10））；契约条款 P0 第 8 项 + d/config.yaml locked=true；改这个值不是调参，是改契约口径：须先改契约条款并重走评审，台账才会跟着变",
"recorded": true,
"sources": [
"state/params_lineage.json",
"accept/params.yaml"
],
"status": "contract"
},
"decision_quote": null,
"decision_ref": "契约·P0 第 8 项",
"decision_why": "无裁定，但 locked=true 且 basis 指契约条款：值由契约钉死，改它须重走契约",
"final_effect": "调低 → 该层事件杀伤力更大，分数降得更狠；调到 1.0 → 该层事件完全不折减，等于关掉。",
"lock_reason_ref": "契约条款 P0 第 8 项 + d/config.yaml locked=true",
"meaning": "L0 层级事件的折减上限（0.8 表示该层事件最多把分数压到 80%）。W_Lx 是折减上限，不是加成系数。",
"missing": false,
"pairs_with": [
"levels.W_L1",
"levels.W_L2",
"levels.W_L3",
"levels.enforce_monotone"
],
"path": "levels.W_L0"
},
"fmt": "num2",
"help": "必须 W_L0 ≥ W_L1 ≥ W_L2 ≥ W_L3",
"irrev": false,
"key": "w_l0",
"label": "W_L0（系统级）",
"lock_reason": "锁定值，改需重走 P0",
"lock_reason_ref": "契约条款 P0 第 8 项 + d/config.yaml locked=true",
"max": 1.0,
"min": 0.0,
"src_file": "d/config.yaml",
"src_state": "ok",
"step": 0.01,
"tier": "fixed",
"tier_label": "已定",
"value": 0.8
},
{
"_src": "levels.W_L1",
"basis_kind": "contract_only",
"decision_basis": {
"decision_ref": "契约·P0 第 8 项",
"label": "契约锁定",
"quote": "39-参数主表 #W_L0_L3（05-提示词/P0-公共宪法.md；现行值 0.80 / 0.40 / 0.20 / 0.10）",
"rationale": "值由契约钉死（39-参数主表 #W_L0_L3（05-提示词/P0-公共宪法.md；现行值 0.80 / 0.40 / 0.20 / 0.10））；契约条款 P0 第 8 项 + d/config.yaml locked=true；改这个值不是调参，是改契约口径：须先改契约条款并重走评审，台账才会跟着变",
"recorded": true,
"sources": [
"state/params_lineage.json",
"accept/params.yaml"
],
"status": "contract"
},
"decision_ref": "契约·P0 第 8 项",
"decision_why": "无裁定，但 locked=true 且 basis 指契约条款：值由契约钉死，改它须重走契约",
"desc_src": "L1 层级折减上限",
"disp": "0.40",
"drift": false,
"editable": false,
"explain": {
"basis_kind": "contract_only",
"chain": "①受单调性约束：必须 ≤ W_L0 且 ≥ W_L2；②与 events.cap_ratio 联动——单主题折减封顶 = W_Lx × cap_ratio。",
"decision_basis": {
"decision_ref": "契约·P0 第 8 项",
"label": "契约锁定",
"quote": "39-参数主表 #W_L0_L3（05-提示词/P0-公共宪法.md；现行值 0.80 / 0.40 / 0.20 / 0.10）",
"rationale": "值由契约钉死（39-参数主表 #W_L0_L3（05-提示词/P0-公共宪法.md；现行值 0.80 / 0.40 / 0.20 / 0.10））；契约条款 P0 第 8 项 + d/config.yaml locked=true；改这个值不是调参，是改契约口径：须先改契约条款并重走评审，台账才会跟着变",
"recorded": true,
"sources": [
"state/params_lineage.json",
"accept/params.yaml"
],
"status": "contract"
},
"decision_quote": null,
"decision_ref": "契约·P0 第 8 项",
"decision_why": "无裁定，但 locked=true 且 basis 指契约条款：值由契约钉死，改它须重走契约",
"final_effect": "调低 → L1 事件（如行业级利空）对分数压制更强。",
"lock_reason_ref": "契约条款 P0 第 8 项 + d/config.yaml locked=true",
"meaning": "L1 层级事件的折减上限。",
"missing": false,
"pairs_with": [
"levels.W_L0",
"levels.W_L2",
"levels.enforce_monotone"
],
"path": "levels.W_L1"
},
"fmt": "num2",
"irrev": false,
"key": "w_l1",
"label": "W_L1（市场级）",
"lock_reason": "锁定值，改需重走 P0",
"lock_reason_ref": "契约条款 P0 第 8 项 + d/config.yaml locked=true",
"max": 1.0,
"min": 0.0,
"src_file": "d/config.yaml",
"src_state": "ok",
"step": 0.01,
"tier": "fixed",
"tier_label": "已定",
"value": 0.4
},
{
"_src": "levels.W_L2",
"basis_kind": "contract_only",
"decision_basis": {
"decision_ref": "契约·P0 第 8 项",
"label": "契约锁定",
"quote": "39-参数主表 #W_L0_L3（05-提示词/P0-公共宪法.md；现行值 0.80 / 0.40 / 0.20 / 0.10）",
"rationale": "值由契约钉死（39-参数主表 #W_L0_L3（05-提示词/P0-公共宪法.md；现行值 0.80 / 0.40 / 0.20 / 0.10））；契约条款 P0 第 8 项 + d/config.yaml locked=true；改这个值不是调参，是改契约口径：须先改契约条款并重走评审，台账才会跟着变",
"recorded": true,
"sources": [
"state/params_lineage.json",
"accept/params.yaml"
],
"status": "contract"
},
"decision_ref": "契约·P0 第 8 项",
"decision_why": "无裁定，但 locked=true 且 basis 指契约条款：值由契约钉死，改它须重走契约",
"desc_src": "L2 层级折减上限",
"disp": "0.20",
"drift": false,
"editable": false,
"explain": {
"basis_kind": "contract_only",
"chain": "①必须落在 W_L1 与 W_L3 之间；②同样受 cap_ratio 的封顶约束。",
"decision_basis": {
"decision_ref": "契约·P0 第 8 项",
"label": "契约锁定",
"quote": "39-参数主表 #W_L0_L3（05-提示词/P0-公共宪法.md；现行值 0.80 / 0.40 / 0.20 / 0.10）",
"rationale": "值由契约钉死（39-参数主表 #W_L0_L3（05-提示词/P0-公共宪法.md；现行值 0.80 / 0.40 / 0.20 / 0.10））；契约条款 P0 第 8 项 + d/config.yaml locked=true；改这个值不是调参，是改契约口径：须先改契约条款并重走评审，台账才会跟着变",
"recorded": true,
"sources": [
"state/params_lineage.json",
"accept/params.yaml"
],
"status": "contract"
},
"decision_quote": null,
"decision_ref": "契约·P0 第 8 项",
"decision_why": "无裁定，但 locked=true 且 basis 指契约条款：值由契约钉死，改它须重走契约",
"final_effect": "调低 → 市场级事件折减更重。",
"lock_reason_ref": "契约条款 P0 第 8 项 + d/config.yaml locked=true",
"meaning": "L2 层级事件的折减上限。",
"missing": false,
"pairs_with": [
"levels.W_L1",
"levels.W_L3",
"levels.enforce_monotone"
],
"path": "levels.W_L2"
},
"fmt": "num2",
"irrev": false,
"key": "w_l2",
"label": "W_L2（板块级）",
"lock_reason": "锁定值，改需重走 P0",
"lock_reason_ref": "契约条款 P0 第 8 项 + d/config.yaml locked=true",
"max": 1.0,
"min": 0.0,
"src_file": "d/config.yaml",
"src_state": "ok",
"step": 0.01,
"tier": "fixed",
"tier_label": "已定",
"value": 0.2
},
{
"_src": "levels.W_L3",
"basis_kind": "contract_only",
"decision_basis": {
"decision_ref": "契约·P0 第 8 项",
"label": "契约锁定",
"quote": "39-参数主表 #W_L0_L3（05-提示词/P0-公共宪法.md；现行值 0.80 / 0.40 / 0.20 / 0.10）",
"rationale": "值由契约钉死（39-参数主表 #W_L0_L3（05-提示词/P0-公共宪法.md；现行值 0.80 / 0.40 / 0.20 / 0.10））；契约条款 P0 第 8 项 + d/config.yaml locked=true；改这个值不是调参，是改契约口径：须先改契约条款并重走评审，台账才会跟着变",
"recorded": true,
"sources": [
"state/params_lineage.json",
"accept/params.yaml"
],
"status": "contract"
},
"decision_ref": "契约·P0 第 8 项",
"decision_why": "无裁定，但 locked=true 且 basis 指契约条款：值由契约钉死，改它须重走契约",
"desc_src": "L3 层级折减上限",
"disp": "0.10",
"drift": false,
"editable": false,
"explain": {
"basis_kind": "contract_only",
"chain": "①必须 ≤ W_L2；②它是四层里最小的一档，改动最敏感，建议最后调。",
"decision_basis": {
"decision_ref": "契约·P0 第 8 项",
"label": "契约锁定",
"quote": "39-参数主表 #W_L0_L3（05-提示词/P0-公共宪法.md；现行值 0.80 / 0.40 / 0.20 / 0.10）",
"rationale": "值由契约钉死（39-参数主表 #W_L0_L3（05-提示词/P0-公共宪法.md；现行值 0.80 / 0.40 / 0.20 / 0.10））；契约条款 P0 第 8 项 + d/config.yaml locked=true；改这个值不是调参，是改契约口径：须先改契约条款并重走评审，台账才会跟着变",
"recorded": true,
"sources": [
"state/params_lineage.json",
"accept/params.yaml"
],
"status": "contract"
},
"decision_quote": null,
"decision_ref": "契约·P0 第 8 项",
"decision_why": "无裁定，但 locked=true 且 basis 指契约条款：值由契约钉死，改它须重走契约",
"final_effect": "调高（如 0.1→0.5）→ 个股级事件杀伤力骤增，可能大面积击穿 t_low。",
"lock_reason_ref": "契约条款 P0 第 8 项 + d/config.yaml locked=true",
"meaning": "L3 层级事件的折减上限（通常最轻，0.1 表示最多压 10%）。",
"missing": false,
"pairs_with": [
"levels.W_L2",
"levels.enforce_monotone"
],
"path": "levels.W_L3"
},
"fmt": "num2",
"irrev": false,
"key": "w_l3",
"label": "W_L3（个券级）",
"lock_reason": "锁定值，改需重走 P0",
"lock_reason_ref": "契约条款 P0 第 8 项 + d/config.yaml locked=true",
"max": 1.0,
"min": 0.0,
"src_file": "d/config.yaml",
"src_state": "ok",
"step": 0.01,
"tier": "fixed",
"tier_label": "已定",
"value": 0.1
},
{
"_src": "chain.max_symbol_pos",
"basis_kind": "default_undeclared",
"decision_basis": {
"decision_ref": "39-参数主表 #max_symbol_pos（05-提示词/P0-公共宪法.md；现行值 0.20（20%））",
"label": "真源口径说明",
"quote": "39-参数主表 #max_symbol_pos（05-提示词/P0-公共宪法.md；现行值 0.20（20%））",
"rationale": "真源取值口径说明（非 HR/DR/W 裁定）——取值口径：单标的权重上限【v2.8.29 / HR-110 派生值】。运行时由 exposure.effective_limits 按 base×λ÷N 覆盖；此处 default 是未开启档位时的兜底上限。老板授权改宪法：原；依据契约条款：39-参数主表 #max_symbol_pos（05-提示词/P0-公共宪法.md；现行值 0.20（20%））；依据分类：master（params_six_fields.json 真源）",
"recorded": true,
"sources": [
"state/params_lineage.json",
"accept/params.yaml",
"state/params_six_fields.json"
],
"status": "documented"
},
"decision_ref": "未裁定·默认值",
"decision_why": "无 HR/DR/W 裁定，也非契约钉死：这是现行默认值，从未有人声明过理由",
"desc_src": "单标的权重上限【v2.8.29 / HR-110 派生值】。运行时由 exposure.effective_limits 按 base×λ÷N 覆盖；此处 default 是未开启档位时的兜底上限。老板授权改宪法：原 locked=0.20 / range[0.15,0.25] 已废。",
"disp": "50.00%",
"drift": false,
"editable": true,
"explain": {
"basis_kind": "default_undeclared",
"chain": "①它与总敞口门、账户剩余三者取 min；②派生公式见 d/gate/exposure.py::derived_symbol_cap；③改 N 会同时改单票上限，n 越小越集中。",
"decision_basis": {
"decision_ref": "39-参数主表 #max_symbol_pos（05-提示词/P0-公共宪法.md；现行值 0.20（20%））",
"label": "真源口径说明",
"quote": "39-参数主表 #max_symbol_pos（05-提示词/P0-公共宪法.md；现行值 0.20（20%））",
"rationale": "真源取值口径说明（非 HR/DR/W 裁定）——取值口径：单标的权重上限【v2.8.29 / HR-110 派生值】。运行时由 exposure.effective_limits 按 base×λ÷N 覆盖；此处 default 是未开启档位时的兜底上限。老板授权改宪法：原；依据契约条款：39-参数主表 #max_symbol_pos（05-提示词/P0-公共宪法.md；现行值 0.20（20%））；依据分类：master（params_six_fields.json 真源）",
"recorded": true,
"sources": [
"state/params_lineage.json",
"accept/params.yaml",
"state/params_six_fields.json"
],
"status": "documented"
},
"decision_quote": null,
"decision_ref": "未裁定·默认值",
"decision_why": "无 HR/DR/W 裁定，也非契约钉死：这是现行默认值，从未有人声明过理由",
"final_effect": "调高不会让单票超配（运行时被派生值覆盖）；真正决定单票集中度的是控制台的 holdings_n 与档位 λ。",
"lock_reason_ref": null,
"meaning": "单只标的的权重硬顶（兜底值）。运行时由「满仓基准 × 档位系数 λ ÷ 持仓只数 N」派生覆盖：N=2 满仓→50%，N=4 满仓→25%，八成→再乘 0.8。此处 default 只在档位关闭时生效。",
"missing": false,
"pairs_with": [
"chain.cash_budget",
"chain.industry_cap",
"chain.min_order_amount"
],
"path": "chain.max_symbol_pos"
},
"fmt": "pct",
"help": "运行时由 base×λ÷N 派生（HR-110）；此处只是未开档位时的兜底上限",
"key": "max_symbol_pos",
"label": "单标的上限",
"max": 1.0,
"min": 0.05,
"src_file": "d/config.yaml",
"src_state": "ok",
"step": 0.0095,
"tier": "fixed",
"tier_label": "已定",
"value": 0.5
},
{
"_src": "chain.min_order_amount",
"basis_kind": "contract_only",
"decision_basis": {
"decision_ref": "契约·P0 第 10 项",
"label": "契约锁定",
"quote": "39-参数主表 #min_order_amount（05-提示词/P0-公共宪法.md；现行值 2000 元）；P0-公共宪法 §2 第 10 项；分水岭 F5",
"rationale": "值由契约钉死（39-参数主表 #min_order_amount（05-提示词/P0-公共宪法.md；现行值 2000 元）；P0-公共宪法 §2 第 10 项；分水岭 F5）；契约条款 P0 第 10 项 + d/config.yaml locked=true；改这个值不是调参，是改契约口径：须先改契约条款并重走评审，台账才会跟着变",
"recorded": true,
"sources": [
"state/params_lineage.json",
"accept/params.yaml"
],
"status": "contract"
},
"decision_ref": "契约·P0 第 10 项",
"decision_why": "无裁定，但 locked=true 且 basis 指契约条款：值由契约钉死，改它须重走契约",
"desc_src": "碎单过滤门槛（元）。只过滤碎单，**不是**仓位地板；小仓位照常发单（P0 第 10 项，F5 分水岭）",
"disp": "2,000.00 元",
"drift": false,
"editable": false,
"explain": {
"basis_kind": "contract_only",
"chain": "①在 10 万本金、437 只池子的情况下，每只均摊仅约 228 元，本参数是决定「能不能发得出单」的关键闸门；②suppressed_reason 会区分 below_min_order_amount（真碎单）与 cash_exhausted（账户剩余不足），调它只影响前者。",
"decision_basis": {
"decision_ref": "契约·P0 第 10 项",
"label": "契约锁定",
"quote": "39-参数主表 #min_order_amount（05-提示词/P0-公共宪法.md；现行值 2000 元）；P0-公共宪法 §2 第 10 项；分水岭 F5",
"rationale": "值由契约钉死（39-参数主表 #min_order_amount（05-提示词/P0-公共宪法.md；现行值 2000 元）；P0-公共宪法 §2 第 10 项；分水岭 F5）；契约条款 P0 第 10 项 + d/config.yaml locked=true；改这个值不是调参，是改契约口径：须先改契约条款并重走评审，台账才会跟着变",
"recorded": true,
"sources": [
"state/params_lineage.json",
"accept/params.yaml"
],
"status": "contract"
},
"decision_quote": null,
"decision_ref": "契约·P0 第 10 项",
"decision_why": "无裁定，但 locked=true 且 basis 指契约条款：值由契约钉死，改它须重走契约",
"final_effect": "调高 → 小额指令被大量过滤，指令表变短，资金利用率下降；调低 → 碎单变多，人工执行成本上升（每笔都要点）。",
"lock_reason_ref": "契约条款 P0 第 10 项 + d/config.yaml locked=true",
"meaning": "碎单过滤门槛（元）。成交金额低于它就不发单。注意它只过滤碎单，不是仓位地板——小仓位该发还是发。",
"missing": false,
"pairs_with": [
"chain.max_symbol_pos",
"chain.lot",
"chain.total_asset"
],
"path": "chain.min_order_amount"
},
"fmt": "money",
"help": "只过滤碎单，不是仓位地板",
"irrev": true,
"key": "min_order_amount",
"label": "最小发单金额",
"lock_reason": "R31-02/B：金额/资金/仓位/成本项——只读展示，前端不可改；需改走契约+会签",
"lock_reason_ref": "契约条款 P0 第 10 项 + d/config.yaml locked=true",
"max": 5000,
"min": 1000,
"src_file": "d/config.yaml",
"src_state": "ok",
"step": 40.0,
"tier": "locked",
"tier_label": "建议",
"value": 2000
}
],
"title": "一、层级权重与门槛"
},
{
"desc": "改这里影响第 2 步（事件层）",
"key": "event",
"params": [
{
"_src": "events.daily_base",
"basis_kind": "contract_only",
"decision_basis": {
"decision_ref": "契约·P0 第 18 项",
"label": "契约锁定",
"quote": "desc:d/config.yaml",
"rationale": "值由契约钉死（desc:d/config.yaml）；契约条款 P0 第 18 项 + d/config.yaml locked=true；改这个值不是调参，是改契约口径：须先改契约条款并重走评审，台账才会跟着变",
"recorded": true,
"sources": [
"state/params_lineage.json",
"accept/params.yaml"
],
"status": "contract"
},
"decision_ref": "契约·P0 第 18 项",
"decision_why": "无裁定，但 locked=true 且 basis 指契约条款：值由契约钉死，改它须重走契约",
"desc_src": "**公式常数**：距最后一次出现的日衰减底数 0.9^days，从最后一次出现起算。改它 = 换公式",
"disp": "0.90",
"drift": false,
"editable": false,
"explain": {
"basis_kind": "contract_only",
"chain": "①与 decay_unit 是乘法关系，两个一起改影响是平方级；②改它等于换公式，历史 E_score 不可比。",
"decision_basis": {
"decision_ref": "契约·P0 第 18 项",
"label": "契约锁定",
"quote": "desc:d/config.yaml",
"rationale": "值由契约钉死（desc:d/config.yaml）；契约条款 P0 第 18 项 + d/config.yaml locked=true；改这个值不是调参，是改契约口径：须先改契约条款并重走评审，台账才会跟着变",
"recorded": true,
"sources": [
"state/params_lineage.json",
"accept/params.yaml"
],
"status": "contract"
},
"decision_quote": null,
"decision_ref": "契约·P0 第 18 项",
"decision_why": "无裁定，但 locked=true 且 basis 指契约条款：值由契约钉死，改它须重走契约",
"final_effect": "调高到 0.98 → 事件影响持续很久，市场可能早已消化但系统还在压分；调低到 0.7 → 两三天后就归零，反应过度灵敏。",
"lock_reason_ref": "契约条款 P0 第 18 项 + d/config.yaml locked=true",
"meaning": "公式常数：距最后一次出现的日衰减底数 0.9^days，从最后一次出现当天起算。",
"missing": false,
"pairs_with": [
"events.recur_base",
"events.decay_unit"
],
"path": "events.daily_base"
},
"fmt": "num2",
"help": "从最后一次出现起算",
"irrev": false,
"key": "decay_daily",
"label": "每日衰减",
"lock_reason": "锁定值，改需重走 P0",
"lock_reason_ref": "契约条款 P0 第 18 项 + d/config.yaml locked=true",
"max": 1.0,
"min": 0.5,
"src_file": "d/config.yaml",
"src_state": "ok",
"step": 0.005,
"tier": "fixed",
"tier_label": "已定",
"value": 0.9
},
{
"_src": "events.recur_base",
"basis_kind": "contract_only",
"decision_basis": {
"decision_ref": "契约·P0 第 18 项",
"label": "契约锁定",
"quote": "desc:d/config.yaml",
"rationale": "值由契约钉死（desc:d/config.yaml）；契约条款 P0 第 18 项 + d/config.yaml locked=true；改这个值不是调参，是改契约口径：须先改契约条款并重走评审，台账才会跟着变",
"recorded": true,
"sources": [
"state/params_lineage.json",
"accept/params.yaml"
],
"status": "contract"
},
"decision_ref": "契约·P0 第 18 项",
"decision_why": "无裁定，但 locked=true 且 basis 指契约条款：值由契约钉死，改它须重走契约",
"desc_src": "**公式常数**：同一 theme 复发衰减底数 0.8^(n−1)，第 1 次 1.0、第 2 次 0.8…。改它 = 换公式",
"disp": "0.80",
"drift": false,
"editable": false,
"explain": {
"basis_kind": "contract_only",
"chain": "①改它等于换公式；②与 daily_base 一起决定「旧闻还剩多少分」，两者共同构成事件层时间衰减。",
"decision_basis": {
"decision_ref": "契约·P0 第 18 项",
"label": "契约锁定",
"quote": "desc:d/config.yaml",
"rationale": "值由契约钉死（desc:d/config.yaml）；契约条款 P0 第 18 项 + d/config.yaml locked=true；改这个值不是调参，是改契约口径：须先改契约条款并重走评审，台账才会跟着变",
"recorded": true,
"sources": [
"state/params_lineage.json",
"accept/params.yaml"
],
"status": "contract"
},
"decision_quote": null,
"decision_ref": "契约·P0 第 18 项",
"decision_why": "无裁定，但 locked=true 且 basis 指契约条款：值由契约钉死，改它须重走契约",
"final_effect": "调高到 0.95 → 反复出现的主题几乎不衰减，同一消息能持续压分；调低 → 第二次出现就基本无效。",
"lock_reason_ref": "契约条款 P0 第 18 项 + d/config.yaml locked=true",
"meaning": "公式常数：同一 theme 反复出现时的衰减底数 0.8^(n−1)。第 1 次 1.0、第 2 次 0.8、第 3 次 0.64。",
"missing": false,
"pairs_with": [
"events.daily_base",
"events.cap_ratio"
],
"path": "events.recur_base"
},
"fmt": "num2",
"help": "0.8^(n−1)",
"irrev": false,
"key": "recurrence",
"label": "复发递减",
"lock_reason": "锁定值，改需重走 P0",
"lock_reason_ref": "契约条款 P0 第 18 项 + d/config.yaml locked=true",
"max": 1.0,
"min": 0.5,
"src_file": "d/config.yaml",
"src_state": "ok",
"step": 0.005,
"tier": "fixed",
"tier_label": "已定",
"value": 0.8
},
{
"_src": "events.cap_ratio",
"basis_kind": "contract_only",
"decision_basis": {
"decision_ref": "契约·P0 第 18 项",
"label": "契约锁定",
"quote": "P0-公共宪法 §2 第 18 项",
"rationale": "值由契约钉死（P0-公共宪法 §2 第 18 项）；契约条款 P0 第 18 项 + d/config.yaml locked=true；改这个值不是调参，是改契约口径：须先改契约条款并重走评审，台账才会跟着变",
"recorded": true,
"sources": [
"state/params_lineage.json",
"accept/params.yaml"
],
"status": "contract"
},
"decision_ref": "契约·P0 第 18 项",
"decision_why": "无裁定，但 locked=true 且 basis 指契约条款：值由契约钉死，改它须重走契约",
"desc_src": "**公式常数**：单主题折减封顶 = W_Lx × 此值（P0 第 18 项）。改了等于换公式，历史 E_score 全部不可比",
"disp": "1.20",
"drift": false,
"editable": false,
"explain": {
"basis_kind": "contract_only",
"chain": "①改了等于换公式，历史 E_score 全部不可比，属锁定项；②它与四层 W_Lx 联动，是「折减上限的上限」。",
"decision_basis": {
"decision_ref": "契约·P0 第 18 项",
"label": "契约锁定",
"quote": "P0-公共宪法 §2 第 18 项",
"rationale": "值由契约钉死（P0-公共宪法 §2 第 18 项）；契约条款 P0 第 18 项 + d/config.yaml locked=true；改这个值不是调参，是改契约口径：须先改契约条款并重走评审，台账才会跟着变",
"recorded": true,
"sources": [
"state/params_lineage.json",
"accept/params.yaml"
],
"status": "contract"
},
"decision_quote": null,
"decision_ref": "契约·P0 第 18 项",
"decision_why": "无裁定，但 locked=true 且 basis 指契约条款：值由契约钉死，改它须重走契约",
"final_effect": "调大 → 同一主题多事件可叠加更深折减；调小 → 单主题杀伤力被封住，多事件堆叠效果递减。",
"lock_reason_ref": "契约条款 P0 第 18 项 + d/config.yaml locked=true",
"meaning": "公式常数：单主题折减封顶 = W_Lx × 此值。防止单一主题无限叠加把分数压死。",
"missing": false,
"pairs_with": [
"levels.W_L0",
"levels.W_L1",
"levels.W_L2",
"levels.W_L3"
],
"path": "events.cap_ratio"
},
"fmt": "num2",
"help": "≤ 本层 W_Lx × 本值",
"irrev": false,
"key": "cap_ratio",
"label": "单主题封顶",
"lock_reason": "锁定值，改需重走 P0",
"lock_reason_ref": "契约条款 P0 第 18 项 + d/config.yaml locked=true",
"max": 2.0,
"min": 1.0,
"src_file": "d/config.yaml",
"src_state": "ok",
"step": 0.01,
"tier": "fixed",
"tier_label": "已定",
"value": 1.2
},
{
"_src": "watchlist.blacklist_block_buy",
"basis_kind": "decision",
"decision_basis": {
"decision_ref": "HR-15",
"label": "裁定",
"quote": "改为读 cfg['watchlist']['blacklist_block_buy'|'blacklist_force_liquidate']['default']",
"rationale": "HR-15 裁定该开关不再写死、改读 config 默认值；裁定原文：「改为读 cfg['watchlist']['blacklist_block_buy'|'blacklist_force_liquidate']['default']」",
"recorded": true,
"sources": [
"state/params_lineage.json",
"accept/params.yaml"
],
"status": "ruling"
},
"decision_quote": "改为读 cfg['watchlist']['blacklist_block_buy'|'blacklist_force_liquidate']['default']",
"decision_ref": "HR-15",
"decision_why": "HR-15 裁定该开关不再写死、改读 config 默认值",
"desc_src": "黑名单是否禁止买入（§七 禁止项 7：用 block_buy 表达，**不能用分数表达**）。只禁买，不清仓",
"disp": "True",
"drift": false,
"editable": true,
"explain": {
"basis_kind": "decision",
"chain": "①与 force_liquidate 是两个独立动作：一个禁买、一个强清；②当前 source=none，无名单可拦，改它暂无可观测效果。",
"decision_basis": {
"decision_ref": "HR-15",
"label": "裁定",
"quote": "改为读 cfg['watchlist']['blacklist_block_buy'|'blacklist_force_liquidate']['default']",
"rationale": "HR-15 裁定该开关不再写死、改读 config 默认值；裁定原文：「改为读 cfg['watchlist']['blacklist_block_buy'|'blacklist_force_liquidate']['default']」",
"recorded": true,
"sources": [
"state/params_lineage.json",
"accept/params.yaml"
],
"status": "ruling"
},
"decision_quote": "改为读 cfg['watchlist']['blacklist_block_buy'|'blacklist_force_liquidate']['default']",
"decision_ref": "HR-15",
"decision_why": "HR-15 裁定该开关不再写死、改读 config 默认值",
"final_effect": "True → 黑名单标的即使分数很高也不发买入指令；False → 黑名单形同虚设。",
"lock_reason_ref": null,
"meaning": "黑名单是否禁止买入。用 block_buy 表达，不能用分数表达（P-D §七 禁止项 7）。只禁买，不清仓。",
"missing": false,
"pairs_with": [
"watchlist.blacklist_force_liquidate"
],
"path": "watchlist.blacklist_block_buy"
},
"help": "黑名单不清仓；清仓需人工勾选 force_liquidate",
"key": "block_buy_blacklist",
"label": "黑名单只拦买入",
"max": false,
"min": true,
"src_file": "d/config.yaml",
"src_state": "ok",
"tier": "fixed",
"tier_label": "已定",
"value": true
}
],
"title": "二、事件与衰减"
},
{
"desc": "dry 期折减按代码强制 1.0",
"key": "factor",
"params": [
{
"_src": "dry.f_dry_run",
"basis_kind": "contract_only",
"decision_basis": {
"decision_ref": "契约·P0 第 25 项",
"label": "契约锁定",
"quote": "39-参数主表 #F_total（05-提示词/P-D-风控网关.md；现行值 min(所有启用的 F_i)，dry 期强制 1.0）",
"rationale": "值由契约钉死（39-参数主表 #F_total（05-提示词/P-D-风控网关.md；现行值 min(所有启用的 F_i)，dry 期强制 1.0））；契约条款 P0 第 25 项 + d/config.yaml locked=true；改这个值不是调参，是改契约口径：须先改契约条款并重走评审，台账才会跟着变",
"recorded": true,
"sources": [
"state/params_lineage.json",
"accept/params.yaml"
],
"status": "contract"
},
"decision_ref": "契约·P0 第 25 项",
"decision_why": "无裁定，但 locked=true 且 basis 指契约条款：值由契约钉死，改它须重走契约",
"desc_src": "F 因子 dry 期【v2.8.29 / HR-111 老板 2026-12-02 裁定解除】。false → f_total 取 d/out/f_daily.parquet 真实合成值。⚠ 本系统不存在券商下单通道：orders.py 只算数量、run_day 终点是本地 orders_*.csv、note='已发单（人工执行）'，解除 dry 不会碰真钱。",
"disp": "False",
"drift": false,
"editable": false,
"explain": {
"basis_kind": "contract_only",
"chain": "①改 false 会让 scores 的 s_final 与 s_final_if_live 收敛为同一个值；②验收 D3 会检查 dry 期间 f_total 是否全为 1.0，改它有明确断言拦着；③实测 dry 已持续 300 个交易日（2025-08-19~2026-11-16），远超原定 3 个月校准期。",
"decision_basis": {
"decision_ref": "契约·P0 第 25 项",
"label": "契约锁定",
"quote": "39-参数主表 #F_total（05-提示词/P-D-风控网关.md；现行值 min(所有启用的 F_i)，dry 期强制 1.0）",
"rationale": "值由契约钉死（39-参数主表 #F_total（05-提示词/P-D-风控网关.md；现行值 min(所有启用的 F_i)，dry 期强制 1.0））；契约条款 P0 第 25 项 + d/config.yaml locked=true；改这个值不是调参，是改契约口径：须先改契约条款并重走评审，台账才会跟着变",
"recorded": true,
"sources": [
"state/params_lineage.json",
"accept/params.yaml"
],
"status": "contract"
},
"decision_quote": null,
"decision_ref": "契约·P0 第 25 项",
"decision_why": "无裁定，但 locked=true 且 basis 指契约条款：值由契约钉死，改它须重走契约",
"final_effect": "保持 true → 风险因子算出来但不影响决策，你能观察 f_raw 与 f_total 的差距；改 false → f_total 真实参与 S_final，全池分数会明显下降。",
"lock_reason_ref": "契约条款 P0 第 25 项 + d/config.yaml locked=true",
"meaning": "F 因子 dry 期开关。true 时 f_total 被强制为 1.0（不折减），但 f_raw 保留真实值照常落盘。这是上线前的强制保护，不是可随意关的开关。",
"missing": false,
"pairs_with": [
"f_factors.total_rule",
"f.__enabled__"
],
"path": "dry.f_dry_run"
},
"help": "兜底副本；真值以 accept/params.yaml 的 dry.f_dry_run 为准。解除后 F_total 真实折减",
"irrev": false,
"key": "f_dry_run",
"label": "dry 模式（v2.8.29 已解除）",
"lock_reason": "锁定值，改需重走 P0",
"lock_reason_ref": "契约条款 P0 第 25 项 + d/config.yaml locked=true",
"max": false,
"min": true,
"src_file": "d/config.yaml",
"src_state": "ok",
"tier": "fixed",
"tier_label": "已定",
"value": false
},
{
"_src": "f.__enabled__",
"decision_basis": {
"decision_ref": "39-参数主表 #F_default_on（05-提示词/P0-公共宪法.md；现行值 3 个（F_volume / F_breadth / F）",
"label": "真源口径说明",
"quote": "39-参数主表 #F_default_on（05-提示词/P0-公共宪法.md；现行值 3 个（F_volume / F_breadth / F）",
"rationale": "真源取值口径说明（非 HR/DR/W 裁定）——依据契约条款：39-参数主表 #F_default_on（05-提示词/P0-公共宪法.md；现行值 3 个（F_volume / F_breadth / F）；依据分类：master（params_six_fields.json 真源）",
"recorded": true,
"sources": [
"accept/params.yaml",
"state/params_six_fields.json"
],
"status": "documented"
},
"desc_src": "已启用的 F 因子（其余默认关，关闭的写 NULL 不写 0）",
"disp": "F_breadth,F_limit,F_volume",
"drift": false,
"editable": false,
"explain": {
"chain": "①必须写 NULL 不能写 0——写 0 会让 250 日分位把「没开」当成「值=0」，直接污染统计；②启用项越多，F_total 越容易被压到最低的那个拖住。",
"decision_basis": {
"decision_ref": "39-参数主表 #F_default_on（05-提示词/P0-公共宪法.md；现行值 3 个（F_volume / F_breadth / F）",
"label": "真源口径说明",
"quote": "39-参数主表 #F_default_on（05-提示词/P0-公共宪法.md；现行值 3 个（F_volume / F_breadth / F）",
"rationale": "真源取值口径说明（非 HR/DR/W 裁定）——依据契约条款：39-参数主表 #F_default_on（05-提示词/P0-公共宪法.md；现行值 3 个（F_volume / F_breadth / F）；依据分类：master（params_six_fields.json 真源）",
"recorded": true,
"sources": [
"accept/params.yaml",
"state/params_six_fields.json"
],
"status": "documented"
},
"final_effect": "加启用项 → F_total 取更多因子的 min，折减更狠；去掉 → 只剩少数因子，风险识别面变窄。",
"meaning": "当前启用的 F 因子清单（F_breadth, F_limit, F_volume）。未启用的因子在 f_daily 里写 NULL，不写 0。",
"missing": false,
"pairs_with": [
"f_factors.total_rule",
"dry.f_dry_run"
],
"path": "f.__enabled__"
},
"help": "其余 13 个默认关，关闭的写 NULL 不写 0",
"key": "f_enabled",
"label": "启用因子",
"src_file": "d/f/registry.yaml",
"src_state": "ok",
"tier": "suggest",
"tier_label": "建议",
"value": "F_breadth,F_limit,F_volume"
},
{
"_src": "f.F_volume.vol_pct",
"basis_kind": "default_undeclared",
"decision_basis": {
"decision_ref": "desc:d/f/registry.yaml",
"label": "真源口径说明",
"quote": "desc:d/f/registry.yaml",
"rationale": "真源取值口径说明（非 HR/DR/W 裁定）——取值口径：两市成交额 250 日分位低于此值 → M1 地量；依据真源文件：d/f/registry.yaml 的 desc；依据分类：doc（params_six_fields.json 真源）",
"recorded": true,
"sources": [
"state/params_lineage.json",
"accept/params.yaml",
"state/params_six_fields.json"
],
"status": "documented"
},
"decision_ref": "未裁定·默认值",
"decision_why": "无 HR/DR/W 裁定，也非契约钉死：这是现行默认值，从未有人声明过理由",
"desc_src": "两市成交额 250 日分位低于此值 → M1 地量",
"disp": "20.00%",
"drift": false,
"editable": false,
"explain": {
"basis_kind": "default_undeclared",
"chain": "①依赖全市场指数成交额（sh000001 + sz399106），误用成分指数会低估 75%；②它属 F 因子阈值，真源在 d/f/registry.yaml——2026-11-19 起参数台与 dsh 已可写该项（软锁：可写、但会记入改动账本），改完必须重跑因子落盘 f_daily，否则打分仍用旧阈值。",
"decision_basis": {
"decision_ref": "desc:d/f/registry.yaml",
"label": "真源口径说明",
"quote": "desc:d/f/registry.yaml",
"rationale": "真源取值口径说明（非 HR/DR/W 裁定）——取值口径：两市成交额 250 日分位低于此值 → M1 地量；依据真源文件：d/f/registry.yaml 的 desc；依据分类：doc（params_six_fields.json 真源）",
"recorded": true,
"sources": [
"state/params_lineage.json",
"accept/params.yaml",
"state/params_six_fields.json"
],
"status": "documented"
},
"decision_quote": null,
"decision_ref": "未裁定·默认值",
"decision_why": "无 HR/DR/W 裁定，也非契约钉死：这是现行默认值，从未有人声明过理由",
"final_effect": "调高到 0.4 → 更容易判地量，折减频繁；调低到 0.05 → 只有极端缩量才算。",
"lock_reason_ref": null,
"meaning": "两市成交额 250 日分位低于此值 → 触发 M1「地量」判定。",
"missing": false,
"pairs_with": [
"f.F_volume.vol_drop",
"f.F_volume.vol_diverge",
"f.F_volume.vol_panic_pct"
],
"path": "f.F_volume.vol_pct"
},
"fmt": "pct",
"key": "vol_pct",
"label": "F_volume M1 分位",
"max": 0.4,
"min": 0.05,
"src_file": "d/f/registry.yaml",
"src_state": "ok",
"step": 0.0035,
"tier": "suggest",
"tier_label": "建议",
"value": 0.2
},
{
"_src": "f.F_volume.vol_drop",
"basis_kind": "default_undeclared",
"decision_basis": {
"decision_ref": "desc:d/f/registry.yaml",
"label": "真源口径说明",
"quote": "desc:d/f/registry.yaml",
"rationale": "真源取值口径说明（非 HR/DR/W 裁定）——取值口径：5 日均 ÷ 20 日均 − 1 低于此值 → M2 缩量；依据真源文件：d/f/registry.yaml 的 desc；依据分类：doc（params_six_fields.json 真源）",
"recorded": true,
"sources": [
"state/params_lineage.json",
"accept/params.yaml",
"state/params_six_fields.json"
],
"status": "documented"
},
"decision_ref": "未裁定·默认值",
"decision_why": "无 HR/DR/W 裁定，也非契约钉死：这是现行默认值，从未有人声明过理由",
"desc_src": "5 日均 ÷ 20 日均 − 1 低于此值 → M2 缩量",
"disp": "-30.00%",
"drift": false,
"editable": false,
"explain": {
"basis_kind": "default_undeclared",
"chain": "①M1/M2 是不同判据，可能同时触发，取最严的折减；②真源在 d/f/registry.yaml。",
"decision_basis": {
"decision_ref": "desc:d/f/registry.yaml",
"label": "真源口径说明",
"quote": "desc:d/f/registry.yaml",
"rationale": "真源取值口径说明（非 HR/DR/W 裁定）——取值口径：5 日均 ÷ 20 日均 − 1 低于此值 → M2 缩量；依据真源文件：d/f/registry.yaml 的 desc；依据分类：doc（params_six_fields.json 真源）",
"recorded": true,
"sources": [
"state/params_lineage.json",
"accept/params.yaml",
"state/params_six_fields.json"
],
"status": "documented"
},
"decision_quote": null,
"decision_ref": "未裁定·默认值",
"decision_why": "无 HR/DR/W 裁定，也非契约钉死：这是现行默认值，从未有人声明过理由",
"final_effect": "调高到 −0.1 → 轻微缩量就报；调低到 −0.5 → 只有腰斩级缩量才报。",
"lock_reason_ref": null,
"meaning": "5 日均成交量 ÷ 20 日均 − 1 低于此值 → 触发 M2「缩量」。",
"missing": false,
"pairs_with": [
"f.F_volume.vol_pct"
],
"path": "f.F_volume.vol_drop"
},
"fmt": "pct",
"key": "vol_drop",
"label": "F_volume M2 缩量",
"max": -0.1,
"min": -0.6,
"src_file": "d/f/registry.yaml",
"src_state": "ok",
"step": 0.005,
"tier": "suggest",
"tier_label": "建议",
"value": -0.3
},
{
"_src": "f.F_breadth.breadth_ratio",
"basis_kind": "default_undeclared",
"decision_basis": {
"decision_ref": "desc:d/f/registry.yaml",
"label": "真源口径说明",
"quote": "desc:d/f/registry.yaml",
"rationale": "真源取值口径说明（非 HR/DR/W 裁定）——取值口径：5 日涨跌家数比（涨÷跌）均值低于此值；依据真源文件：d/f/registry.yaml 的 desc；依据分类：doc（params_six_fields.json 真源）",
"recorded": true,
"sources": [
"state/params_lineage.json",
"accept/params.yaml",
"state/params_six_fields.json"
],
"status": "documented"
},
"decision_ref": "未裁定·默认值",
"decision_why": "无 HR/DR/W 裁定，也非契约钉死：这是现行默认值，从未有人声明过理由",
"desc_src": "5 日涨跌家数比（涨÷跌）均值低于此值",
"disp": "0.50",
"drift": false,
"editable": false,
"explain": {
"basis_kind": "default_undeclared",
"chain": "①依赖全市场涨跌家数（breadth_daily），数据缺失时该因子为 NULL 不是 0；②真源在 d/f/registry.yaml。",
"decision_basis": {
"decision_ref": "desc:d/f/registry.yaml",
"label": "真源口径说明",
"quote": "desc:d/f/registry.yaml",
"rationale": "真源取值口径说明（非 HR/DR/W 裁定）——取值口径：5 日涨跌家数比（涨÷跌）均值低于此值；依据真源文件：d/f/registry.yaml 的 desc；依据分类：doc（params_six_fields.json 真源）",
"recorded": true,
"sources": [
"state/params_lineage.json",
"accept/params.yaml",
"state/params_six_fields.json"
],
"status": "documented"
},
"decision_quote": null,
"decision_ref": "未裁定·默认值",
"decision_why": "无 HR/DR/W 裁定，也非契约钉死：这是现行默认值，从未有人声明过理由",
"final_effect": "调高到 0.8 → 大部分时间都判恶化；调低到 0.3 → 只有普跌才判。",
"lock_reason_ref": null,
"meaning": "5 日涨跌家数比（上涨家数÷下跌家数）均值低于此值 → 广度恶化。",
"missing": false,
"pairs_with": [
"f.F_limit.limit_up_cnt",
"f.F_limit.zhaban_rate"
],
"path": "f.F_breadth.breadth_ratio"
},
"fmt": "num2",
"key": "breadth_ratio",
"label": "F_breadth 宽度",
"max": 0.8,
"min": 0.2,
"src_file": "d/f/registry.yaml",
"src_state": "ok",
"step": 0.006,
"tier": "suggest",
"tier_label": "建议",
"value": 0.5
},
{
"_src": "f.F_limit.limit_up_cnt",
"basis_kind": "default_undeclared",
"decision_basis": {
"decision_ref": "desc:d/f/registry.yaml",
"label": "真源口径说明",
"quote": "desc:d/f/registry.yaml",
"rationale": "真源取值口径说明（非 HR/DR/W 裁定）——取值口径：全市场涨停家数低于此值；依据真源文件：d/f/registry.yaml 的 desc；依据分类：doc（params_six_fields.json 真源）",
"recorded": true,
"sources": [
"state/params_lineage.json",
"accept/params.yaml",
"state/params_six_fields.json"
],
"status": "documented"
},
"decision_ref": "未裁定·默认值",
"decision_why": "无 HR/DR/W 裁定，也非契约钉死：这是现行默认值，从未有人声明过理由",
"desc_src": "全市场涨停家数低于此值",
"disp": "20",
"drift": false,
"editable": false,
"explain": {
"basis_kind": "default_undeclared",
"chain": "①依赖涨停家数统计，与 breadth_daily 同源；②真源在 d/f/registry.yaml。",
"decision_basis": {
"decision_ref": "desc:d/f/registry.yaml",
"label": "真源口径说明",
"quote": "desc:d/f/registry.yaml",
"rationale": "真源取值口径说明（非 HR/DR/W 裁定）——取值口径：全市场涨停家数低于此值；依据真源文件：d/f/registry.yaml 的 desc；依据分类：doc（params_six_fields.json 真源）",
"recorded": true,
"sources": [
"state/params_lineage.json",
"accept/params.yaml",
"state/params_six_fields.json"
],
"status": "documented"
},
"decision_quote": null,
"decision_ref": "未裁定·默认值",
"decision_why": "无 HR/DR/W 裁定，也非契约钉死：这是现行默认值，从未有人声明过理由",
"final_effect": "调高到 50 → 只有强市才达标，弱市长期触发折减。",
"lock_reason_ref": null,
"meaning": "全市场涨停家数低于此值 → 情绪转弱。",
"missing": false,
"pairs_with": [
"f.F_limit.zhaban_rate",
"f.F_breadth.breadth_ratio"
],
"path": "f.F_limit.limit_up_cnt"
},
"fmt": "int",
"key": "limit_up_cnt",
"label": "F_limit 涨停数",
"max": 60.0,
"min": 5.0,
"src_file": "d/f/registry.yaml",
"src_state": "ok",
"step": 0.55,
"tier": "suggest",
"tier_label": "建议",
"value": 20
},
{
"_src": "f.F_limit.zhaban_rate",
"basis_kind": "default_undeclared",
"decision_basis": {
"decision_ref": "desc:d/f/registry.yaml",
"label": "真源口径说明",
"quote": "desc:d/f/registry.yaml",
"rationale": "真源取值口径说明（非 HR/DR/W 裁定）——取值口径：炸板率高于此值；依据真源文件：d/f/registry.yaml 的 desc；依据分类：doc（params_six_fields.json 真源）",
"recorded": true,
"sources": [
"state/params_lineage.json",
"accept/params.yaml",
"state/params_six_fields.json"
],
"status": "documented"
},
"decision_ref": "未裁定·默认值",
"decision_why": "无 HR/DR/W 裁定，也非契约钉死：这是现行默认值，从未有人声明过理由",
"desc_src": "炸板率高于此值",
"disp": "40.00%",
"drift": false,
"editable": false,
"explain": {
"basis_kind": "default_undeclared",
"chain": "①与涨停家数互补：一个看赚钱效应，一个看赚钱效应的稳定性；②真源在 d/f/registry.yaml。",
"decision_basis": {
"decision_ref": "desc:d/f/registry.yaml",
"label": "真源口径说明",
"quote": "desc:d/f/registry.yaml",
"rationale": "真源取值口径说明（非 HR/DR/W 裁定）——取值口径：炸板率高于此值；依据真源文件：d/f/registry.yaml 的 desc；依据分类：doc（params_six_fields.json 真源）",
"recorded": true,
"sources": [
"state/params_lineage.json",
"accept/params.yaml",
"state/params_six_fields.json"
],
"status": "documented"
},
"decision_quote": null,
"decision_ref": "未裁定·默认值",
"decision_why": "无 HR/DR/W 裁定，也非契约钉死：这是现行默认值，从未有人声明过理由",
"final_effect": "调低到 0.2 → 轻微炸板就报，可能过于敏感。",
"lock_reason_ref": null,
"meaning": "炸板率高于此值 → 情绪不稳。炸板率 = 打开涨停家数 ÷ 曾涨停家数。",
"missing": false,
"pairs_with": [
"f.F_limit.limit_up_cnt"
],
"path": "f.F_limit.zhaban_rate"
},
"fmt": "pct",
"key": "zhaban_rate",
"label": "F_limit 炸板率",
"max": 0.7,
"min": 0.2,
"src_file": "d/f/registry.yaml",
"src_state": "ok",
"step": 0.005,
"tier": "suggest",
"tier_label": "建议",
"value": 0.4
}
],
"title": "三、F 因子"
},
{
"desc": "改这里影响第 8、9 步",
"key": "exec",
"params": [
{
"_src": "chain.lot",
"basis_kind": "default_undeclared",
"decision_basis": {
"decision_ref": "39-参数主表 #lot_size（09-契约-统一Schema.md；现行值 100 份/手（ETF））",
"label": "真源口径说明",
"quote": "39-参数主表 #lot_size（09-契约-统一Schema.md；现行值 100 份/手（ETF））",
"rationale": "真源取值口径说明（非 HR/DR/W 裁定）——取值口径：最小交易单位（份）。ETF 一级申赎 100 份起，场内交易 1 份起，下单按 100 份对齐；依据契约条款：39-参数主表 #lot_size（09-契约-统一Schema.md；现行值 100 份/手（ETF））；依据分类：master（params_six_fields.json 真源）",
"recorded": true,
"sources": [
"state/params_lineage.json",
"accept/params.yaml",
"state/params_six_fields.json"
],
"status": "documented"
},
"decision_ref": "未裁定·默认值",
"decision_why": "无 HR/DR/W 裁定，也非契约钉死：这是现行默认值，从未有人声明过理由",
"desc_src": "最小交易单位（份）。ETF 一级申赎 100 份起，场内交易 1 份起，下单按 100 份对齐",
"disp": "100",
"drift": false,
"editable": false,
"explain": {
"basis_kind": "default_undeclared",
"chain": "①lot 与 lot×价格 的乘积决定最低成单金额，二者与 min_order_amount 存在隐式耦合；②qty 列的变化会连带变化 amount 列。",
"decision_basis": {
"decision_ref": "39-参数主表 #lot_size（09-契约-统一Schema.md；现行值 100 份/手（ETF））",
"label": "真源口径说明",
"quote": "39-参数主表 #lot_size（09-契约-统一Schema.md；现行值 100 份/手（ETF））",
"rationale": "真源取值口径说明（非 HR/DR/W 裁定）——取值口径：最小交易单位（份）。ETF 一级申赎 100 份起，场内交易 1 份起，下单按 100 份对齐；依据契约条款：39-参数主表 #lot_size（09-契约-统一Schema.md；现行值 100 份/手（ETF））；依据分类：master（params_six_fields.json 真源）",
"recorded": true,
"sources": [
"state/params_lineage.json",
"accept/params.yaml",
"state/params_six_fields.json"
],
"status": "documented"
},
"decision_quote": null,
"decision_ref": "未裁定·默认值",
"decision_why": "无 HR/DR/W 裁定，也非契约钉死：这是现行默认值，从未有人声明过理由",
"final_effect": "调大（如 100→1000）→ 小额指令无法满足一手，被 qty_below_lot 拦下；调小到 1 → 可以买零碎份数，但金额精度下降。",
"lock_reason_ref": null,
"meaning": "最小交易单位（份）。下单数量按它向下取整。ETF 场内 1 份起，但按整手对齐可读性更好。",
"missing": false,
"pairs_with": [
"chain.min_order_amount",
"chain.total_asset"
],
"path": "chain.lot"
},
"fmt": "int",
"irrev": true,
"key": "lot",
"label": "最小单位（股）",
"lock_reason": "R31-02/B：金额/资金/仓位/成本项——只读展示，前端不可改；需改走契约+会签",
"max": 1000,
"min": 1,
"src_file": "d/config.yaml",
"src_state": "ok",
"step": 9.99,
"tier": "locked",
"tier_label": "建议",
"value": 100
},
{
"_src": "cost.COMMISSION_RATE",
"basis_kind": "contract_only",
"decision_basis": {
"decision_ref": "契约·P0（参数表 desc 提到 P0，未标具体项号）",
"label": "契约锁定",
"quote": "desc:d/config.yaml",
"rationale": "值由契约钉死（desc:d/config.yaml）；契约条款 P0（参数表 desc 提到 P0，未标具体项号） + d/config.yaml locked=true；改这个值不是调参，是改契约口径：须先改契约条款并重走评审，台账才会跟着变",
"recorded": true,
"sources": [
"state/params_lineage.json",
"accept/params.yaml"
],
"status": "contract"
},
"decision_ref": "契约·P0（参数表 desc 提到 P0，未标具体项号）",
"decision_why": "无裁定，但 locked=true 且 basis 指契约条款：值由契约钉死，改它须重走契约",
"desc_src": "双边佣金费率（成交额 × 此值，与券商最低佣金取大）。改它 = 改所有历史回测的净收益，需重走 P0",
"disp": "0.000",
"drift": false,
"editable": false,
"explain": {
"basis_kind": "contract_only",
"chain": "第 9 步落账（e/ingest/paper.py）算成交费用时用到；不参与选股打分——它不决定买哪只，只决定买完账上还剩多少。",
"decision_basis": {
"decision_ref": "契约·P0（参数表 desc 提到 P0，未标具体项号）",
"label": "契约锁定",
"quote": "desc:d/config.yaml",
"rationale": "值由契约钉死（desc:d/config.yaml）；契约条款 P0（参数表 desc 提到 P0，未标具体项号） + d/config.yaml locked=true；改这个值不是调参，是改契约口径：须先改契约条款并重走评审，台账才会跟着变",
"recorded": true,
"sources": [
"state/params_lineage.json",
"accept/params.yaml"
],
"status": "contract"
},
"decision_quote": null,
"decision_ref": "契约·P0（参数表 desc 提到 P0，未标具体项号）",
"decision_why": "无裁定，但 locked=true 且 basis 指契约条款：值由契约钉死，改它须重走契约",
"final_effect": "抬高每一笔的现金支出：买 10 万元约付 30 元佣金；调大会让所有回测净收益变差，所以 locked。",
"lock_reason_ref": "契约条款 P0（参数表 desc 提到 P0，未标具体项号） + d/config.yaml locked=true",
"meaning": "买卖都要付的佣金费率：成交额 × 0.0003（万分之三）。系统实收不是直接乘积，而是 max(成交额×费率, 最低佣金 5 元)，见 e/ingest/paper.py:458 的 fee 计算。",
"missing": false,
"pairs_with": [
"c",
"o",
"s",
"t",
".",
"M",
"I",
"N",
"_",
"C",
"O",
"M",
"M",
"I",
"S",
"S",
"I",
"O",
"N",
"（",
"小",
"单",
"时",
"由",
"它",
"兜",
"底",
"）",
"、",
"c",
"o",
"s",
"t",
".",
"S",
"L",
"I",
"P",
"P",
"A",
"G",
"E",
"_",
"T",
"I",
"C",
"K",
"S",
"（",
"另",
"一",
"项",
"成",
"交",
"成",
"本",
"）"
],
"path": "cost.COMMISSION_RATE"
},
"fmt": "num3",
"irrev": true,
"key": "commission_rate",
"label": "佣金率",
"lock_reason": "R31-02/B：金额/资金/仓位/成本项——只读展示，前端不可改；需改走契约+会签",
"lock_reason_ref": "契约条款 P0（参数表 desc 提到 P0，未标具体项号） + d/config.yaml locked=true",
"max": 0.01,
"min": 0.0,
"src_file": "d/config.yaml",
"src_state": "ok",
"step": 0.0001,
"tier": "locked",
"tier_label": "建议",
"value": 0.0003
},
{
"_src": "cost.SLIPPAGE_TICKS",
"basis_kind": "contract_only",
"decision_basis": {
"decision_ref": "契约·P0（参数表 desc 提到 P0，未标具体项号）",
"label": "契约锁定",
"quote": "desc:d/config.yaml",
"rationale": "值由契约钉死（desc:d/config.yaml）；契约条款 P0（参数表 desc 提到 P0，未标具体项号） + d/config.yaml locked=true；改这个值不是调参，是改契约口径：须先改契约条款并重走评审，台账才会跟着变",
"recorded": true,
"sources": [
"state/params_lineage.json",
"accept/params.yaml"
],
"status": "contract"
},
"decision_ref": "契约·P0（参数表 desc 提到 P0，未标具体项号）",
"decision_why": "无裁定，但 locked=true 且 basis 指契约条款：值由契约钉死，改它须重走契约",
"desc_src": "滑点（tick 数，买入上滑 / 卖出下滑）。1 tick = 0.001 元。改它 = 改所有成交价，需重走 P0",
"disp": "1",
"drift": false,
"editable": false,
"explain": {
"basis_kind": "contract_only",
"chain": "第 9 步落账（e/ingest/paper.py:345 取 slippage_ticks）算成交价时使用；不参与选股。",
"decision_basis": {
"decision_ref": "契约·P0（参数表 desc 提到 P0，未标具体项号）",
"label": "契约锁定",
"quote": "desc:d/config.yaml",
"rationale": "值由契约钉死（desc:d/config.yaml）；契约条款 P0（参数表 desc 提到 P0，未标具体项号） + d/config.yaml locked=true；改这个值不是调参，是改契约口径：须先改契约条款并重走评审，台账才会跟着变",
"recorded": true,
"sources": [
"state/params_lineage.json",
"accept/params.yaml"
],
"status": "contract"
},
"decision_quote": null,
"decision_ref": "契约·P0（参数表 desc 提到 P0，未标具体项号）",
"decision_why": "无裁定，但 locked=true 且 basis 指契约条款：值由契约钉死，改它须重走契约",
"final_effect": "每笔成交价偏移 0.001 元；对 1 元左右的 ETF 约万分之十，比佣金本身还贵，是短线策略的主要摩擦。",
"lock_reason_ref": "契约条款 P0（参数表 desc 提到 P0，未标具体项号） + d/config.yaml locked=true",
"meaning": "滑点，单位 tick（1 tick = 0.001 元）。买入按成交价上滑、卖出下滑，模拟真实成交拿不到理想价。",
"missing": false,
"pairs_with": [
"c",
"o",
"s",
"t",
".",
"C",
"O",
"M",
"M",
"I",
"S",
"S",
"I",
"O",
"N",
"_",
"R",
"A",
"T",
"E",
"（",
"同",
"为",
"成",
"交",
"成",
"本",
"，",
"一",
"个",
"按",
"比",
"例",
"一",
"个",
"按",
"价",
"格",
"档",
"位",
"）"
],
"path": "cost.SLIPPAGE_TICKS"
},
"fmt": "int",
"irrev": true,
"key": "slippage_ticks",
"label": "滑点（跳）",
"lock_reason": "R31-02/B：金额/资金/仓位/成本项——只读展示，前端不可改；需改走契约+会签",
"lock_reason_ref": "契约条款 P0（参数表 desc 提到 P0，未标具体项号） + d/config.yaml locked=true",
"max": 10,
"min": 0,
"src_file": "d/config.yaml",
"src_state": "ok",
"step": 0.1,
"tier": "locked",
"tier_label": "建议",
"value": 1
},
{
"_src": "",
"disp": "True",
"drift": true,
"help": "手输「确认」+ 显示影响范围 + 不可撤销提示，三项缺一不可",
"key": "force_liquidate_requires_confirm",
"label": "清仓需手输确认",
"src_file": "",
"src_state": "missing",
"tier": "fixed",
"tier_label": "已定",
"value": true
}
],
"title": "四、执行与通道"
},
{
"_source": "d/config.yaml",
"desc": "台面原先未覆盖的真源参数（值 / 范围 / 描述全部取自真源）",
"key": "src_anomaly",
"params": [
{
"_src": "anomaly.cusum_h",
"basis_kind": "default_undeclared",
"decision_basis": {
"decision_ref": "desc:d/config.yaml",
"label": "真源口径说明",
"quote": "desc:d/config.yaml",
"rationale": "真源取值口径说明（非 HR/DR/W 裁定）——取值口径：CUSUM ≥ 此值 → 触发 cusum（持续漂移）。**触发阈值**（公式原值），dry 期可校准；依据真源文件：d/config.yaml 的 desc；依据分类：doc（params_six_fields.json 真源）",
"recorded": true,
"sources": [
"state/params_lineage.json",
"accept/params.yaml",
"state/params_six_fields.json"
],
"status": "documented"
},
"decision_ref": "未裁定·默认值",
"decision_why": "无 HR/DR/W 裁定，也非契约钉死：这是现行默认值，从未有人声明过理由",
"desc_src": "CUSUM ≥ 此值 → 触发 cusum（持续漂移）。**触发阈值**（公式原值），dry 期可校准",
"disp": "4",
"drift": false,
"editable": true,
"explain": {
"basis_kind": "default_undeclared",
"chain": "①与 single 告警互补：single 抓单日尖峰，cusum 抓连续小偏；②只影响 alerts，不影响评分。",
"decision_basis": {
"decision_ref": "desc:d/config.yaml",
"label": "真源口径说明",
"quote": "desc:d/config.yaml",
"rationale": "真源取值口径说明（非 HR/DR/W 裁定）——取值口径：CUSUM ≥ 此值 → 触发 cusum（持续漂移）。**触发阈值**（公式原值），dry 期可校准；依据真源文件：d/config.yaml 的 desc；依据分类：doc（params_six_fields.json 真源）",
"recorded": true,
"sources": [
"state/params_lineage.json",
"accept/params.yaml",
"state/params_six_fields.json"
],
"status": "documented"
},
"decision_quote": null,
"decision_ref": "未裁定·默认值",
"decision_why": "无 HR/DR/W 裁定，也非契约钉死：这是现行默认值，从未有人声明过理由",
"final_effect": "调低到 3 → 持续几天的温和漂移就会报；调高到 6 → 只报长期显著漂移。",
"lock_reason_ref": null,
"meaning": "CUSUM 触发阈值：累积值 ≥ 此值 → 触发 cusum 告警（持续漂移）。",
"missing": false,
"pairs_with": [
"anomaly.cusum_k",
"anomaly.z_threshold"
],
"path": "anomaly.cusum_h"
},
"fmt": "int",
"help": "CUSUM ≥ 此值 → 触发 cusum（持续漂移）。**触发阈值**（公式原值），dry 期可校准",
"irrev": false,
"key": "anomaly__cusum_h",
"label": "anomaly.cusum_h",
"max": 20.0,
"min": 1.0,
"src_file": "d/config.yaml",
"src_state": "ok",
"step": 0.19,
"tier": "suggest",
"tier_label": "建议",
"value": 4.0
},
{
"_src": "anomaly.cusum_k",
"basis_kind": "contract_only",
"decision_basis": {
"decision_ref": "契约·P-D §五",
"label": "契约锁定",
"quote": "desc:d/config.yaml",
"rationale": "值由契约钉死（desc:d/config.yaml）；契约条款 P-D §五 + d/config.yaml locked=true；改这个值不是调参，是改契约口径：须先改契约条款并重走评审，台账才会跟着变",
"recorded": true,
"sources": [
"state/params_lineage.json",
"accept/params.yaml"
],
"status": "contract"
},
"decision_ref": "契约·P-D §五",
"decision_why": "无裁定，但 locked=true 且 basis 指契约条款：值由契约钉死，改它须重走契约",
"desc_src": "**公式常数**：CUSUM 参考值 k，CUSUM_t = max(0, CUSUM_(t−1) + z_t − 0.5)。改它 = 换公式",
"disp": "0.50",
"drift": false,
"editable": false,
"explain": {
"basis_kind": "contract_only",
"chain": "①它与 cusum_h 共同决定「多偏、多久才报」；②改它等于换公式。",
"decision_basis": {
"decision_ref": "契约·P-D §五",
"label": "契约锁定",
"quote": "desc:d/config.yaml",
"rationale": "值由契约钉死（desc:d/config.yaml）；契约条款 P-D §五 + d/config.yaml locked=true；改这个值不是调参，是改契约口径：须先改契约条款并重走评审，台账才会跟着变",
"recorded": true,
"sources": [
"state/params_lineage.json",
"accept/params.yaml"
],
"status": "contract"
},
"decision_quote": null,
"decision_ref": "契约·P-D §五",
"decision_why": "无裁定，但 locked=true 且 basis 指契约条款：值由契约钉死，改它须重走契约",
"final_effect": "调大 k → 只有持续偏离才累积，灵敏度下降；调小 → 轻微漂移也会累积触发。",
"lock_reason_ref": "契约条款 P-D §五 + d/config.yaml locked=true",
"meaning": "公式常数：CUSUM 的参考值 k，用来滤掉小幅波动。CUSUM_t = max(0, CUSUM_(t−1) + z_t − k)。",
"missing": false,
"pairs_with": [
"anomaly.cusum_h",
"anomaly.z_window"
],
"path": "anomaly.cusum_k"
},
"fmt": "num2",
"help": "**公式常数**：CUSUM 参考值 k，CUSUM_t = max(0, CUSUM_(t−1) + z_t − 0.5)。改它 = 换公式",
"irrev": false,
"key": "anomaly__cusum_k",
"label": "anomaly.cusum_k",
"lock_reason_ref": "契约条款 P-D §五 + d/config.yaml locked=true",
"max": 3.0,
"min": 0.0,
"src_file": "d/config.yaml",
"src_state": "ok",
"step": 0.03,
"tier": "fixed",
"tier_label": "已定",
"value": 0.5
},
{
"_src": "anomaly.drift_n",
"basis_kind": "contract_only",
"decision_basis": {
"decision_ref": "契约·P-D §五",
"label": "契约锁定",
"quote": "desc:d/config.yaml",
"rationale": "值由契约钉死（desc:d/config.yaml）；契约条款 P-D §五 + d/config.yaml locked=true；改这个值不是调参，是改契约口径：须先改契约条款并重走评审，台账才会跟着变",
"recorded": true,
"sources": [
"state/params_lineage.json",
"accept/params.yaml"
],
"status": "contract"
},
"decision_ref": "契约·P-D §五",
"decision_why": "无裁定，但 locked=true 且 basis 指契约条款：值由契约钉死，改它须重走契约",
"desc_src": "**公式常数**：N 日累积的 N（(x_t/x_(t−N) − 1)/(σ_daily·√N)）。任务卡 §5.1 只写「N 日累积」未给 N，此值按 §5.2 极慢档 20 取，标 assumed",
"disp": "20",
"drift": false,
"editable": false,
"explain": {
"basis_kind": "contract_only",
"chain": "①改它等于换公式，drift 告警历史不可比；②σ_daily·√N 是标准化的关键，N 变化会同时改变分子与分母。",
"decision_basis": {
"decision_ref": "契约·P-D §五",
"label": "契约锁定",
"quote": "desc:d/config.yaml",
"rationale": "值由契约钉死（desc:d/config.yaml）；契约条款 P-D §五 + d/config.yaml locked=true；改这个值不是调参，是改契约口径：须先改契约条款并重走评审，台账才会跟着变",
"recorded": true,
"sources": [
"state/params_lineage.json",
"accept/params.yaml"
],
"status": "contract"
},
"decision_quote": null,
"decision_ref": "契约·P-D §五",
"decision_why": "无裁定，但 locked=true 且 basis 指契约条款：值由契约钉死，改它须重走契约",
"final_effect": "调小到 5 → 抓短期急变；调大到 60 → 抓季度级趋势。",
"lock_reason_ref": "契约条款 P-D §五 + d/config.yaml locked=true",
"meaning": "公式常数：N 日累积的窗口 N。判据是 (x_t/x_(t−N) − 1)/(σ_daily·√N)。",
"missing": false,
"pairs_with": [
"anomaly.drift_threshold"
],
"path": "anomaly.drift_n"
},
"fmt": "int",
"help": "**公式常数**：N 日累积的 N（(x_t/x_(t−N) − 1)/(σ_daily·√N)）。任务卡 §5.1 只写「N 日累积」未给 N，此值按 §5.2 极慢档 20 取，标 assumed",
"irrev": false,
"key": "anomaly__drift_n",
"label": "anomaly.drift_n",
"lock_reason_ref": "契约条款 P-D §五 + d/config.yaml locked=true",
"max": 120,
"min": 5,
"src_file": "d/config.yaml",
"src_state": "ok",
"step": 1.15,
"tier": "fixed",
"tier_label": "已定",
"value": 20
},
{
"_src": "anomaly.drift_threshold",
"basis_kind": "default_undeclared",
"decision_basis": {
"decision_ref": "desc:d/config.yaml",
"label": "真源口径说明",
"quote": "desc:d/config.yaml",
"rationale": "真源取值口径说明（非 HR/DR/W 裁定）——取值口径：N 日累积 ≥ 此值 → 触发 drift。**触发阈值**，dry 期可校准；依据真源文件：d/config.yaml 的 desc；依据分类：doc（params_six_fields.json 真源）",
"recorded": true,
"sources": [
"state/params_lineage.json",
"accept/params.yaml",
"state/params_six_fields.json"
],
"status": "documented"
},
"decision_ref": "未裁定·默认值",
"decision_why": "无 HR/DR/W 裁定，也非契约钉死：这是现行默认值，从未有人声明过理由",
"desc_src": "N 日累积 ≥ 此值 → 触发 drift。**触发阈值**，dry 期可校准",
"disp": "3",
"drift": false,
"editable": true,
"explain": {
"basis_kind": "default_undeclared",
"chain": "①与 drift_n 是「窗口与刻度」的关系；②只影响 alerts。",
"decision_basis": {
"decision_ref": "desc:d/config.yaml",
"label": "真源口径说明",
"quote": "desc:d/config.yaml",
"rationale": "真源取值口径说明（非 HR/DR/W 裁定）——取值口径：N 日累积 ≥ 此值 → 触发 drift。**触发阈值**，dry 期可校准；依据真源文件：d/config.yaml 的 desc；依据分类：doc（params_six_fields.json 真源）",
"recorded": true,
"sources": [
"state/params_lineage.json",
"accept/params.yaml",
"state/params_six_fields.json"
],
"status": "documented"
},
"decision_quote": null,
"decision_ref": "未裁定·默认值",
"decision_why": "无 HR/DR/W 裁定，也非契约钉死：这是现行默认值，从未有人声明过理由",
"final_effect": "调低到 2 → 轻微的 N 日趋势也会报；调高到 4 → 只报强趋势。",
"lock_reason_ref": null,
"meaning": "N 日累积的触发阈值：标准化后的累积偏离 ≥ 此值 → 触发 drift 告警。",
"missing": false,
"pairs_with": [
"anomaly.drift_n",
"anomaly.z_threshold"
],
"path": "anomaly.drift_threshold"
},
"fmt": "int",
"help": "N 日累积 ≥ 此值 → 触发 drift。**触发阈值**，dry 期可校准",
"irrev": false,
"key": "anomaly__drift_threshold",
"label": "anomaly.drift_threshold",
"max": 10.0,
"min": 1.5,
"src_file": "d/config.yaml",
"src_state": "ok",
"step": 0.085,
"tier": "suggest",
"tier_label": "建议",
"value": 3.0
},
{
"_src": "anomaly.sources_registry",
"basis_kind": "decision",
"decision_basis": {
"decision_ref": "HR-15",
"label": "裁定",
"quote": "anomaly.sources_registry 改读 config（默认 34 源 vs 指到探测文件 1 源）",
"rationale": "HR-15 裁定改读 config，34 源是裁定里写明的默认值；裁定原文：「anomaly.sources_registry 改读 config（默认 34 源 vs 指到探测文件 1 源）」",
"recorded": true,
"sources": [
"state/params_lineage.json",
"accept/params.yaml"
],
"status": "ruling"
},
"decision_quote": "anomaly.sources_registry 改读 config（默认 34 源 vs 指到探测文件 1 源）",
"decision_ref": "HR-15",
"decision_why": "HR-15 裁定改读 config，34 源是裁定里写明的默认值",
"desc_src": "34 源登记表（每源 tracking_days 已写在这里，anomaly 只读不改）",
"disp": "d/sources/registry.yaml",
"drift": false,
"editable": true,
"explain": {
"basis_kind": "decision",
"chain": "①registry 里的 per-source tracking_days 优先级高于这里的默认档位；②改路径不改变数据，只改变「从哪里读分档」。",
"decision_basis": {
"decision_ref": "HR-15",
"label": "裁定",
"quote": "anomaly.sources_registry 改读 config（默认 34 源 vs 指到探测文件 1 源）",
"rationale": "HR-15 裁定改读 config，34 源是裁定里写明的默认值；裁定原文：「anomaly.sources_registry 改读 config（默认 34 源 vs 指到探测文件 1 源）」",
"recorded": true,
"sources": [
"state/params_lineage.json",
"accept/params.yaml"
],
"status": "ruling"
},
"decision_quote": "anomaly.sources_registry 改读 config（默认 34 源 vs 指到探测文件 1 源）",
"decision_ref": "HR-15",
"decision_why": "HR-15 裁定改读 config，34 源是裁定里写明的默认值",
"final_effect": "指向不存在的文件 → 读不到源分档，全部退到默认档位。",
"lock_reason_ref": null,
"meaning": "34 源登记表路径。每个源的 tracking_days 写在这个文件里，anomaly 只读不改。",
"missing": false,
"pairs_with": [
"anomaly.tracking_fast",
"anomaly.tracking_mid",
"anomaly.tracking_slow",
"anomaly.tracking_very_slow"
],
"path": "anomaly.sources_registry"
},
"fmt": "",
"help": "34 源登记表（每源 tracking_days 已写在这里，anomaly 只读不改）",
"irrev": false,
"key": "anomaly__sources_registry",
"label": "anomaly.sources_registry",
"src_file": "d/config.yaml",
"src_state": "ok",
"tier": "suggest",
"tier_label": "建议",
"value": "d/sources/registry.yaml"
},
{
"_src": "anomaly.tracking_fast",
"basis_kind": "default_undeclared",
"decision_basis": {
"decision_ref": "P0-公共宪法 §2 第 22 项",
"label": "真源口径说明",
"quote": "P0-公共宪法 §2 第 22 项",
"rationale": "真源取值口径说明（非 HR/DR/W 裁定）——取值口径：快档 tracking 天数（P0 第 22 项）：原油/商品期货、北向、涨跌家数、热点情绪、全市场成交额；依据契约条款：P0-公共宪法 §2 第 22 项；依据分类：constitution（params_six_fields.json 真源）",
"recorded": true,
"sources": [
"state/params_lineage.json",
"accept/params.yaml",
"state/params_six_fields.json"
],
"status": "documented"
},
"decision_ref": "未裁定·默认值",
"decision_why": "无 HR/DR/W 裁定，也非契约钉死：这是现行默认值，从未有人声明过理由",
"desc_src": "快档 tracking 天数（P0 第 22 项）：原油/商品期货、北向、涨跌家数、热点情绪、全市场成交额",
"disp": "3",
"drift": false,
"editable": true,
"explain": {
"basis_kind": "default_undeclared",
"chain": "①同 theme 存在快慢共存时取最长的档位；②它是「多久算突变」的容忍天数，改它不改变任何阈值。",
"decision_basis": {
"decision_ref": "P0-公共宪法 §2 第 22 项",
"label": "真源口径说明",
"quote": "P0-公共宪法 §2 第 22 项",
"rationale": "真源取值口径说明（非 HR/DR/W 裁定）——取值口径：快档 tracking 天数（P0 第 22 项）：原油/商品期货、北向、涨跌家数、热点情绪、全市场成交额；依据契约条款：P0-公共宪法 §2 第 22 项；依据分类：constitution（params_six_fields.json 真源）",
"recorded": true,
"sources": [
"state/params_lineage.json",
"accept/params.yaml",
"state/params_six_fields.json"
],
"status": "documented"
},
"decision_quote": null,
"decision_ref": "未裁定·默认值",
"decision_why": "无 HR/DR/W 裁定，也非契约钉死：这是现行默认值，从未有人声明过理由",
"final_effect": "调大到 10 → 快档序列的突变判定变迟钝，热点情绪等当天变化可能漏报。",
"lock_reason_ref": null,
"meaning": "快档 tracking 天数（3 天）。用于原油/商品期货、北向、涨跌家数、热点情绪、全市场成交额这类日频高频序列。",
"missing": false,
"pairs_with": [
"anomaly.tracking_mid",
"anomaly.tracking_slow",
"anomaly.tracking_very_slow"
],
"path": "anomaly.tracking_fast"
},
"fmt": "int",
"help": "快档 tracking 天数（P0 第 22 项）：原油/商品期货、北向、涨跌家数、热点情绪、全市场成交额",
"irrev": false,
"key": "anomaly__tracking_fast",
"label": "anomaly.tracking_fast",
"max": 60,
"min": 1,
"src_file": "d/config.yaml",
"src_state": "ok",
"step": 0.59,
"tier": "suggest",
"tier_label": "建议",
"value": 3
},
{
"_src": "anomaly.tracking_mid",
"basis_kind": "default_undeclared",
"decision_basis": {
"decision_ref": "desc:d/config.yaml",
"label": "真源口径说明",
"quote": "desc:d/config.yaml",
"rationale": "真源取值口径说明（非 HR/DR/W 裁定）——取值口径：中档 tracking 天数：VIX/期权 IV、新闻密度、ETF 份额、基差、ETF 成交额；依据真源文件：d/config.yaml 的 desc；依据分类：doc（params_six_fields.json 真源）",
"recorded": true,
"sources": [
"state/params_lineage.json",
"accept/params.yaml",
"state/params_six_fields.json"
],
"status": "documented"
},
"decision_ref": "未裁定·默认值",
"decision_why": "无 HR/DR/W 裁定，也非契约钉死：这是现行默认值，从未有人声明过理由",
"desc_src": "中档 tracking 天数：VIX/期权 IV、新闻密度、ETF 份额、基差、ETF 成交额",
"disp": "5",
"drift": false,
"editable": true,
"explain": {
"basis_kind": "default_undeclared",
"chain": "①与 fast/slow 是同一套档位体系，改一档会让相邻档位失去梯度。",
"decision_basis": {
"decision_ref": "desc:d/config.yaml",
"label": "真源口径说明",
"quote": "desc:d/config.yaml",
"rationale": "真源取值口径说明（非 HR/DR/W 裁定）——取值口径：中档 tracking 天数：VIX/期权 IV、新闻密度、ETF 份额、基差、ETF 成交额；依据真源文件：d/config.yaml 的 desc；依据分类：doc（params_six_fields.json 真源）",
"recorded": true,
"sources": [
"state/params_lineage.json",
"accept/params.yaml",
"state/params_six_fields.json"
],
"status": "documented"
},
"decision_quote": null,
"decision_ref": "未裁定·默认值",
"decision_why": "无 HR/DR/W 裁定，也非契约钉死：这是现行默认值，从未有人声明过理由",
"final_effect": "调大 → 这些中等频率序列的判定更稳但更慢。",
"lock_reason_ref": null,
"meaning": "中档 tracking 天数（5 天）。用于 VIX/期权 IV、新闻密度、ETF 份额、基差、ETF 成交额。",
"missing": false,
"pairs_with": [
"anomaly.tracking_fast",
"anomaly.tracking_slow"
],
"path": "anomaly.tracking_mid"
},
"fmt": "int",
"help": "中档 tracking 天数：VIX/期权 IV、新闻密度、ETF 份额、基差、ETF 成交额",
"irrev": false,
"key": "anomaly__tracking_mid",
"label": "anomaly.tracking_mid",
"max": 60,
"min": 1,
"src_file": "d/config.yaml",
"src_state": "ok",
"step": 0.59,
"tier": "suggest",
"tier_label": "建议",
"value": 5
},
{
"_src": "anomaly.tracking_slow",
"basis_kind": "default_undeclared",
"decision_basis": {
"decision_ref": "desc:d/config.yaml",
"label": "真源口径说明",
"quote": "desc:d/config.yaml",
"rationale": "真源取值口径说明（非 HR/DR/W 裁定）——取值口径：慢档 tracking 天数：汇率、10Y 国债、DR007、信用利差、指数估值；依据真源文件：d/config.yaml 的 desc；依据分类：doc（params_six_fields.json 真源）",
"recorded": true,
"sources": [
"state/params_lineage.json",
"accept/params.yaml",
"state/params_six_fields.json"
],
"status": "documented"
},
"decision_ref": "未裁定·默认值",
"decision_why": "无 HR/DR/W 裁定，也非契约钉死：这是现行默认值，从未有人声明过理由",
"desc_src": "慢档 tracking 天数：汇率、10Y 国债、DR007、信用利差、指数估值",
"disp": "10",
"drift": false,
"editable": true,
"explain": {
"basis_kind": "default_undeclared",
"chain": "①宏观序列本身噪声大，档位过短是误报主要来源。",
"decision_basis": {
"decision_ref": "desc:d/config.yaml",
"label": "真源口径说明",
"quote": "desc:d/config.yaml",
"rationale": "真源取值口径说明（非 HR/DR/W 裁定）——取值口径：慢档 tracking 天数：汇率、10Y 国债、DR007、信用利差、指数估值；依据真源文件：d/config.yaml 的 desc；依据分类：doc（params_six_fields.json 真源）",
"recorded": true,
"sources": [
"state/params_lineage.json",
"accept/params.yaml",
"state/params_six_fields.json"
],
"status": "documented"
},
"decision_quote": null,
"decision_ref": "未裁定·默认值",
"decision_why": "无 HR/DR/W 裁定，也非契约钉死：这是现行默认值，从未有人声明过理由",
"final_effect": "调小到 5 → 宏观慢变量的正常波动也当突变报，误报上升。",
"lock_reason_ref": null,
"meaning": "慢档 tracking 天数（10 天）。用于汇率、10Y 国债、DR007、信用利差、指数估值。",
"missing": false,
"pairs_with": [
"anomaly.tracking_mid",
"anomaly.tracking_very_slow"
],
"path": "anomaly.tracking_slow"
},
"fmt": "int",
"help": "慢档 tracking 天数：汇率、10Y 国债、DR007、信用利差、指数估值",
"irrev": false,
"key": "anomaly__tracking_slow",
"label": "anomaly.tracking_slow",
"max": 60,
"min": 1,
"src_file": "d/config.yaml",
"src_state": "ok",
"step": 0.59,
"tier": "suggest",
"tier_label": "建议",
"value": 10
},
{
"_src": "anomaly.tracking_very_slow",
"basis_kind": "default_undeclared",
"decision_basis": {
"decision_ref": "desc:d/config.yaml",
"label": "真源口径说明",
"quote": "desc:d/config.yaml",
"rationale": "真源取值口径说明（非 HR/DR/W 裁定）——取值口径：极慢档 tracking 天数：社融、PMI、LPR、季报；依据真源文件：d/config.yaml 的 desc；依据分类：doc（params_six_fields.json 真源）",
"recorded": true,
"sources": [
"state/params_lineage.json",
"accept/params.yaml",
"state/params_six_fields.json"
],
"status": "documented"
},
"decision_ref": "未裁定·默认值",
"decision_why": "无 HR/DR/W 裁定，也非契约钉死：这是现行默认值，从未有人声明过理由",
"desc_src": "极慢档 tracking 天数：社融、PMI、LPR、季报",
"disp": "20",
"drift": false,
"editable": true,
"explain": {
"basis_kind": "default_undeclared",
"chain": "①月频数据本身上报间隔就长，档位必须覆盖数据周期。",
"decision_basis": {
"decision_ref": "desc:d/config.yaml",
"label": "真源口径说明",
"quote": "desc:d/config.yaml",
"rationale": "真源取值口径说明（非 HR/DR/W 裁定）——取值口径：极慢档 tracking 天数：社融、PMI、LPR、季报；依据真源文件：d/config.yaml 的 desc；依据分类：doc（params_six_fields.json 真源）",
"recorded": true,
"sources": [
"state/params_lineage.json",
"accept/params.yaml",
"state/params_six_fields.json"
],
"status": "documented"
},
"decision_quote": null,
"decision_ref": "未裁定·默认值",
"decision_why": "无 HR/DR/W 裁定，也非契约钉死：这是现行默认值，从未有人声明过理由",
"final_effect": "调小到 5 → 月频数据会被当成每天都在突变，几乎必然误报。",
"lock_reason_ref": null,
"meaning": "极慢档 tracking 天数（20 天）。用于社融、PMI、LPR、季报这类低频数据。",
"missing": false,
"pairs_with": [
"anomaly.tracking_slow"
],
"path": "anomaly.tracking_very_slow"
},
"fmt": "int",
"help": "极慢档 tracking 天数：社融、PMI、LPR、季报",
"irrev": false,
"key": "anomaly__tracking_very_slow",
"label": "anomaly.tracking_very_slow",
"max": 60,
"min": 1,
"src_file": "d/config.yaml",
"src_state": "ok",
"step": 0.59,
"tier": "suggest",
"tier_label": "建议",
"value": 20
},
{
"_src": "anomaly.z_threshold",
"basis_kind": "default_undeclared",
"decision_basis": {
"decision_ref": "desc:d/config.yaml",
"label": "真源口径说明",
"quote": "desc:d/config.yaml",
"rationale": "真源取值口径说明（非 HR/DR/W 裁定）——取值口径：|z| ≥ 此值 → 触发 single（单日突变）。**触发阈值**：dry 期可用真实序列校准误报率；依据真源文件：d/config.yaml 的 desc；依据分类：doc（params_six_fields.json 真源）",
"recorded": true,
"sources": [
"state/params_lineage.json",
"accept/params.yaml",
"state/params_six_fields.json"
],
"status": "documented"
},
"decision_ref": "未裁定·默认值",
"decision_why": "无 HR/DR/W 裁定，也非契约钉死：这是现行默认值，从未有人声明过理由",
"desc_src": "|z| ≥ 此值 → 触发 single（单日突变）。**触发阈值**：dry 期可用真实序列校准误报率",
"disp": "3",
"drift": false,
"editable": true,
"explain": {
"basis_kind": "default_undeclared",
"chain": "①三条告警通道（single/cusum/drift）用的是同一批序列，任一阈值调低都会让 alerts 总量上升；②告警是「数据突变提示」，不是交易信号，改它不影响 scores。",
"decision_basis": {
"decision_ref": "desc:d/config.yaml",
"label": "真源口径说明",
"quote": "desc:d/config.yaml",
"rationale": "真源取值口径说明（非 HR/DR/W 裁定）——取值口径：|z| ≥ 此值 → 触发 single（单日突变）。**触发阈值**：dry 期可用真实序列校准误报率；依据真源文件：d/config.yaml 的 desc；依据分类：doc（params_six_fields.json 真源）",
"recorded": true,
"sources": [
"state/params_lineage.json",
"accept/params.yaml",
"state/params_six_fields.json"
],
"status": "documented"
},
"decision_quote": null,
"decision_ref": "未裁定·默认值",
"decision_why": "无 HR/DR/W 裁定，也非契约钉死：这是现行默认值，从未有人声明过理由",
"final_effect": "调低到 2 → 告警明显变多（实测 sensitive 预设就是 2.0）；调高到 4 → 只报极端异常，日常几乎无告警。",
"lock_reason_ref": null,
"meaning": "单日突变触发阈值：|z| ≥ 此值 → 触发 single 告警。",
"missing": false,
"pairs_with": [
"anomaly.z_window",
"anomaly.cusum_h",
"anomaly.drift_threshold"
],
"path": "anomaly.z_threshold"
},
"fmt": "int",
"help": "|z| ≥ 此值 → 触发 single（单日突变）。**触发阈值**：dry 期可用真实序列校准误报率",
"irrev": false,
"key": "anomaly__z_threshold",
"label": "anomaly.z_threshold",
"max": 10.0,
"min": 1.5,
"src_file": "d/config.yaml",
"src_state": "ok",
"step": 0.085,
"tier": "suggest",
"tier_label": "建议",
"value": 3.0
},
{
"_src": "anomaly.z_window",
"basis_kind": "contract_only",
"decision_basis": {
"decision_ref": "契约·P-D §五",
"label": "契约锁定",
"quote": "desc:d/config.yaml",
"rationale": "值由契约钉死（desc:d/config.yaml）；契约条款 P-D §五 + d/config.yaml locked=true；改这个值不是调参，是改契约口径：须先改契约条款并重走评审，台账才会跟着变",
"recorded": true,
"sources": [
"state/params_lineage.json",
"accept/params.yaml"
],
"status": "contract"
},
"decision_ref": "契约·P-D §五",
"decision_why": "无裁定，但 locked=true 且 basis 指契约条款：值由契约钉死，改它须重走契约",
"desc_src": "**公式常数**：单日 z = (x − μ60) / σ60 的 μ/σ 窗口（天）。改它 = 换公式",
"disp": "60",
"drift": false,
"editable": false,
"explain": {
"basis_kind": "contract_only",
"chain": "①改它等于换公式，所有 z 值与告警历史不可比；②它与 z_threshold 是「尺子与刻度」的关系，必须一起看。",
"decision_basis": {
"decision_ref": "契约·P-D §五",
"label": "契约锁定",
"quote": "desc:d/config.yaml",
"rationale": "值由契约钉死（desc:d/config.yaml）；契约条款 P-D §五 + d/config.yaml locked=true；改这个值不是调参，是改契约口径：须先改契约条款并重走评审，台账才会跟着变",
"recorded": true,
"sources": [
"state/params_lineage.json",
"accept/params.yaml"
],
"status": "contract"
},
"decision_quote": null,
"decision_ref": "契约·P-D §五",
"decision_why": "无裁定，但 locked=true 且 basis 指契约条款：值由契约钉死，改它须重走契约",
"final_effect": "调小到 20 → 基准随近期波动，敏感但易误报；调大到 120 → 基准稳定，但反应迟钝。",
"lock_reason_ref": "契约条款 P-D §五 + d/config.yaml locked=true",
"meaning": "公式常数：单日 z 分的 μ/σ 统计窗口（天）。z = (x − μ60) / σ60。",
"missing": false,
"pairs_with": [
"anomaly.z_threshold",
"anomaly.cusum_k"
],
"path": "anomaly.z_window"
},
"fmt": "int",
"help": "**公式常数**：单日 z = (x − μ60) / σ60 的 μ/σ 窗口（天）。改它 = 换公式",
"irrev": false,
"key": "anomaly__z_window",
"label": "anomaly.z_window",
"lock_reason_ref": "契约条款 P-D §五 + d/config.yaml locked=true",
"max": 250,
"min": 20,
"src_file": "d/config.yaml",
"src_state": "ok",
"step": 2.3,
"tier": "fixed",
"tier_label": "已定",
"value": 60
}
],
"title": "九、突变检测"
},
{
"_source": "d/config.yaml",
"desc": "台面原先未覆盖的真源参数（值 / 范围 / 描述全部取自真源）",
"key": "src_chain",
"params": [
{
"_src": "chain.cash_budget",
"basis_kind": "default_undeclared",
"decision_basis": {
"decision_ref": "desc:d/config.yaml",
"label": "真源口径说明",
"quote": "desc:d/config.yaml",
"rationale": "真源取值口径说明（非 HR/DR/W 裁定）——取值口径：第 7 步「账户剩余」预算上限占总资产比例。1.0 = 允许满仓；依据真源文件：d/config.yaml 的 desc；依据分类：doc（params_six_fields.json 真源）",
"recorded": true,
"sources": [
"state/params_lineage.json",
"accept/params.yaml",
"state/params_six_fields.json"
],
"status": "documented"
},
"decision_ref": "未裁定·默认值",
"decision_why": "无 HR/DR/W 裁定，也非契约钉死：这是现行默认值，从未有人声明过理由",
"desc_src": "第 7 步「账户剩余」预算上限占总资产比例。1.0 = 允许满仓",
"disp": "1.00",
"drift": false,
"editable": false,
"explain": {
"basis_kind": "default_undeclared",
"chain": "①它是第 7 步三个 min 之一，可能与 max_symbol_pos 互为约束；②分配完后 cash_left 会作为余额落盘，可对照验收。",
"decision_basis": {
"decision_ref": "desc:d/config.yaml",
"label": "真源口径说明",
"quote": "desc:d/config.yaml",
"rationale": "真源取值口径说明（非 HR/DR/W 裁定）——取值口径：第 7 步「账户剩余」预算上限占总资产比例。1.0 = 允许满仓；依据真源文件：d/config.yaml 的 desc；依据分类：doc（params_six_fields.json 真源）",
"recorded": true,
"sources": [
"state/params_lineage.json",
"accept/params.yaml",
"state/params_six_fields.json"
],
"status": "documented"
},
"decision_quote": null,
"decision_ref": "未裁定·默认值",
"decision_why": "无 HR/DR/W 裁定，也非契约钉死：这是现行默认值，从未有人声明过理由",
"final_effect": "调低到 0.6 → 只有 60% 资产可分配，后面的标的会因 cash_remaining 卡住；1.0 → 满仓分配。",
"lock_reason_ref": null,
"meaning": "「账户剩余」预算上限占总资产的比例。1.0 = 允许满仓。",
"missing": false,
"pairs_with": [
"chain.max_symbol_pos",
"chain.industry_cap"
],
"path": "chain.cash_budget"
},
"fmt": "num2",
"help": "第 7 步「账户剩余」预算上限占总资产比例。1.0 = 允许满仓",
"irrev": true,
"key": "chain__cash_budget",
"label": "chain.cash_budget",
"lock_reason": "R31-02/B：金额/资金/仓位/成本项——只读展示，前端不可改；需改走契约+会签",
"max": 1.0,
"min": 0.0,
"src_file": "d/config.yaml",
"src_state": "ok",
"step": 0.01,
"tier": "locked",
"tier_label": "建议",
"value": 1.0
},
{
"_src": "chain.full_exposure_base",
"basis_kind": "default_undeclared",
"decision_basis": {
"decision_ref": "desc:d/config.yaml",
"label": "真源口径说明",
"quote": "desc:d/config.yaml",
"rationale": "真源取值口径说明（非 HR/DR/W 裁定）——取值口径：满仓基准【v2.8.29 / HR-106 老板声明账户最多可用 100% 资金】。档位系数 λ 是相对该基准的百分比，1.0 = 100%。；依据真源文件：d/config.yaml 的 desc；依据分类：doc（params_six_fields.json 真源）",
"recorded": true,
"sources": [
"state/params_lineage.json",
"accept/params.yaml",
"state/params_six_fields.json"
],
"status": "documented"
},
"decision_ref": "未裁定·默认值",
"decision_why": "无 HR/DR/W 裁定，也非契约钉死：这是现行默认值，从未有人声明过理由",
"desc_src": "满仓基准【v2.8.29 / HR-106 老板声明账户最多可用 100% 资金】。档位系数 λ 是相对该基准的百分比，1.0 = 100%。",
"disp": "1.00",
"drift": false,
"editable": true,
"explain": {
"basis_kind": "default_undeclared",
"chain": "实际生效敞口 = min(硬顶, 基准 × λ)。硬顶更低时本参数被截断。",
"decision_basis": {
"decision_ref": "desc:d/config.yaml",
"label": "真源口径说明",
"quote": "desc:d/config.yaml",
"rationale": "真源取值口径说明（非 HR/DR/W 裁定）——取值口径：满仓基准【v2.8.29 / HR-106 老板声明账户最多可用 100% 资金】。档位系数 λ 是相对该基准的百分比，1.0 = 100%。；依据真源文件：d/config.yaml 的 desc；依据分类：doc（params_six_fields.json 真源）",
"recorded": true,
"sources": [
"state/params_lineage.json",
"accept/params.yaml",
"state/params_six_fields.json"
],
"status": "documented"
},
"decision_quote": null,
"decision_ref": "未裁定·默认值",
"decision_why": "无 HR/DR/W 裁定，也非契约钉死：这是现行默认值，从未有人声明过理由",
"final_effect": "调低 → 所有档位的目标敞口等比缩小；但它不会突破总敞口硬顶 max_industry_pos。",
"lock_reason_ref": null,
"meaning": "满仓基准：账户最多可动用多少比例的资金（老板裁定 A1 = 100%）。档位 λ 是相对它的系数。",
"missing": false,
"pairs_with": [
"chain.holdings_n",
"chain.max_industry_pos"
],
"path": "chain.full_exposure_base"
},
"fmt": "num2",
"help": "满仓基准【v2.8.29 / HR-106 老板声明账户最多可用 100% 资金】。档位系数 λ 是相对该基准的百分比，1.0 = 100%。",
"irrev": false,
"key": "chain__full_exposure_base",
"label": "chain.full_exposure_base",
"max": 1.0,
"min": 0.1,
"src_file": "d/config.yaml",
"src_state": "ok",
"step": 0.009,
"tier": "suggest",
"tier_label": "建议",
"value": 1.0
},
{
"_src": "chain.holdings_n",
"basis_kind": "default_undeclared",
"decision_basis": {
"decision_ref": "desc:d/config.yaml",
"label": "真源口径说明",
"quote": "desc:d/config.yaml",
"rationale": "真源取值口径说明（非 HR/DR/W 裁定）——取值口径：持仓只数 N【v2.8.29 / HR-110 老板要求控制台可调】。单票上限 = 满仓基准 × 档位系数 ÷ N；N=2 满仓→50%，N=4 满仓→25%。；依据真源文件：d/config.yaml 的 desc；依据分类：doc（params_six_fields.json 真源）",
"recorded": true,
"sources": [
"state/params_lineage.json",
"accept/params.yaml",
"state/params_six_fields.json"
],
"status": "documented"
},
"decision_ref": "未裁定·默认值",
"decision_why": "无 HR/DR/W 裁定，也非契约钉死：这是现行默认值，从未有人声明过理由",
"desc_src": "持仓只数 N【v2.8.29 / HR-110 老板要求控制台可调】。单票上限 = 满仓基准 × 档位系数 ÷ N；N=2 满仓→50%，N=4 满仓→25%。",
"disp": "4",
"drift": false,
"editable": true,
"explain": {
"basis_kind": "default_undeclared",
"chain": "改它会立刻改变所有标的的单票上限；不会改变档位 λ 与总敞口硬顶。",
"decision_basis": {
"decision_ref": "desc:d/config.yaml",
"label": "真源口径说明",
"quote": "desc:d/config.yaml",
"rationale": "真源取值口径说明（非 HR/DR/W 裁定）——取值口径：持仓只数 N【v2.8.29 / HR-110 老板要求控制台可调】。单票上限 = 满仓基准 × 档位系数 ÷ N；N=2 满仓→50%，N=4 满仓→25%。；依据真源文件：d/config.yaml 的 desc；依据分类：doc（params_six_fields.json 真源）",
"recorded": true,
"sources": [
"state/params_lineage.json",
"accept/params.yaml",
"state/params_six_fields.json"
],
"status": "documented"
},
"decision_quote": null,
"decision_ref": "未裁定·默认值",
"decision_why": "无 HR/DR/W 裁定，也非契约钉死：这是现行默认值，从未有人声明过理由",
"final_effect": "N 调大 → 更分散、单票上限下降、碎单概率上升；N 调小 → 更集中、单票风险上升。",
"lock_reason_ref": null,
"meaning": "持仓只数 N。单票上限 = 满仓基准 × 档位系数 λ ÷ N；老板举例：2 只满仓单票≤50%，4 只满仓单票≤25%",
"missing": false,
"pairs_with": [
"chain.max_symbol_pos",
"chain.full_exposure_base",
"chain.max_industry_pos"
],
"path": "chain.holdings_n"
},
"fmt": "int",
"help": "持仓只数 N【v2.8.29 / HR-110 老板要求控制台可调】。单票上限 = 满仓基准 × 档位系数 ÷ N；N=2 满仓→50%，N=4 满仓→25%。",
"irrev": false,
"key": "chain__holdings_n",
"label": "chain.holdings_n",
"max": 20,
"min": 1,
"src_file": "d/config.yaml",
"src_state": "ok",
"step": 0.19,
"tier": "suggest",
"tier_label": "建议",
"value": 4
},
{
"_src": "chain.industry_cap",
"basis_kind": "default_undeclared",
"decision_basis": {
"decision_ref": "desc:d/config.yaml",
"label": "真源口径说明",
"quote": "desc:d/config.yaml",
"rationale": "真源取值口径说明（非 HR/DR/W 裁定）——取值口径：行业上限（第 7 步 min 的第 3 项）。一期 ETF 无行业分类字段（etf_list 只有 category=股票/债券/商品），取 1.0 = 不启用；启用需先有权威行业分类源；依据真源文件：d/config.yaml 的 desc；依据分类：doc（params_six_fields.json 真源）",
"recorded": true,
"sources": [
"state/params_lineage.json",
"accept/params.yaml",
"state/params_six_fields.json"
],
"status": "documented"
},
"decision_ref": "未裁定·默认值",
"decision_why": "无 HR/DR/W 裁定，也非契约钉死：这是现行默认值，从未有人声明过理由",
"desc_src": "行业上限（第 7 步 min 的第 3 项）。一期 ETF 无行业分类字段（etf_list 只有 category=股票/债券/商品），取 1.0 = 不启用；启用需先有权威行业分类源",
"disp": "1.00",
"drift": false,
"editable": true,
"explain": {
"basis_kind": "default_undeclared",
"chain": "①要让它真生效，得先在数据层补行业/主题标签，否则改了没有任何可观测变化；②别误以为它已经在起作用。",
"decision_basis": {
"decision_ref": "desc:d/config.yaml",
"label": "真源口径说明",
"quote": "desc:d/config.yaml",
"rationale": "真源取值口径说明（非 HR/DR/W 裁定）——取值口径：行业上限（第 7 步 min 的第 3 项）。一期 ETF 无行业分类字段（etf_list 只有 category=股票/债券/商品），取 1.0 = 不启用；启用需先有权威行业分类源；依据真源文件：d/config.yaml 的 desc；依据分类：doc（params_six_fields.json 真源）",
"recorded": true,
"sources": [
"state/params_lineage.json",
"accept/params.yaml",
"state/params_six_fields.json"
],
"status": "documented"
},
"decision_quote": null,
"decision_ref": "未裁定·默认值",
"decision_why": "无 HR/DR/W 裁定，也非契约钉死：这是现行默认值，从未有人声明过理由",
"final_effect": "调到 0.3 在现状下也不会真正限制任何标的——因为没有行业字段可归组。",
"lock_reason_ref": null,
"meaning": "行业上限（第 7 步取 min 的第 3 项）。⚠ 一期 ETF 无行业分类字段（etf_list 只有 category=股票/债券/商品），实际取 1.0 等于不生效。",
"missing": false,
"pairs_with": [
"chain.max_symbol_pos",
"chain.cash_budget"
],
"path": "chain.industry_cap"
},
"fmt": "num2",
"help": "行业上限（第 7 步 min 的第 3 项）。一期 ETF 无行业分类字段（etf_list 只有 category=股票/债券/商品），取 1.0 = 不启用；启用需先有权威行业分类源",
"irrev": false,
"key": "chain__industry_cap",
"label": "chain.industry_cap",
"max": 1.0,
"min": 0.1,
"src_file": "d/config.yaml",
"src_state": "ok",
"step": 0.009,
"tier": "suggest",
"tier_label": "建议",
"value": 1.0
},
{
"_src": "chain.max_industry_pos",
"basis_kind": "default_undeclared",
"decision_basis": {
"decision_ref": "desc:d/config.yaml",
"label": "真源口径说明",
"quote": "desc:d/config.yaml",
"rationale": "真源取值口径说明（非 HR/DR/W 裁定）——取值口径：单行业仓位上限（M2 / R18-01，06-契约-D网关-v3 §9.4）。同一行业持仓权重之和超过该值即拒单；默认 40%，行业口径见 d/gate/limits.py；依据真源文件：d/config.yaml 的 desc；依据分类：doc（params_six_fields.json 真源）",
"recorded": true,
"sources": [
"state/params_lineage.json",
"accept/params.yaml",
"state/params_six_fields.json"
],
"status": "documented"
},
"decision_ref": "未裁定·默认值",
"decision_why": "无 HR/DR/W 裁定，也非契约钉死：这是现行默认值，从未有人声明过理由",
"desc_src": "单行业仓位上限（M2 / R18-01，06-契约-D网关-v3 §9.4）。同一行业持仓权重之和超过该值即拒单；默认 40%，行业口径见 d/gate/limits.py",
"disp": "0.40",
"drift": false,
"editable": false,
"explain": {
"basis_kind": "default_undeclared",
"chain": "第 9 步下单前过风控闸（d/gate/limits.py:6,12）逐单检查；拒单会写进 suppressed_detail 而不是静默丢弃。",
"decision_basis": {
"decision_ref": "desc:d/config.yaml",
"label": "真源口径说明",
"quote": "desc:d/config.yaml",
"rationale": "真源取值口径说明（非 HR/DR/W 裁定）——取值口径：单行业仓位上限（M2 / R18-01，06-契约-D网关-v3 §9.4）。同一行业持仓权重之和超过该值即拒单；默认 40%，行业口径见 d/gate/limits.py；依据真源文件：d/config.yaml 的 desc；依据分类：doc（params_six_fields.json 真源）",
"recorded": true,
"sources": [
"state/params_lineage.json",
"accept/params.yaml",
"state/params_six_fields.json"
],
"status": "documented"
},
"decision_quote": null,
"decision_ref": "未裁定·默认值",
"decision_why": "无 HR/DR/W 裁定，也非契约钉死：这是现行默认值，从未有人声明过理由",
"final_effect": "超过 40% 的买单直接被拒（suppressed_reason=max_industry_pos），表现为「想买但买不进」。",
"lock_reason_ref": null,
"meaning": "单行业最大持仓占比 40%。注意口径：2026-11-26 起是「全部持仓不分桶合计」≤40%，不再是每个行业各限 40%。",
"missing": false,
"pairs_with": [
"c",
"h",
"a",
"i",
"n",
".",
"m",
"a",
"x",
"_",
"t",
"o",
"t",
"a",
"l",
"_",
"p",
"o",
"s",
"（",
"总",
"仓",
"位",
"上",
"限",
"）",
"、",
"c",
"h",
"a",
"i",
"n",
".",
"m",
"a",
"x",
"_",
"s",
"y",
"m",
"b",
"o",
"l",
"_",
"p",
"o",
"s",
"（",
"单",
"票",
"上",
"限",
"）"
],
"path": "chain.max_industry_pos"
},
"fmt": "num2",
"help": "单行业仓位上限（M2 / R18-01，06-契约-D网关-v3 §9.4）。同一行业持仓权重之和超过该值即拒单；默认 40%，行业口径见 d/gate/limits.py",
"irrev": true,
"key": "chain__max_industry_pos",
"label": "chain.max_industry_pos",
"lock_reason": "R31-02/B：金额/资金/仓位/成本项——只读展示，前端不可改；需改走契约+会签",
"max": 1.0,
"min": 0.1,
"src_file": "d/config.yaml",
"src_state": "ok",
"step": 0.009,
"tier": "locked",
"tier_label": "建议",
"value": 0.4
},
{
"_src": "chain.max_total_pos",
"basis_kind": "default_undeclared",
"decision_basis": {
"decision_ref": "desc:d/config.yaml",
"label": "真源口径说明",
"quote": "desc:d/config.yaml",
"rationale": "真源取值口径说明（非 HR/DR/W 裁定）——取值口径：组合总仓位上限（M2 / R18-01，06-契约-D网关-v3 §9.4）。持仓市值/账户权益超过该值即拒单；1.0 = 不允许加杠杆；依据真源文件：d/config.yaml 的 desc；依据分类：doc（params_six_fields.json 真源）",
"recorded": true,
"sources": [
"state/params_lineage.json",
"accept/params.yaml",
"state/params_six_fields.json"
],
"status": "documented"
},
"decision_ref": "未裁定·默认值",
"decision_why": "无 HR/DR/W 裁定，也非契约钉死：这是现行默认值，从未有人声明过理由",
"desc_src": "组合总仓位上限（M2 / R18-01，06-契约-D网关-v3 §9.4）。持仓市值/账户权益超过该值即拒单；1.0 = 不允许加杠杆",
"disp": "1.00",
"drift": false,
"editable": false,
"explain": {
"basis_kind": "default_undeclared",
"chain": "第 9 步下单前过风控闸（d/gate/limits.py:5）；与行业/单票上限是三条并列的拒单规则。",
"decision_basis": {
"decision_ref": "desc:d/config.yaml",
"label": "真源口径说明",
"quote": "desc:d/config.yaml",
"rationale": "真源取值口径说明（非 HR/DR/W 裁定）——取值口径：组合总仓位上限（M2 / R18-01，06-契约-D网关-v3 §9.4）。持仓市值/账户权益超过该值即拒单；1.0 = 不允许加杠杆；依据真源文件：d/config.yaml 的 desc；依据分类：doc（params_six_fields.json 真源）",
"recorded": true,
"sources": [
"state/params_lineage.json",
"accept/params.yaml",
"state/params_six_fields.json"
],
"status": "documented"
},
"decision_quote": null,
"decision_ref": "未裁定·默认值",
"decision_why": "无 HR/DR/W 裁定，也非契约钉死：这是现行默认值，从未有人声明过理由",
"final_effect": "超过上限的买单被拒；设 1.0 时账户永不会出现负现金加杠杆。",
"lock_reason_ref": null,
"meaning": "总仓位上限（持仓市值 / 账户权益）。默认 1.0 = 满仓、不许加杠杆。",
"missing": false,
"pairs_with": [
"c",
"h",
"a",
"i",
"n",
".",
"m",
"a",
"x",
"_",
"i",
"n",
"d",
"u",
"s",
"t",
"r",
"y",
"_",
"p",
"o",
"s",
"（",
"行",
"业",
"集",
"中",
"度",
"）",
"、",
"c",
"h",
"a",
"i",
"n",
".",
"m",
"a",
"x",
"_",
"s",
"y",
"m",
"b",
"o",
"l",
"_",
"p",
"o",
"s",
"（",
"单",
"票",
"集",
"中",
"度",
"）"
],
"path": "chain.max_total_pos"
},
"fmt": "num2",
"help": "组合总仓位上限（M2 / R18-01，06-契约-D网关-v3 §9.4）。持仓市值/账户权益超过该值即拒单；1.0 = 不允许加杠杆",
"irrev": true,
"key": "chain__max_total_pos",
"label": "chain.max_total_pos",
"lock_reason": "R31-02/B：金额/资金/仓位/成本项——只读展示，前端不可改；需改走契约+会签",
"max": 1.0,
"min": 0.2,
"src_file": "d/config.yaml",
"src_state": "ok",
"step": 0.008,
"tier": "locked",
"tier_label": "建议",
"value": 1.0
},
{
"_src": "chain.top_n",
"basis_kind": "default_undeclared",
"decision_basis": {
"decision_ref": "desc:d/config.yaml",
"label": "真源口径说明",
"quote": "desc:d/config.yaml",
"rationale": "真源取值口径说明（非 HR/DR/W 裁定）——取值口径：指令表最多 N 条（第 9 步与 Top-5 调仓粒度对齐）。按 w_capped 降序截断，被截断的记 suppressed_reason=out_of_top_n；依据真源文件：d/config.yaml 的 desc；依据分类：doc（params_six_fields.json 真源）",
"recorded": true,
"sources": [
"state/params_lineage.json",
"accept/params.yaml",
"state/params_six_fields.json"
],
"status": "documented"
},
"decision_ref": "未裁定·默认值",
"decision_why": "无 HR/DR/W 裁定，也非契约钉死：这是现行默认值，从未有人声明过理由",
"desc_src": "指令表最多 N 条（第 9 步与 Top-5 调仓粒度对齐）。按 w_capped 降序截断，被截断的记 suppressed_reason=out_of_top_n",
"disp": "5",
"drift": false,
"editable": false,
"explain": {
"basis_kind": "default_undeclared",
"chain": "①它只截断，不重算权重，被截断的资金不会分给别人（cash_left 按新资产重算）；②改它不影响 scores 里任何分数列，只影响 orders 的条数与 emitted 标志。",
"decision_basis": {
"decision_ref": "desc:d/config.yaml",
"label": "真源口径说明",
"quote": "desc:d/config.yaml",
"rationale": "真源取值口径说明（非 HR/DR/W 裁定）——取值口径：指令表最多 N 条（第 9 步与 Top-5 调仓粒度对齐）。按 w_capped 降序截断，被截断的记 suppressed_reason=out_of_top_n；依据真源文件：d/config.yaml 的 desc；依据分类：doc（params_six_fields.json 真源）",
"recorded": true,
"sources": [
"state/params_lineage.json",
"accept/params.yaml",
"state/params_six_fields.json"
],
"status": "documented"
},
"decision_quote": null,
"decision_ref": "未裁定·默认值",
"decision_why": "无 HR/DR/W 裁定，也非契约钉死：这是现行默认值，从未有人声明过理由",
"final_effect": "调大 → 发单更多、更分散、每笔金额更小，容易撞碎单门槛；调小 → 更集中，但可能漏掉分数接近的机会。",
"lock_reason_ref": null,
"meaning": "指令表最多 N 条。第 9 步按 w_capped 降序截断，被截掉的记 suppressed_reason=out_of_top_n（权重已算出但本轮不发）。",
"missing": false,
"pairs_with": [
"chain.t_low",
"chain.min_order_amount"
],
"path": "chain.top_n"
},
"fmt": "int",
"help": "指令表最多 N 条（第 9 步与 Top-5 调仓粒度对齐）。按 w_capped 降序截断，被截断的记 suppressed_reason=out_of_top_n",
"irrev": true,
"key": "chain__top_n",
"label": "chain.top_n",
"lock_reason": "R31-02/B：金额/资金/仓位/成本项——只读展示，前端不可改；需改走契约+会签",
"max": 20,
"min": 1,
"src_file": "d/config.yaml",
"src_state": "ok",
"step": 0.19,
"tier": "locked",
"tier_label": "建议",
"value": 5
},
{
"_src": "chain.total_asset",
"basis_kind": "default_undeclared",
"decision_basis": {
"decision_ref": "P0-公共宪法 §1",
"label": "真源口径说明",
"quote": "P0-公共宪法 §1",
"rationale": "真源取值口径说明（非 HR/DR/W 裁定）——取值口径：账户总资产（元）。本金 10 万（P0 §1）；依据契约条款：P0-公共宪法 §1；依据分类：constitution（params_six_fields.json 真源）",
"recorded": true,
"sources": [
"state/params_lineage.json",
"accept/params.yaml",
"state/params_six_fields.json"
],
"status": "documented"
},
"decision_ref": "未裁定·默认值",
"decision_why": "无 HR/DR/W 裁定，也非契约钉死：这是现行默认值，从未有人声明过理由",
"desc_src": "账户总资产（元）。本金 10 万（P0 §1）",
"disp": "100,000.00 元",
"drift": false,
"editable": false,
"explain": {
"basis_kind": "default_undeclared",
"chain": "①它是纯分母，不改任何权重比例；②但它与 min_order_amount 的比值决定了「能发几只」——本金越少，能发出的单越少；③改它不改历史产物口径，因为产物记录的是绝对金额。",
"decision_basis": {
"decision_ref": "P0-公共宪法 §1",
"label": "真源口径说明",
"quote": "P0-公共宪法 §1",
"rationale": "真源取值口径说明（非 HR/DR/W 裁定）——取值口径：账户总资产（元）。本金 10 万（P0 §1）；依据契约条款：P0-公共宪法 §1；依据分类：constitution（params_six_fields.json 真源）",
"recorded": true,
"sources": [
"state/params_lineage.json",
"accept/params.yaml",
"state/params_six_fields.json"
],
"status": "documented"
},
"decision_quote": null,
"decision_ref": "未裁定·默认值",
"decision_why": "无 HR/DR/W 裁定，也非契约钉死：这是现行默认值，从未有人声明过理由",
"final_effect": "调大 → 各条指令金额等比放大，更容易越过碎单门槛；调小 → 更容易全部变成碎单。",
"lock_reason_ref": null,
"meaning": "账户总资产（元），所有权重换算成金额的分母。",
"missing": false,
"pairs_with": [
"chain.cash_budget",
"chain.max_symbol_pos",
"chain.min_order_amount"
],
"path": "chain.total_asset"
},
"fmt": "money",
"help": "账户总资产（元）。本金 10 万（P0 §1）",
"irrev": true,
"key": "chain__total_asset",
"label": "chain.total_asset",
"lock_reason": "R31-02/B：金额/资金/仓位/成本项——只读展示，前端不可改；需改走契约+会签",
"max": 100000000,
"min": 10000,
"src_file": "d/config.yaml",
"src_state": "ok",
"step": 999900.0,
"tier": "locked",
"tier_label": "建议",
"value": 100000
}
],
"title": "一、传导链（第 5–9 步）"
},
{
"_source": "d/config.yaml",
"desc": "台面原先未覆盖的真源参数（值 / 范围 / 描述全部取自真源）",
"key": "src_cost",
"params": [
{
"_src": "cost.INIT_CAPITAL",
"basis_kind": "contract_only",
"decision_basis": {
"decision_ref": "契约·P0（参数表 desc 提到 P0，未标具体项号）",
"label": "契约锁定",
"quote": "契约 §五",
"rationale": "值由契约钉死（契约 §五）；契约条款 P0（参数表 desc 提到 P0，未标具体项号） + d/config.yaml locked=true；改这个值不是调参，是改契约口径：须先改契约条款并重走评审，台账才会跟着变",
"recorded": true,
"sources": [
"state/params_lineage.json",
"accept/params.yaml"
],
"status": "contract"
},
"decision_ref": "契约·P0（参数表 desc 提到 P0，未标具体项号）",
"decision_why": "无裁定，但 locked=true 且 basis 指契约条款：值由契约钉死，改它须重走契约",
"desc_src": "纸面记账初始本金（元，P-E §五）。与 chain.total_asset 同值；改它 = 改所有收益率分母，需重走 P0",
"disp": "100,000",
"drift": false,
"editable": false,
"explain": {
"basis_kind": "contract_only",
"chain": "第 1 步建账（e/config.py:31）时确定起始现金；后续每步读账户权益做仓位判断。",
"decision_basis": {
"decision_ref": "契约·P0（参数表 desc 提到 P0，未标具体项号）",
"label": "契约锁定",
"quote": "契约 §五",
"rationale": "值由契约钉死（契约 §五）；契约条款 P0（参数表 desc 提到 P0，未标具体项号） + d/config.yaml locked=true；改这个值不是调参，是改契约口径：须先改契约条款并重走评审，台账才会跟着变",
"recorded": true,
"sources": [
"state/params_lineage.json",
"accept/params.yaml"
],
"status": "contract"
},
"decision_quote": null,
"decision_ref": "契约·P0（参数表 desc 提到 P0，未标具体项号）",
"decision_why": "无裁定，但 locked=true 且 basis 指契约条款：值由契约钉死，改它须重走契约",
"final_effect": "改它等于改所有收益率的分母：10 万变 100 万，同样的盈亏会显示成十分之一的收益率。",
"lock_reason_ref": "契约条款 P0（参数表 desc 提到 P0，未标具体项号） + d/config.yaml locked=true",
"meaning": "纸面记账的初始本金（元）。它是所有收益率的分母，也是仓位上限的计算基数。",
"missing": false,
"pairs_with": [
"c",
"h",
"a",
"i",
"n",
".",
"t",
"o",
"t",
"a",
"l",
"_",
"a",
"s",
"s",
"e",
"t",
"（",
"同",
"值",
"，",
"账",
"户",
"权",
"益",
"起",
"点",
"）"
],
"path": "cost.INIT_CAPITAL"
},
"fmt": "int",
"help": "纸面记账初始本金（元，P-E §五）。与 chain.total_asset 同值；改它 = 改所有收益率分母，需重走 P0",
"irrev": true,
"key": "cost__INIT_CAPITAL",
"label": "cost.INIT_CAPITAL",
"lock_reason": "R31-02/B：金额/资金/仓位/成本项——只读展示，前端不可改；需改走契约+会签",
"lock_reason_ref": "契约条款 P0（参数表 desc 提到 P0，未标具体项号） + d/config.yaml locked=true",
"max": 100000000.0,
"min": 10000.0,
"src_file": "d/config.yaml",
"src_state": "ok",
"step": 999900.0,
"tier": "locked",
"tier_label": "建议",
"value": 100000.0
},
{
"_src": "cost.MIN_COMMISSION",
"basis_kind": "contract_only",
"decision_basis": {
"decision_ref": "契约·P0（参数表 desc 提到 P0，未标具体项号）",
"label": "契约锁定",
"quote": "desc:d/config.yaml",
"rationale": "值由契约钉死（desc:d/config.yaml）；契约条款 P0（参数表 desc 提到 P0，未标具体项号） + d/config.yaml locked=true；改这个值不是调参，是改契约口径：须先改契约条款并重走评审，台账才会跟着变",
"recorded": true,
"sources": [
"state/params_lineage.json",
"accept/params.yaml"
],
"status": "contract"
},
"decision_ref": "契约·P0（参数表 desc 提到 P0，未标具体项号）",
"decision_why": "无裁定，但 locked=true 且 basis 指契约条款：值由契约钉死，改它须重走契约",
"desc_src": "券商最低佣金（元/笔，佣金不足此值按此值收）。改它 = 改小单成本，需重走 P0",
"disp": "5",
"drift": false,
"editable": false,
"explain": {
"basis_kind": "contract_only",
"chain": "第 9 步落账（e/ingest/paper.py:458）与佣金费率一起取 max；不参与选股。",
"decision_basis": {
"decision_ref": "契约·P0（参数表 desc 提到 P0，未标具体项号）",
"label": "契约锁定",
"quote": "desc:d/config.yaml",
"rationale": "值由契约钉死（desc:d/config.yaml）；契约条款 P0（参数表 desc 提到 P0，未标具体项号） + d/config.yaml locked=true；改这个值不是调参，是改契约口径：须先改契约条款并重走评审，台账才会跟着变",
"recorded": true,
"sources": [
"state/params_lineage.json",
"accept/params.yaml"
],
"status": "contract"
},
"decision_quote": null,
"decision_ref": "契约·P0（参数表 desc 提到 P0，未标具体项号）",
"decision_why": "无裁定，但 locked=true 且 basis 指契约条款：值由契约钉死，改它须重走契约",
"final_effect": "决定小单的成本下限：买 1 万元，理论佣金 3 元但实收 5 元，相当于费率万分之五。",
"lock_reason_ref": "契约条款 P0（参数表 desc 提到 P0，未标具体项号） + d/config.yaml locked=true",
"meaning": "券商最低佣金，元/笔。佣金算出来不足 5 元时按 5 元收，所以小单的真实费率远高于 0.0003。",
"missing": false,
"pairs_with": [
"c",
"o",
"s",
"t",
".",
"C",
"O",
"M",
"M",
"I",
"S",
"S",
"I",
"O",
"N",
"_",
"R",
"A",
"T",
"E",
"（",
"两",
"者",
"取",
"大",
"：",
"m",
"a",
"x",
"(",
"成",
"交",
"额",
"×",
"费",
"率",
",",
" ",
"本",
"值",
")",
"）"
],
"path": "cost.MIN_COMMISSION"
},
"fmt": "int",
"help": "券商最低佣金（元/笔，佣金不足此值按此值收）。改它 = 改小单成本，需重走 P0",
"irrev": true,
"key": "cost__MIN_COMMISSION",
"label": "cost.MIN_COMMISSION",
"lock_reason": "R31-02/B：金额/资金/仓位/成本项——只读展示，前端不可改；需改走契约+会签",
"lock_reason_ref": "契约条款 P0（参数表 desc 提到 P0，未标具体项号） + d/config.yaml locked=true",
"max": 50.0,
"min": 0.0,
"src_file": "d/config.yaml",
"src_state": "ok",
"step": 0.5,
"tier": "locked",
"tier_label": "建议",
"value": 5.0
},
{
"_src": "e.config.COMMISSION_RATE",
"basis_kind": "contract_only",
"decision_basis": {
"decision_ref": "契约·P0（参数表 desc 提到 P0，未标具体项号）",
"label": "契约锁定",
"quote": "desc:d/config.yaml",
"rationale": "值由契约钉死（desc:d/config.yaml）；契约条款 P0（参数表 desc 提到 P0，未标具体项号） + d/config.yaml locked=true；改这个值不是调参，是改契约口径：须先改契约条款并重走评审，台账才会跟着变",
"recorded": true,
"sources": [
"state/params_lineage.json",
"accept/params.yaml"
],
"status": "contract"
},
"decision_ref": "契约·P0（参数表 desc 提到 P0，未标具体项号）",
"decision_why": "无裁定，但 locked=true 且 basis 指契约条款：值由契约钉死，改它须重走契约",
"desc_src": "双边佣金",
"disp": "0.00",
"drift": false,
"editable": false,
"explain": {
"basis_kind": "contract_only",
"chain": "未知。改之前请先读源码确认它被谁读取。",
"decision_basis": {
"decision_ref": "契约·P0（参数表 desc 提到 P0，未标具体项号）",
"label": "契约锁定",
"quote": "desc:d/config.yaml",
"rationale": "值由契约钉死（desc:d/config.yaml）；契约条款 P0（参数表 desc 提到 P0，未标具体项号） + d/config.yaml locked=true；改这个值不是调参，是改契约口径：须先改契约条款并重走评审，台账才会跟着变",
"recorded": true,
"sources": [
"state/params_lineage.json",
"accept/params.yaml"
],
"status": "contract"
},
"decision_quote": null,
"decision_ref": "契约·P0（参数表 desc 提到 P0，未标具体项号）",
"decision_why": "无裁定，但 locked=true 且 basis 指契约条款：值由契约钉死，改它须重走契约",
"final_effect": "未知——不要假设它没有影响。",
"lock_reason_ref": "契约条款 P0（参数表 desc 提到 P0，未标具体项号） + d/config.yaml locked=true",
"meaning": "此项暂无说明。说明表 d/param_docs.json 里没有收录它。",
"missing": true,
"pairs_with": [],
"path": "e.config.COMMISSION_RATE"
},
"fmt": "num2",
"help": "双边佣金",
"irrev": true,
"key": "cost__COMMISSION_RATE",
"label": "e.COMMISSION_RATE",
"lock_reason": "R31-02/B：金额/资金/仓位/成本项——只读展示，前端不可改；需改走契约+会签",
"lock_reason_ref": "契约条款 P0（参数表 desc 提到 P0，未标具体项号） + d/config.yaml locked=true",
"src_file": "e/config.py",
"src_state": "ok",
"tier": "locked",
"tier_label": "建议",
"value": 0.0003
},
{
"_src": "e.config.MIN_COMMISSION",
"basis_kind": "contract_only",
"decision_basis": {
"decision_ref": "契约·P0（参数表 desc 提到 P0，未标具体项号）",
"label": "契约锁定",
"quote": "desc:d/config.yaml",
"rationale": "值由契约钉死（desc:d/config.yaml）；契约条款 P0（参数表 desc 提到 P0，未标具体项号） + d/config.yaml locked=true；改这个值不是调参，是改契约口径：须先改契约条款并重走评审，台账才会跟着变",
"recorded": true,
"sources": [
"state/params_lineage.json",
"accept/params.yaml"
],
"status": "contract"
},
"decision_ref": "契约·P0（参数表 desc 提到 P0，未标具体项号）",
"decision_why": "无裁定，但 locked=true 且 basis 指契约条款：值由契约钉死，改它须重走契约",
"desc_src": "券商最低佣金",
"disp": "5",
"drift": false,
"editable": false,
"explain": {
"basis_kind": "contract_only",
"chain": "未知。改之前请先读源码确认它被谁读取。",
"decision_basis": {
"decision_ref": "契约·P0（参数表 desc 提到 P0，未标具体项号）",
"label": "契约锁定",
"quote": "desc:d/config.yaml",
"rationale": "值由契约钉死（desc:d/config.yaml）；契约条款 P0（参数表 desc 提到 P0，未标具体项号） + d/config.yaml locked=true；改这个值不是调参，是改契约口径：须先改契约条款并重走评审，台账才会跟着变",
"recorded": true,
"sources": [
"state/params_lineage.json",
"accept/params.yaml"
],
"status": "contract"
},
"decision_quote": null,
"decision_ref": "契约·P0（参数表 desc 提到 P0，未标具体项号）",
"decision_why": "无裁定，但 locked=true 且 basis 指契约条款：值由契约钉死，改它须重走契约",
"final_effect": "未知——不要假设它没有影响。",
"lock_reason_ref": "契约条款 P0（参数表 desc 提到 P0，未标具体项号） + d/config.yaml locked=true",
"meaning": "此项暂无说明。说明表 d/param_docs.json 里没有收录它。",
"missing": true,
"pairs_with": [],
"path": "e.config.MIN_COMMISSION"
},
"fmt": "int",
"help": "券商最低佣金",
"irrev": true,
"key": "cost__MIN_COMMISSION",
"label": "e.MIN_COMMISSION",
"lock_reason": "R31-02/B：金额/资金/仓位/成本项——只读展示，前端不可改；需改走契约+会签",
"lock_reason_ref": "契约条款 P0（参数表 desc 提到 P0，未标具体项号） + d/config.yaml locked=true",
"src_file": "e/config.py",
"src_state": "ok",
"tier": "locked",
"tier_label": "建议",
"value": 5.0
},
{
"_src": "e.config.SLIPPAGE_TICKS",
"basis_kind": "contract_only",
"decision_basis": {
"decision_ref": "契约·P0（参数表 desc 提到 P0，未标具体项号）",
"label": "契约锁定",
"quote": "desc:d/config.yaml",
"rationale": "值由契约钉死（desc:d/config.yaml）；契约条款 P0（参数表 desc 提到 P0，未标具体项号） + d/config.yaml locked=true；改这个值不是调参，是改契约口径：须先改契约条款并重走评审，台账才会跟着变",
"recorded": true,
"sources": [
"state/params_lineage.json",
"accept/params.yaml"
],
"status": "contract"
},
"decision_ref": "契约·P0（参数表 desc 提到 P0，未标具体项号）",
"decision_why": "无裁定，但 locked=true 且 basis 指契约条款：值由契约钉死，改它须重走契约",
"desc_src": "1 tick 滑点（买入上滑 / 卖出下滑）",
"disp": "1",
"drift": false,
"editable": false,
"explain": {
"basis_kind": "contract_only",
"chain": "未知。改之前请先读源码确认它被谁读取。",
"decision_basis": {
"decision_ref": "契约·P0（参数表 desc 提到 P0，未标具体项号）",
"label": "契约锁定",
"quote": "desc:d/config.yaml",
"rationale": "值由契约钉死（desc:d/config.yaml）；契约条款 P0（参数表 desc 提到 P0，未标具体项号） + d/config.yaml locked=true；改这个值不是调参，是改契约口径：须先改契约条款并重走评审，台账才会跟着变",
"recorded": true,
"sources": [
"state/params_lineage.json",
"accept/params.yaml"
],
"status": "contract"
},
"decision_quote": null,
"decision_ref": "契约·P0（参数表 desc 提到 P0，未标具体项号）",
"decision_why": "无裁定，但 locked=true 且 basis 指契约条款：值由契约钉死，改它须重走契约",
"final_effect": "未知——不要假设它没有影响。",
"lock_reason_ref": "契约条款 P0（参数表 desc 提到 P0，未标具体项号） + d/config.yaml locked=true",
"meaning": "此项暂无说明。说明表 d/param_docs.json 里没有收录它。",
"missing": true,
"pairs_with": [],
"path": "e.config.SLIPPAGE_TICKS"
},
"fmt": "int",
"help": "1 tick 滑点（买入上滑 / 卖出下滑）",
"irrev": true,
"key": "cost__SLIPPAGE_TICKS",
"label": "e.SLIPPAGE_TICKS",
"lock_reason": "R31-02/B：金额/资金/仓位/成本项——只读展示，前端不可改；需改走契约+会签",
"lock_reason_ref": "契约条款 P0（参数表 desc 提到 P0，未标具体项号） + d/config.yaml locked=true",
"src_file": "e/config.py",
"src_state": "ok",
"tier": "locked",
"tier_label": "建议",
"value": 1.0
}
],
"title": "十二、执行成本（硬锁·只读）"
},
{
"_source": "d/config.yaml",
"desc": "台面原先未覆盖的真源参数（值 / 范围 / 描述全部取自真源）",
"key": "src_data",
"params": [
{
"_src": "data.etf_daily_path",
"basis_kind": "default_undeclared",
"decision_basis": {
"decision_ref": "desc:d/config.yaml",
"label": "真源口径说明",
"quote": "desc:d/config.yaml",
"rationale": "真源取值口径说明（非 HR/DR/W 裁定）——取值口径：ETF 日线数据源（基础）。正式集到 2023-12-29（712,503 行）；as_of 超出时 trading_dates 自动切 full_archive（到 2026-11-13），当日仍缺再由；依据真源文件：d/config.yaml 的 desc；依据分类：doc（params_six_fields.json 真源）",
"recorded": true,
"sources": [
"state/params_lineage.json",
"accept/params.yaml",
"state/params_six_fields.json"
],
"status": "documented"
},
"decision_ref": "未裁定·默认值",
"decision_why": "无 HR/DR/W 裁定，也非契约钉死：这是现行默认值，从未有人声明过理由",
"desc_src": "ETF 日线数据源（基础）。正式集到 2023-12-29（712,503 行）；as_of 超出时 trading_dates 自动切 full_archive（到 2026-11-13），当日仍缺再由 fetch_day 补到 d/data/daily_ext/。补行**绝不写回** data/etf_daily*.parquet（sha256 已冻结）",
"disp": "data/etf_daily.parquet",
"drift": false,
"editable": true,
"explain": {
"basis_kind": "default_undeclared",
"chain": "①2026-11-18 已把默认读口改为 full_archive，并把正式集降级为校验基准；②改它会让 data_source 字段在 archive / etf_daily 之间切换，可用来复现旧结果。",
"decision_basis": {
"decision_ref": "desc:d/config.yaml",
"label": "真源口径说明",
"quote": "desc:d/config.yaml",
"rationale": "真源取值口径说明（非 HR/DR/W 裁定）——取值口径：ETF 日线数据源（基础）。正式集到 2023-12-29（712,503 行）；as_of 超出时 trading_dates 自动切 full_archive（到 2026-11-13），当日仍缺再由；依据真源文件：d/config.yaml 的 desc；依据分类：doc（params_six_fields.json 真源）",
"recorded": true,
"sources": [
"state/params_lineage.json",
"accept/params.yaml",
"state/params_six_fields.json"
],
"status": "documented"
},
"decision_quote": null,
"decision_ref": "未裁定·默认值",
"decision_why": "无 HR/DR/W 裁定，也非契约钉死：这是现行默认值，从未有人声明过理由",
"final_effect": "指回正式集 → 查 2023 年之后的日子会被静默切到 archive，出现「查不同年份读不同基座」的双口径问题。",
"lock_reason_ref": null,
"meaning": "ETF 日线数据源路径。当前指向正式集（到 2023-12-29）。⚠ 2026-11-18 起代码默认已切到 full_archive，此配置仅作覆盖用。",
"missing": false,
"pairs_with": [
"signal.min_history",
"f_factors.daily_days"
],
"path": "data.etf_daily_path"
},
"fmt": "",
"help": "ETF 日线数据源（基础）。正式集到 2023-12-29（712,503 行）；as_of 超出时 trading_dates 自动切 full_archive（到 2026-11-13），当日仍缺再由 fetch_day 补到 d/data/daily_ext/。补行**绝不写回** data/etf_daily*.parquet（sha256 已冻结）",
"irrev": false,
"key": "data__etf_daily_path",
"label": "data.etf_daily_path",
"src_file": "d/config.yaml",
"src_state": "ok",
"tier": "suggest",
"tier_label": "建议",
"value": "data/etf_daily.parquet"
}
],
"title": "十、数据源"
},
{
"_source": "d/config.yaml",
"desc": "台面原先未覆盖的真源参数（值 / 范围 / 描述全部取自真源）",
"key": "src_dry",
"params": [
{
"_src": "dry.f_apply_mode",
"basis_kind": "default_undeclared",
"decision_basis": {
"decision_ref": "desc:d/config.yaml",
"label": "真源口径说明",
"quote": "desc:d/config.yaml",
"rationale": "真源取值口径说明（非 HR/DR/W 裁定）——取值口径：F 折减乘在哪一层。score=旧口径，F 乘进 S_final（会连带影响 t_low 准入）； post_cap=新口径，S_final 只含 alpha，F 在单票/总敞口截断**之后**乘到；依据真源文件：d/config.yaml 的 desc；依据分类：doc（params_six_fields.json 真源）",
"recorded": true,
"sources": [
"state/params_lineage.json",
"accept/params.yaml",
"state/params_six_fields.json"
],
"status": "documented"
},
"decision_ref": "未裁定·默认值",
"decision_why": "无 HR/DR/W 裁定，也非契约钉死：这是现行默认值，从未有人声明过理由",
"desc_src": ">-",
"disp": "post_cap",
"drift": false,
"editable": true,
"explain": {
"basis_kind": "default_undeclared",
"chain": "第 5–9 步：score 走 S_final；post_cap 走第 7 步截断之后、第 8 步整手换算之前。切换需人工审批（改的是风险传导路径，不是普通工程参数）。",
"decision_basis": {
"decision_ref": "desc:d/config.yaml",
"label": "真源口径说明",
"quote": "desc:d/config.yaml",
"rationale": "真源取值口径说明（非 HR/DR/W 裁定）——取值口径：F 折减乘在哪一层。score=旧口径，F 乘进 S_final（会连带影响 t_low 准入）； post_cap=新口径，S_final 只含 alpha，F 在单票/总敞口截断**之后**乘到；依据真源文件：d/config.yaml 的 desc；依据分类：doc（params_six_fields.json 真源）",
"recorded": true,
"sources": [
"state/params_lineage.json",
"accept/params.yaml",
"state/params_six_fields.json"
],
"status": "documented"
},
"decision_quote": null,
"decision_ref": "未裁定·默认值",
"decision_why": "无 HR/DR/W 裁定，也非契约钉死：这是现行默认值，从未有人声明过理由",
"final_effect": "score 口径下 F 从 1.0 打到 0.70，发单金额一分不变（实测 7 个交易日）；post_cap 口径下 F=0.90 → 占用资金 −9.8%、F=0.70 → −30%，连续可调。默认 score = 行为零变化。",
"lock_reason_ref": null,
"meaning": "决定 F 折减系数乘在哪一层。score=乘进 S_final（旧口径，会连带改变 t_low 准入门槛）；post_cap=分数只含 alpha，系数在单票/总敞口截断之后乘到实际仓位上。",
"missing": false,
"pairs_with": [
"d",
"r",
"y",
".",
"f",
"_",
"d",
"r",
"y",
"_",
"r",
"u",
"n",
"（",
"总",
"开",
"关",
"）",
"、",
"c",
"h",
"a",
"i",
"n",
".",
"m",
"a",
"x",
"_",
"s",
"y",
"m",
"b",
"o",
"l",
"_",
"p",
"o",
"s",
"（",
"单",
"票",
"上",
"限",
"，",
"正",
"是",
"它",
"把",
" ",
"s",
"c",
"o",
"r",
"e",
" ",
"口",
"径",
"的",
"乘",
"数",
"吃",
"掉",
"）",
"、",
"c",
"h",
"a",
"i",
"n",
".",
"m",
"a",
"x",
"_",
"i",
"n",
"d",
"u",
"s",
"t",
"r",
"y",
"_",
"p",
"o",
"s",
"（",
"总",
"敞",
"口",
"门",
"）"
],
"path": "dry.f_apply_mode"
},
"fmt": "",
"help": ">-",
"irrev": false,
"key": "dry__f_apply_mode",
"label": "dry.f_apply_mode",
"src_file": "d/config.yaml",
"src_state": "ok",
"tier": "suggest",
"tier_label": "建议",
"value": "post_cap"
}
],
"title": "二、dry 期"
},
{
"_source": "d/config.yaml",
"desc": "台面原先未覆盖的真源参数（值 / 范围 / 描述全部取自真源）",
"key": "src_events",
"params": [
{
"_src": "events.decay_unit",
"basis_kind": "default_undeclared",
"decision_basis": {
"decision_ref": "desc:d/config.yaml",
"label": "真源口径说明",
"quote": "desc:d/config.yaml",
"rationale": "真源取值口径说明（非 HR/DR/W 裁定）——取值口径：衰减天数口径。natural_day = 自然日（含周末长假，国庆后首日 0.9^7≈0.478）；与 events/resolve.py 一致；依据真源文件：d/config.yaml 的 desc；依据分类：doc（params_six_fields.json 真源）",
"recorded": true,
"sources": [
"state/params_lineage.json",
"accept/params.yaml",
"state/params_six_fields.json"
],
"status": "documented"
},
"decision_ref": "未裁定·默认值",
"decision_why": "无 HR/DR/W 裁定，也非契约钉死：这是现行默认值，从未有人声明过理由",
"desc_src": "衰减天数口径。natural_day = 自然日（含周末长假，国庆后首日 0.9^7≈0.478）；与 events/resolve.py 一致",
"disp": "natural_day",
"drift": false,
"editable": true,
"explain": {
"basis_kind": "default_undeclared",
"chain": "①它和 daily_base 是乘法关系，两个一起改等于平方级影响；②口径变更后历史 E_score 全部不可比，必须重算。",
"decision_basis": {
"decision_ref": "desc:d/config.yaml",
"label": "真源口径说明",
"quote": "desc:d/config.yaml",
"rationale": "真源取值口径说明（非 HR/DR/W 裁定）——取值口径：衰减天数口径。natural_day = 自然日（含周末长假，国庆后首日 0.9^7≈0.478）；与 events/resolve.py 一致；依据真源文件：d/config.yaml 的 desc；依据分类：doc（params_six_fields.json 真源）",
"recorded": true,
"sources": [
"state/params_lineage.json",
"accept/params.yaml",
"state/params_six_fields.json"
],
"status": "documented"
},
"decision_quote": null,
"decision_ref": "未裁定·默认值",
"decision_why": "无 HR/DR/W 裁定，也非契约钉死：这是现行默认值，从未有人声明过理由",
"final_effect": "自然日口径下，国庆长假后首日衰减 0.9^7≈0.478，影响直接腰斩；换成交易日口径则只衰减 0.9^5≈0.59（按 5 个工作日）。长假前后差别明显。",
"lock_reason_ref": null,
"meaning": "事件衰减的天数口径。natural_day = 自然日（含周末长假），trading_day = 交易日。",
"missing": false,
"pairs_with": [
"events.daily_base",
"events.recur_base",
"events.cap_ratio"
],
"path": "events.decay_unit"
},
"fmt": "",
"help": "衰减天数口径。natural_day = 自然日（含周末长假，国庆后首日 0.9^7≈0.478）；与 events/resolve.py 一致",
"irrev": false,
"key": "events__decay_unit",
"label": "events.decay_unit",
"src_file": "d/config.yaml",
"src_state": "ok",
"tier": "suggest",
"tier_label": "建议",
"value": "natural_day"
},
{
"_src": "events.w_min",
"basis_kind": "decision",
"decision_basis": {
"decision_ref": "HR-15",
"label": "裁定",
"quote": "events.w_min 在事件权重计算后加下限钳制",
"rationale": "HR-15 裁定 w_min 的语义是「计算后钳制 max(w,w_min)」，值随该语义落地；裁定原文：「events.w_min 在事件权重计算后加下限钳制」",
"recorded": true,
"sources": [
"state/params_lineage.json",
"accept/params.yaml"
],
"status": "ruling"
},
"decision_quote": "events.w_min 在事件权重计算后加下限钳制",
"decision_ref": "HR-15",
"decision_why": "HR-15 裁定 w_min 的语义是「计算后钳制 max(w,w_min)」，值随该语义落地",
"desc_src": "层内单个事件的 wᵢ 下限（06 §11.2）。0.0 = **未设置（unset）**：事件层不额外裁剪 w_base；06 给出权威值后填入。注意它是层内下限，不参与跨层比较",
"disp": "0.00",
"drift": false,
"editable": true,
"explain": {
"basis_kind": "decision",
"chain": "①它是下限，不是权重本身，改它只会抬高弱事件；②事件层权威值尚未给出，属于待定项。",
"decision_basis": {
"decision_ref": "HR-15",
"label": "裁定",
"quote": "events.w_min 在事件权重计算后加下限钳制",
"rationale": "HR-15 裁定 w_min 的语义是「计算后钳制 max(w,w_min)」，值随该语义落地；裁定原文：「events.w_min 在事件权重计算后加下限钳制」",
"recorded": true,
"sources": [
"state/params_lineage.json",
"accept/params.yaml"
],
"status": "ruling"
},
"decision_quote": "events.w_min 在事件权重计算后加下限钳制",
"decision_ref": "HR-15",
"decision_why": "HR-15 裁定 w_min 的语义是「计算后钳制 max(w,w_min)」，值随该语义落地",
"final_effect": "设成 0.1 → 微弱事件（如低分新闻）被抬到至少 0.1 的权重，等于「小事件也算数」；保持 0.0 → 小事件权重接近 0，等同忽略。",
"lock_reason_ref": null,
"meaning": "层内单个事件的权重下限。当前 0.0 表示未设置（unset）——事件层里没有额外裁剪 w_base。",
"missing": false,
"pairs_with": [
"levels.W_L0",
"events.cap_ratio"
],
"path": "events.w_min"
},
"fmt": "num2",
"help": "层内单个事件的 wᵢ 下限（06 §11.2）。0.0 = **未设置（unset）**：事件层不额外裁剪 w_base；06 给出权威值后填入。注意它是层内下限，不参与跨层比较",
"irrev": false,
"key": "events__w_min",
"label": "events.w_min",
"max": 1.0,
"min": 0.0,
"src_file": "d/config.yaml",
"src_state": "ok",
"step": 0.01,
"tier": "suggest",
"tier_label": "建议",
"value": 0.0
}
],
"title": "四、事件衰减"
},
{
"_source": "d/f/registry.yaml",
"desc": "台面原先未覆盖的真源参数（值 / 范围 / 描述全部取自真源）",
"key": "src_f",
"params": [
{
"_src": "f.F_liquid.L1_pct",
"basis_kind": "default_undeclared",
"decision_basis": {
"decision_ref": "desc:d/f/registry.yaml",
"label": "真源口径说明",
"quote": "desc:d/f/registry.yaml",
"rationale": "真源取值口径说明（非 HR/DR/W 裁定）——取值口径：自身分位低于此值 → 0.70；依据真源文件：d/f/registry.yaml 的 desc；依据分类：doc（params_six_fields.json 真源）",
"recorded": true,
"sources": [
"state/params_lineage.json",
"accept/params.yaml",
"state/params_six_fields.json"
],
"status": "documented"
},
"decision_ref": "未裁定·默认值",
"decision_why": "无 HR/DR/W 裁定，也非契约钉死：这是现行默认值，从未有人声明过理由",
"desc_src": "自身分位低于此值 → 0.70",
"disp": "0.10",
"drift": false,
"editable": true,
"explain": {
"basis_kind": "default_undeclared",
"chain": "①L1/L2/L3 是三个并列判据，命中任一即按对应档折减；②真源在 d/f/registry.yaml。",
"decision_basis": {
"decision_ref": "desc:d/f/registry.yaml",
"label": "真源口径说明",
"quote": "desc:d/f/registry.yaml",
"rationale": "真源取值口径说明（非 HR/DR/W 裁定）——取值口径：自身分位低于此值 → 0.70；依据真源文件：d/f/registry.yaml 的 desc；依据分类：doc（params_six_fields.json 真源）",
"recorded": true,
"sources": [
"state/params_lineage.json",
"accept/params.yaml",
"state/params_six_fields.json"
],
"status": "documented"
},
"decision_quote": null,
"decision_ref": "未裁定·默认值",
"decision_why": "无 HR/DR/W 裁定，也非契约钉死：这是现行默认值，从未有人声明过理由",
"final_effect": "调高到 0.3 → 更多标的被判流动性差，折减面扩大。",
"lock_reason_ref": null,
"meaning": "流动性分档 L1：自身成交额分位低于此值 → 该因子取 0.70（折减 30%）。",
"missing": false,
"pairs_with": [
"f.F_liquid.L2_ratio",
"f.F_liquid.L3_vs_median"
],
"path": "f.F_liquid.L1_pct"
},
"fmt": "num2",
"help": "自身分位低于此值 → 0.70",
"irrev": false,
"key": "f__L1_pct",
"label": "f.L1_pct",
"max": 0.2,
"min": 0.05,
"src_file": "d/f/registry.yaml",
"src_state": "ok",
"step": 0.0015,
"tier": "suggest",
"tier_label": "建议",
"value": 0.1
},
{
"_src": "f.F_liquid.L2_ratio",
"basis_kind": "default_undeclared",
"decision_basis": {
"decision_ref": "desc:d/f/registry.yaml",
"label": "真源口径说明",
"quote": "desc:d/f/registry.yaml",
"rationale": "真源取值口径说明（非 HR/DR/W 裁定）——取值口径：当日/20 日均 < 此值 → 0.50；依据真源文件：d/f/registry.yaml 的 desc；依据分类：doc（params_six_fields.json 真源）",
"recorded": true,
"sources": [
"state/params_lineage.json",
"accept/params.yaml",
"state/params_six_fields.json"
],
"status": "documented"
},
"decision_ref": "未裁定·默认值",
"decision_why": "无 HR/DR/W 裁定，也非契约钉死：这是现行默认值，从未有人声明过理由",
"desc_src": "当日/20 日均 < 此值 → 0.50",
"disp": "0.50",
"drift": false,
"editable": true,
"explain": {
"basis_kind": "default_undeclared",
"chain": "①与 L1 是不同维度（历史分位 vs 近期均值比）；②真源在 d/f/registry.yaml。",
"decision_basis": {
"decision_ref": "desc:d/f/registry.yaml",
"label": "真源口径说明",
"quote": "desc:d/f/registry.yaml",
"rationale": "真源取值口径说明（非 HR/DR/W 裁定）——取值口径：当日/20 日均 < 此值 → 0.50；依据真源文件：d/f/registry.yaml 的 desc；依据分类：doc（params_six_fields.json 真源）",
"recorded": true,
"sources": [
"state/params_lineage.json",
"accept/params.yaml",
"state/params_six_fields.json"
],
"status": "documented"
},
"decision_quote": null,
"decision_ref": "未裁定·默认值",
"decision_why": "无 HR/DR/W 裁定，也非契约钉死：这是现行默认值，从未有人声明过理由",
"final_effect": "调高到 0.8 → 大部分标的都算缩量，折减面扩大。",
"lock_reason_ref": null,
"meaning": "流动性分档 L2：当日成交额 ÷ 20 日均 < 此值 → 因子取 0.50。",
"missing": false,
"pairs_with": [
"f.F_liquid.L1_pct",
"f.F_liquid.L3_vs_median"
],
"path": "f.F_liquid.L2_ratio"
},
"fmt": "num2",
"help": "当日/20 日均 < 此值 → 0.50",
"irrev": false,
"key": "f__L2_ratio",
"label": "f.L2_ratio",
"max": 0.7,
"min": 0.3,
"src_file": "d/f/registry.yaml",
"src_state": "ok",
"step": 0.004,
"tier": "suggest",
"tier_label": "建议",
"value": 0.5
},
{
"_src": "f.F_liquid.L3_vs_median",
"basis_kind": "default_undeclared",
"decision_basis": {
"decision_ref": "desc:d/f/registry.yaml",
"label": "真源口径说明",
"quote": "desc:d/f/registry.yaml",
"rationale": "真源取值口径说明（非 HR/DR/W 裁定）——取值口径：当日/池内中位 < 此值 → 0.60；依据真源文件：d/f/registry.yaml 的 desc；依据分类：doc（params_six_fields.json 真源）",
"recorded": true,
"sources": [
"state/params_lineage.json",
"accept/params.yaml",
"state/params_six_fields.json"
],
"status": "documented"
},
"decision_ref": "未裁定·默认值",
"decision_why": "无 HR/DR/W 裁定，也非契约钉死：这是现行默认值，从未有人声明过理由",
"desc_src": "当日/池内中位 < 此值 → 0.60",
"disp": "0.30",
"drift": false,
"editable": true,
"explain": {
"basis_kind": "default_undeclared",
"chain": "①它是横截面相对判据，池子构成变化会直接影响命中率；②真源在 d/f/registry.yaml。",
"decision_basis": {
"decision_ref": "desc:d/f/registry.yaml",
"label": "真源口径说明",
"quote": "desc:d/f/registry.yaml",
"rationale": "真源取值口径说明（非 HR/DR/W 裁定）——取值口径：当日/池内中位 < 此值 → 0.60；依据真源文件：d/f/registry.yaml 的 desc；依据分类：doc（params_six_fields.json 真源）",
"recorded": true,
"sources": [
"state/params_lineage.json",
"accept/params.yaml",
"state/params_six_fields.json"
],
"status": "documented"
},
"decision_quote": null,
"decision_ref": "未裁定·默认值",
"decision_why": "无 HR/DR/W 裁定，也非契约钉死：这是现行默认值，从未有人声明过理由",
"final_effect": "调高到 0.8 → 只要低于池内中位 20% 就折减，影响面大。",
"lock_reason_ref": null,
"meaning": "流动性分档 L3：当日成交额 ÷ 池内中位数 < 此值 → 因子取 0.60。",
"missing": false,
"pairs_with": [
"f.F_liquid.L1_pct",
"f.F_liquid.L2_ratio"
],
"path": "f.F_liquid.L3_vs_median"
},
"fmt": "num2",
"help": "当日/池内中位 < 此值 → 0.60",
"irrev": false,
"key": "f__L3_vs_median",
"label": "f.L3_vs_median",
"max": 0.5,
"min": 0.1,
"src_file": "d/f/registry.yaml",
"src_state": "ok",
"step": 0.004,
"tier": "suggest",
"tier_label": "建议",
"value": 0.3
},
{
"_src": "f.F_volume.vol_diverge",
"basis_kind": "default_undeclared",
"decision_basis": {
"decision_ref": "desc:d/f/registry.yaml",
"label": "真源口径说明",
"quote": "desc:d/f/registry.yaml",
"rationale": "真源取值口径说明（非 HR/DR/W 裁定）——取值口径：成交额 +20% 且 指数 20 日 < 0 → M3 背离；依据真源文件：d/f/registry.yaml 的 desc；依据分类：doc（params_six_fields.json 真源）",
"recorded": true,
"sources": [
"state/params_lineage.json",
"accept/params.yaml",
"state/params_six_fields.json"
],
"status": "documented"
},
"decision_ref": "未裁定·默认值",
"decision_why": "无 HR/DR/W 裁定，也非契约钉死：这是现行默认值，从未有人声明过理由",
"desc_src": "成交额 +20% 且 指数 20 日 < 0 → M3 背离",
"disp": "0.20",
"drift": false,
"editable": true,
"explain": {
"basis_kind": "default_undeclared",
"chain": "①依赖指数 20 日收益，与 index_for_regime 所选指数有关；②真源在 d/f/registry.yaml。",
"decision_basis": {
"decision_ref": "desc:d/f/registry.yaml",
"label": "真源口径说明",
"quote": "desc:d/f/registry.yaml",
"rationale": "真源取值口径说明（非 HR/DR/W 裁定）——取值口径：成交额 +20% 且 指数 20 日 < 0 → M3 背离；依据真源文件：d/f/registry.yaml 的 desc；依据分类：doc（params_six_fields.json 真源）",
"recorded": true,
"sources": [
"state/params_lineage.json",
"accept/params.yaml",
"state/params_six_fields.json"
],
"status": "documented"
},
"decision_quote": null,
"decision_ref": "未裁定·默认值",
"decision_why": "无 HR/DR/W 裁定，也非契约钉死：这是现行默认值，从未有人声明过理由",
"final_effect": "调低到 0.1 → 更容易判背离，可能把正常放量当成风险。",
"lock_reason_ref": null,
"meaning": "成交额增加 ≥20% 且指数 20 日收益 < 0 → 触发 M3「量增价跌背离」。",
"missing": false,
"pairs_with": [
"f.F_volume.vol_pct",
"f.F_volume.vol_drop"
],
"path": "f.F_volume.vol_diverge"
},
"fmt": "num2",
"help": "成交额 +20% 且 指数 20 日 < 0 → M3 背离",
"irrev": false,
"key": "f__vol_diverge",
"label": "f.vol_diverge",
"max": 0.5,
"min": 0.1,
"src_file": "d/f/registry.yaml",
"src_state": "ok",
"step": 0.004,
"tier": "suggest",
"tier_label": "建议",
"value": 0.2
},
{
"_src": "f.F_volume.vol_panic_drop",
"basis_kind": "default_undeclared",
"decision_basis": {
"decision_ref": "desc:d/f/registry.yaml",
"label": "真源口径说明",
"quote": "desc:d/f/registry.yaml",
"rationale": "真源取值口径说明（非 HR/DR/W 裁定）——取值口径：M4 的指数 5 日跌幅阈值；依据真源文件：d/f/registry.yaml 的 desc；依据分类：doc（params_six_fields.json 真源）",
"recorded": true,
"sources": [
"state/params_lineage.json",
"accept/params.yaml",
"state/params_six_fields.json"
],
"status": "documented"
},
"decision_ref": "未裁定·默认值",
"decision_why": "无 HR/DR/W 裁定，也非契约钉死：这是现行默认值，从未有人声明过理由",
"desc_src": "M4 的指数 5 日跌幅阈值",
"disp": "-0.03",
"drift": false,
"editable": true,
"explain": {
"basis_kind": "default_undeclared",
"chain": "①与 vol_panic_pct 是 AND 关系；②真源在 d/f/registry.yaml。",
"decision_basis": {
"decision_ref": "desc:d/f/registry.yaml",
"label": "真源口径说明",
"quote": "desc:d/f/registry.yaml",
"rationale": "真源取值口径说明（非 HR/DR/W 裁定）——取值口径：M4 的指数 5 日跌幅阈值；依据真源文件：d/f/registry.yaml 的 desc；依据分类：doc（params_six_fields.json 真源）",
"recorded": true,
"sources": [
"state/params_lineage.json",
"accept/params.yaml",
"state/params_six_fields.json"
],
"status": "documented"
},
"decision_quote": null,
"decision_ref": "未裁定·默认值",
"decision_why": "无 HR/DR/W 裁定，也非契约钉死：这是现行默认值，从未有人声明过理由",
"final_effect": "调高到 −0.05 → 需要跌 5% 才触发，更严格。",
"lock_reason_ref": null,
"meaning": "M4 的指数 5 日跌幅阈值（−3%）。",
"missing": false,
"pairs_with": [
"f.F_volume.vol_panic_pct"
],
"path": "f.F_volume.vol_panic_drop"
},
"fmt": "num2",
"help": "M4 的指数 5 日跌幅阈值",
"irrev": false,
"key": "f__vol_panic_drop",
"label": "f.vol_panic_drop",
"max": -0.01,
"min": -0.08,
"src_file": "d/f/registry.yaml",
"src_state": "ok",
"step": 0.0007,
"tier": "suggest",
"tier_label": "建议",
"value": -0.03
},
{
"_src": "f.F_volume.vol_panic_pct",
"basis_kind": "default_undeclared",
"decision_basis": {
"decision_ref": "desc:d/f/registry.yaml",
"label": "真源口径说明",
"quote": "desc:d/f/registry.yaml",
"rationale": "真源取值口径说明（非 HR/DR/W 裁定）——取值口径：分位高于此值 且 指数 5 日 <−3% → M4 极端；依据真源文件：d/f/registry.yaml 的 desc；依据分类：doc（params_six_fields.json 真源）",
"recorded": true,
"sources": [
"state/params_lineage.json",
"accept/params.yaml",
"state/params_six_fields.json"
],
"status": "documented"
},
"decision_ref": "未裁定·默认值",
"decision_why": "无 HR/DR/W 裁定，也非契约钉死：这是现行默认值，从未有人声明过理由",
"desc_src": "分位高于此值 且 指数 5 日 <−3% → M4 极端",
"disp": "0.97",
"drift": false,
"editable": true,
"explain": {
"basis_kind": "default_undeclared",
"chain": "①必须与 vol_panic_drop 同时满足才触发，单改一个通常无效；②真源在 d/f/registry.yaml。",
"decision_basis": {
"decision_ref": "desc:d/f/registry.yaml",
"label": "真源口径说明",
"quote": "desc:d/f/registry.yaml",
"rationale": "真源取值口径说明（非 HR/DR/W 裁定）——取值口径：分位高于此值 且 指数 5 日 <−3% → M4 极端；依据真源文件：d/f/registry.yaml 的 desc；依据分类：doc（params_six_fields.json 真源）",
"recorded": true,
"sources": [
"state/params_lineage.json",
"accept/params.yaml",
"state/params_six_fields.json"
],
"status": "documented"
},
"decision_quote": null,
"decision_ref": "未裁定·默认值",
"decision_why": "无 HR/DR/W 裁定，也非契约钉死：这是现行默认值，从未有人声明过理由",
"final_effect": "调低到 0.9 → 更容易判极端，误报上升。",
"lock_reason_ref": null,
"meaning": "成交额分位高于此值且指数 5 日跌幅超阈值 → 触发 M4「极端恐慌放量」。",
"missing": false,
"pairs_with": [
"f.F_volume.vol_panic_drop"
],
"path": "f.F_volume.vol_panic_pct"
},
"fmt": "num2",
"help": "分位高于此值 且 指数 5 日 <−3% → M4 极端",
"irrev": false,
"key": "f__vol_panic_pct",
"label": "f.vol_panic_pct",
"max": 0.99,
"min": 0.9,
"src_file": "d/f/registry.yaml",
"src_state": "ok",
"step": 0.0009,
"tier": "suggest",
"tier_label": "建议",
"value": 0.97
}
],
"title": "F 因子注册表（d/f/registry.yaml）"
},
{
"_source": "d/config.yaml",
"desc": "台面原先未覆盖的真源参数（值 / 范围 / 描述全部取自真源）",
"key": "src_f_factors",
"params": [
{
"_src": "f_factors.daily_days",
"basis_kind": "default_undeclared",
"decision_basis": {
"decision_ref": "desc:d/config.yaml",
"label": "真源口径说明",
"quote": "desc:d/config.yaml",
"rationale": "真源取值口径说明（非 HR/DR/W 裁定）——取值口径：f_daily 输出多少交易日。**临时值 300**（够 250 日分位 + 50 缓冲）；全历史（约 1900 日）另行作为独立后台任务，不应改这里来跑全量；依据真源文件：d/config.yaml 的 desc；依据分类：doc（params_six_fields.json 真源）",
"recorded": true,
"sources": [
"state/params_lineage.json",
"accept/params.yaml",
"state/params_six_fields.json"
],
"status": "documented"
},
"decision_ref": "未裁定·默认值",
"decision_why": "无 HR/DR/W 裁定，也非契约钉死：这是现行默认值，从未有人声明过理由",
"desc_src": "f_daily 输出多少交易日。**临时值 300**（够 250 日分位 + 50 缓冲）；全历史（约 1900 日）另行作为独立后台任务，不应改这里来跑全量",
"disp": "300",
"drift": false,
"editable": true,
"explain": {
"basis_kind": "default_undeclared",
"chain": "①必须 ≥ 分位窗口（250）+ 缓冲；②它是重算范围，不改变任何阈值。",
"decision_basis": {
"decision_ref": "desc:d/config.yaml",
"label": "真源口径说明",
"quote": "desc:d/config.yaml",
"rationale": "真源取值口径说明（非 HR/DR/W 裁定）——取值口径：f_daily 输出多少交易日。**临时值 300**（够 250 日分位 + 50 缓冲）；全历史（约 1900 日）另行作为独立后台任务，不应改这里来跑全量；依据真源文件：d/config.yaml 的 desc；依据分类：doc（params_six_fields.json 真源）",
"recorded": true,
"sources": [
"state/params_lineage.json",
"accept/params.yaml",
"state/params_six_fields.json"
],
"status": "documented"
},
"decision_quote": null,
"decision_ref": "未裁定·默认值",
"decision_why": "无 HR/DR/W 裁定，也非契约钉死：这是现行默认值，从未有人声明过理由",
"final_effect": "调小到 60 → 250 日分位算不出来，F_volume 会缺值；调大到全历史 → 计算时间显著上升。",
"lock_reason_ref": null,
"meaning": "f_daily 输出多少交易日。当前 300 是临时值（够 250 日分位 + 50 缓冲）。",
"missing": false,
"pairs_with": [
"f_factors.f_daily_path"
],
"path": "f_factors.daily_days"
},
"fmt": "int",
"help": "f_daily 输出多少交易日。**临时值 300**（够 250 日分位 + 50 缓冲）；全历史（约 1900 日）另行作为独立后台任务，不应改这里来跑全量",
"irrev": false,
"key": "f_factors__daily_days",
"label": "f_factors.daily_days",
"max": 3000,
"min": 60,
"src_file": "d/config.yaml",
"src_state": "ok",
"step": 29.4,
"tier": "suggest",
"tier_label": "建议",
"value": 300
},
{
"_src": "f_factors.f_daily_path",
"basis_kind": "default_undeclared",
"decision_basis": {
"decision_ref": "desc:d/config.yaml",
"label": "真源口径说明",
"quote": "desc:d/config.yaml",
"rationale": "真源取值口径说明（非 HR/DR/W 裁定）——取值口径：F 因子每日结果路径（compute.py 产出），scores 从这里取当日 f_total / f_raw；依据真源文件：d/config.yaml 的 desc；依据分类：doc（params_six_fields.json 真源）",
"recorded": true,
"sources": [
"state/params_lineage.json",
"accept/params.yaml",
"state/params_six_fields.json"
],
"status": "documented"
},
"decision_ref": "未裁定·默认值",
"decision_why": "无 HR/DR/W 裁定，也非契约钉死：这是现行默认值，从未有人声明过理由",
"desc_src": "F 因子每日结果路径（compute.py 产出），scores 从这里取当日 f_total / f_raw",
"disp": "d/out/f_daily.parquet",
"drift": false,
"editable": true,
"explain": {
"basis_kind": "default_undeclared",
"chain": "①路径不存在时不会报错，而是静默退到「无 F 数据」状态，容易误判成「因子没影响」；②改它要保证 compute 侧写的是同一路径。",
"decision_basis": {
"decision_ref": "desc:d/config.yaml",
"label": "真源口径说明",
"quote": "desc:d/config.yaml",
"rationale": "真源取值口径说明（非 HR/DR/W 裁定）——取值口径：F 因子每日结果路径（compute.py 产出），scores 从这里取当日 f_total / f_raw；依据真源文件：d/config.yaml 的 desc；依据分类：doc（params_six_fields.json 真源）",
"recorded": true,
"sources": [
"state/params_lineage.json",
"accept/params.yaml",
"state/params_six_fields.json"
],
"status": "documented"
},
"decision_quote": null,
"decision_ref": "未裁定·默认值",
"decision_why": "无 HR/DR/W 裁定，也非契约钉死：这是现行默认值，从未有人声明过理由",
"final_effect": "指向错误或空文件 → f_source 变成 dry_forced_no_f_daily，f_total 恒为 1.0。",
"lock_reason_ref": null,
"meaning": "F 因子每日结果的读取路径。scores 从这里取当日 f_total / f_raw。",
"missing": false,
"pairs_with": [
"f_factors.daily_days"
],
"path": "f_factors.f_daily_path"
},
"fmt": "",
"help": "F 因子每日结果路径（compute.py 产出），scores 从这里取当日 f_total / f_raw",
"irrev": false,
"key": "f_factors__f_daily_path",
"label": "f_factors.f_daily_path",
"src_file": "d/config.yaml",
"src_state": "ok",
"tier": "suggest",
"tier_label": "建议",
"value": "d/out/f_daily.parquet"
},
{
"_src": "f_factors.total_rule",
"basis_kind": "default_undeclared",
"decision_basis": {
"decision_ref": "39-参数主表 #F_total（05-提示词/P-D-风控网关.md；现行值 min(所有启用的 F_i)，dry 期强制 1.0）；P-D-风控网关 §八；契约 §八",
"label": "真源口径说明",
"quote": "39-参数主表 #F_total（05-提示词/P-D-风控网关.md；现行值 min(所有启用的 F_i)，dry 期强制 1.0）；P-D-风控网关 §八；契约 §八",
"rationale": "真源取值口径说明（非 HR/DR/W 裁定）——取值口径：F_total 合成规则。**硬锁 min**，禁止连乘、禁止按顺序截断、禁止设下限（P-D §八 第 2 条）；依据契约条款：39-参数主表 #F_total（05-提示词/P-D-风控网关.md；现行值 min(所有启用的 F_i)，dry 期强制 1.0）；P-D-风控网关 §八；契约 §八；依据分类：master（params_six_fields.json 真源）",
"recorded": true,
"sources": [
"state/params_lineage.json",
"accept/params.yaml",
"state/params_six_fields.json"
],
"status": "documented"
},
"decision_ref": "未裁定·默认值",
"decision_why": "无 HR/DR/W 裁定，也非契约钉死：这是现行默认值，从未有人声明过理由",
"desc_src": "F_total 合成规则。**硬锁 min**，禁止连乘、禁止按顺序截断、禁止设下限（P-D §八 第 2 条）",
"disp": "min",
"drift": false,
"editable": true,
"explain": {
"basis_kind": "default_undeclared",
"chain": "①这是产品硬约束（P-D §八 第 2 条），不该改；②改它会改变 f_daily 的 f_total 列，历史不可比。",
"decision_basis": {
"decision_ref": "39-参数主表 #F_total（05-提示词/P-D-风控网关.md；现行值 min(所有启用的 F_i)，dry 期强制 1.0）；P-D-风控网关 §八；契约 §八",
"label": "真源口径说明",
"quote": "39-参数主表 #F_total（05-提示词/P-D-风控网关.md；现行值 min(所有启用的 F_i)，dry 期强制 1.0）；P-D-风控网关 §八；契约 §八",
"rationale": "真源取值口径说明（非 HR/DR/W 裁定）——取值口径：F_total 合成规则。**硬锁 min**，禁止连乘、禁止按顺序截断、禁止设下限（P-D §八 第 2 条）；依据契约条款：39-参数主表 #F_total（05-提示词/P-D-风控网关.md；现行值 min(所有启用的 F_i)，dry 期强制 1.0）；P-D-风控网关 §八；契约 §八；依据分类：master（params_six_fields.json 真源）",
"recorded": true,
"sources": [
"state/params_lineage.json",
"accept/params.yaml",
"state/params_six_fields.json"
],
"status": "documented"
},
"decision_quote": null,
"decision_ref": "未裁定·默认值",
"decision_why": "无 HR/DR/W 裁定，也非契约钉死：这是现行默认值，从未有人声明过理由",
"final_effect": "改成连乘 → 多因子同时轻微恶化会叠加成极端折减，风险被过度放大。",
"lock_reason_ref": null,
"meaning": "F_total 的合成规则。硬锁为 min——所有启用的 F_i 取最小值。禁止连乘、禁止按顺序截断、禁止设下限。",
"missing": false,
"pairs_with": [
"dry.f_dry_run",
"f.__enabled__"
],
"path": "f_factors.total_rule"
},
"fmt": "",
"help": "F_total 合成规则。**硬锁 min**，禁止连乘、禁止按顺序截断、禁止设下限（P-D §八 第 2 条）",
"irrev": false,
"key": "f_factors__total_rule",
"label": "f_factors.total_rule",
"src_file": "d/config.yaml",
"src_state": "ok",
"tier": "suggest",
"tier_label": "建议",
"value": "min"
}
],
"title": "八、F 因子落盘"
},
{
"_source": "d/config.yaml",
"desc": "台面原先未覆盖的真源参数（值 / 范围 / 描述全部取自真源）",
"key": "src_health",
"params": [
{
"_src": "health.h_regime",
"basis_kind": "default_undeclared",
"decision_basis": {
"decision_ref": "desc:d/config.yaml",
"label": "真源口径说明",
"quote": "desc:d/config.yaml",
"rationale": "真源取值口径说明（非 HR/DR/W 裁定）——取值口径：择时健康度 H_regime（第 6b 步乘入）。W6 未接，1.0 = 中性占位；依据真源文件：d/config.yaml 的 desc；依据分类：doc（params_six_fields.json 真源）",
"recorded": true,
"sources": [
"state/params_lineage.json",
"accept/params.yaml",
"state/params_six_fields.json"
],
"status": "documented"
},
"decision_ref": "未裁定·默认值",
"decision_why": "无 HR/DR/W 裁定，也非契约钉死：这是现行默认值，从未有人声明过理由",
"desc_src": "择时健康度 H_regime（第 6b 步乘入）。W6 未接，1.0 = 中性占位",
"disp": "1.00",
"drift": false,
"editable": true,
"explain": {
"basis_kind": "default_undeclared",
"chain": "①与 h_strategy 同为全局乘数，两个都调低是叠乘（0.8×0.5=0.4）；②⚠ W6 未接，当前是手工常数。",
"decision_basis": {
"decision_ref": "desc:d/config.yaml",
"label": "真源口径说明",
"quote": "desc:d/config.yaml",
"rationale": "真源取值口径说明（非 HR/DR/W 裁定）——取值口径：择时健康度 H_regime（第 6b 步乘入）。W6 未接，1.0 = 中性占位；依据真源文件：d/config.yaml 的 desc；依据分类：doc（params_six_fields.json 真源）",
"recorded": true,
"sources": [
"state/params_lineage.json",
"accept/params.yaml",
"state/params_six_fields.json"
],
"status": "documented"
},
"decision_quote": null,
"decision_ref": "未裁定·默认值",
"decision_why": "无 HR/DR/W 裁定，也非契约钉死：这是现行默认值，从未有人声明过理由",
"final_effect": "调到 0.5 → 相当于认定市场环境恶劣，所有仓位减半。",
"lock_reason_ref": null,
"meaning": "择时健康度 H_regime，第 6b 步乘入。当前 1.0 = 中性占位。",
"missing": false,
"pairs_with": [
"health.h_strategy"
],
"path": "health.h_regime"
},
"fmt": "num2",
"help": "择时健康度 H_regime（第 6b 步乘入）。W6 未接，1.0 = 中性占位",
"irrev": false,
"key": "health__h_regime",
"label": "health.h_regime",
"max": 1.0,
"min": 0.0,
"src_file": "d/config.yaml",
"src_state": "ok",
"step": 0.01,
"tier": "suggest",
"tier_label": "建议",
"value": 1.0
},
{
"_src": "health.h_strategy",
"basis_kind": "default_undeclared",
"decision_basis": {
"decision_ref": "desc:d/config.yaml",
"label": "真源口径说明",
"quote": "desc:d/config.yaml",
"rationale": "真源取值口径说明（非 HR/DR/W 裁定）——取值口径：策略健康度 H_strategy（第 6b 步乘入，**不进 S_final**）。W6 策略健康度未接，1.0 = 中性不折减；接上后按 W6 证据下调，禁止拍脑袋；依据真源文件：d/config.yaml 的 desc；依据分类：doc（params_six_fields.json 真源）",
"recorded": true,
"sources": [
"state/params_lineage.json",
"accept/params.yaml",
"state/params_six_fields.json"
],
"status": "documented"
},
"decision_ref": "未裁定·默认值",
"decision_why": "无 HR/DR/W 裁定，也非契约钉死：这是现行默认值，从未有人声明过理由",
"desc_src": "策略健康度 H_strategy（第 6b 步乘入，**不进 S_final**）。W6 策略健康度未接，1.0 = 中性不折减；接上后按 W6 证据下调，禁止拍脑袋",
"disp": "1.00",
"drift": false,
"editable": true,
"explain": {
"basis_kind": "default_undeclared",
"chain": "①它是全局系数，不是逐标的判断，改它等于对所有标的无差别折减；②⚠ W6 策略健康度模块未接，当前只能手工填常数；③因为不进 S_final，对候选池大小无影响，只影响后续权重。",
"decision_basis": {
"decision_ref": "desc:d/config.yaml",
"label": "真源口径说明",
"quote": "desc:d/config.yaml",
"rationale": "真源取值口径说明（非 HR/DR/W 裁定）——取值口径：策略健康度 H_strategy（第 6b 步乘入，**不进 S_final**）。W6 策略健康度未接，1.0 = 中性不折减；接上后按 W6 证据下调，禁止拍脑袋；依据真源文件：d/config.yaml 的 desc；依据分类：doc（params_six_fields.json 真源）",
"recorded": true,
"sources": [
"state/params_lineage.json",
"accept/params.yaml",
"state/params_six_fields.json"
],
"status": "documented"
},
"decision_quote": null,
"decision_ref": "未裁定·默认值",
"decision_why": "无 HR/DR/W 裁定，也非契约钉死：这是现行默认值，从未有人声明过理由",
"final_effect": "调到 0.8 → 所有标的分数统一打八折，可能大面积击穿 t_low。",
"lock_reason_ref": null,
"meaning": "策略健康度 H_strategy，第 6b 步乘入，但不进 S_final。当前 1.0 = 中性不折减。",
"missing": false,
"pairs_with": [
"health.h_regime",
"chain.t_low"
],
"path": "health.h_strategy"
},
"fmt": "num2",
"help": "策略健康度 H_strategy（第 6b 步乘入，**不进 S_final**）。W6 策略健康度未接，1.0 = 中性不折减；接上后按 W6 证据下调，禁止拍脑袋",
"irrev": false,
"key": "health__h_strategy",
"label": "health.h_strategy",
"max": 1.0,
"min": 0.0,
"src_file": "d/config.yaml",
"src_state": "ok",
"step": 0.01,
"tier": "suggest",
"tier_label": "建议",
"value": 1.0
}
],
"title": "七、健康度"
},
{
"_source": "d/config.yaml",
"desc": "台面原先未覆盖的真源参数（值 / 范围 / 描述全部取自真源）",
"key": "src_io",
"params": [
{
"_src": "io.alerts_prefix",
"basis_kind": "default_undeclared",
"decision_basis": {
"decision_ref": "desc:d/config.yaml",
"label": "真源口径说明",
"quote": "desc:d/config.yaml",
"rationale": "真源取值口径说明（非 HR/DR/W 裁定）——取值口径：告警文件前缀 → alerts_YYYYMMDD.json；依据真源文件：d/config.yaml 的 desc；依据分类：doc（params_six_fields.json 真源）",
"recorded": true,
"sources": [
"state/params_lineage.json",
"accept/params.yaml",
"state/params_six_fields.json"
],
"status": "documented"
},
"decision_ref": "未裁定·默认值",
"decision_why": "无 HR/DR/W 裁定，也非契约钉死：这是现行默认值，从未有人声明过理由",
"desc_src": "告警文件前缀 → alerts_YYYYMMDD.json",
"disp": "alerts_",
"drift": false,
"editable": true,
"explain": {
"basis_kind": "default_undeclared",
"chain": "①accept/check.py 的 D2 与 D3 按 alerts_*.json 扫描，改它会让那两条验收失效。",
"decision_basis": {
"decision_ref": "desc:d/config.yaml",
"label": "真源口径说明",
"quote": "desc:d/config.yaml",
"rationale": "真源取值口径说明（非 HR/DR/W 裁定）——取值口径：告警文件前缀 → alerts_YYYYMMDD.json；依据真源文件：d/config.yaml 的 desc；依据分类：doc（params_six_fields.json 真源）",
"recorded": true,
"sources": [
"state/params_lineage.json",
"accept/params.yaml",
"state/params_six_fields.json"
],
"status": "documented"
},
"decision_quote": null,
"decision_ref": "未裁定·默认值",
"decision_why": "无 HR/DR/W 裁定，也非契约钉死：这是现行默认值，从未有人声明过理由",
"final_effect": "改名 → 验收 D2 扫不到 alerts，双源校验的 suspect 结论无法核对。",
"lock_reason_ref": null,
"meaning": "告警文件前缀，产出 alerts_YYYYMMDD.json。",
"missing": false,
"pairs_with": [
"io.out_dir",
"io.scores_prefix"
],
"path": "io.alerts_prefix"
},
"fmt": "",
"help": "告警文件前缀 → alerts_YYYYMMDD.json",
"irrev": false,
"key": "io__alerts_prefix",
"label": "io.alerts_prefix",
"src_file": "d/config.yaml",
"src_state": "ok",
"tier": "suggest",
"tier_label": "建议",
"value": "alerts_"
},
{
"_src": "io.orders_prefix",
"basis_kind": "default_undeclared",
"decision_basis": {
"decision_ref": "desc:d/config.yaml",
"label": "真源口径说明",
"quote": "desc:d/config.yaml",
"rationale": "真源取值口径说明（非 HR/DR/W 裁定）——取值口径：指令表前缀 → orders_YYYYMMDD.csv；依据真源文件：d/config.yaml 的 desc；依据分类：doc（params_six_fields.json 真源）",
"recorded": true,
"sources": [
"state/params_lineage.json",
"accept/params.yaml",
"state/params_six_fields.json"
],
"status": "documented"
},
"decision_ref": "未裁定·默认值",
"decision_why": "无 HR/DR/W 裁定，也非契约钉死：这是现行默认值，从未有人声明过理由",
"desc_src": "指令表前缀 → orders_YYYYMMDD.csv",
"disp": "orders_",
"drift": false,
"editable": true,
"explain": {
"basis_kind": "default_undeclared",
"chain": "①同上，多处硬编码依赖。",
"decision_basis": {
"decision_ref": "desc:d/config.yaml",
"label": "真源口径说明",
"quote": "desc:d/config.yaml",
"rationale": "真源取值口径说明（非 HR/DR/W 裁定）——取值口径：指令表前缀 → orders_YYYYMMDD.csv；依据真源文件：d/config.yaml 的 desc；依据分类：doc（params_six_fields.json 真源）",
"recorded": true,
"sources": [
"state/params_lineage.json",
"accept/params.yaml",
"state/params_six_fields.json"
],
"status": "documented"
},
"decision_quote": null,
"decision_ref": "未裁定·默认值",
"decision_why": "无 HR/DR/W 裁定，也非契约钉死：这是现行默认值，从未有人声明过理由",
"final_effect": "改名 → 指令表读取失败，绩效复盘拿不到成交意图。",
"lock_reason_ref": null,
"meaning": "指令表前缀，产出 orders_YYYYMMDD.csv。",
"missing": false,
"pairs_with": [
"io.out_dir",
"io.scores_prefix"
],
"path": "io.orders_prefix"
},
"fmt": "",
"help": "指令表前缀 → orders_YYYYMMDD.csv",
"irrev": false,
"key": "io__orders_prefix",
"label": "io.orders_prefix",
"src_file": "d/config.yaml",
"src_state": "ok",
"tier": "suggest",
"tier_label": "建议",
"value": "orders_"
},
{
"_src": "io.out_dir",
"basis_kind": "default_undeclared",
"decision_basis": {
"decision_ref": "P0-公共宪法 §0",
"label": "真源口径说明",
"quote": "P0-公共宪法 §0",
"rationale": "真源取值口径说明（非 HR/DR/W 裁定）——取值口径：产物目录（相对 quant/）。所有产物必须写在工作根内（P0 §0 第 4 条）；依据契约条款：P0-公共宪法 §0；依据分类：constitution（params_six_fields.json 真源）",
"recorded": true,
"sources": [
"state/params_lineage.json",
"accept/params.yaml",
"state/params_six_fields.json"
],
"status": "documented"
},
"decision_ref": "未裁定·默认值",
"decision_why": "无 HR/DR/W 裁定，也非契约钉死：这是现行默认值，从未有人声明过理由",
"desc_src": "产物目录（相对 quant/）。所有产物必须写在工作根内（P0 §0 第 4 条）",
"disp": "d/out",
"drift": false,
"editable": true,
"explain": {
"basis_kind": "default_undeclared",
"chain": "①accept 与 ui 适配器都硬编码读 d/out，改这里等于同时断开多条读取链路；②不建议改。",
"decision_basis": {
"decision_ref": "P0-公共宪法 §0",
"label": "真源口径说明",
"quote": "P0-公共宪法 §0",
"rationale": "真源取值口径说明（非 HR/DR/W 裁定）——取值口径：产物目录（相对 quant/）。所有产物必须写在工作根内（P0 §0 第 4 条）；依据契约条款：P0-公共宪法 §0；依据分类：constitution（params_six_fields.json 真源）",
"recorded": true,
"sources": [
"state/params_lineage.json",
"accept/params.yaml",
"state/params_six_fields.json"
],
"status": "documented"
},
"decision_quote": null,
"decision_ref": "未裁定·默认值",
"decision_why": "无 HR/DR/W 裁定，也非契约钉死：这是现行默认值，从未有人声明过理由",
"final_effect": "改到别处 → 验收脚本与看板适配器都找不到产物，全屏变「无数据」。",
"lock_reason_ref": null,
"meaning": "产物目录（相对 quant/）。所有产物必须写在工作根内。",
"missing": false,
"pairs_with": [
"io.scores_prefix",
"io.orders_prefix",
"io.alerts_prefix"
],
"path": "io.out_dir"
},
"fmt": "",
"help": "产物目录（相对 quant/）。所有产物必须写在工作根内（P0 §0 第 4 条）",
"irrev": false,
"key": "io__out_dir",
"label": "io.out_dir",
"src_file": "d/config.yaml",
"src_state": "ok",
"tier": "suggest",
"tier_label": "建议",
"value": "d/out"
},
{
"_src": "io.scores_prefix",
"basis_kind": "default_undeclared",
"decision_basis": {
"decision_ref": "desc:d/config.yaml",
"label": "真源口径说明",
"quote": "desc:d/config.yaml",
"rationale": "真源取值口径说明（非 HR/DR/W 裁定）——取值口径：分值文件前缀 → scores_YYYYMMDD.parquet；依据真源文件：d/config.yaml 的 desc；依据分类：doc（params_six_fields.json 真源）",
"recorded": true,
"sources": [
"state/params_lineage.json",
"accept/params.yaml",
"state/params_six_fields.json"
],
"status": "documented"
},
"decision_ref": "未裁定·默认值",
"decision_why": "无 HR/DR/W 裁定，也非契约钉死：这是现行默认值，从未有人声明过理由",
"desc_src": "分值文件前缀 → scores_YYYYMMDD.parquet",
"disp": "scores_",
"drift": false,
"editable": true,
"explain": {
"basis_kind": "default_undeclared",
"chain": "①前后端、验收脚本都按前缀 glob，改它需要同步改三处；②不建议改。",
"decision_basis": {
"decision_ref": "desc:d/config.yaml",
"label": "真源口径说明",
"quote": "desc:d/config.yaml",
"rationale": "真源取值口径说明（非 HR/DR/W 裁定）——取值口径：分值文件前缀 → scores_YYYYMMDD.parquet；依据真源文件：d/config.yaml 的 desc；依据分类：doc（params_six_fields.json 真源）",
"recorded": true,
"sources": [
"state/params_lineage.json",
"accept/params.yaml",
"state/params_six_fields.json"
],
"status": "documented"
},
"decision_quote": null,
"decision_ref": "未裁定·默认值",
"decision_why": "无 HR/DR/W 裁定，也非契约钉死：这是现行默认值，从未有人声明过理由",
"final_effect": "改名 → 看板与验收按旧前缀找不到 scores，显示为空。",
"lock_reason_ref": null,
"meaning": "分值文件前缀，产出 scores_YYYYMMDD.parquet。",
"missing": false,
"pairs_with": [
"io.out_dir",
"io.orders_prefix"
],
"path": "io.scores_prefix"
},
"fmt": "",
"help": "分值文件前缀 → scores_YYYYMMDD.parquet",
"irrev": false,
"key": "io__scores_prefix",
"label": "io.scores_prefix",
"src_file": "d/config.yaml",
"src_state": "ok",
"tier": "suggest",
"tier_label": "建议",
"value": "scores_"
}
],
"title": "十一、产物路径"
},
{
"_source": "d/config.yaml",
"desc": "台面原先未覆盖的真源参数（值 / 范围 / 描述全部取自真源）",
"key": "src_levels",
"params": [
{
"_src": "levels.enforce_monotone",
"basis_kind": "decision",
"decision_basis": {
"decision_ref": "HR-15",
"label": "裁定",
"quote": "enforce_monotone 改为 True 才校验",
"rationale": "HR-15 裁定开关语义改为「True 才校验」，默认 False 由此而来；裁定原文：「enforce_monotone 改为 True 才校验」",
"recorded": true,
"sources": [
"state/params_lineage.json",
"accept/params.yaml"
],
"status": "ruling"
},
"decision_quote": "enforce_monotone 改为 True 才校验",
"decision_ref": "HR-15",
"decision_why": "HR-15 裁定开关语义改为「True 才校验」，默认 False 由此而来",
"desc_src": "必须 W_L0 ≥ W_L1 ≥ W_L2 ≥ W_L3；倒挂即加载报错拒绝启动（P-D §九 最后一条）",
"disp": "True",
"drift": false,
"editable": true,
"explain": {
"basis_kind": "decision",
"chain": "①关它等于拆掉一道安全护栏，只应在调试时短暂关闭；②它不改变任何数值，只改变「是否允许矛盾配置通过」。",
"decision_basis": {
"decision_ref": "HR-15",
"label": "裁定",
"quote": "enforce_monotone 改为 True 才校验",
"rationale": "HR-15 裁定开关语义改为「True 才校验」，默认 False 由此而来；裁定原文：「enforce_monotone 改为 True 才校验」",
"recorded": true,
"sources": [
"state/params_lineage.json",
"accept/params.yaml"
],
"status": "ruling"
},
"decision_quote": "enforce_monotone 改为 True 才校验",
"decision_ref": "HR-15",
"decision_why": "HR-15 裁定开关语义改为「True 才校验」，默认 False 由此而来",
"final_effect": "关掉 → 允许倒挂，不会报错，但事件层折减顺序失去意义，S_final 可能反直觉。",
"lock_reason_ref": null,
"meaning": "是否强制 W_L0 ≥ W_L1 ≥ W_L2 ≥ W_L3。开着时，倒挂会直接让配置加载报错、拒绝启动。",
"missing": false,
"pairs_with": [
"levels.W_L0",
"levels.W_L1",
"levels.W_L2",
"levels.W_L3"
],
"path": "levels.enforce_monotone"
},
"fmt": "",
"help": "必须 W_L0 ≥ W_L1 ≥ W_L2 ≥ W_L3；倒挂即加载报错拒绝启动（P-D §九 最后一条）",
"irrev": false,
"key": "levels__enforce_monotone",
"label": "levels.enforce_monotone",
"max": false,
"min": true,
"src_file": "d/config.yaml",
"src_state": "ok",
"tier": "suggest",
"tier_label": "建议",
"value": true
}
],
"title": "三、层级权重"
},
{
"_source": "d/config.yaml",
"desc": "台面原先未覆盖的真源参数（值 / 范围 / 描述全部取自真源）",
"key": "src_signal",
"params": [
{
"_src": "signal.min_history",
"basis_kind": "default_undeclared",
"decision_basis": {
"decision_ref": "desc:d/config.yaml",
"label": "真源口径说明",
"quote": "desc:d/config.yaml",
"rationale": "真源取值口径说明（非 HR/DR/W 裁定）——取值口径：计算占位 S₀ 所需最小历史条数；不足 → S₀=NULL 并从池中剔除（不编造）；依据真源文件：d/config.yaml 的 desc；依据分类：doc（params_six_fields.json 真源）",
"recorded": true,
"sources": [
"state/params_lineage.json",
"accept/params.yaml",
"state/params_six_fields.json"
],
"status": "documented"
},
"decision_ref": "未裁定·默认值",
"decision_why": "无 HR/DR/W 裁定，也非契约钉死：这是现行默认值，从未有人声明过理由",
"desc_src": "计算占位 S₀ 所需最小历史条数；不足 → S₀=NULL 并从池中剔除（不编造）",
"disp": "21",
"drift": false,
"editable": true,
"explain": {
"basis_kind": "default_undeclared",
"chain": "①必须 ≥ momentum_window+1，否则全部标的都算不出 S₀；②它直接改变池内标的数，进而影响所有横截面排名。",
"decision_basis": {
"decision_ref": "desc:d/config.yaml",
"label": "真源口径说明",
"quote": "desc:d/config.yaml",
"rationale": "真源取值口径说明（非 HR/DR/W 裁定）——取值口径：计算占位 S₀ 所需最小历史条数；不足 → S₀=NULL 并从池中剔除（不编造）；依据真源文件：d/config.yaml 的 desc；依据分类：doc（params_six_fields.json 真源）",
"recorded": true,
"sources": [
"state/params_lineage.json",
"accept/params.yaml",
"state/params_six_fields.json"
],
"status": "documented"
},
"decision_quote": null,
"decision_ref": "未裁定·默认值",
"decision_why": "无 HR/DR/W 裁定，也非契约钉死：这是现行默认值，从未有人声明过理由",
"final_effect": "调大 → 次新 ETF 被剔出池，池子变小但数据更干净；调小 → 新上市标的进池，但动量计算基于极短样本，噪声大。",
"lock_reason_ref": null,
"meaning": "计算占位 S₀ 所需的最小历史条数。不足则 S₀=NULL 并从池中剔除——不编造。",
"missing": false,
"pairs_with": [
"signal.momentum_window"
],
"path": "signal.min_history"
},
"fmt": "int",
"help": "计算占位 S₀ 所需最小历史条数；不足 → S₀=NULL 并从池中剔除（不编造）",
"irrev": false,
"key": "signal__min_history",
"label": "signal.min_history",
"max": 260,
"min": 5,
"src_file": "d/config.yaml",
"src_state": "ok",
"step": 2.55,
"tier": "suggest",
"tier_label": "建议",
"value": 21
},
{
"_src": "signal.momentum_window",
"basis_kind": "default_undeclared",
"decision_basis": {
"decision_ref": "desc:d/config.yaml",
"label": "真源口径说明",
"quote": "desc:d/config.yaml",
"rationale": "真源取值口径说明（非 HR/DR/W 裁定）——取值口径：占位 S₀ 的动量窗口（交易日）：adj_close_t / adj_close_(t-N) − 1 的横截面百分位；依据真源文件：d/config.yaml 的 desc；依据分类：doc（params_six_fields.json 真源）",
"recorded": true,
"sources": [
"state/params_lineage.json",
"accept/params.yaml",
"state/params_six_fields.json"
],
"status": "documented"
},
"decision_ref": "未裁定·默认值",
"decision_why": "无 HR/DR/W 裁定，也非契约钉死：这是现行默认值，从未有人声明过理由",
"desc_src": "占位 S₀ 的动量窗口（交易日）：adj_close_t / adj_close_(t-N) − 1 的横截面百分位",
"disp": "20",
"drift": false,
"editable": true,
"explain": {
"basis_kind": "default_undeclared",
"chain": "①窗口越大，所需历史越长，可能触发 min_history 不足把标的剔出池；②只在 signal.source=proxy 时有效。",
"decision_basis": {
"decision_ref": "desc:d/config.yaml",
"label": "真源口径说明",
"quote": "desc:d/config.yaml",
"rationale": "真源取值口径说明（非 HR/DR/W 裁定）——取值口径：占位 S₀ 的动量窗口（交易日）：adj_close_t / adj_close_(t-N) − 1 的横截面百分位；依据真源文件：d/config.yaml 的 desc；依据分类：doc（params_six_fields.json 真源）",
"recorded": true,
"sources": [
"state/params_lineage.json",
"accept/params.yaml",
"state/params_six_fields.json"
],
"status": "documented"
},
"decision_quote": null,
"decision_ref": "未裁定·默认值",
"decision_why": "无 HR/DR/W 裁定，也非契约钉死：这是现行默认值，从未有人声明过理由",
"final_effect": "调小（20→5）→ 反应最近几天涨跌，S₀ 排名剧烈换手；调大（20→120）→ 变成中期趋势，排名稳定但迟钝。",
"lock_reason_ref": null,
"meaning": "占位 S₀ 的动量窗口（交易日）：adj_close_t / adj_close_(t−N) − 1 的横截面百分位。",
"missing": false,
"pairs_with": [
"signal.source",
"signal.min_history"
],
"path": "signal.momentum_window"
},
"fmt": "int",
"help": "占位 S₀ 的动量窗口（交易日）：adj_close_t / adj_close_(t-N) − 1 的横截面百分位",
"irrev": false,
"key": "signal__momentum_window",
"label": "signal.momentum_window",
"max": 120,
"min": 5,
"src_file": "d/config.yaml",
"src_state": "ok",
"step": 1.15,
"tier": "suggest",
"tier_label": "建议",
"value": 20
},
{
"_src": "signal.pool_category",
"basis_kind": "default_undeclared",
"decision_basis": {
"decision_ref": "P0-公共宪法 §2 第 16 项",
"label": "真源口径说明",
"quote": "P0-公共宪法 §2 第 16 项",
"rationale": "真源取值口径说明（非 HR/DR/W 裁定）——取值口径：ETF 池类别过滤（P0 第 16 项：宽基 + 行业主题）。跨境/QDII 已从 data/etf_list.parquet 删行，不设开关（老板 HR-07：不是过滤，是不碰）；依据契约条款：P0-公共宪法 §2 第 16 项；依据分类：constitution（params_six_fields.json 真源）",
"recorded": true,
"sources": [
"state/params_lineage.json",
"accept/params.yaml",
"state/params_six_fields.json"
],
"status": "documented"
},
"decision_ref": "未裁定·默认值",
"decision_why": "无 HR/DR/W 裁定，也非契约钉死：这是现行默认值，从未有人声明过理由",
"desc_src": "ETF 池类别过滤（P0 第 16 项：宽基 + 行业主题）。跨境/QDII 已从 data/etf_list.parquet 删行，不设开关（老板 HR-07：不是过滤，是不碰）",
"disp": "股票",
"drift": false,
"editable": true,
"explain": {
"basis_kind": "default_undeclared",
"chain": "①池子变大后 min_order_amount 与 max_symbol_pos 会同时吃紧，实际发单数不一定增加；②品类混合会让横截面排名失去可比性。",
"decision_basis": {
"decision_ref": "P0-公共宪法 §2 第 16 项",
"label": "真源口径说明",
"quote": "P0-公共宪法 §2 第 16 项",
"rationale": "真源取值口径说明（非 HR/DR/W 裁定）——取值口径：ETF 池类别过滤（P0 第 16 项：宽基 + 行业主题）。跨境/QDII 已从 data/etf_list.parquet 删行，不设开关（老板 HR-07：不是过滤，是不碰）；依据契约条款：P0-公共宪法 §2 第 16 项；依据分类：constitution（params_six_fields.json 真源）",
"recorded": true,
"sources": [
"state/params_lineage.json",
"accept/params.yaml",
"state/params_six_fields.json"
],
"status": "documented"
},
"decision_quote": null,
"decision_ref": "未裁定·默认值",
"decision_why": "无 HR/DR/W 裁定，也非契约钉死：这是现行默认值，从未有人声明过理由",
"final_effect": "改成不限 → 池子从 437 只扩到 1640 只，大部分是债券 ETF，价格波动极小，动量和排名基本失效。",
"lock_reason_ref": null,
"meaning": "ETF 池的类别过滤。当前「股票」，即只留股票型 ETF，排除债券与商品。",
"missing": false,
"pairs_with": [
"signal.exclude_cross_border",
"signal.exclude_qdii_name"
],
"path": "signal.pool_category"
},
"fmt": "",
"help": "ETF 池类别过滤（P0 第 16 项：宽基 + 行业主题）。跨境/QDII 已从 data/etf_list.parquet 删行，不设开关（老板 HR-07：不是过滤，是不碰）",
"irrev": false,
"key": "signal__pool_category",
"label": "signal.pool_category",
"src_file": "d/config.yaml",
"src_state": "ok",
"tier": "suggest",
"tier_label": "建议",
"value": "股票"
},
{
"_src": "signal.source",
"basis_kind": "default_undeclared",
"decision_basis": {
"decision_ref": "desc:d/config.yaml",
"label": "真源口径说明",
"quote": "desc:d/config.yaml",
"rationale": "真源取值口径说明（非 HR/DR/W 裁定）——取值口径：S₀ 来源。upstream = 读 A/B/C 信号表（scores.csv）；proxy_momentum_rank = 用动量横截面分位占位。占位会写进 scores 的 s0_source；依据真源文件：d/config.yaml 的 desc；依据分类：doc（params_six_fields.json 真源）",
"recorded": true,
"sources": [
"state/params_lineage.json",
"accept/params.yaml",
"state/params_six_fields.json"
],
"status": "documented"
},
"decision_ref": "未裁定·默认值",
"decision_why": "无 HR/DR/W 裁定，也非契约钉死：这是现行默认值，从未有人声明过理由",
"desc_src": "S₀ 来源。upstream = 读 A/B/C 信号表（scores.csv）；proxy_momentum_rank = 用动量横截面分位占位。占位会写进 scores 的 s0_source 列，上游接管后必须切走",
"disp": "proxy_momentum_rank",
"drift": false,
"editable": true,
"explain": {
"basis_kind": "default_undeclared",
"chain": "①切换后 proxy 相关的 momentum_window / min_history 立即失效；②当前全链路所有分数都建立在「动量占位」之上，这是一个必须知道的前提。",
"decision_basis": {
"decision_ref": "desc:d/config.yaml",
"label": "真源口径说明",
"quote": "desc:d/config.yaml",
"rationale": "真源取值口径说明（非 HR/DR/W 裁定）——取值口径：S₀ 来源。upstream = 读 A/B/C 信号表（scores.csv）；proxy_momentum_rank = 用动量横截面分位占位。占位会写进 scores 的 s0_source；依据真源文件：d/config.yaml 的 desc；依据分类：doc（params_six_fields.json 真源）",
"recorded": true,
"sources": [
"state/params_lineage.json",
"accept/params.yaml",
"state/params_six_fields.json"
],
"status": "documented"
},
"decision_quote": null,
"decision_ref": "未裁定·默认值",
"decision_why": "无 HR/DR/W 裁定，也非契约钉死：这是现行默认值，从未有人声明过理由",
"final_effect": "现用 proxy → S₀ 完全由动量决定，与实际策略信号无关；切 upstream → S₀ 来自真实信号表，但要求上游有产物，否则全空。",
"lock_reason_ref": null,
"meaning": "S₀（初始信号分）的来源。upstream = 读 A/B/C 三线的信号表；proxy_momentum_rank = 用动量横截面分位占位。",
"missing": false,
"pairs_with": [
"signal.momentum_window",
"signal.min_history",
"signal.pool_category"
],
"path": "signal.source"
},
"fmt": "",
"help": "S₀ 来源。upstream = 读 A/B/C 信号表（scores.csv）；proxy_momentum_rank = 用动量横截面分位占位。占位会写进 scores 的 s0_source 列，上游接管后必须切走",
"irrev": false,
"key": "signal__source",
"label": "signal.source",
"src_file": "d/config.yaml",
"src_state": "ok",
"tier": "suggest",
"tier_label": "建议",
"value": "proxy_momentum_rank"
}
],
"title": "五、S₀ 与池"
},
{
"_source": "d/config.yaml",
"desc": "台面原先未覆盖的真源参数（值 / 范围 / 描述全部取自真源）",
"key": "src_watchlist",
"params": [
{
"_src": "watchlist.blacklist_force_liquidate",
"basis_kind": "decision",
"decision_basis": {
"decision_ref": "HR-15",
"label": "裁定",
"quote": "改为读 cfg['watchlist']['blacklist_block_buy'|'blacklist_force_liquidate']['default']",
"rationale": "HR-15 裁定该开关不再写死、改读 config 默认值（HR-30 只推迟了它的验证，不改取值）；裁定原文：「改为读 cfg['watchlist']['blacklist_block_buy'|'blacklist_force_liquidate']['default']」",
"recorded": true,
"sources": [
"state/params_lineage.json",
"accept/params.yaml"
],
"status": "ruling"
},
"decision_quote": "改为读 cfg['watchlist']['blacklist_block_buy'|'blacklist_force_liquidate']['default']",
"decision_ref": "HR-15",
"decision_why": "HR-15 裁定该开关不再写死、改读 config 默认值（HR-30 只推迟了它的验证，不改取值）",
"desc_src": "黑名单是否强制清仓（§七 禁止项 7 点名字段）。默认 false = 永不清仓；置 true 属人工勾选的极端操作，须单独留痕",
"disp": "False",
"drift": false,
"editable": true,
"explain": {
"basis_kind": "decision",
"chain": "①这是全系统唯一会主动清仓的开关，误开代价最大；②它依赖真实名单（source≠none），当前改它无效果。",
"decision_basis": {
"decision_ref": "HR-15",
"label": "裁定",
"quote": "改为读 cfg['watchlist']['blacklist_block_buy'|'blacklist_force_liquidate']['default']",
"rationale": "HR-15 裁定该开关不再写死、改读 config 默认值（HR-30 只推迟了它的验证，不改取值）；裁定原文：「改为读 cfg['watchlist']['blacklist_block_buy'|'blacklist_force_liquidate']['default']」",
"recorded": true,
"sources": [
"state/params_lineage.json",
"accept/params.yaml"
],
"status": "ruling"
},
"decision_quote": "改为读 cfg['watchlist']['blacklist_block_buy'|'blacklist_force_liquidate']['default']",
"decision_ref": "HR-15",
"decision_why": "HR-15 裁定该开关不再写死、改读 config 默认值（HR-30 只推迟了它的验证，不改取值）",
"final_effect": "True → 名单内持仓会被生成清仓指令，直接产生卖出动作。",
"lock_reason_ref": null,
"meaning": "黑名单是否强制清仓。默认 False = 永不清仓；置 True 属极端操作，必须单独留痕。",
"missing": false,
"pairs_with": [
"watchlist.blacklist_block_buy",
"watchlist.source"
],
"path": "watchlist.blacklist_force_liquidate"
},
"fmt": "",
"help": "黑名单是否强制清仓（§七 禁止项 7 点名字段）。默认 false = 永不清仓；置 true 属人工勾选的极端操作，须单独留痕",
"irrev": false,
"key": "watchlist__blacklist_force_liquidate",
"label": "watchlist.blacklist_force_liquidate",
"max": false,
"min": true,
"src_file": "d/config.yaml",
"src_state": "ok",
"tier": "suggest",
"tier_label": "建议",
"value": false
},
{
"_src": "watchlist.source",
"basis_kind": "default_undeclared",
"decision_basis": {
"decision_ref": "desc:d/config.yaml",
"label": "真源口径说明",
"quote": "desc:d/config.yaml",
"rationale": "真源取值口径说明（非 HR/DR/W 裁定）——取值口径：观察名单来源。none = 无名单 → watch=1.0、block_buy=false（黑名单永不清仓）；依据真源文件：d/config.yaml 的 desc；依据分类：doc（params_six_fields.json 真源）",
"recorded": true,
"sources": [
"state/params_lineage.json",
"accept/params.yaml",
"state/params_six_fields.json"
],
"status": "documented"
},
"decision_ref": "未裁定·默认值",
"decision_why": "无 HR/DR/W 裁定，也非契约钉死：这是现行默认值，从未有人声明过理由",
"desc_src": "观察名单来源。none = 无名单 → watch=1.0、block_buy=false（黑名单永不清仓）",
"disp": "none",
"drift": false,
"editable": true,
"explain": {
"basis_kind": "default_undeclared",
"chain": "①⚠ 当前仅支持 none，填其它值会抛 NotImplementedError（一期无观察名单产物）；②名单功能接通前，watchlist.watch_coeff 改了也没用。",
"decision_basis": {
"decision_ref": "desc:d/config.yaml",
"label": "真源口径说明",
"quote": "desc:d/config.yaml",
"rationale": "真源取值口径说明（非 HR/DR/W 裁定）——取值口径：观察名单来源。none = 无名单 → watch=1.0、block_buy=false（黑名单永不清仓）；依据真源文件：d/config.yaml 的 desc；依据分类：doc（params_six_fields.json 真源）",
"recorded": true,
"sources": [
"state/params_lineage.json",
"accept/params.yaml",
"state/params_six_fields.json"
],
"status": "documented"
},
"decision_quote": null,
"decision_ref": "未裁定·默认值",
"decision_why": "无 HR/DR/W 裁定，也非契约钉死：这是现行默认值，从未有人声明过理由",
"final_effect": "保持 none → 第 3 步完全不折减；接上真实名单后，名单内标的分数被打折。",
"lock_reason_ref": null,
"meaning": "观察名单来源。none = 无名单，watch 系数恒为 1.0、block_buy=false。",
"missing": false,
"pairs_with": [
"watchlist.watch_coeff",
"watchlist.blacklist_block_buy"
],
"path": "watchlist.source"
},
"fmt": "",
"help": "观察名单来源。none = 无名单 → watch=1.0、block_buy=false（黑名单永不清仓）",
"irrev": false,
"key": "watchlist__source",
"label": "watchlist.source",
"src_file": "d/config.yaml",
"src_state": "ok",
"tier": "suggest",
"tier_label": "建议",
"value": "none"
},
{
"_src": "watchlist.watch_coeff",
"basis_kind": "default_undeclared",
"decision_basis": {
"decision_ref": "desc:d/config.yaml",
"label": "真源口径说明",
"quote": "desc:d/config.yaml",
"rationale": "真源取值口径说明（非 HR/DR/W 裁定）——取值口径：观察名单折减系数（第 3 步 WatchList_coeff，1.0 / 0.5）。黑名单走 blacklist_block_buy，不折减分数；依据真源文件：d/config.yaml 的 desc；依据分类：doc（params_six_fields.json 真源）",
"recorded": true,
"sources": [
"state/params_lineage.json",
"accept/params.yaml",
"state/params_six_fields.json"
],
"status": "documented"
},
"decision_ref": "未裁定·默认值",
"decision_why": "无 HR/DR/W 裁定，也非契约钉死：这是现行默认值，从未有人声明过理由",
"desc_src": "观察名单折减系数（第 3 步 WatchList_coeff，1.0 / 0.5）。黑名单走 blacklist_block_buy，不折减分数",
"disp": "0.50",
"drift": false,
"editable": true,
"explain": {
"basis_kind": "default_undeclared",
"chain": "①当前是「参数在、通道没通」的状态，别误以为改它就生效；②它只折减，不阻止买入（阻止买入是 blacklist_block_buy 的事）。",
"decision_basis": {
"decision_ref": "desc:d/config.yaml",
"label": "真源口径说明",
"quote": "desc:d/config.yaml",
"rationale": "真源取值口径说明（非 HR/DR/W 裁定）——取值口径：观察名单折减系数（第 3 步 WatchList_coeff，1.0 / 0.5）。黑名单走 blacklist_block_buy，不折减分数；依据真源文件：d/config.yaml 的 desc；依据分类：doc（params_six_fields.json 真源）",
"recorded": true,
"sources": [
"state/params_lineage.json",
"accept/params.yaml",
"state/params_six_fields.json"
],
"status": "documented"
},
"decision_quote": null,
"decision_ref": "未裁定·默认值",
"decision_why": "无 HR/DR/W 裁定，也非契约钉死：这是现行默认值，从未有人声明过理由",
"final_effect": "在 source=none 时改它没有任何效果；名单接通后，0.5 会让名单内标的几乎必然跌破 t_low。",
"lock_reason_ref": null,
"meaning": "观察名单的折减系数（第 3 步乘入 S_final）。1.0 不折减，0.5 打五折。",
"missing": false,
"pairs_with": [
"watchlist.source"
],
"path": "watchlist.watch_coeff"
},
"fmt": "num2",
"help": "观察名单折减系数（第 3 步 WatchList_coeff，1.0 / 0.5）。黑名单走 blacklist_block_buy，不折减分数",
"irrev": false,
"key": "watchlist__watch_coeff",
"label": "watchlist.watch_coeff",
"max": 1.0,
"min": 0.0,
"src_file": "d/config.yaml",
"src_state": "ok",
"step": 0.01,
"tier": "suggest",
"tier_label": "建议",
"value": 0.5
}
],
"title": "六、观察名单"
}
],
"saved": false,
"sources": [
{
"error": null,
"file": "d/config.yaml",
"params": 57
},
{
"error": null,
"file": "d/f/registry.yaml",
"params": 12
},
{
"error": null,
"file": "e/config.py",
"params": 3
}
],
"t_low": 0.26,
"t_low_disp": "26 分",
"thresholds": {
"t_low": 0.26
},
"trial_id": null,
"updated_at": "2026-12-04T15:47:16+08:00"
},
"endpoint": "d/config",
"job_id": null,
"job_started_at": null,
"method": "GET",
"ok": true,
"source": "real",
"ts": "2026-12-04 15:47:16"
},
"/api/d/conflicts": {
"data": {
"_adapter": "e.db 三通道持仓（口径 = perf.reconcile_rate）",
"_generated_at": "2026-12-04 15:47:16",
"as_of": "2026-11-19",
"conflicts": [
{
"a_qty": 0.0,
"a_score": null,
"a_score_disp": null,
"allowed_actions": [],
"b_qty": 100.0,
"b_score": null,
"b_score_disp": null,
"channel_a": "paper（纸上记账）",
"channel_b": "csv_export（券商交割单）",
"diff_qty": -100.0,
"diff_rate": 1.0,
"id": "CF-0001",
"name": "上证50ETF",
"note": "差异 -100 股（100.00%）超容差 1.00%，已禁止驱动自动干预",
"symbol": "sh510050",
"verdict": "fail",
"verdict_label": "未过"
},
{
"a_qty": 0.0,
"a_score": null,
"a_score_disp": null,
"allowed_actions": [],
"b_qty": 200.0,
"b_score": null,
"b_score_disp": null,
"channel_a": "paper（纸上记账）",
"channel_b": "csv_export（券商交割单）",
"diff_qty": -200.0,
"diff_rate": 1.0,
"id": "CF-0002",
"name": "沪深300ETF",
"note": "差异 -200 股（100.00%）超容差 1.00%，已禁止驱动自动干预；另有 OCR 通道 +200 股，仅对账不参与裁决",
"symbol": "sh510300",
"verdict": "fail",
"verdict_label": "未过"
},
{
"a_qty": 300.0,
"a_score": null,
"a_score_disp": null,
"allowed_actions": [],
"b_qty": 300.0,
"b_score": null,
"b_score_disp": null,
"channel_a": "paper（纸上记账）",
"channel_b": "csv_export（券商交割单）",
"diff_qty": 0.0,
"diff_rate": 0.0,
"id": "CF-0003",
"name": "中证500ETF",
"note": "两通道净持仓一致；另有 OCR 通道 +300 股，仅对账不参与裁决",
"symbol": "sh510500",
"verdict": "pass",
"verdict_label": "通过"
},
{
"a_qty": 65500.0,
"a_score": null,
"a_score_disp": null,
"allowed_actions": [],
"b_qty": 0.0,
"b_score": null,
"b_score_disp": null,
"channel_a": "paper（纸上记账）",
"channel_b": "csv_export（券商交割单）",
"diff_qty": 65500.0,
"diff_rate": 65500.0,
"id": "CF-0004",
"name": "嘉实中证主要消费ETF",
"note": "差异 +65500 股（6550000.00%）超容差 1.00%，已禁止驱动自动干预",
"symbol": "sh512600",
"verdict": "fail",
"verdict_label": "未过"
},
{
"a_qty": 15700.0,
"a_score": null,
"a_score_disp": null,
"allowed_actions": [],
"b_qty": 0.0,
"b_score": null,
"b_score_disp": null,
"channel_a": "paper（纸上记账）",
"channel_b": "csv_export（券商交割单）",
"diff_qty": 15700.0,
"diff_rate": 15700.0,
"id": "CF-0005",
"name": "国联中证500ETF",
"note": "差异 +15700 股（1570000.00%）超容差 1.00%，已禁止驱动自动干预",
"symbol": "sh515550",
"verdict": "fail",
"verdict_label": "未过"
},
{
"a_qty": 34500.0,
"a_score": null,
"a_score_disp": null,
"allowed_actions": [],
"b_qty": 0.0,
"b_score": null,
"b_score_disp": null,
"channel_a": "paper（纸上记账）",
"channel_b": "csv_export（券商交割单）",
"diff_qty": 34500.0,
"diff_rate": 34500.0,
"id": "CF-0006",
"name": "富国中证消费50ETF",
"note": "差异 +34500 股（3450000.00%）超容差 1.00%，已禁止驱动自动干预",
"symbol": "sh515650",
"verdict": "fail",
"verdict_label": "未过"
},
{
"a_qty": 22400.0,
"a_score": null,
"a_score_disp": null,
"allowed_actions": [],
"b_qty": 0.0,
"b_score": null,
"b_score_disp": null,
"channel_a": "paper（纸上记账）",
"channel_b": "csv_export（券商交割单）",
"diff_qty": 22400.0,
"diff_rate": 22400.0,
"id": "CF-0007",
"name": "华泰柏瑞中证光伏产业ETF",
"note": "差异 +22400 股（2240000.00%）超容差 1.00%，已禁止驱动自动干预",
"symbol": "sh515790",
"verdict": "fail",
"verdict_label": "未过"
},
{
"a_qty": 25600.0,
"a_score": null,
"a_score_disp": null,
"allowed_actions": [],
"b_qty": 0.0,
"b_score": null,
"b_score_disp": null,
"channel_a": "paper（纸上记账）",
"channel_b": "csv_export（券商交割单）",
"diff_qty": 25600.0,
"diff_rate": 25600.0,
"id": "CF-0008",
"name": "万家中证工业有色金属主题ETF",
"note": "差异 +25600 股（2560000.00%）超容差 1.00%，已禁止驱动自动干预",
"symbol": "sh560860",
"verdict": "fail",
"verdict_label": "未过"
},
{
"a_qty": 34000.0,
"a_score": null,
"a_score_disp": null,
"allowed_actions": [],
"b_qty": 0.0,
"b_score": null,
"b_score_disp": null,
"channel_a": "paper（纸上记账）",
"channel_b": "csv_export（券商交割单）",
"diff_qty": 34000.0,
"diff_rate": 34000.0,
"id": "CF-0009",
"name": "广发中证光伏龙头30ETF",
"note": "差异 +34000 股（3400000.00%）超容差 1.00%，已禁止驱动自动干预",
"symbol": "sh560980",
"verdict": "fail",
"verdict_label": "未过"
},
{
"a_qty": 0.0,
"a_score": null,
"a_score_disp": null,
"allowed_actions": [],
"b_qty": 0.0,
"b_score": null,
"b_score_disp": null,
"channel_a": "paper（纸上记账）",
"channel_b": "csv_export（券商交割单）",
"diff_qty": 0.0,
"diff_rate": 0.0,
"id": "CF-0010",
"name": "科创50ETF",
"note": "两通道净持仓一致",
"symbol": "sh588000",
"verdict": "pass",
"verdict_label": "通过"
},
{
"a_qty": 42500.0,
"a_score": null,
"a_score_disp": null,
"allowed_actions": [],
"b_qty": 0.0,
"b_score": null,
"b_score_disp": null,
"channel_a": "paper（纸上记账）",
"channel_b": "csv_export（券商交割单）",
"diff_qty": 42500.0,
"diff_rate": 42500.0,
"id": "CF-0011",
"name": "国联安中证消费50ETF",
"note": "差异 +42500 股（4250000.00%）超容差 1.00%，已禁止驱动自动干预",
"symbol": "sz159670",
"verdict": "fail",
"verdict_label": "未过"
},
{
"a_qty": 29800.0,
"a_score": null,
"a_score_disp": null,
"allowed_actions": [],
"b_qty": 0.0,
"b_score": null,
"b_score_disp": null,
"channel_a": "paper（纸上记账）",
"channel_b": "csv_export（券商交割单）",
"diff_qty": 29800.0,
"diff_rate": 29800.0,
"id": "CF-0012",
"name": "博时主要消费ETF",
"note": "差异 +29800 股（2980000.00%）超容差 1.00%，已禁止驱动自动干预",
"symbol": "sz159672",
"verdict": "fail",
"verdict_label": "未过"
},
{
"a_qty": 29600.0,
"a_score": null,
"a_score_disp": null,
"allowed_actions": [],
"b_qty": 0.0,
"b_score": null,
"b_score_disp": null,
"channel_a": "paper（纸上记账）",
"channel_b": "csv_export（券商交割单）",
"diff_qty": 29600.0,
"diff_rate": 29600.0,
"id": "CF-0013",
"name": "南方中证主要消费ETF",
"note": "差异 +29600 股（2960000.00%）超容差 1.00%，已禁止驱动自动干预",
"symbol": "sz159689",
"verdict": "fail",
"verdict_label": "未过"
},
{
"a_qty": 22600.0,
"a_score": null,
"a_score_disp": null,
"allowed_actions": [],
"b_qty": 0.0,
"b_score": null,
"b_score_disp": null,
"channel_a": "paper（纸上记账）",
"channel_b": "csv_export（券商交割单）",
"diff_qty": 22600.0,
"diff_rate": 22600.0,
"id": "CF-0014",
"name": "银华中证影视主题ETF",
"note": "差异 +22600 股（2260000.00%）超容差 1.00%，已禁止驱动自动干预",
"symbol": "sz159855",
"verdict": "fail",
"verdict_label": "未过"
},
{
"a_qty": 0.0,
"a_score": null,
"a_score_disp": null,
"allowed_actions": [],
"b_qty": 0.0,
"b_score": null,
"b_score_disp": null,
"channel_a": "paper（纸上记账）",
"channel_b": "csv_export（券商交割单）",
"diff_qty": 0.0,
"diff_rate": 0.0,
"id": "CF-0015",
"name": "创业板ETF",
"note": "两通道净持仓一致",
"symbol": "sz159915",
"verdict": "pass",
"verdict_label": "通过"
},
{
"a_qty": 10500.0,
"a_score": null,
"a_score_disp": null,
"allowed_actions": [],
"b_qty": 0.0,
"b_score": null,
"b_score_disp": null,
"channel_a": "paper（纸上记账）",
"channel_b": "csv_export（券商交割单）",
"diff_qty": 10500.0,
"diff_rate": 10500.0,
"id": "CF-0016",
"name": "嘉实中创400ETF",
"note": "差异 +10500 股（1050000.00%）超容差 1.00%，已禁止驱动自动干预",
"symbol": "sz159918",
"verdict": "fail",
"verdict_label": "未过"
},
{
"a_qty": 28100.0,
"a_score": null,
"a_score_disp": null,
"allowed_actions": [],
"b_qty": 0.0,
"b_score": null,
"b_score_disp": null,
"channel_a": "paper（纸上记账）",
"channel_b": "csv_export（券商交割单）",
"diff_qty": 28100.0,
"diff_rate": 28100.0,
"id": "CF-0017",
"name": "汇添富中证主要消费ETF",
"note": "差异 +28100 股（2810000.00%）超容差 1.00%，已禁止驱动自动干预",
"symbol": "sz159928",
"verdict": "fail",
"verdict_label": "未过"
}
],
"count_disp": "17",
"note": "本块是通道净持仓对账（paper vs csv_export），不是评分对比；a_score / b_score 无数据源故留空。OCR 与手工补录通道仅对账，永不参与裁决。",
"summary": {
"conflict": 14,
"tolerance": 0.01,
"total": 17,
"verdict": "14 个标的净持仓超容差，自动干预应暂停"
}
},
"endpoint": "d/conflicts",
"job_id": null,
"job_started_at": null,
"method": "GET",
"ok": true,
"source": "real",
"ts": "2026-12-04 15:47:16"
},
"/api/d/orders": {
"data": {
"_adapter": "d/out/orders_*.csv + limits_*.json + sells_*.csv",
"as_of": "2026-12-03",
"channel": {
"adapter": null,
"channel": "local_csv",
"config_sha8": "4fdb241a",
"configured": true,
"execution": "manual",
"label": "本机 CSV（人工下单）",
"live": false,
"missing": [],
"note": "指令落 d/out/orders_*.csv，由人拿到券商 App/柜台下单。系统不会自动发出任何委托。",
"receipt": {
"accepted": 2,
"adapter": null,
"amount": 36937.8,
"as_of": "2026-12-03",
"at": "2026-12-04T09:16:02",
"channel": "local_csv",
"config_sha8": "4fdb241a",
"configured": true,
"execution": "manual",
"instruction": "打开 orders_20261203.csv 逐笔人工下单；成交后到看板「成交导入」登记，否则持仓口径不会更新（容差带与主动调仓会按旧持仓算）。",
"label": "本机 CSV（人工下单）",
"live": false,
"missing": [],
"note": "指令落 d/out/orders_*.csv，由人拿到券商 App/柜台下单。系统不会自动发出任何委托。",
"receipt_file": "E:\\Deepseek Harness Project\\纳佳量化工作台\\quant\\d\\out\\exec_receipt_20261203.json",
"rejected": 0,
"ticket_file": "E:\\Deepseek Harness Project\\纳佳量化工作台\\quant\\d\\out\\orders_20261203.csv"
}
},
"emitted_count": 2,
"emitted_count_disp": "2",
"generated_at": "2026-12-04 09:16:02",
"limits": {
"account": {
"cash_left": 63062.2,
"current_exposure": 0.389528,
"current_exposure_disp": "39.0%",
"total_asset": 100000.0
},
"analysis": [
{
"key": "档位",
"value": "L3",
"why": "f_raw=0.90 → 阈值 0.90"
},
{
"key": "档位系数 λ",
"value": "0.85",
"why": "满仓基准 1.0 × λ = 意图总敞口 85%；硬顶 40% → 实际 40%"
},
{
"key": "单票上限",
"value": "21.25%",
"why": "base 1.00 × λ ÷ N4 = 1.00 × 0.85 ÷ 4"
},
{
"key": "持仓只数 N",
"value": "4",
"why": "控制台可调（chain.holdings_n）；N 决定单票上限的分母"
},
{
"key": "容差带",
"value": "保持当前 38.95%",
"why": "目标与现状差 <2pp，不动手；否则档位在边界抖动时会天天整仓调仓"
},
{
"key": "总敞口硬顶",
"value": "40%",
"why": "accept/params.yaml 的 chain.max_industry_pos（全局累计口径，DR23-01=B）；它高于档位目标时不起作用，低于时截断"
},
{
"key": "账户资金口径",
"value": "100,000 元",
"why": "可用现金 63,062 元；当前敞口 39.0%"
},
{
"key": "主动调仓",
"value": "不动",
"why": "当前敞口 39.0% 未高于目标 39.0%"
}
],
"as_of": "2026-12-03",
"broker": {
"adapter": null,
"channel": "local_csv",
"config_sha8": "4fdb241a",
"configured": true,
"execution": "manual",
"label": "本机 CSV（人工下单）",
"live": false,
"missing": [],
"note": "指令落 d/out/orders_*.csv，由人拿到券商 App/柜台下单。系统不会自动发出任何委托。",
"receipt": {
"accepted": 2,
"adapter": null,
"amount": 36937.8,
"as_of": "2026-12-03",
"at": "2026-12-04T09:16:02",
"channel": "local_csv",
"config_sha8": "4fdb241a",
"configured": true,
"execution": "manual",
"instruction": "打开 orders_20261203.csv 逐笔人工下单；成交后到看板「成交导入」登记，否则持仓口径不会更新（容差带与主动调仓会按旧持仓算）。",
"label": "本机 CSV（人工下单）",
"live": false,
"missing": [],
"note": "指令落 d/out/orders_*.csv，由人拿到券商 App/柜台下单。系统不会自动发出任何委托。",
"receipt_file": "E:\\Deepseek Harness Project\\纳佳量化工作台\\quant\\d\\out\\exec_receipt_20261203.json",
"rejected": 0,
"ticket_file": "E:\\Deepseek Harness Project\\纳佳量化工作台\\quant\\d\\out\\orders_20261203.csv"
}
},
"generated_at": "2026-12-04T09:16:02",
"ladder_effect": {
"available": true,
"base": 1.0,
"distinct_applied": [
0.4
],
"hard_cap": 0.4,
"holdings_n": 4,
"ladder_effective": false,
"reason": "四档目标总敞口全部被 max_industry_pos=40% 截断为同一值 40%：档位只改变单票上限分配，不改变「总共投多少钱」。要让档位真的降总敞口，须把硬顶提到满仓基准100%（宪法参数，待老板裁定 HR-117）。",
"rows": [
{
"applied_exposure": 0.4,
"intended_exposure": 1.0,
"label": "正常",
"lambda": 1.0,
"level": "L4",
"symbol_cap": 0.25,
"truncated": true
},
{
"applied_exposure": 0.4,
"intended_exposure": 0.85,
"label": "偏冷",
"lambda": 0.85,
"level": "L3",
"symbol_cap": 0.2125,
"truncated": true
},
{
"applied_exposure": 0.4,
"intended_exposure": 0.65,
"label": "冷",
"lambda": 0.65,
"level": "L2",
"symbol_cap": 0.1625,
"truncated": true
},
{
"applied_exposure": 0.4,
"intended_exposure": 0.5,
"label": "很冷",
"lambda": 0.5,
"level": "L1",
"symbol_cap": 0.125,
"truncated": true
}
]
},
"limits": {
"effective": {
"max_industry_pos": 0.389528,
"max_symbol_pos": 0.2125
},
"hard": {
"max_industry_pos": 0.4,
"max_total_pos": 1.0
},
"truncated": {
"applied": 0.4,
"by": "max_industry_pos",
"intended": 0.85,
"note": "档位 L3 目标 85% 被总敞口硬顶 40% 截断，实际最多 40%；容差带再保持当前 38.95%"
}
},
"plan": {
"buy_amount": 36937.8,
"buy_count": 2,
"note": "买单来自九步链、卖单来自主动调仓；通道当前为 local_csv，两份 CSV 都需人工下单，系统不会自动发出委托。",
"sell_amount": 0,
"sell_count": 0,
"suppressed_by_reason": {
"below_min_order_amount": 320,
"zero_weight": 112
},
"ticket_count": 2,
"top_n": 5
},
"price_source": "archive+tdx_today",
"schema": 1,
"sell_plan": {
"act": false,
"direction": "无需减仓",
"plan": {
"reason": "当前敞口 39.0% 未高于目标 39.0%"
}
},
"throttle": {
"base_cap": 0.4,
"basis": "f_raw=0.90 → 阈值 0.90",
"derived_formula": "1.00 × 0.85 ÷ 4",
"derived_symbol_cap": 0.2125,
"exposure": 0.389528,
"exposure_input": {
"available": true,
"current_exposure": 0.389528,
"note": "持仓口径取自模拟账户 state/sim.json；无模拟账户时为 None，2pp 容差带不参与判定并如实登记，target 仍按 档位×波动率 计算。",
"tolerance_engaged": true
},
"full_exposure_base": 1.0,
"held_by_tolerance": true,
"holdings_n": 4,
"lambda": 0.85,
"level": "L3",
"mode": "trim",
"rebalance": {
"abs_gap": 0.010472,
"act": false,
"current": 0.389528,
"direction": "加仓",
"gap": 0.010472,
"reason": "差 1.05% < 容差 2.00% → 抖动，不执行",
"target": 0.4,
"tol": 0.02
},
"tested": true,
"upside_window": {
"coefficient": null,
"enabled": false,
"tested": false,
"trigger": null,
"untested_reason": "老板 2026-12-02 要求预留窗口、之后再做；本轮无信号定义、无系数、无历史验证"
}
}
},
"limits_missing": null,
"no_auto_trade": true,
"note": "读自 quant/d/out/orders_20261203.csv",
"orders": [
{
"amount": 19096.2,
"amount_disp": "19,096.20 元",
"emitted": true,
"name": "华安上证科创板芯片ETF",
"price": 0.927,
"price_disp": "0.927",
"qty": 20600,
"qty_disp": "20,600",
"side": "buy",
"side_label": "买入",
"suppressed_reason": null,
"symbol": "sh588290",
"w_capped": 0.19125,
"w_capped_disp": "0.191"
},
{
"amount": 17841.6,
"amount_disp": "17,841.60 元",
"emitted": true,
"name": "嘉实上证科创板芯片ETF",
"price": 0.944,
"price_disp": "0.944",
"qty": 18900,
"qty_disp": "18,900",
"side": "buy",
"side_label": "买入",
"suppressed_reason": null,
"symbol": "sh588200",
"w_capped": 0.17845019999999998,
"w_capped_disp": "0.178"
}
],
"sells": [],
"sells_note": "读自 quant/d/out/sells_20261203.csv",
"suppressed": [
{
"amount": 1700.4,
"amount_disp": "1,700.40 元",
"emitted": false,
"name": "工银瑞信上证科创板50成份ETF",
"price": 1.417,
"qty": 1200,
"qty_disp": "1,200",
"reason": "below_min_order_amount",
"reason_text": "below_min_order_amount",
"side": "buy",
"suppressed_reason": "below_min_order_amount",
"symbol": "sh588050",
"w_capped": 0.017845020000000007
},
{
"amount": 1750.8000000000002,
"amount_disp": "1,750.80 元",
"emitted": false,
"name": "华夏上证科创板50成份ETF",
"price": 1.459,
"qty": 1200,
"qty_disp": "1,200",
"reason": "below_min_order_amount",
"reason_text": "below_min_order_amount",
"side": "buy",
"suppressed_reason": "below_min_order_amount",
"symbol": "sh588000",
"w_capped": 0.017845020000000007
},
{
"amount": 1711.9,
"amount_disp": "1,711.90 元",
"emitted": false,
"name": "国联安科创ETF",
"price": 0.901,
"qty": 1900,
"qty_disp": "1,900",
"reason": "below_min_order_amount",
"reason_text": "below_min_order_amount",
"side": "buy",
"suppressed_reason": "below_min_order_amount",
"symbol": "sh588180",
"w_capped": 0.017845020000000007
},
{
"amount": 1705.2,
"amount_disp": "1,705.20 元",
"emitted": false,
"name": "华泰柏瑞上证科创板50成份ETF",
"price": 1.421,
"qty": 1200,
"qty_disp": "1,200",
"reason": "below_min_order_amount",
"reason_text": "below_min_order_amount",
"side": "buy",
"suppressed_reason": "below_min_order_amount",
"symbol": "sh588090",
"w_capped": 0.017845020000000007
},
{
"amount": 1742.3000000000002,
"amount_disp": "1,742.30 元",
"emitted": false,
"name": "华夏国证半导体芯片ETF",
"price": 0.917,
"qty": 1900,
"qty_disp": "1,900",
"reason": "below_min_order_amount",
"reason_text": "below_min_order_amount",
"side": "buy",
"suppressed_reason": "below_min_order_amount",
"symbol": "sz159995",
"w_capped": 0.017845020000000007
},
{
"amount": 1730.9,
"amount_disp": "1,730.90 元",
"emitted": false,
"name": "广发国证半导体芯片ETF",
"price": 0.911,
"qty": 1900,
"qty_disp": "1,900",
"reason": "below_min_order_amount",
"reason_text": "below_min_order_amount",
"side": "buy",
"suppressed_reason": "below_min_order_amount",
"symbol": "sz159801",
"w_capped": 0.017845020000000007
},
{
"amount": 1767.0,
"amount_disp": "1,767.00 元",
"emitted": false,
"name": "鹏华国证半导体芯片ETF",
"price": 0.589,
"qty": 3000,
"qty_disp": "3,000",
"reason": "below_min_order_amount",
"reason_text": "below_min_order_amount",
"side": "buy",
"suppressed_reason": "below_min_order_amount",
"symbol": "sz159813",
"w_capped": 0.017845020000000007
},
{
"amount": 1699.1999999999998,
"amount_disp": "1,699.20 元",
"emitted": false,
"name": "易方达上证科创板50ETF",
"price": 1.416,
"qty": 1200,
"qty_disp": "1,200",
"reason": "below_min_order_amount",
"reason_text": "below_min_order_amount",
"side": "buy",
"suppressed_reason": "below_min_order_amount",
"symbol": "sh588080",
"w_capped": 0.017845020000000007
},
{
"amount": 1752.3,
"amount_disp": "1,752.30 元",
"emitted": false,
"name": "工银瑞信国证半导体芯片ETF",
"price": 1.947,
"qty": 900,
"qty_disp": "900",
"reason": "below_min_order_amount",
"reason_text": "below_min_order_amount",
"side": "buy",
"suppressed_reason": "below_min_order_amount",
"symbol": "sz159665",
"w_capped": 0.017845020000000007
},
{
"amount": 1754.0,
"amount_disp": "1,754.00 元",
"emitted": false,
"name": "南方上证科创板新材料ETF",
"price": 0.877,
"qty": 2000,
"qty_disp": "2,000",
"reason": "below_min_order_amount",
"reason_text": "below_min_order_amount",
"side": "buy",
"suppressed_reason": "below_min_order_amount",
"symbol": "sh588160",
"w_capped": 0.017845020000000007
},
{
"amount": 1687.0,
"amount_disp": "1,687.00 元",
"emitted": false,
"name": "鹏华上证科创板50成份增强策略ETF",
"price": 1.687,
"qty": 1000,
"qty_disp": "1,000",
"reason": "below_min_order_amount",
"reason_text": "below_min_order_amount",
"side": "buy",
"suppressed_reason": "below_min_order_amount",
"symbol": "sh588460",
"w_capped": 0.017845020000000007
},
{
"amount": 1766.1,
"amount_disp": "1,766.10 元",
"emitted": false,
"name": "国联安半导体ETF",
"price": 0.841,
"qty": 2100,
"qty_disp": "2,100",
"reason": "below_min_order_amount",
"reason_text": "below_min_order_amount",
"side": "buy",
"suppressed_reason": "below_min_order_amount",
"symbol": "sh512480",
"w_capped": 0.017845020000000007
},
{
"amount": 1708.1000000000001,
"amount_disp": "1,708.10 元",
"emitted": false,
"name": "国泰CES芯片ETF",
"price": 0.899,
"qty": 1900,
"qty_disp": "1,900",
"reason": "below_min_order_amount",
"reason_text": "below_min_order_amount",
"side": "buy",
"suppressed_reason": "below_min_order_amount",
"symbol": "sh512760",
"w_capped": 0.017845020000000007
},
{
"amount": 1753.2,
"amount_disp": "1,753.20 元",
"emitted": false,
"name": "南方上证科创板50成份增强策略ETF",
"price": 1.461,
"qty": 1200,
"qty_disp": "1,200",
"reason": "below_min_order_amount",
"reason_text": "below_min_order_amount",
"side": "buy",
"suppressed_reason": "below_min_order_amount",
"symbol": "sh588370",
"w_capped": 0.017845020000000007
},
{
"amount": 1704.0,
"amount_disp": "1,704.00 元",
"emitted": false,
"name": "博时上证科创板新材料ETF",
"price": 0.852,
"qty": 2000,
"qty_disp": "2,000",
"reason": "below_min_order_amount",
"reason_text": "below_min_order_amount",
"side": "buy",
"suppressed_reason": "below_min_order_amount",
"symbol": "sh588010",
"w_capped": 0.017845020000000007
},
{
"amount": 1692.8999999999999,
"amount_disp": "1,692.90 元",
"emitted": false,
"name": "南方中证500信息技术ETF",
"price": 1.539,
"qty": 1100,
"qty_disp": "1,100",
"reason": "below_min_order_amount",
"reason_text": "below_min_order_amount",
"side": "buy",
"suppressed_reason": "below_min_order_amount",
"symbol": "sh512330",
"w_capped": 0.017845020000000007
},
{
"amount": 1755.0,
"amount_disp": "1,755.00 元",
"emitted": false,
"name": "国泰中证全指通信设备ETF",
"price": 0.45,
"qty": 3900,
"qty_disp": "3,900",
"reason": "below_min_order_amount",
"reason_text": "below_min_order_amount",
"side": "buy",
"suppressed_reason": "below_min_order_amount",
"symbol": "sh515880",
"w_capped": 0.017845020000000007
},
{
"amount": 1772.5,
"amount_disp": "1,772.50 元",
"emitted": false,
"name": "嘉实国证通信ETF",
"price": 0.709,
"qty": 2500,
"qty_disp": "2,500",
"reason": "below_min_order_amount",
"reason_text": "below_min_order_amount",
"side": "buy",
"suppressed_reason": "below_min_order_amount",
"symbol": "sz159695",
"w_capped": 0.017845020000000007
},
{
"amount": 1749.6000000000001,
"amount_disp": "1,749.60 元",
"emitted": false,
"name": "广发国证通信ETF",
"price": 0.648,
"qty": 2700,
"qty_disp": "2,700",
"reason": "below_min_order_amount",
"reason_text": "below_min_order_amount",
"side": "buy",
"suppressed_reason": "below_min_order_amount",
"symbol": "sz159507",
"w_capped": 0.017845020000000007
},
{
"amount": 1772.0,
"amount_disp": "1,772.00 元",
"emitted": false,
"name": "易方达中证信息安全主题ETF",
"price": 0.886,
"qty": 2000,
"qty_disp": "2,000",
"reason": "below_min_order_amount",
"reason_text": "below_min_order_amount",
"side": "buy",
"suppressed_reason": "below_min_order_amount",
"symbol": "sh562920",
"w_capped": 0.017845020000000007
},
{
"amount": 1779.0,
"amount_disp": "1,779.00 元",
"emitted": false,
"name": "华安中证电子50ETF",
"price": 1.186,
"qty": 1500,
"qty_disp": "1,500",
"reason": "below_min_order_amount",
"reason_text": "below_min_order_amount",
"side": "buy",
"suppressed_reason": "below_min_order_amount",
"symbol": "sh515320",
"w_capped": 0.017845020000000007
},
{
"amount": 1643.4,
"amount_disp": "1,643.40 元",
"emitted": false,
"name": "易方达中证银行ETF",
"price": 1.494,
"qty": 1100,
"qty_disp": "1,100",
"reason": "below_min_order_amount",
"reason_text": "below_min_order_amount",
"side": "buy",
"suppressed_reason": "below_min_order_amount",
"symbol": "sh516310",
"w_capped": 0.017845020000000007
},
{
"amount": 1661.4,
"amount_disp": "1,661.40 元",
"emitted": false,
"name": "鹏华中证银行ETF",
"price": 1.846,
"qty": 900,
"qty_disp": "900",
"reason": "below_min_order_amount",
"reason_text": "below_min_order_amount",
"side": "buy",
"suppressed_reason": "below_min_order_amount",
"symbol": "sh512730",
"w_capped": 0.017845020000000007
},
{
"amount": 1772.4,
"amount_disp": "1,772.40 元",
"emitted": false,
"name": "富国中证800银行ETF",
"price": 1.477,
"qty": 1200,
"qty_disp": "1,200",
"reason": "below_min_order_amount",
"reason_text": "below_min_order_amount",
"side": "buy",
"suppressed_reason": "below_min_order_amount",
"symbol": "sz159887",
"w_capped": 0.017845020000000007
},
{
"amount": 1773.9,
"amount_disp": "1,773.90 元",
"emitted": false,
"name": "华宝中证电子50ETF",
"price": 0.657,
"qty": 2700,
"qty_disp": "2,700",
"reason": "below_min_order_amount",
"reason_text": "below_min_order_amount",
"side": "buy",
"suppressed_reason": "below_min_order_amount",
"symbol": "sh515260",
"w_capped": 0.017845020000000007
},
{
"amount": 1683.2,
"amount_disp": "1,683.20 元",
"emitted": false,
"name": "博时中证5G产业50ETF",
"price": 2.104,
"qty": 800,
"qty_disp": "800",
"reason": "below_min_order_amount",
"reason_text": "below_min_order_amount",
"side": "buy",
"suppressed_reason": "below_min_order_amount",
"symbol": "sz159811",
"w_capped": 0.017845020000000007
},
{
"amount": 1738.8,
"amount_disp": "1,738.80 元",
"emitted": false,
"name": "华夏中证银行ETF",
"price": 1.932,
"qty": 900,
"qty_disp": "900",
"reason": "below_min_order_amount",
"reason_text": "below_min_order_amount",
"side": "buy",
"suppressed_reason": "below_min_order_amount",
"symbol": "sh515020",
"w_capped": 0.017845020000000007
},
{
"amount": 1779.8000000000002,
"amount_disp": "1,779.80 元",
"emitted": false,
"name": "天弘中证银行ETF",
"price": 1.618,
"qty": 1100,
"qty_disp": "1,100",
"reason": "below_min_order_amount",
"reason_text": "below_min_order_amount",
"side": "buy",
"suppressed_reason": "below_min_order_amount",
"symbol": "sh515290",
"w_capped": 0.017845020000000007
},
{
"amount": 1643.0,
"amount_disp": "1,643.00 元",
"emitted": false,
"name": "天弘中证电子ETF",
"price": 1.643,
"qty": 1000,
"qty_disp": "1,000",
"reason": "below_min_order_amount",
"reason_text": "below_min_order_amount",
"side": "buy",
"suppressed_reason": "below_min_order_amount",
"symbol": "sz159997",
"w_capped": 0.017845020000000007
},
{
"amount": 1710.0,
"amount_disp": "1,710.00 元",
"emitted": false,
"name": "华宝中证银行ETF",
"price": 0.9,
"qty": 1900,
"qty_disp": "1,900",
"reason": "below_min_order_amount",
"reason_text": "below_min_order_amount",
"side": "buy",
"suppressed_reason": "below_min_order_amount",
"symbol": "sh512800",
"w_capped": 0.017845020000000007
},
{
"amount": 1718.0,
"amount_disp": "1,718.00 元",
"emitted": false,
"name": "银华中证5G通信主题ETF",
"price": 0.859,
"qty": 2000,
"qty_disp": "2,000",
"reason": "below_min_order_amount",
"reason_text": "below_min_order_amount",
"side": "buy",
"suppressed_reason": "below_min_order_amount",
"symbol": "sz159994",
"w_capped": 0.017845020000000007
},
{
"amount": 1762.0,
"amount_disp": "1,762.00 元",
"emitted": false,
"name": "广发中证全指信息技术ETF",
"price": 0.881,
"qty": 2000,
"qty_disp": "2,000",
"reason": "below_min_order_amount",
"reason_text": "below_min_order_amount",
"side": "buy",
"suppressed_reason": "below_min_order_amount",
"symbol": "sz159939",
"w_capped": 0.017845020000000007
},
{
"amount": 1744.9999999999998,
"amount_disp": "1,745.00 元",
"emitted": false,
"name": "华夏中证5G通信主题ETF",
"price": 0.698,
"qty": 2500,
"qty_disp": "2,500",
"reason": "below_min_order_amount",
"reason_text": "below_min_order_amount",
"side": "buy",
"suppressed_reason": "below_min_order_amount",
"symbol": "sh515050",
"w_capped": 0.017845020000000007
},
{
"amount": 1733.6000000000001,
"amount_disp": "1,733.60 元",
"emitted": false,
"name": "银华中证科创创业50ETF",
"price": 0.788,
"qty": 2200,
"qty_disp": "2,200",
"reason": "below_min_order_amount",
"reason_text": "below_min_order_amount",
"side": "buy",
"suppressed_reason": "below_min_order_amount",
"symbol": "sz159782",
"w_capped": 0.017845020000000007
},
{
"amount": 1740.0,
"amount_disp": "1,740.00 元",
"emitted": false,
"name": "华安中证数字经济主题ETF",
"price": 1.45,
"qty": 1200,
"qty_disp": "1,200",
"reason": "below_min_order_amount",
"reason_text": "below_min_order_amount",
"side": "buy",
"suppressed_reason": "below_min_order_amount",
"symbol": "sz159658",
"w_capped": 0.017845020000000007
},
{
"amount": 1716.0,
"amount_disp": "1,716.00 元",
"emitted": false,
"name": "国泰中证科创创业50ETF",
"price": 0.858,
"qty": 2000,
"qty_disp": "2,000",
"reason": "below_min_order_amount",
"reason_text": "below_min_order_amount",
"side": "buy",
"suppressed_reason": "below_min_order_amount",
"symbol": "sh588360",
"w_capped": 0.017845020000000007
},
{
"amount": 1733.6000000000001,
"amount_disp": "1,733.60 元",
"emitted": false,
"name": "华夏中证科创创业50ETF",
"price": 0.788,
"qty": 2200,
"qty_disp": "2,200",
"reason": "below_min_order_amount",
"reason_text": "below_min_order_amount",
"side": "buy",
"suppressed_reason": "below_min_order_amount",
"symbol": "sz159783",
"w_capped": 0.017845020000000007
},
{
"amount": 1760.0,
"amount_disp": "1,760.00 元",
"emitted": false,
"name": "华宝双创龙头ETF",
"price": 0.8,
"qty": 2200,
"qty_disp": "2,200",
"reason": "below_min_order_amount",
"reason_text": "below_min_order_amount",
"side": "buy",
"suppressed_reason": "below_min_order_amount",
"symbol": "sh588330",
"w_capped": 0.017845020000000007
},
{
"amount": 1720.6000000000001,
"amount_disp": "1,720.60 元",
"emitted": false,
"name": "鹏扬中证科创创业50ETF",
"price": 1.229,
"qty": 1400,
"qty_disp": "1,400",
"reason": "below_min_order_amount",
"reason_text": "below_min_order_amount",
"side": "buy",
"suppressed_reason": "below_min_order_amount",
"symbol": "sh588350",
"w_capped": 0.017845020000000007
},
{
"amount": 1711.5,
"amount_disp": "1,711.50 元",
"emitted": false,
"name": "招商中证科创创业50ETF",
"price": 0.815,
"qty": 2100,
"qty_disp": "2,100",
"reason": "below_min_order_amount",
"reason_text": "below_min_order_amount",
"side": "buy",
"suppressed_reason": "below_min_order_amount",
"symbol": "sh588300",
"w_capped": 0.017845020000000007
},
{
"amount": 1718.2,
"amount_disp": "1,718.20 元",
"emitted": false,
"name": "易方达中证科创创业50ETF",
"price": 0.781,
"qty": 2200,
"qty_disp": "2,200",
"reason": "below_min_order_amount",
"reason_text": "below_min_order_amount",
"side": "buy",
"suppressed_reason": "below_min_order_amount",
"symbol": "sz159781",
"w_capped": 0.017845020000000007
},
{
"amount": 1757.8000000000002,
"amount_disp": "1,757.80 元",
"emitted": false,
"name": "嘉实中证科创创业50ETF",
"price": 0.799,
"qty": 2200,
"qty_disp": "2,200",
"reason": "below_min_order_amount",
"reason_text": "below_min_order_amount",
"side": "buy",
"suppressed_reason": "below_min_order_amount",
"symbol": "sh588400",
"w_capped": 0.017845020000000007
},
{
"amount": 1760.0,
"amount_disp": "1,760.00 元",
"emitted": false,
"name": "富国中证科创创业50ETF",
"price": 0.8,
"qty": 2200,
"qty_disp": "2,200",
"reason": "below_min_order_amount",
"reason_text": "below_min_order_amount",
"side": "buy",
"suppressed_reason": "below_min_order_amount",
"symbol": "sh588380",
"w_capped": 0.017845020000000007
},
{
"amount": 1722.6000000000001,
"amount_disp": "1,722.60 元",
"emitted": false,
"name": "南方中证科创创业50ETF",
"price": 0.783,
"qty": 2200,
"qty_disp": "2,200",
"reason": "below_min_order_amount",
"reason_text": "below_min_order_amount",
"side": "buy",
"suppressed_reason": "below_min_order_amount",
"symbol": "sz159780",
"w_capped": 0.017845020000000007
},
{
"amount": 1728.0,
"amount_disp": "1,728.00 元",
"emitted": false,
"name": "建信沪深300红利ETF",
"price": 1.728,
"qty": 1000,
"qty_disp": "1,000",
"reason": "below_min_order_amount",
"reason_text": "below_min_order_amount",
"side": "buy",
"suppressed_reason": "below_min_order_amount",
"symbol": "sh512530",
"w_capped": 0.017845020000000007
},
{
"amount": 1677.6,
"amount_disp": "1,677.60 元",
"emitted": false,
"name": "国泰中证全指家用电器ETF",
"price": 1.398,
"qty": 1200,
"qty_disp": "1,200",
"reason": "below_min_order_amount",
"reason_text": "below_min_order_amount",
"side": "buy",
"suppressed_reason": "below_min_order_amount",
"symbol": "sz159996",
"w_capped": 0.017845020000000007
},
{
"amount": 1751.3999999999999,
"amount_disp": "1,751.40 元",
"emitted": false,
"name": "广发中证科创创业50增强策略ETF",
"price": 1.251,
"qty": 1400,
"qty_disp": "1,400",
"reason": "below_min_order_amount",
"reason_text": "below_min_order_amount",
"side": "buy",
"suppressed_reason": "below_min_order_amount",
"symbol": "sh588320",
"w_capped": 0.017845020000000007
},
{
"amount": 1524.5,
"amount_disp": "1,524.50 元",
"emitted": false,
"name": "上证金融地产发起式ETF",
"price": 3.049,
"qty": 500,
"qty_disp": "500",
"reason": "below_min_order_amount",
"reason_text": "below_min_order_amount",
"side": "buy",
"suppressed_reason": "below_min_order_amount",
"symbol": "sh510650",
"w_capped": 0.017845020000000007
},
{
"amount": 1675.5,
"amount_disp": "1,675.50 元",
"emitted": false,
"name": "上证180价值ETF",
"price": 1.117,
"qty": 1500,
"qty_disp": "1,500",
"reason": "below_min_order_amount",
"reason_text": "below_min_order_amount",
"side": "buy",
"suppressed_reason": "below_min_order_amount",
"symbol": "sh510030",
"w_capped": 0.017845020000000007
},
{
"amount": 1700.8,
"amount_disp": "1,700.80 元",
"emitted": false,
"name": "工银中证科技龙头ETF",
"price": 1.063,
"qty": 1600,
"qty_disp": "1,600",
"reason": "below_min_order_amount",
"reason_text": "below_min_order_amount",
"side": "buy",
"suppressed_reason": "below_min_order_amount",
"symbol": "sh516050",
"w_capped": 0.017845020000000007
},
{
"amount": 1762.2,
"amount_disp": "1,762.20 元",
"emitted": false,
"name": "华宝中证科技龙头ETF",
"price": 0.979,
"qty": 1800,
"qty_disp": "1,800",
"reason": "below_min_order_amount",
"reason_text": "below_min_order_amount",
"side": "buy",
"suppressed_reason": "below_min_order_amount",
"symbol": "sh515000",
"w_capped": 0.017845020000000007
},
{
"amount": 1733.2,
"amount_disp": "1,733.20 元",
"emitted": false,
"name": "华泰柏瑞中证红利低波动ETF",
"price": 1.238,
"qty": 1400,
"qty_disp": "1,400",
"reason": "below_min_order_amount",
"reason_text": "below_min_order_amount",
"side": "buy",
"suppressed_reason": "below_min_order_amount",
"symbol": "sh512890",
"w_capped": 0.017845020000000007
},
{
"amount": 1635.0,
"amount_disp": "1,635.00 元",
"emitted": false,
"name": "工银上证央企ETF",
"price": 2.725,
"qty": 600,
"qty_disp": "600",
"reason": "below_min_order_amount",
"reason_text": "below_min_order_amount",
"side": "buy",
"suppressed_reason": "below_min_order_amount",
"symbol": "sh510060",
"w_capped": 0.017845020000000007
},
{
"amount": 1742.4,
"amount_disp": "1,742.40 元",
"emitted": false,
"name": "华宝中证智能制造ETF",
"price": 0.792,
"qty": 2200,
"qty_disp": "2,200",
"reason": "below_min_order_amount",
"reason_text": "below_min_order_amount",
"side": "buy",
"suppressed_reason": "below_min_order_amount",
"symbol": "sh516800",
"w_capped": 0.017845020000000007
},
{
"amount": 1721.9999999999998,
"amount_disp": "1,722.00 元",
"emitted": false,
"name": "富国中证消费50ETF",
"price": 1.148,
"qty": 1500,
"qty_disp": "1,500",
"reason": "below_min_order_amount",
"reason_text": "below_min_order_amount",
"side": "buy",
"suppressed_reason": "below_min_order_amount",
"symbol": "sh515650",
"w_capped": 0.017845020000000007
},
{
"amount": 1495.5,
"amount_disp": "1,495.50 元",
"emitted": false,
"name": "国投瑞银金融地产ETF",
"price": 2.991,
"qty": 500,
"qty_disp": "500",
"reason": "below_min_order_amount",
"reason_text": "below_min_order_amount",
"side": "buy",
"suppressed_reason": "below_min_order_amount",
"symbol": "sz159933",
"w_capped": 0.017845020000000007
},
{
"amount": 1767.0,
"amount_disp": "1,767.00 元",
"emitted": false,
"name": "国联安中证消费50ETF",
"price": 0.93,
"qty": 1900,
"qty_disp": "1,900",
"reason": "below_min_order_amount",
"reason_text": "below_min_order_amount",
"side": "buy",
"suppressed_reason": "below_min_order_amount",
"symbol": "sz159670",
"w_capped": 0.017845020000000007
},
{
"amount": 1713.8,
"amount_disp": "1,713.80 元",
"emitted": false,
"name": "华夏中证人工智能主题ETF",
"price": 0.902,
"qty": 1900,
"qty_disp": "1,900",
"reason": "below_min_order_amount",
"reason_text": "below_min_order_amount",
"side": "buy",
"suppressed_reason": "below_min_order_amount",
"symbol": "sh515070",
"w_capped": 0.017845020000000007
},
{
"amount": 1705.2,
"amount_disp": "1,705.20 元",
"emitted": false,
"name": "嘉实中证金融地产ETF",
"price": 2.436,
"qty": 700,
"qty_disp": "700",
"reason": "below_min_order_amount",
"reason_text": "below_min_order_amount",
"side": "buy",
"suppressed_reason": "below_min_order_amount",
"symbol": "sh512640",
"w_capped": 0.017845020000000007
},
{
"amount": 1709.3999999999999,
"amount_disp": "1,709.40 元",
"emitted": false,
"name": "华富中证人工智能产业ETF",
"price": 0.814,
"qty": 2100,
"qty_disp": "2,100",
"reason": "below_min_order_amount",
"reason_text": "below_min_order_amount",
"side": "buy",
"suppressed_reason": "below_min_order_amount",
"symbol": "sh515980",
"w_capped": 0.017845020000000007
},
{
"amount": 1701.9,
"amount_disp": "1,701.90 元",
"emitted": false,
"name": "华夏战略新兴成指ETF",
"price": 1.891,
"qty": 900,
"qty_disp": "900",
"reason": "below_min_order_amount",
"reason_text": "below_min_order_amount",
"side": "buy",
"suppressed_reason": "below_min_order_amount",
"symbol": "sh512770",
"w_capped": 0.017845020000000007
},
{
"amount": 1712.4,
"amount_disp": "1,712.40 元",
"emitted": false,
"name": "易方达中证人工智能主题ETF",
"price": 1.427,
"qty": 1200,
"qty_disp": "1,200",
"reason": "below_min_order_amount",
"reason_text": "below_min_order_amount",
"side": "buy",
"suppressed_reason": "below_min_order_amount",
"symbol": "sz159819",
"w_capped": 0.017845020000000007
},
{
"amount": 1770.6000000000001,
"amount_disp": "1,770.60 元",
"emitted": false,
"name": "银华沪深300价值ETF",
"price": 1.362,
"qty": 1300,
"qty_disp": "1,300",
"reason": "below_min_order_amount",
"reason_text": "below_min_order_amount",
"side": "buy",
"suppressed_reason": "below_min_order_amount",
"symbol": "sh562320",
"w_capped": 0.017845020000000007
},
{
"amount": 1759.8,
"amount_disp": "1,759.80 元",
"emitted": false,
"name": "申万菱信沪深300价值ETF",
"price": 1.257,
"qty": 1400,
"qty_disp": "1,400",
"reason": "below_min_order_amount",
"reason_text": "below_min_order_amount",
"side": "buy",
"suppressed_reason": "below_min_order_amount",
"symbol": "sh560330",
"w_capped": 0.017845020000000007
},
{
"amount": 1755.0000000000002,
"amount_disp": "1,755.00 元",
"emitted": false,
"name": "易方达中证软件服务ETF",
"price": 0.675,
"qty": 2600,
"qty_disp": "2,600",
"reason": "below_min_order_amount",
"reason_text": "below_min_order_amount",
"side": "buy",
"suppressed_reason": "below_min_order_amount",
"symbol": "sh562930",
"w_capped": 0.017845020000000007
},
{
"amount": 1684.8,
"amount_disp": "1,684.80 元",
"emitted": false,
"name": "博时上证50ETF",
"price": 4.212,
"qty": 400,
"qty_disp": "400",
"reason": "below_min_order_amount",
"reason_text": "below_min_order_amount",
"side": "buy",
"suppressed_reason": "below_min_order_amount",
"symbol": "sh510710",
"w_capped": 0.017845020000000007
},
{
"amount": 1713.6,
"amount_disp": "1,713.60 元",
"emitted": false,
"name": "汇添富中证金融地产ETF",
"price": 1.904,
"qty": 900,
"qty_disp": "900",
"reason": "below_min_order_amount",
"reason_text": "below_min_order_amount",
"side": "buy",
"suppressed_reason": "below_min_order_amount",
"symbol": "sz159931",
"w_capped": 0.017845020000000007
},
{
"amount": 1640.0,
"amount_disp": "1,640.00 元",
"emitted": false,
"name": "国联央视财经50ETF",
"price": 1.64,
"qty": 1000,
"qty_disp": "1,000",
"reason": "below_min_order_amount",
"reason_text": "below_min_order_amount",
"side": "buy",
"suppressed_reason": "below_min_order_amount",
"symbol": "sz159965",
"w_capped": 0.017845020000000007
},
{
"amount": 1718.2,
"amount_disp": "1,718.20 元",
"emitted": false,
"name": "银华中证央企结构调整ETF",
"price": 1.562,
"qty": 1100,
"qty_disp": "1,100",
"reason": "below_min_order_amount",
"reason_text": "below_min_order_amount",
"side": "buy",
"suppressed_reason": "below_min_order_amount",
"symbol": "sz159959",
"w_capped": 0.017845020000000007
},
{
"amount": 1752.0,
"amount_disp": "1,752.00 元",
"emitted": false,
"name": "华宝中证金融科技主题ETF",
"price": 0.584,
"qty": 3000,
"qty_disp": "3,000",
"reason": "below_min_order_amount",
"reason_text": "below_min_order_amount",
"side": "buy",
"suppressed_reason": "below_min_order_amount",
"symbol": "sz159851",
"w_capped": 0.017845020000000007
},
{
"amount": 1508.0,
"amount_disp": "1,508.00 元",
"emitted": false,
"name": "申万菱信上证50ETF",
"price": 3.77,
"qty": 400,
"qty_disp": "400",
"reason": "below_min_order_amount",
"reason_text": "below_min_order_amount",
"side": "buy",
"suppressed_reason": "below_min_order_amount",
"symbol": "sh510600",
"w_capped": 0.017845020000000007
},
{
"amount": 1771.9,
"amount_disp": "1,771.90 元",
"emitted": false,
"name": "建信上证50ETF",
"price": 1.363,
"qty": 1300,
"qty_disp": "1,300",
"reason": "below_min_order_amount",
"reason_text": "below_min_order_amount",
"side": "buy",
"suppressed_reason": "below_min_order_amount",
"symbol": "sh510800",
"w_capped": 0.017845020000000007
},
{
"amount": 1550.5,
"amount_disp": "1,550.50 元",
"emitted": false,
"name": "万家上证50ETF",
"price": 3.101,
"qty": 500,
"qty_disp": "500",
"reason": "below_min_order_amount",
"reason_text": "below_min_order_amount",
"side": "buy",
"suppressed_reason": "below_min_order_amount",
"symbol": "sh510680",
"w_capped": 0.017845020000000007
},
{
"amount": 1741.5,
"amount_disp": "1,741.50 元",
"emitted": false,
"name": "嘉实中证软件服务ETF",
"price": 0.645,
"qty": 2700,
"qty_disp": "2,700",
"reason": "below_min_order_amount",
"reason_text": "below_min_order_amount",
"side": "buy",
"suppressed_reason": "below_min_order_amount",
"symbol": "sz159852",
"w_capped": 0.017845020000000007
},
{
"amount": 1725.6,
"amount_disp": "1,725.60 元",
"emitted": false,
"name": "华夏中证央企ETF",
"price": 1.438,
"qty": 1200,
"qty_disp": "1,200",
"reason": "below_min_order_amount",
"reason_text": "below_min_order_amount",
"side": "buy",
"suppressed_reason": "below_min_order_amount",
"symbol": "sh512950",
"w_capped": 0.017845020000000007
},
{
"amount": 1729.0000000000002,
"amount_disp": "1,729.00 元",
"emitted": false,
"name": "广发中证全指金融地产ETF",
"price": 1.235,
"qty": 1400,
"qty_disp": "1,400",
"reason": "below_min_order_amount",
"reason_text": "below_min_order_amount",
"side": "buy",
"suppressed_reason": "below_min_order_amount",
"symbol": "sz159940",
"w_capped": 0.017845020000000007
},
{
"amount": 1742.0,
"amount_disp": "1,742.00 元",
"emitted": false,
"name": "工银瑞信上证50ETF",
"price": 3.484,
"qty": 500,
"qty_disp": "500",
"reason": "below_min_order_amount",
"reason_text": "below_min_order_amount",
"side": "buy",
"suppressed_reason": "below_min_order_amount",
"symbol": "sh510850",
"w_capped": 0.017845020000000007
},
{
"amount": 1715.8,
"amount_disp": "1,715.80 元",
"emitted": false,
"name": "易方达中证科技50ETF",
"price": 0.746,
"qty": 2300,
"qty_disp": "2,300",
"reason": "below_min_order_amount",
"reason_text": "below_min_order_amount",
"side": "buy",
"suppressed_reason": "below_min_order_amount",
"symbol": "sz159807",
"w_capped": 0.017845020000000007
},
{
"amount": 1783.6000000000001,
"amount_disp": "1,783.60 元",
"emitted": false,
"name": "工银瑞信深证物联网50ETF",
"price": 1.372,
"qty": 1300,
"qty_disp": "1,300",
"reason": "below_min_order_amount",
"reason_text": "below_min_order_amount",
"side": "buy",
"suppressed_reason": "below_min_order_amount",
"symbol": "sz159709",
"w_capped": 0.017845020000000007
},
{
"amount": 1678.8,
"amount_disp": "1,678.80 元",
"emitted": false,
"name": "华安上证50ETF",
"price": 4.197,
"qty": 400,
"qty_disp": "400",
"reason": "below_min_order_amount",
"reason_text": "below_min_order_amount",
"side": "buy",
"suppressed_reason": "below_min_order_amount",
"symbol": "sh510190",
"w_capped": 0.017845020000000007
},
{
"amount": 1779.3999999999999,
"amount_disp": "1,779.40 元",
"emitted": false,
"name": "招商国证食品饮料ETF",
"price": 0.574,
"qty": 3100,
"qty_disp": "3,100",
"reason": "below_min_order_amount",
"reason_text": "below_min_order_amount",
"side": "buy",
"suppressed_reason": "below_min_order_amount",
"symbol": "sz159843",
"w_capped": 0.017845020000000007
},
{
"amount": 1756.8,
"amount_disp": "1,756.80 元",
"emitted": false,
"name": "易方达中证云计算与大数据主题ETF",
"price": 1.464,
"qty": 1200,
"qty_disp": "1,200",
"reason": "below_min_order_amount",
"reason_text": "below_min_order_amount",
"side": "buy",
"suppressed_reason": "below_min_order_amount",
"symbol": "sh516510",
"w_capped": 0.017845020000000007
},
{
"amount": 1762.2,
"amount_disp": "1,762.20 元",
"emitted": false,
"name": "招商深证TMT50ETF",
"price": 0.979,
"qty": 1800,
"qty_disp": "1,800",
"reason": "below_min_order_amount",
"reason_text": "below_min_order_amount",
"side": "buy",
"suppressed_reason": "below_min_order_amount",
"symbol": "sz159909",
"w_capped": 0.017845020000000007
},
{
"amount": 1655.4999999999998,
"amount_disp": "1,655.50 元",
"emitted": false,
"name": "招商中证云计算ETF",
"price": 1.505,
"qty": 1100,
"qty_disp": "1,100",
"reason": "below_min_order_amount",
"reason_text": "below_min_order_amount",
"side": "buy",
"suppressed_reason": "below_min_order_amount",
"symbol": "sz159890",
"w_capped": 0.017845020000000007
},
{
"amount": 1630.8,
"amount_disp": "1,630.80 元",
"emitted": false,
"name": "浙商汇金中证浙江凤凰行动50ETF",
"price": 2.718,
"qty": 600,
"qty_disp": "600",
"reason": "below_min_order_amount",
"reason_text": "below_min_order_amount",
"side": "buy",
"suppressed_reason": "below_min_order_amount",
"symbol": "sh512190",
"w_capped": 0.017845020000000007
},
{
"amount": 1781.6000000000001,
"amount_disp": "1,781.60 元",
"emitted": false,
"name": "华安中证申万食品饮料ETF",
"price": 0.524,
"qty": 3400,
"qty_disp": "3,400",
"reason": "below_min_order_amount",
"reason_text": "below_min_order_amount",
"side": "buy",
"suppressed_reason": "below_min_order_amount",
"symbol": "sh516900",
"w_capped": 0.017845020000000007
},
{
"amount": 1533.2,
"amount_disp": "1,533.20 元",
"emitted": false,
"name": "博时上证超大盘ETF",
"price": 3.833,
"qty": 400,
"qty_disp": "400",
"reason": "below_min_order_amount",
"reason_text": "below_min_order_amount",
"side": "buy",
"suppressed_reason": "below_min_order_amount",
"symbol": "sh510020",
"w_capped": 0.017845020000000007
},
{
"amount": 1367.2,
"amount_disp": "1,367.20 元",
"emitted": false,
"name": "易方达上证中盘ETF",
"price": 6.836,
"qty": 200,
"qty_disp": "200",
"reason": "below_min_order_amount",
"reason_text": "below_min_order_amount",
"side": "buy",
"suppressed_reason": "below_min_order_amount",
"symbol": "sh510130",
"w_capped": 0.017845020000000007
},
{
"amount": 1782.0000000000002,
"amount_disp": "1,782.00 元",
"emitted": false,
"name": "嘉实中证锐联基本面50ETF",
"price": 1.485,
"qty": 1200,
"qty_disp": "1,200",
"reason": "below_min_order_amount",
"reason_text": "below_min_order_amount",
"side": "buy",
"suppressed_reason": "below_min_order_amount",
"symbol": "sh512750",
"w_capped": 0.017845020000000007
},
{
"amount": 1735.8000000000002,
"amount_disp": "1,735.80 元",
"emitted": false,
"name": "华宝中证细分食品饮料产业主题ETF",
"price": 0.526,
"qty": 3300,
"qty_disp": "3,300",
"reason": "below_min_order_amount",
"reason_text": "below_min_order_amount",
"side": "buy",
"suppressed_reason": "below_min_order_amount",
"symbol": "sh515710",
"w_capped": 0.017845020000000007
},
{
"amount": 1709.9999999999998,
"amount_disp": "1,710.00 元",
"emitted": false,
"name": "富国中证绿色电力ETF",
"price": 1.14,
"qty": 1500,
"qty_disp": "1,500",
"reason": "below_min_order_amount",
"reason_text": "below_min_order_amount",
"side": "buy",
"suppressed_reason": "below_min_order_amount",
"symbol": "sh561170",
"w_capped": 0.017845020000000007
},
{
"amount": 1697.9999999999998,
"amount_disp": "1,698.00 元",
"emitted": false,
"name": "华夏中证绿色电力ETF",
"price": 1.132,
"qty": 1500,
"qty_disp": "1,500",
"reason": "below_min_order_amount",
"reason_text": "below_min_order_amount",
"side": "buy",
"suppressed_reason": "below_min_order_amount",
"symbol": "sh562550",
"w_capped": 0.017845020000000007
},
{
"amount": 1703.9999999999998,
"amount_disp": "1,704.00 元",
"emitted": false,
"name": "易方达中证绿色电力ETF",
"price": 1.136,
"qty": 1500,
"qty_disp": "1,500",
"reason": "below_min_order_amount",
"reason_text": "below_min_order_amount",
"side": "buy",
"suppressed_reason": "below_min_order_amount",
"symbol": "sh562960",
"w_capped": 0.017845020000000007
},
{
"amount": 1652.2,
"amount_disp": "1,652.20 元",
"emitted": false,
"name": "中银上证国企100ETF",
"price": 1.502,
"qty": 1100,
"qty_disp": "1,100",
"reason": "below_min_order_amount",
"reason_text": "below_min_order_amount",
"side": "buy",
"suppressed_reason": "below_min_order_amount",
"symbol": "sh510270",
"w_capped": 0.017845020000000007
},
{
"amount": 1771.2,
"amount_disp": "1,771.20 元",
"emitted": false,
"name": "华夏中证细分食品饮料产业主题ETF",
"price": 0.492,
"qty": 3600,
"qty_disp": "3,600",
"reason": "below_min_order_amount",
"reason_text": "below_min_order_amount",
"side": "buy",
"suppressed_reason": "below_min_order_amount",
"symbol": "sh515170",
"w_capped": 0.017845020000000007
},
{
"amount": 1704.0,
"amount_disp": "1,704.00 元",
"emitted": false,
"name": "华夏消费ETF",
"price": 0.852,
"qty": 2000,
"qty_disp": "2,000",
"reason": "below_min_order_amount",
"reason_text": "below_min_order_amount",
"side": "buy",
"suppressed_reason": "below_min_order_amount",
"symbol": "sh510630",
"w_capped": 0.017845020000000007
},
{
"amount": 1726.4,
"amount_disp": "1,726.40 元",
"emitted": false,
"name": "博时主要消费ETF",
"price": 0.664,
"qty": 2600,
"qty_disp": "2,600",
"reason": "below_min_order_amount",
"reason_text": "below_min_order_amount",
"side": "buy",
"suppressed_reason": "below_min_order_amount",
"symbol": "sz159672",
"w_capped": 0.017845020000000007
},
{
"amount": 1780.9,
"amount_disp": "1,780.90 元",
"emitted": false,
"name": "嘉实富时中国A50ETF",
"price": 1.619,
"qty": 1100,
"qty_disp": "1,100",
"reason": "below_min_order_amount",
"reason_text": "below_min_order_amount",
"side": "buy",
"suppressed_reason": "below_min_order_amount",
"symbol": "sh512550",
"w_capped": 0.017845020000000007
},
{
"amount": 1685.0,
"amount_disp": "1,685.00 元",
"emitted": false,
"name": "富时中国A50ETF",
"price": 1.685,
"qty": 1000,
"qty_disp": "1,000",
"reason": "below_min_order_amount",
"reason_text": "below_min_order_amount",
"side": "buy",
"suppressed_reason": "below_min_order_amount",
"symbol": "sh512150",
"w_capped": 0.017845020000000007
},
{
"amount": 1739.2,
"amount_disp": "1,739.20 元",
"emitted": false,
"name": "南方中证全指电力公用事业ETF",
"price": 1.087,
"qty": 1600,
"qty_disp": "1,600",
"reason": "below_min_order_amount",
"reason_text": "below_min_order_amount",
"side": "buy",
"suppressed_reason": "below_min_order_amount",
"symbol": "sh560580",
"w_capped": 0.017845020000000007
},
{
"amount": 1707.2,
"amount_disp": "1,707.20 元",
"emitted": false,
"name": "华夏中证机床ETF",
"price": 0.776,
"qty": 2200,
"qty_disp": "2,200",
"reason": "below_min_order_amount",
"reason_text": "below_min_order_amount",
"side": "buy",
"suppressed_reason": "below_min_order_amount",
"symbol": "sz159663",
"w_capped": 0.017845020000000007
},
{
"amount": 1782.5,
"amount_disp": "1,782.50 元",
"emitted": false,
"name": "广发中证主要消费ETF",
"price": 0.775,
"qty": 2300,
"qty_disp": "2,300",
"reason": "below_min_order_amount",
"reason_text": "below_min_order_amount",
"side": "buy",
"suppressed_reason": "below_min_order_amount",
"symbol": "sh560680",
"w_capped": 0.017845020000000007
},
{
"amount": 1753.0,
"amount_disp": "1,753.00 元",
"emitted": false,
"name": "交银上证180公司治理ETF",
"price": 1.753,
"qty": 1000,
"qty_disp": "1,000",
"reason": "below_min_order_amount",
"reason_text": "below_min_order_amount",
"side": "buy",
"suppressed_reason": "below_min_order_amount",
"symbol": "sh510010",
"w_capped": 0.017845020000000007
},
{
"amount": 1672.0,
"amount_disp": "1,672.00 元",
"emitted": false,
"name": "汇添富中证能源ETF",
"price": 1.672,
"qty": 1000,
"qty_disp": "1,000",
"reason": "below_min_order_amount",
"reason_text": "below_min_order_amount",
"side": "buy",
"suppressed_reason": "below_min_order_amount",
"symbol": "sz159930",
"w_capped": 0.017845020000000007
},
{
"amount": 1723.4,
"amount_disp": "1,723.40 元",
"emitted": false,
"name": "摩根MSCI中国A股ETF",
"price": 1.231,
"qty": 1400,
"qty_disp": "1,400",
"reason": "below_min_order_amount",
"reason_text": "below_min_order_amount",
"side": "buy",
"suppressed_reason": "below_min_order_amount",
"symbol": "sh515770",
"w_capped": 0.017845020000000007
},
{
"amount": 1725.4999999999998,
"amount_disp": "1,725.50 元",
"emitted": false,
"name": "博时智能消费ETF",
"price": 1.015,
"qty": 1700,
"qty_disp": "1,700",
"reason": "below_min_order_amount",
"reason_text": "below_min_order_amount",
"side": "buy",
"suppressed_reason": "below_min_order_amount",
"symbol": "sh515920",
"w_capped": 0.017845020000000007
},
{
"amount": 1754.5,
"amount_disp": "1,754.50 元",
"emitted": false,
"name": "嘉实中证主要消费ETF",
"price": 0.605,
"qty": 2900,
"qty_disp": "2,900",
"reason": "below_min_order_amount",
"reason_text": "below_min_order_amount",
"side": "buy",
"suppressed_reason": "below_min_order_amount",
"symbol": "sh512600",
"w_capped": 0.017845020000000007
},
{
"amount": 1768.8000000000002,
"amount_disp": "1,768.80 元",
"emitted": false,
"name": "博时央企创新驱动ETF",
"price": 1.608,
"qty": 1100,
"qty_disp": "1,100",
"reason": "below_min_order_amount",
"reason_text": "below_min_order_amount",
"side": "buy",
"suppressed_reason": "below_min_order_amount",
"symbol": "sh515900",
"w_capped": 0.017845020000000007
},
{
"amount": 1768.8000000000002,
"amount_disp": "1,768.80 元",
"emitted": false,
"name": "华宝大数据ETF",
"price": 0.804,
"qty": 2200,
"qty_disp": "2,200",
"reason": "below_min_order_amount",
"reason_text": "below_min_order_amount",
"side": "buy",
"suppressed_reason": "below_min_order_amount",
"symbol": "sh516700",
"w_capped": 0.017845020000000007
},
{
"amount": 1775.6000000000001,
"amount_disp": "1,775.60 元",
"emitted": false,
"name": "富国中证大数据产业ETF",
"price": 0.772,
"qty": 2300,
"qty_disp": "2,300",
"reason": "below_min_order_amount",
"reason_text": "below_min_order_amount",
"side": "buy",
"suppressed_reason": "below_min_order_amount",
"symbol": "sh515400",
"w_capped": 0.017845020000000007
},
{
"amount": 1634.0,
"amount_disp": "1,634.00 元",
"emitted": false,
"name": "嘉实央企创新驱动ETF",
"price": 1.634,
"qty": 1000,
"qty_disp": "1,000",
"reason": "below_min_order_amount",
"reason_text": "below_min_order_amount",
"side": "buy",
"suppressed_reason": "below_min_order_amount",
"symbol": "sh515680",
"w_capped": 0.017845020000000007
},
{
"amount": 1757.5,
"amount_disp": "1,757.50 元",
"emitted": false,
"name": "汇添富中证主要消费ETF",
"price": 0.703,
"qty": 2500,
"qty_disp": "2,500",
"reason": "below_min_order_amount",
"reason_text": "below_min_order_amount",
"side": "buy",
"suppressed_reason": "below_min_order_amount",
"symbol": "sz159928",
"w_capped": 0.017845020000000007
},
{
"amount": 1747.6000000000001,
"amount_disp": "1,747.60 元",
"emitted": false,
"name": "国泰中证机床ETF",
"price": 0.514,
"qty": 3400,
"qty_disp": "3,400",
"reason": "below_min_order_amount",
"reason_text": "below_min_order_amount",
"side": "buy",
"suppressed_reason": "below_min_order_amount",
"symbol": "sz159667",
"w_capped": 0.017845020000000007
},
{
"amount": 1739.4,
"amount_disp": "1,739.40 元",
"emitted": false,
"name": "南方中证主要消费ETF",
"price": 0.669,
"qty": 2600,
"qty_disp": "2,600",
"reason": "below_min_order_amount",
"reason_text": "below_min_order_amount",
"side": "buy",
"suppressed_reason": "below_min_order_amount",
"symbol": "sz159689",
"w_capped": 0.017845020000000007
},
{
"amount": 1696.6,
"amount_disp": "1,696.60 元",
"emitted": false,
"name": "工银瑞信中证180ESGETF",
"price": 0.998,
"qty": 1700,
"qty_disp": "1,700",
"reason": "below_min_order_amount",
"reason_text": "below_min_order_amount",
"side": "buy",
"suppressed_reason": "below_min_order_amount",
"symbol": "sh510990",
"w_capped": 0.017845020000000007
},
{
"amount": 1731.0,
"amount_disp": "1,731.00 元",
"emitted": false,
"name": "富国央企创新ETF",
"price": 1.731,
"qty": 1000,
"qty_disp": "1,000",
"reason": "below_min_order_amount",
"reason_text": "below_min_order_amount",
"side": "buy",
"suppressed_reason": "below_min_order_amount",
"symbol": "sz159974",
"w_capped": 0.017845020000000007
},
{
"amount": 1623.0,
"amount_disp": "1,623.00 元",
"emitted": false,
"name": "广发中证央企创新驱动ETF",
"price": 1.623,
"qty": 1000,
"qty_disp": "1,000",
"reason": "below_min_order_amount",
"reason_text": "below_min_order_amount",
"side": "buy",
"suppressed_reason": "below_min_order_amount",
"symbol": "sh515600",
"w_capped": 0.017845020000000007
},
{
"amount": 1782.8999999999999,
"amount_disp": "1,782.90 元",
"emitted": false,
"name": "华夏中证大数据产业ETF",
"price": 0.849,
"qty": 2100,
"qty_disp": "2,100",
"reason": "below_min_order_amount",
"reason_text": "below_min_order_amount",
"side": "buy",
"suppressed_reason": "below_min_order_amount",
"symbol": "sh516000",
"w_capped": 0.017845020000000007
},
{
"amount": 1752.0,
"amount_disp": "1,752.00 元",
"emitted": false,
"name": "国泰国证绿色电力ETF",
"price": 1.095,
"qty": 1600,
"qty_disp": "1,600",
"reason": "below_min_order_amount",
"reason_text": "below_min_order_amount",
"side": "buy",
"suppressed_reason": "below_min_order_amount",
"symbol": "sz159669",
"w_capped": 0.017845020000000007
},
{
"amount": 1677.2,
"amount_disp": "1,677.20 元",
"emitted": false,
"name": "华安沪深300增强策略ETF",
"price": 1.198,
"qty": 1400,
"qty_disp": "1,400",
"reason": "below_min_order_amount",
"reason_text": "below_min_order_amount",
"side": "buy",
"suppressed_reason": "below_min_order_amount",
"symbol": "sh561000",
"w_capped": 0.017845020000000007
},
{
"amount": 1706.3999999999999,
"amount_disp": "1,706.40 元",
"emitted": false,
"name": "招商MSCI中国A股国际通ETF",
"price": 1.422,
"qty": 1200,
"qty_disp": "1,200",
"reason": "below_min_order_amount",
"reason_text": "below_min_order_amount",
"side": "buy",
"suppressed_reason": "below_min_order_amount",
"symbol": "sh515160",
"w_capped": 0.017845020000000007
},
{
"amount": 1611.8999999999999,
"amount_disp": "1,611.90 元",
"emitted": false,
"name": "华夏MSCI中国A股国际通ETF",
"price": 1.791,
"qty": 900,
"qty_disp": "900",
"reason": "below_min_order_amount",
"reason_text": "below_min_order_amount",
"side": "buy",
"suppressed_reason": "below_min_order_amount",
"symbol": "sh512990",
"w_capped": 0.017845020000000007
},
{
"amount": 1761.0,
"amount_disp": "1,761.00 元",
"emitted": false,
"name": "中金MSCI中国A股国际质量ETF",
"price": 0.587,
"qty": 3000,
"qty_disp": "3,000",
"reason": "below_min_order_amount",
"reason_text": "below_min_order_amount",
"side": "buy",
"suppressed_reason": "below_min_order_amount",
"symbol": "sh515910",
"w_capped": 0.017845020000000007
},
{
"amount": 1780.8,
"amount_disp": "1,780.80 元",
"emitted": false,
"name": "天弘中证计算机主题ETF",
"price": 0.848,
"qty": 2100,
"qty_disp": "2,100",
"reason": "below_min_order_amount",
"reason_text": "below_min_order_amount",
"side": "buy",
"suppressed_reason": "below_min_order_amount",
"symbol": "sz159998",
"w_capped": 0.017845020000000007
},
{
"amount": 1749.0,
"amount_disp": "1,749.00 元",
"emitted": false,
"name": "易方达MSCI中国A股国际通ETF",
"price": 1.749,
"qty": 1000,
"qty_disp": "1,000",
"reason": "below_min_order_amount",
"reason_text": "below_min_order_amount",
"side": "buy",
"suppressed_reason": "below_min_order_amount",
"symbol": "sh512090",
"w_capped": 0.017845020000000007
},
{
"amount": 1684.8,
"amount_disp": "1,684.80 元",
"emitted": false,
"name": "银华MSCI中国A股ETF",
"price": 1.404,
"qty": 1200,
"qty_disp": "1,200",
"reason": "below_min_order_amount",
"reason_text": "below_min_order_amount",
"side": "buy",
"suppressed_reason": "below_min_order_amount",
"symbol": "sh512380",
"w_capped": 0.017845020000000007
},
{
"amount": 1664.1,
"amount_disp": "1,664.10 元",
"emitted": false,
"name": "民生加银沪深300ETF",
"price": 5.547,
"qty": 300,
"qty_disp": "300",
"reason": "below_min_order_amount",
"reason_text": "below_min_order_amount",
"side": "buy",
"suppressed_reason": "below_min_order_amount",
"symbol": "sh515350",
"w_capped": 0.017845020000000007
},
{
"amount": 1713.4,
"amount_disp": "1,713.40 元",
"emitted": false,
"name": "广发中证全指能源ETF",
"price": 1.318,
"qty": 1300,
"qty_disp": "1,300",
"reason": "below_min_order_amount",
"reason_text": "below_min_order_amount",
"side": "buy",
"suppressed_reason": "below_min_order_amount",
"symbol": "sz159945",
"w_capped": 0.017845020000000007
},
{
"amount": 1207.0,
"amount_disp": "1,207.00 元",
"emitted": false,
"name": "方正富邦沪深300ETF",
"price": 6.035,
"qty": 200,
"qty_disp": "200",
"reason": "below_min_order_amount",
"reason_text": "below_min_order_amount",
"side": "buy",
"suppressed_reason": "below_min_order_amount",
"symbol": "sh515360",
"w_capped": 0.017845020000000007
},
{
"amount": 1771.8999999999999,
"amount_disp": "1,771.90 元",
"emitted": false,
"name": "工银瑞信中证消费服务领先ETF",
"price": 0.611,
"qty": 2900,
"qty_disp": "2,900",
"reason": "below_min_order_amount",
"reason_text": "below_min_order_amount",
"side": "buy",
"suppressed_reason": "below_min_order_amount",
"symbol": "sh516600",
"w_capped": 0.017845020000000007
},
{
"amount": 1744.6000000000001,
"amount_disp": "1,744.60 元",
"emitted": false,
"name": "招商中证全指软件ETF",
"price": 0.671,
"qty": 2600,
"qty_disp": "2,600",
"reason": "below_min_order_amount",
"reason_text": "below_min_order_amount",
"side": "buy",
"suppressed_reason": "below_min_order_amount",
"symbol": "sz159899",
"w_capped": 0.017845020000000007
},
{
"amount": 1718.4,
"amount_disp": "1,718.40 元",
"emitted": false,
"name": "南方沪深300ESG基准ETF",
"price": 1.074,
"qty": 1600,
"qty_disp": "1,600",
"reason": "below_min_order_amount",
"reason_text": "below_min_order_amount",
"side": "buy",
"suppressed_reason": "below_min_order_amount",
"symbol": "sh560180",
"w_capped": 0.017845020000000007
},
{
"amount": 1552.8,
"amount_disp": "1,552.80 元",
"emitted": false,
"name": "国联安沪深300ETF",
"price": 5.176,
"qty": 300,
"qty_disp": "300",
"reason": "below_min_order_amount",
"reason_text": "below_min_order_amount",
"side": "buy",
"suppressed_reason": "below_min_order_amount",
"symbol": "sh515660",
"w_capped": 0.017845020000000007
},
{
"amount": 1783.2,
"amount_disp": "1,783.20 元",
"emitted": false,
"name": "建信MSCI中国A股国际通ETF",
"price": 1.486,
"qty": 1200,
"qty_disp": "1,200",
"reason": "below_min_order_amount",
"reason_text": "below_min_order_amount",
"side": "buy",
"suppressed_reason": "below_min_order_amount",
"symbol": "sh512180",
"w_capped": 0.017845020000000007
},
{
"amount": 1706.1,
"amount_disp": "1,706.10 元",
"emitted": false,
"name": "平安MSCI中国A股国际ETF",
"price": 1.551,
"qty": 1100,
"qty_disp": "1,100",
"reason": "below_min_order_amount",
"reason_text": "below_min_order_amount",
"side": "buy",
"suppressed_reason": "below_min_order_amount",
"symbol": "sh512360",
"w_capped": 0.017845020000000007
},
{
"amount": 1763.2,
"amount_disp": "1,763.20 元",
"emitted": false,
"name": "富国沪深300ESG基准ETF",
"price": 0.928,
"qty": 1900,
"qty_disp": "1,900",
"reason": "below_min_order_amount",
"reason_text": "below_min_order_amount",
"side": "buy",
"suppressed_reason": "below_min_order_amount",
"symbol": "sh516830",
"w_capped": 0.017845020000000007
},
{
"amount": 1781.0000000000002,
"amount_disp": "1,781.00 元",
"emitted": false,
"name": "博时沪深300ETF",
"price": 1.37,
"qty": 1300,
"qty_disp": "1,300",
"reason": "below_min_order_amount",
"reason_text": "below_min_order_amount",
"side": "buy",
"suppressed_reason": "below_min_order_amount",
"symbol": "sh515130",
"w_capped": 0.017845020000000007
},
{
"amount": 1688.3999999999999,
"amount_disp": "1,688.40 元",
"emitted": false,
"name": "华安沪深300ETF",
"price": 1.206,
"qty": 1400,
"qty_disp": "1,400",
"reason": "below_min_order_amount",
"reason_text": "below_min_order_amount",
"side": "buy",
"suppressed_reason": "below_min_order_amount",
"symbol": "sh515390",
"w_capped": 0.017845020000000007
},
{
"amount": 1673.0,
"amount_disp": "1,673.00 元",
"emitted": false,
"name": "添富中证长三角ETF",
"price": 1.195,
"qty": 1400,
"qty_disp": "1,400",
"reason": "below_min_order_amount",
"reason_text": "below_min_order_amount",
"side": "buy",
"suppressed_reason": "below_min_order_amount",
"symbol": "sh512650",
"w_capped": 0.017845020000000007
},
{
"amount": 1443.3,
"amount_disp": "1,443.30 元",
"emitted": false,
"name": "泰康沪深300ETF",
"price": 4.811,
"qty": 300,
"qty_disp": "300",
"reason": "below_min_order_amount",
"reason_text": "below_min_order_amount",
"side": "buy",
"suppressed_reason": "below_min_order_amount",
"symbol": "sh515380",
"w_capped": 0.017845020000000007
},
{
"amount": 1768.0,
"amount_disp": "1,768.00 元",
"emitted": false,
"name": "招商沪深300ESG基准ETF",
"price": 0.884,
"qty": 2000,
"qty_disp": "2,000",
"reason": "below_min_order_amount",
"reason_text": "below_min_order_amount",
"side": "buy",
"suppressed_reason": "below_min_order_amount",
"symbol": "sh561900",
"w_capped": 0.017845020000000007
},
{
"amount": 1778.0,
"amount_disp": "1,778.00 元",
"emitted": false,
"name": "华夏创成长ETF",
"price": 0.508,
"qty": 3500,
"qty_disp": "3,500",
"reason": "below_min_order_amount",
"reason_text": "below_min_order_amount",
"side": "buy",
"suppressed_reason": "below_min_order_amount",
"symbol": "sz159967",
"w_capped": 0.017845020000000007
},
{
"amount": 1763.1000000000001,
"amount_disp": "1,763.10 元",
"emitted": false,
"name": "国泰中证全指软件ETF",
"price": 0.653,
"qty": 2700,
"qty_disp": "2,700",
"reason": "below_min_order_amount",
"reason_text": "below_min_order_amount",
"side": "buy",
"suppressed_reason": "below_min_order_amount",
"symbol": "sh515230",
"w_capped": 0.017845020000000007
},
{
"amount": 1736.6000000000001,
"amount_disp": "1,736.60 元",
"emitted": false,
"name": "兴业沪深300ETF",
"price": 0.914,
"qty": 1900,
"qty_disp": "1,900",
"reason": "below_min_order_amount",
"reason_text": "below_min_order_amount",
"side": "buy",
"suppressed_reason": "below_min_order_amount",
"symbol": "sh510370",
"w_capped": 0.017845020000000007
},
{
"amount": 1710.8000000000002,
"amount_disp": "1,710.80 元",
"emitted": false,
"name": "博时中证500增强策略ETF",
"price": 1.316,
"qty": 1300,
"qty_disp": "1,300",
"reason": "below_min_order_amount",
"reason_text": "below_min_order_amount",
"side": "buy",
"suppressed_reason": "below_min_order_amount",
"symbol": "sz159678",
"w_capped": 0.017845020000000007
},
{
"amount": 1736.8999999999999,
"amount_disp": "1,736.90 元",
"emitted": false,
"name": "广发沪深300ETF",
"price": 1.579,
"qty": 1100,
"qty_disp": "1,100",
"reason": "below_min_order_amount",
"reason_text": "below_min_order_amount",
"side": "buy",
"suppressed_reason": "below_min_order_amount",
"symbol": "sh510360",
"w_capped": 0.017845020000000007
},
{
"amount": 1782.0,
"amount_disp": "1,782.00 元",
"emitted": false,
"name": "中证南方小康产业指数ETF",
"price": 0.891,
"qty": 2000,
"qty_disp": "2,000",
"reason": "below_min_order_amount",
"reason_text": "below_min_order_amount",
"side": "buy",
"suppressed_reason": "below_min_order_amount",
"symbol": "sh510160",
"w_capped": 0.017845020000000007
},
{
"amount": 1779.0,
"amount_disp": "1,779.00 元",
"emitted": false,
"name": "天弘沪深300ETF",
"price": 1.186,
"qty": 1500,
"qty_disp": "1,500",
"reason": "below_min_order_amount",
"reason_text": "below_min_order_amount",
"side": "buy",
"suppressed_reason": "below_min_order_amount",
"symbol": "sh515330",
"w_capped": 0.017845020000000007
},
{
"amount": 1653.3,
"amount_disp": "1,653.30 元",
"emitted": false,
"name": "易方达中证800ETF",
"price": 1.503,
"qty": 1100,
"qty_disp": "1,100",
"reason": "below_min_order_amount",
"reason_text": "below_min_order_amount",
"side": "buy",
"suppressed_reason": "below_min_order_amount",
"symbol": "sh515810",
"w_capped": 0.017845020000000007
},
{
"amount": 1724.8,
"amount_disp": "1,724.80 元",
"emitted": false,
"name": "国寿安保沪深300ETF",
"price": 1.232,
"qty": 1400,
"qty_disp": "1,400",
"reason": "below_min_order_amount",
"reason_text": "below_min_order_amount",
"side": "buy",
"suppressed_reason": "below_min_order_amount",
"symbol": "sh510380",
"w_capped": 0.017845020000000007
},
{
"amount": 1720.6000000000001,
"amount_disp": "1,720.60 元",
"emitted": false,
"name": "添富沪深300ETF",
"price": 1.229,
"qty": 1400,
"qty_disp": "1,400",
"reason": "below_min_order_amount",
"reason_text": "below_min_order_amount",
"side": "buy",
"suppressed_reason": "below_min_order_amount",
"symbol": "sh515310",
"w_capped": 0.017845020000000007
},
{
"amount": 1666.6000000000001,
"amount_disp": "1,666.60 元",
"emitted": false,
"name": "招商中证国新央企股东回报ETF",
"price": 1.282,
"qty": 1300,
"qty_disp": "1,300",
"reason": "below_min_order_amount",
"reason_text": "below_min_order_amount",
"side": "buy",
"suppressed_reason": "below_min_order_amount",
"symbol": "sh561960",
"w_capped": 0.017845020000000007
},
{
"amount": 1764.0,
"amount_disp": "1,764.00 元",
"emitted": false,
"name": "招商上证消费80ETF",
"price": 0.504,
"qty": 3500,
"qty_disp": "3,500",
"reason": "below_min_order_amount",
"reason_text": "below_min_order_amount",
"side": "buy",
"suppressed_reason": "below_min_order_amount",
"symbol": "sh510150",
"w_capped": 0.017845020000000007
},
{
"amount": 1714.3,
"amount_disp": "1,714.30 元",
"emitted": false,
"name": "建信上证社会责任ETF",
"price": 2.449,
"qty": 700,
"qty_disp": "700",
"reason": "below_min_order_amount",
"reason_text": "below_min_order_amount",
"side": "buy",
"suppressed_reason": "below_min_order_amount",
"symbol": "sh510090",
"w_capped": 0.017845020000000007
},
{
"amount": 1700.4,
"amount_disp": "1,700.40 元",
"emitted": false,
"name": "南华中证杭州湾区ETF",
"price": 1.308,
"qty": 1300,
"qty_disp": "1,300",
"reason": "below_min_order_amount",
"reason_text": "below_min_order_amount",
"side": "buy",
"suppressed_reason": "below_min_order_amount",
"symbol": "sh512870",
"w_capped": 0.017845020000000007
},
{
"amount": 1699.1999999999998,
"amount_disp": "1,699.20 元",
"emitted": false,
"name": "大成中证A100ETF",
"price": 1.888,
"qty": 900,
"qty_disp": "900",
"reason": "below_min_order_amount",
"reason_text": "below_min_order_amount",
"side": "buy",
"suppressed_reason": "below_min_order_amount",
"symbol": "sz159923",
"w_capped": 0.017845020000000007
},
{
"amount": 1741.1,
"amount_disp": "1,741.10 元",
"emitted": false,
"name": "易方达沪深300非银ETF",
"price": 0.757,
"qty": 2300,
"qty_disp": "2,300",
"reason": "below_min_order_amount",
"reason_text": "below_min_order_amount",
"side": "buy",
"suppressed_reason": "below_min_order_amount",
"symbol": "sh512070",
"w_capped": 0.017845020000000007
},
{
"amount": 1677.2,
"amount_disp": "1,677.20 元",
"emitted": false,
"name": "汇添富中证A100ETF",
"price": 1.198,
"qty": 1400,
"qty_disp": "1,400",
"reason": "below_min_order_amount",
"reason_text": "below_min_order_amount",
"side": "buy",
"suppressed_reason": "below_min_order_amount",
"symbol": "sz159630",
"w_capped": 0.017845020000000007
},
{
"amount": 1771.5,
"amount_disp": "1,771.50 元",
"emitted": false,
"name": "招商中证500增强策略ETF",
"price": 1.181,
"qty": 1500,
"qty_disp": "1,500",
"reason": "below_min_order_amount",
"reason_text": "below_min_order_amount",
"side": "buy",
"suppressed_reason": "below_min_order_amount",
"symbol": "sh561950",
"w_capped": 0.017845020000000007
},
{
"amount": 1697.0,
"amount_disp": "1,697.00 元",
"emitted": false,
"name": "嘉实新兴科技100ETF",
"price": 1.697,
"qty": 1000,
"qty_disp": "1,000",
"reason": "below_min_order_amount",
"reason_text": "below_min_order_amount",
"side": "buy",
"suppressed_reason": "below_min_order_amount",
"symbol": "sh515860",
"w_capped": 0.017845020000000007
},
{
"amount": 1715.9999999999998,
"amount_disp": "1,716.00 元",
"emitted": false,
"name": "富国中证A100ETF",
"price": 1.144,
"qty": 1500,
"qty_disp": "1,500",
"reason": "below_min_order_amount",
"reason_text": "below_min_order_amount",
"side": "buy",
"suppressed_reason": "below_min_order_amount",
"symbol": "sh561180",
"w_capped": 0.017845020000000007
},
{
"amount": 1464.8,
"amount_disp": "1,464.80 元",
"emitted": false,
"name": "泰康中证500ETF",
"price": 3.662,
"qty": 400,
"qty_disp": "400",
"reason": "below_min_order_amount",
"reason_text": "below_min_order_amount",
"side": "buy",
"suppressed_reason": "below_min_order_amount",
"symbol": "sh515530",
"w_capped": 0.017845020000000007
},
{
"amount": 1616.3000000000002,
"amount_disp": "1,616.30 元",
"emitted": false,
"name": "南方上证380ETF",
"price": 2.309,
"qty": 700,
"qty_disp": "700",
"reason": "below_min_order_amount",
"reason_text": "below_min_order_amount",
"side": "buy",
"suppressed_reason": "below_min_order_amount",
"symbol": "sh510290",
"w_capped": 0.017845020000000007
},
{
"amount": 1783.3,
"amount_disp": "1,783.30 元",
"emitted": false,
"name": "兴业中证500ETF",
"price": 1.049,
"qty": 1700,
"qty_disp": "1,700",
"reason": "below_min_order_amount",
"reason_text": "below_min_order_amount",
"side": "buy",
"suppressed_reason": "below_min_order_amount",
"symbol": "sh510570",
"w_capped": 0.017845020000000007
},
{
"amount": 1741.6000000000001,
"amount_disp": "1,741.60 元",
"emitted": false,
"name": "博时中证500ETF",
"price": 8.708,
"qty": 200,
"qty_disp": "200",
"reason": "below_min_order_amount",
"reason_text": "below_min_order_amount",
"side": "buy",
"suppressed_reason": "below_min_order_amount",
"symbol": "sz159968",
"w_capped": 0.017845020000000007
},
{
"amount": 1616.4,
"amount_disp": "1,616.40 元",
"emitted": false,
"name": "鹏华中证500ETF",
"price": 1.796,
"qty": 900,
"qty_disp": "900",
"reason": "below_min_order_amount",
"reason_text": "below_min_order_amount",
"side": "buy",
"suppressed_reason": "below_min_order_amount",
"symbol": "sz159982",
"w_capped": 0.017845020000000007
},
{
"amount": 1696.5,
"amount_disp": "1,696.50 元",
"emitted": false,
"name": "华夏中证A100ETF",
"price": 1.131,
"qty": 1500,
"qty_disp": "1,500",
"reason": "below_min_order_amount",
"reason_text": "below_min_order_amount",
"side": "buy",
"suppressed_reason": "below_min_order_amount",
"symbol": "sz159627",
"w_capped": 0.017845020000000007
},
{
"amount": 1500.0,
"amount_disp": "1,500.00 元",
"emitted": false,
"name": "华夏中证500ETF",
"price": 3.75,
"qty": 400,
"qty_disp": "400",
"reason": "below_min_order_amount",
"reason_text": "below_min_order_amount",
"side": "buy",
"suppressed_reason": "below_min_order_amount",
"symbol": "sh512500",
"w_capped": 0.017845020000000007
},
{
"amount": 1729.5,
"amount_disp": "1,729.50 元",
"emitted": false,
"name": "天弘中证500ETF",
"price": 1.153,
"qty": 1500,
"qty_disp": "1,500",
"reason": "below_min_order_amount",
"reason_text": "below_min_order_amount",
"side": "buy",
"suppressed_reason": "below_min_order_amount",
"symbol": "sz159820",
"w_capped": 0.017845020000000007
},
{
"amount": 1710.8000000000002,
"amount_disp": "1,710.80 元",
"emitted": false,
"name": "华泰柏瑞中证物联网主题ETF",
"price": 1.316,
"qty": 1300,
"qty_disp": "1,300",
"reason": "below_min_order_amount",
"reason_text": "below_min_order_amount",
"side": "buy",
"suppressed_reason": "below_min_order_amount",
"symbol": "sh516330",
"w_capped": 0.017845020000000007
},
{
"amount": 1747.5,
"amount_disp": "1,747.50 元",
"emitted": false,
"name": "易方达中证500ETF",
"price": 3.495,
"qty": 500,
"qty_disp": "500",
"reason": "below_min_order_amount",
"reason_text": "below_min_order_amount",
"side": "buy",
"suppressed_reason": "below_min_order_amount",
"symbol": "sh510580",
"w_capped": 0.017845020000000007
},
{
"amount": 1720.8,
"amount_disp": "1,720.80 元",
"emitted": false,
"name": "国泰中证内地运输主题ETF",
"price": 0.956,
"qty": 1800,
"qty_disp": "1,800",
"reason": "below_min_order_amount",
"reason_text": "below_min_order_amount",
"side": "buy",
"suppressed_reason": "below_min_order_amount",
"symbol": "sh561320",
"w_capped": 0.017845020000000007
},
{
"amount": 1630.3999999999999,
"amount_disp": "1,630.40 元",
"emitted": false,
"name": "申万菱信中证研发创新100ETF",
"price": 2.038,
"qty": 800,
"qty_disp": "800",
"reason": "below_min_order_amount",
"reason_text": "below_min_order_amount",
"side": "buy",
"suppressed_reason": "below_min_order_amount",
"symbol": "sh515200",
"w_capped": 0.017845020000000007
},
{
"amount": 1662.0,
"amount_disp": "1,662.00 元",
"emitted": false,
"name": "国寿安保中证500ETF",
"price": 1.662,
"qty": 1000,
"qty_disp": "1,000",
"reason": "below_min_order_amount",
"reason_text": "below_min_order_amount",
"side": "buy",
"suppressed_reason": "below_min_order_amount",
"symbol": "sh510560",
"w_capped": 0.017845020000000007
},
{
"amount": 1702.0,
"amount_disp": "1,702.00 元",
"emitted": false,
"name": "方正富邦中证500ETF",
"price": 1.702,
"qty": 1000,
"qty_disp": "1,000",
"reason": "below_min_order_amount",
"reason_text": "below_min_order_amount",
"side": "buy",
"suppressed_reason": "below_min_order_amount",
"symbol": "sh510550",
"w_capped": 0.017845020000000007
},
{
"amount": 1725.6,
"amount_disp": "1,725.60 元",
"emitted": false,
"name": "广发中证500ETF",
"price": 2.157,
"qty": 800,
"qty_disp": "800",
"reason": "below_min_order_amount",
"reason_text": "below_min_order_amount",
"side": "buy",
"suppressed_reason": "below_min_order_amount",
"symbol": "sh510510",
"w_capped": 0.017845020000000007
},
{
"amount": 1783.5,
"amount_disp": "1,783.50 元",
"emitted": false,
"name": "富国创业板增强策略ETF",
"price": 1.189,
"qty": 1500,
"qty_disp": "1,500",
"reason": "below_min_order_amount",
"reason_text": "below_min_order_amount",
"side": "buy",
"suppressed_reason": "below_min_order_amount",
"symbol": "sz159676",
"w_capped": 0.017845020000000007
},
{
"amount": 1671.2,
"amount_disp": "1,671.20 元",
"emitted": false,
"name": "景顺长城中证500ETF",
"price": 2.089,
"qty": 800,
"qty_disp": "800",
"reason": "below_min_order_amount",
"reason_text": "below_min_order_amount",
"side": "buy",
"suppressed_reason": "below_min_order_amount",
"symbol": "sz159935",
"w_capped": 0.017845020000000007
},
{
"amount": 1666.8,
"amount_disp": "1,666.80 元",
"emitted": false,
"name": "中银证券中证500ETF",
"price": 1.389,
"qty": 1200,
"qty_disp": "1,200",
"reason": "below_min_order_amount",
"reason_text": "below_min_order_amount",
"side": "buy",
"suppressed_reason": "below_min_order_amount",
"symbol": "sh515190",
"w_capped": 0.017845020000000007
},
{
"amount": 1498.8,
"amount_disp": "1,498.80 元",
"emitted": false,
"name": "工银中证500ETF",
"price": 7.494,
"qty": 200,
"qty_disp": "200",
"reason": "below_min_order_amount",
"reason_text": "below_min_order_amount",
"side": "buy",
"suppressed_reason": "below_min_order_amount",
"symbol": "sh510530",
"w_capped": 0.017845020000000007
},
{
"amount": 1719.9999999999998,
"amount_disp": "1,720.00 元",
"emitted": false,
"name": "华泰柏瑞中证企业核心竞争力50ETF",
"price": 0.688,
"qty": 2500,
"qty_disp": "2,500",
"reason": "below_min_order_amount",
"reason_text": "below_min_order_amount",
"side": "buy",
"suppressed_reason": "below_min_order_amount",
"symbol": "sh561500",
"w_capped": 0.017845020000000007
},
{
"amount": 1695.6000000000001,
"amount_disp": "1,695.60 元",
"emitted": false,
"name": "添富中证国企一带一路ETF",
"price": 1.413,
"qty": 1200,
"qty_disp": "1,200",
"reason": "below_min_order_amount",
"reason_text": "below_min_order_amount",
"side": "buy",
"suppressed_reason": "below_min_order_amount",
"symbol": "sh515990",
"w_capped": 0.017845020000000007
},
{
"amount": 1666.8,
"amount_disp": "1,666.80 元",
"emitted": false,
"name": "博时央企结构调整ETF",
"price": 1.389,
"qty": 1200,
"qty_disp": "1,200",
"reason": "below_min_order_amount",
"reason_text": "below_min_order_amount",
"side": "buy",
"suppressed_reason": "below_min_order_amount",
"symbol": "sh512960",
"w_capped": 0.017845020000000007
},
{
"amount": 1736.4,
"amount_disp": "1,736.40 元",
"emitted": false,
"name": "富国中证国企一带一路ETF",
"price": 1.447,
"qty": 1200,
"qty_disp": "1,200",
"reason": "below_min_order_amount",
"reason_text": "below_min_order_amount",
"side": "buy",
"suppressed_reason": "below_min_order_amount",
"symbol": "sh515150",
"w_capped": 0.017845020000000007
},
{
"amount": 1680.8,
"amount_disp": "1,680.80 元",
"emitted": false,
"name": "易方达中证国企一带一路ETF",
"price": 1.528,
"qty": 1100,
"qty_disp": "1,100",
"reason": "below_min_order_amount",
"reason_text": "below_min_order_amount",
"side": "buy",
"suppressed_reason": "below_min_order_amount",
"symbol": "sh515110",
"w_capped": 0.017845020000000007
},
{
"amount": 1641.6000000000001,
"amount_disp": "1,641.60 元",
"emitted": false,
"name": "富国中证科技50策略ETF",
"price": 1.824,
"qty": 900,
"qty_disp": "900",
"reason": "below_min_order_amount",
"reason_text": "below_min_order_amount",
"side": "buy",
"suppressed_reason": "below_min_order_amount",
"symbol": "sh515750",
"w_capped": 0.017845020000000007
},
{
"amount": 1747.8,
"amount_disp": "1,747.80 元",
"emitted": false,
"name": "万家沪深300成长ETF",
"price": 0.971,
"qty": 1800,
"qty_disp": "1,800",
"reason": "below_min_order_amount",
"reason_text": "below_min_order_amount",
"side": "buy",
"suppressed_reason": "below_min_order_amount",
"symbol": "sz159656",
"w_capped": 0.017845020000000007
},
{
"amount": 1636.8,
"amount_disp": "1,636.80 元",
"emitted": false,
"name": "国联中证500ETF",
"price": 1.488,
"qty": 1100,
"qty_disp": "1,100",
"reason": "below_min_order_amount",
"reason_text": "below_min_order_amount",
"side": "buy",
"suppressed_reason": "below_min_order_amount",
"symbol": "sh515550",
"w_capped": 0.017845020000000007
},
{
"amount": 1771.5,
"amount_disp": "1,771.50 元",
"emitted": false,
"name": "鹏华中证800证保ETF",
"price": 1.181,
"qty": 1500,
"qty_disp": "1,500",
"reason": "below_min_order_amount",
"reason_text": "below_min_order_amount",
"side": "buy",
"suppressed_reason": "below_min_order_amount",
"symbol": "sh515630",
"w_capped": 0.017845020000000007
},
{
"amount": 1715.0000000000002,
"amount_disp": "1,715.00 元",
"emitted": false,
"name": "博时可持续发展100ETF",
"price": 1.225,
"qty": 1400,
"qty_disp": "1,400",
"reason": "below_min_order_amount",
"reason_text": "below_min_order_amount",
"side": "buy",
"suppressed_reason": "below_min_order_amount",
"symbol": "sh515090",
"w_capped": 0.017845020000000007
},
{
"amount": 1712.2,
"amount_disp": "1,712.20 元",
"emitted": false,
"name": "鹏华国证石油天然气ETF",
"price": 1.223,
"qty": 1400,
"qty_disp": "1,400",
"reason": "below_min_order_amount",
"reason_text": "below_min_order_amount",
"side": "buy",
"suppressed_reason": "below_min_order_amount",
"symbol": "sz159697",
"w_capped": 0.017845020000000007
},
{
"amount": 1683.2,
"amount_disp": "1,683.20 元",
"emitted": false,
"name": "国联安国证ESG300ETF",
"price": 1.052,
"qty": 1600,
"qty_disp": "1,600",
"reason": "below_min_order_amount",
"reason_text": "below_min_order_amount",
"side": "buy",
"suppressed_reason": "below_min_order_amount",
"symbol": "sz159653",
"w_capped": 0.017845020000000007
},
{
"amount": 1756.8,
"amount_disp": "1,756.80 元",
"emitted": false,
"name": "南方国证交通运输行业ETF",
"price": 0.976,
"qty": 1800,
"qty_disp": "1,800",
"reason": "below_min_order_amount",
"reason_text": "below_min_order_amount",
"side": "buy",
"suppressed_reason": "below_min_order_amount",
"symbol": "sz159662",
"w_capped": 0.017845020000000007
},
{
"amount": 1776.0,
"amount_disp": "1,776.00 元",
"emitted": false,
"name": "华泰柏瑞中证沪港深创新药产业ETF",
"price": 0.74,
"qty": 2400,
"qty_disp": "2,400",
"reason": "below_min_order_amount",
"reason_text": "below_min_order_amount",
"side": "buy",
"suppressed_reason": "below_min_order_amount",
"symbol": "sh517120",
"w_capped": 0.017845020000000007
},
{
"amount": 1749.3,
"amount_disp": "1,749.30 元",
"emitted": false,
"name": "嘉实创业板增强策略ETF",
"price": 1.029,
"qty": 1700,
"qty_disp": "1,700",
"reason": "below_min_order_amount",
"reason_text": "below_min_order_amount",
"side": "buy",
"suppressed_reason": "below_min_order_amount",
"symbol": "sz159675",
"w_capped": 0.017845020000000007
},
{
"amount": 1623.6000000000001,
"amount_disp": "1,623.60 元",
"emitted": false,
"name": "广发中证全指可选消费ETF",
"price": 1.804,
"qty": 900,
"qty_disp": "900",
"reason": "below_min_order_amount",
"reason_text": "below_min_order_amount",
"side": "buy",
"suppressed_reason": "below_min_order_amount",
"symbol": "sz159936",
"w_capped": 0.017845020000000007
},
{
"amount": 1749.6,
"amount_disp": "1,749.60 元",
"emitted": false,
"name": "华夏中证全指运输ETF",
"price": 0.972,
"qty": 1800,
"qty_disp": "1,800",
"reason": "below_min_order_amount",
"reason_text": "below_min_order_amount",
"side": "buy",
"suppressed_reason": "below_min_order_amount",
"symbol": "sz159666",
"w_capped": 0.017845020000000007
},
{
"amount": 1711.5,
"amount_disp": "1,711.50 元",
"emitted": false,
"name": "创新药ETF沪港深",
"price": 1.141,
"qty": 1500,
"qty_disp": "1,500",
"reason": "below_min_order_amount",
"reason_text": "below_min_order_amount",
"side": "buy",
"suppressed_reason": "below_min_order_amount",
"symbol": "sz159622",
"w_capped": 0.017845020000000007
},
{
"amount": 1747.5,
"amount_disp": "1,747.50 元",
"emitted": false,
"name": "大成深证成长40ETF",
"price": 1.165,
"qty": 1500,
"qty_disp": "1,500",
"reason": "below_min_order_amount",
"reason_text": "below_min_order_amount",
"side": "buy",
"suppressed_reason": "below_min_order_amount",
"symbol": "sz159906",
"w_capped": 0.017845020000000007
},
{
"amount": 1731.6000000000001,
"amount_disp": "1,731.60 元",
"emitted": false,
"name": "嘉实中证大农业ETF",
"price": 0.666,
"qty": 2600,
"qty_disp": "2,600",
"reason": "below_min_order_amount",
"reason_text": "below_min_order_amount",
"side": "buy",
"suppressed_reason": "below_min_order_amount",
"symbol": "sh516550",
"w_capped": 0.017845020000000007
},
{
"amount": 1760.0,
"amount_disp": "1,760.00 元",
"emitted": false,
"name": "华安中证500低波ETF",
"price": 1.76,
"qty": 1000,
"qty_disp": "1,000",
"reason": "below_min_order_amount",
"reason_text": "below_min_order_amount",
"side": "buy",
"suppressed_reason": "below_min_order_amount",
"symbol": "sh512260",
"w_capped": 0.017845020000000007
},
{
"amount": 1772.3999999999999,
"amount_disp": "1,772.40 元",
"emitted": false,
"name": "国寿安保中证沪港深300ETF",
"price": 0.844,
"qty": 2100,
"qty_disp": "2,100",
"reason": "below_min_order_amount",
"reason_text": "below_min_order_amount",
"side": "buy",
"suppressed_reason": "below_min_order_amount",
"symbol": "sh517300",
"w_capped": 0.017845020000000007
},
{
"amount": 1706.8999999999999,
"amount_disp": "1,706.90 元",
"emitted": false,
"name": "易方达中证500增强策略ETF",
"price": 1.313,
"qty": 1300,
"qty_disp": "1,300",
"reason": "below_min_order_amount",
"reason_text": "below_min_order_amount",
"side": "buy",
"suppressed_reason": "below_min_order_amount",
"symbol": "sh563030",
"w_capped": 0.017845020000000007
},
{
"amount": 1696.0,
"amount_disp": "1,696.00 元",
"emitted": false,
"name": "前海开源中证500等权ETF",
"price": 1.696,
"qty": 1000,
"qty_disp": "1,000",
"reason": "below_min_order_amount",
"reason_text": "below_min_order_amount",
"side": "buy",
"suppressed_reason": "below_min_order_amount",
"symbol": "sh515590",
"w_capped": 0.017845020000000007
},
{
"amount": 1738.0,
"amount_disp": "1,738.00 元",
"emitted": false,
"name": "华宝深证100ETF",
"price": 0.869,
"qty": 2000,
"qty_disp": "2,000",
"reason": "below_min_order_amount",
"reason_text": "below_min_order_amount",
"side": "buy",
"suppressed_reason": "below_min_order_amount",
"symbol": "sz159716",
"w_capped": 0.017845020000000007
},
{
"amount": 1708.5,
"amount_disp": "1,708.50 元",
"emitted": false,
"name": "富国中证现代物流ETF",
"price": 1.139,
"qty": 1500,
"qty_disp": "1,500",
"reason": "below_min_order_amount",
"reason_text": "below_min_order_amount",
"side": "buy",
"suppressed_reason": "below_min_order_amount",
"symbol": "sh516910",
"w_capped": 0.017845020000000007
},
{
"amount": 1771.0,
"amount_disp": "1,771.00 元",
"emitted": false,
"name": "工银瑞信深证100ETF",
"price": 0.805,
"qty": 2200,
"qty_disp": "2,200",
"reason": "below_min_order_amount",
"reason_text": "below_min_order_amount",
"side": "buy",
"suppressed_reason": "below_min_order_amount",
"symbol": "sz159970",
"w_capped": 0.017845020000000007
},
{
"amount": 1767.0,
"amount_disp": "1,767.00 元",
"emitted": false,
"name": "招商中证畜牧养殖ETF",
"price": 0.589,
"qty": 3000,
"qty_disp": "3,000",
"reason": "below_min_order_amount",
"reason_text": "below_min_order_amount",
"side": "buy",
"suppressed_reason": "below_min_order_amount",
"symbol": "sh516670",
"w_capped": 0.017845020000000007
},
{
"amount": 1716.3999999999999,
"amount_disp": "1,716.40 元",
"emitted": false,
"name": "天弘中证1000增强策略ETF",
"price": 1.226,
"qty": 1400,
"qty_disp": "1,400",
"reason": "below_min_order_amount",
"reason_text": "below_min_order_amount",
"side": "buy",
"suppressed_reason": "below_min_order_amount",
"symbol": "sz159685",
"w_capped": 0.017845020000000007
},
{
"amount": 1562.4,
"amount_disp": "1,562.40 元",
"emitted": false,
"name": "交银深证300价值ETF",
"price": 2.232,
"qty": 700,
"qty_disp": "700",
"reason": "below_min_order_amount",
"reason_text": "below_min_order_amount",
"side": "buy",
"suppressed_reason": "below_min_order_amount",
"symbol": "sz159913",
"w_capped": 0.017845020000000007
},
{
"amount": 1742.9999999999998,
"amount_disp": "1,743.00 元",
"emitted": false,
"name": "工银瑞信粤港澳大湾区创新100ETF",
"price": 1.162,
"qty": 1500,
"qty_disp": "1,500",
"reason": "below_min_order_amount",
"reason_text": "below_min_order_amount",
"side": "buy",
"suppressed_reason": "below_min_order_amount",
"symbol": "sz159976",
"w_capped": 0.017845020000000007
},
{
"amount": 1713.6,
"amount_disp": "1,713.60 元",
"emitted": false,
"name": "永赢深证100ETF",
"price": 0.816,
"qty": 2100,
"qty_disp": "2,100",
"reason": "below_min_order_amount",
"reason_text": "below_min_order_amount",
"side": "buy",
"suppressed_reason": "below_min_order_amount",
"symbol": "sz159721",
"w_capped": 0.017845020000000007
},
{
"amount": 1774.8,
"amount_disp": "1,774.80 元",
"emitted": false,
"name": "国泰中证畜牧养殖ETF",
"price": 0.522,
"qty": 3400,
"qty_disp": "3,400",
"reason": "below_min_order_amount",
"reason_text": "below_min_order_amount",
"side": "buy",
"suppressed_reason": "below_min_order_amount",
"symbol": "sz159865",
"w_capped": 0.017845020000000007
},
{
"amount": 1723.0,
"amount_disp": "1,723.00 元",
"emitted": false,
"name": "方正富邦深证100ETF",
"price": 1.723,
"qty": 1000,
"qty_disp": "1,000",
"reason": "below_min_order_amount",
"reason_text": "below_min_order_amount",
"side": "buy",
"suppressed_reason": "below_min_order_amount",
"symbol": "sz159961",
"w_capped": 0.017845020000000007
},
{
"amount": 1667.6,
"amount_disp": "1,667.60 元",
"emitted": false,
"name": "汇添富深证300ETF",
"price": 1.516,
"qty": 1100,
"qty_disp": "1,100",
"reason": "below_min_order_amount",
"reason_text": "below_min_order_amount",
"side": "buy",
"suppressed_reason": "below_min_order_amount",
"symbol": "sz159912",
"w_capped": 0.017845020000000007
},
{
"amount": 1726.5,
"amount_disp": "1,726.50 元",
"emitted": false,
"name": "银华中证500价值ETF",
"price": 1.151,
"qty": 1500,
"qty_disp": "1,500",
"reason": "below_min_order_amount",
"reason_text": "below_min_order_amount",
"side": "buy",
"suppressed_reason": "below_min_order_amount",
"symbol": "sh562330",
"w_capped": 0.017845020000000007
},
{
"amount": 1764.0,
"amount_disp": "1,764.00 元",
"emitted": false,
"name": "招商深证100ETF",
"price": 0.588,
"qty": 3000,
"qty_disp": "3,000",
"reason": "below_min_order_amount",
"reason_text": "below_min_order_amount",
"side": "buy",
"suppressed_reason": "below_min_order_amount",
"symbol": "sz159975",
"w_capped": 0.017845020000000007
},
{
"amount": 1758.9,
"amount_disp": "1,758.90 元",
"emitted": false,
"name": "鹏华中证畜牧养殖ETF",
"price": 0.533,
"qty": 3300,
"qty_disp": "3,300",
"reason": "below_min_order_amount",
"reason_text": "below_min_order_amount",
"side": "buy",
"suppressed_reason": "below_min_order_amount",
"symbol": "sz159867",
"w_capped": 0.017845020000000007
},
{
"amount": 1779.2000000000003,
"amount_disp": "1,779.20 元",
"emitted": false,
"name": "国泰中证1000增强策略ETF",
"price": 1.112,
"qty": 1600,
"qty_disp": "1,600",
"reason": "below_min_order_amount",
"reason_text": "below_min_order_amount",
"side": "buy",
"suppressed_reason": "below_min_order_amount",
"symbol": "sz159679",
"w_capped": 0.017845020000000007
},
{
"amount": 1646.4,
"amount_disp": "1,646.40 元",
"emitted": false,
"name": "南方创业板ETF",
"price": 2.744,
"qty": 600,
"qty_disp": "600",
"reason": "below_min_order_amount",
"reason_text": "below_min_order_amount",
"side": "buy",
"suppressed_reason": "below_min_order_amount",
"symbol": "sz159948",
"w_capped": 0.017845020000000007
},
{
"amount": 1702.4,
"amount_disp": "1,702.40 元",
"emitted": false,
"name": "鹏华国证证券龙头ETF",
"price": 1.064,
"qty": 1600,
"qty_disp": "1,600",
"reason": "below_min_order_amount",
"reason_text": "below_min_order_amount",
"side": "buy",
"suppressed_reason": "below_min_order_amount",
"symbol": "sz159993",
"w_capped": 0.017845020000000007
},
{
"amount": 1629.0,
"amount_disp": "1,629.00 元",
"emitted": false,
"name": "华夏创业板ETF",
"price": 1.629,
"qty": 1000,
"qty_disp": "1,000",
"reason": "below_min_order_amount",
"reason_text": "below_min_order_amount",
"side": "buy",
"suppressed_reason": "below_min_order_amount",
"symbol": "sz159957",
"w_capped": 0.017845020000000007
},
{
"amount": 1719.2,
"amount_disp": "1,719.20 元",
"emitted": false,
"name": "大成深证成份ETF",
"price": 1.228,
"qty": 1400,
"qty_disp": "1,400",
"reason": "below_min_order_amount",
"reason_text": "below_min_order_amount",
"side": "buy",
"suppressed_reason": "below_min_order_amount",
"symbol": "sz159943",
"w_capped": 0.017845020000000007
},
{
"amount": 1660.1,
"amount_disp": "1,660.10 元",
"emitted": false,
"name": "华夏中证浙江国资创新发展ETF",
"price": 1.277,
"qty": 1300,
"qty_disp": "1,300",
"reason": "below_min_order_amount",
"reason_text": "below_min_order_amount",
"side": "buy",
"suppressed_reason": "below_min_order_amount",
"symbol": "sh515760",
"w_capped": 0.017845020000000007
},
{
"amount": 1631.0,
"amount_disp": "1,631.00 元",
"emitted": false,
"name": "博时创业板ETF",
"price": 2.33,
"qty": 700,
"qty_disp": "700",
"reason": "below_min_order_amount",
"reason_text": "below_min_order_amount",
"side": "buy",
"suppressed_reason": "below_min_order_amount",
"symbol": "sz159908",
"w_capped": 0.017845020000000007
},
{
"amount": 1748.3999999999999,
"amount_disp": "1,748.40 元",
"emitted": false,
"name": "平安中证畜牧养殖ETF",
"price": 0.564,
"qty": 3100,
"qty_disp": "3,100",
"reason": "below_min_order_amount",
"reason_text": "below_min_order_amount",
"side": "buy",
"suppressed_reason": "below_min_order_amount",
"symbol": "sh516760",
"w_capped": 0.017845020000000007
},
{
"amount": 1673.1,
"amount_disp": "1,673.10 元",
"emitted": false,
"name": "天弘创业板ETF",
"price": 1.287,
"qty": 1300,
"qty_disp": "1,300",
"reason": "below_min_order_amount",
"reason_text": "below_min_order_amount",
"side": "buy",
"suppressed_reason": "below_min_order_amount",
"symbol": "sz159977",
"w_capped": 0.017845020000000007
},
{
"amount": 1655.4999999999998,
"amount_disp": "1,655.50 元",
"emitted": false,
"name": "广发创业板ETF",
"price": 1.505,
"qty": 1100,
"qty_disp": "1,100",
"reason": "below_min_order_amount",
"reason_text": "below_min_order_amount",
"side": "buy",
"suppressed_reason": "below_min_order_amount",
"symbol": "sz159952",
"w_capped": 0.017845020000000007
},
{
"amount": 1654.4,
"amount_disp": "1,654.40 元",
"emitted": false,
"name": "工银瑞信创业板ETF",
"price": 1.504,
"qty": 1100,
"qty_disp": "1,100",
"reason": "below_min_order_amount",
"reason_text": "below_min_order_amount",
"side": "buy",
"suppressed_reason": "below_min_order_amount",
"symbol": "sz159958",
"w_capped": 0.017845020000000007
},
{
"amount": 1758.8999999999999,
"amount_disp": "1,758.90 元",
"emitted": false,
"name": "南方深证成份ETF",
"price": 1.353,
"qty": 1300,
"qty_disp": "1,300",
"reason": "below_min_order_amount",
"reason_text": "below_min_order_amount",
"side": "buy",
"suppressed_reason": "below_min_order_amount",
"symbol": "sz159903",
"w_capped": 0.017845020000000007
},
{
"amount": 1410.6,
"amount_disp": "1,410.60 元",
"emitted": false,
"name": "建信深证基本面60ETF",
"price": 4.702,
"qty": 300,
"qty_disp": "300",
"reason": "below_min_order_amount",
"reason_text": "below_min_order_amount",
"side": "buy",
"suppressed_reason": "below_min_order_amount",
"symbol": "sz159916",
"w_capped": 0.017845020000000007
},
{
"amount": 1728.0,
"amount_disp": "1,728.00 元",
"emitted": false,
"name": "富国创业板ETF",
"price": 0.864,
"qty": 2000,
"qty_disp": "2,000",
"reason": "below_min_order_amount",
"reason_text": "below_min_order_amount",
"side": "buy",
"suppressed_reason": "below_min_order_amount",
"symbol": "sz159971",
"w_capped": 0.017845020000000007
},
{
"amount": 1699.1999999999998,
"amount_disp": "1,699.20 元",
"emitted": false,
"name": "招商中证1000增强策略ETF",
"price": 1.416,
"qty": 1200,
"qty_disp": "1,200",
"reason": "below_min_order_amount",
"reason_text": "below_min_order_amount",
"side": "buy",
"suppressed_reason": "below_min_order_amount",
"symbol": "sz159680",
"w_capped": 0.017845020000000007
},
{
"amount": 1724.8000000000002,
"amount_disp": "1,724.80 元",
"emitted": false,
"name": "嘉实深证基本面120ETF",
"price": 2.156,
"qty": 800,
"qty_disp": "800",
"reason": "below_min_order_amount",
"reason_text": "below_min_order_amount",
"side": "buy",
"suppressed_reason": "below_min_order_amount",
"symbol": "sz159910",
"w_capped": 0.017845020000000007
},
{
"amount": 1757.2,
"amount_disp": "1,757.20 元",
"emitted": false,
"name": "易方达沪深300医药ETF",
"price": 0.382,
"qty": 4600,
"qty_disp": "4,600",
"reason": "below_min_order_amount",
"reason_text": "below_min_order_amount",
"side": "buy",
"suppressed_reason": "below_min_order_amount",
"symbol": "sh512010",
"w_capped": 0.017845020000000007
},
{
"amount": 1728.1,
"amount_disp": "1,728.10 元",
"emitted": false,
"name": "建信创业板ETF",
"price": 1.571,
"qty": 1100,
"qty_disp": "1,100",
"reason": "below_min_order_amount",
"reason_text": "below_min_order_amount",
"side": "buy",
"suppressed_reason": "below_min_order_amount",
"symbol": "sz159956",
"w_capped": 0.017845020000000007
},
{
"amount": 1766.9999999999998,
"amount_disp": "1,767.00 元",
"emitted": false,
"name": "招商创业板大盘ETF",
"price": 0.57,
"qty": 3100,
"qty_disp": "3,100",
"reason": "below_min_order_amount",
"reason_text": "below_min_order_amount",
"side": "buy",
"suppressed_reason": "below_min_order_amount",
"symbol": "sz159991",
"w_capped": 0.017845020000000007
},
{
"amount": 1720.4,
"amount_disp": "1,720.40 元",
"emitted": false,
"name": "国联安中证全指证券公司ETF",
"price": 0.782,
"qty": 2200,
"qty_disp": "2,200",
"reason": "below_min_order_amount",
"reason_text": "below_min_order_amount",
"side": "buy",
"suppressed_reason": "below_min_order_amount",
"symbol": "sz159848",
"w_capped": 0.017845020000000007
},
{
"amount": 1691.5,
"amount_disp": "1,691.50 元",
"emitted": false,
"name": "浦银创业板ETF",
"price": 0.995,
"qty": 1700,
"qty_disp": "1,700",
"reason": "below_min_order_amount",
"reason_text": "below_min_order_amount",
"side": "buy",
"suppressed_reason": "below_min_order_amount",
"symbol": "sz159810",
"w_capped": 0.017845020000000007
},
{
"amount": 1706.2,
"amount_disp": "1,706.20 元",
"emitted": false,
"name": "建信中证全指证券公司ETF",
"price": 0.898,
"qty": 1900,
"qty_disp": "1,900",
"reason": "below_min_order_amount",
"reason_text": "below_min_order_amount",
"side": "buy",
"suppressed_reason": "below_min_order_amount",
"symbol": "sh515560",
"w_capped": 0.017845020000000007
},
{
"amount": 1735.3,
"amount_disp": "1,735.30 元",
"emitted": false,
"name": "易方达创业板ETF",
"price": 2.479,
"qty": 700,
"qty_disp": "700",
"reason": "below_min_order_amount",
"reason_text": "below_min_order_amount",
"side": "buy",
"suppressed_reason": "below_min_order_amount",
"symbol": "sz159915",
"w_capped": 0.017845020000000007
},
{
"amount": 1772.7,
"amount_disp": "1,772.70 元",
"emitted": false,
"name": "银华中证全指证券公司ETF",
"price": 0.933,
"qty": 1900,
"qty_disp": "1,900",
"reason": "below_min_order_amount",
"reason_text": "below_min_order_amount",
"side": "buy",
"suppressed_reason": "below_min_order_amount",
"symbol": "sz159842",
"w_capped": 0.017845020000000007
},
{
"amount": 1752.0,
"amount_disp": "1,752.00 元",
"emitted": false,
"name": "证券ETF东财",
"price": 1.095,
"qty": 1600,
"qty_disp": "1,600",
"reason": "below_min_order_amount",
"reason_text": "below_min_order_amount",
"side": "buy",
"suppressed_reason": "below_min_order_amount",
"symbol": "sz159692",
"w_capped": 0.017845020000000007
},
{
"amount": 1774.8,
"amount_disp": "1,774.80 元",
"emitted": false,
"name": "易方达中证全指证券公司ETF",
"price": 0.986,
"qty": 1800,
"qty_disp": "1,800",
"reason": "below_min_order_amount",
"reason_text": "below_min_order_amount",
"side": "buy",
"suppressed_reason": "below_min_order_amount",
"symbol": "sh512570",
"w_capped": 0.017845020000000007
},
{
"amount": 1627.0,
"amount_disp": "1,627.00 元",
"emitted": false,
"name": "平安创业板ETF",
"price": 1.627,
"qty": 1000,
"qty_disp": "1,000",
"reason": "below_min_order_amount",
"reason_text": "below_min_order_amount",
"side": "buy",
"suppressed_reason": "below_min_order_amount",
"symbol": "sz159964",
"w_capped": 0.017845020000000007
},
{
"amount": 1667.2,
"amount_disp": "1,667.20 元",
"emitted": false,
"name": "嘉实中创400ETF",
"price": 2.084,
"qty": 800,
"qty_disp": "800",
"reason": "below_min_order_amount",
"reason_text": "below_min_order_amount",
"side": "buy",
"suppressed_reason": "below_min_order_amount",
"symbol": "sz159918",
"w_capped": 0.017845020000000007
},
{
"amount": 1681.6,
"amount_disp": "1,681.60 元",
"emitted": false,
"name": "汇添富中证全指证券公司ETF",
"price": 1.051,
"qty": 1600,
"qty_disp": "1,600",
"reason": "below_min_order_amount",
"reason_text": "below_min_order_amount",
"side": "buy",
"suppressed_reason": "below_min_order_amount",
"symbol": "sh560090",
"w_capped": 0.017845020000000007
},
{
"amount": 1778.4,
"amount_disp": "1,778.40 元",
"emitted": false,
"name": "华安中证全指证券公司ETF",
"price": 0.936,
"qty": 1900,
"qty_disp": "1,900",
"reason": "below_min_order_amount",
"reason_text": "below_min_order_amount",
"side": "buy",
"suppressed_reason": "below_min_order_amount",
"symbol": "sh516200",
"w_capped": 0.017845020000000007
},
{
"amount": 1768.9,
"amount_disp": "1,768.90 元",
"emitted": false,
"name": "中银证券创业板ETF",
"price": 0.931,
"qty": 1900,
"qty_disp": "1,900",
"reason": "below_min_order_amount",
"reason_text": "below_min_order_amount",
"side": "buy",
"suppressed_reason": "below_min_order_amount",
"symbol": "sz159821",
"w_capped": 0.017845020000000007
},
{
"amount": 1708.1999999999998,
"amount_disp": "1,708.20 元",
"emitted": false,
"name": "天弘创业板300ETF",
"price": 0.949,
"qty": 1800,
"qty_disp": "1,800",
"reason": "below_min_order_amount",
"reason_text": "below_min_order_amount",
"side": "buy",
"suppressed_reason": "below_min_order_amount",
"symbol": "sz159836",
"w_capped": 0.017845020000000007
},
{
"amount": 1646.0,
"amount_disp": "1,646.00 元",
"emitted": false,
"name": "博时上证自然资源ETF",
"price": 1.646,
"qty": 1000,
"qty_disp": "1,000",
"reason": "below_min_order_amount",
"reason_text": "below_min_order_amount",
"side": "buy",
"suppressed_reason": "below_min_order_amount",
"symbol": "sh510410",
"w_capped": 0.017845020000000007
},
{
"amount": 1688.9999999999998,
"amount_disp": "1,689.00 元",
"emitted": false,
"name": "华夏中证全指证券公司ETF",
"price": 1.126,
"qty": 1500,
"qty_disp": "1,500",
"reason": "below_min_order_amount",
"reason_text": "below_min_order_amount",
"side": "buy",
"suppressed_reason": "below_min_order_amount",
"symbol": "sh515010",
"w_capped": 0.017845020000000007
},
{
"amount": 1782.0,
"amount_disp": "1,782.00 元",
"emitted": false,
"name": "西部利得创业板大盘ETF",
"price": 0.495,
"qty": 3600,
"qty_disp": "3,600",
"reason": "below_min_order_amount",
"reason_text": "below_min_order_amount",
"side": "buy",
"suppressed_reason": "below_min_order_amount",
"symbol": "sz159814",
"w_capped": 0.017845020000000007
},
{
"amount": 1665.3,
"amount_disp": "1,665.30 元",
"emitted": false,
"name": "华泰柏瑞中证1000增强策略ETF",
"price": 1.281,
"qty": 1300,
"qty_disp": "1,300",
"reason": "below_min_order_amount",
"reason_text": "below_min_order_amount",
"side": "buy",
"suppressed_reason": "below_min_order_amount",
"symbol": "sh561590",
"w_capped": 0.017845020000000007
},
{
"amount": 1735.2,
"amount_disp": "1,735.20 元",
"emitted": false,
"name": "华富中证证券公司先锋策略ETF",
"price": 0.964,
"qty": 1800,
"qty_disp": "1,800",
"reason": "below_min_order_amount",
"reason_text": "below_min_order_amount",
"side": "buy",
"suppressed_reason": "below_min_order_amount",
"symbol": "sh516980",
"w_capped": 0.017845020000000007
},
{
"amount": 1760.3999999999999,
"amount_disp": "1,760.40 元",
"emitted": false,
"name": "国泰中证全指证券公司ETF",
"price": 0.978,
"qty": 1800,
"qty_disp": "1,800",
"reason": "below_min_order_amount",
"reason_text": "below_min_order_amount",
"side": "buy",
"suppressed_reason": "below_min_order_amount",
"symbol": "sh512880",
"w_capped": 0.017845020000000007
},
{
"amount": 1596.0,
"amount_disp": "1,596.00 元",
"emitted": false,
"name": "华泰柏瑞中证500ETF",
"price": 1.995,
"qty": 800,
"qty_disp": "800",
"reason": "below_min_order_amount",
"reason_text": "below_min_order_amount",
"side": "buy",
"suppressed_reason": "below_min_order_amount",
"symbol": "sh512510",
"w_capped": 0.017845020000000007
},
{
"amount": 1742.3999999999999,
"amount_disp": "1,742.40 元",
"emitted": false,
"name": "南方中证全指证券公司ETF",
"price": 0.968,
"qty": 1800,
"qty_disp": "1,800",
"reason": "below_min_order_amount",
"reason_text": "below_min_order_amount",
"side": "buy",
"suppressed_reason": "below_min_order_amount",
"symbol": "sh512900",
"w_capped": 0.017845020000000007
},
{
"amount": 1709.4,
"amount_disp": "1,709.40 元",
"emitted": false,
"name": "富国中证全指证券公司ETF",
"price": 1.221,
"qty": 1400,
"qty_disp": "1,400",
"reason": "below_min_order_amount",
"reason_text": "below_min_order_amount",
"side": "buy",
"suppressed_reason": "below_min_order_amount",
"symbol": "sh515850",
"w_capped": 0.017845020000000007
},
{
"amount": 1744.0000000000002,
"amount_disp": "1,744.00 元",
"emitted": false,
"name": "鹏华创业板50ETF",
"price": 1.09,
"qty": 1600,
"qty_disp": "1,600",
"reason": "below_min_order_amount",
"reason_text": "below_min_order_amount",
"side": "buy",
"suppressed_reason": "below_min_order_amount",
"symbol": "sz159681",
"w_capped": 0.017845020000000007
},
{
"amount": 1774.0,
"amount_disp": "1,774.00 元",
"emitted": false,
"name": "华夏中证沪港深500ETF",
"price": 0.887,
"qty": 2000,
"qty_disp": "2,000",
"reason": "below_min_order_amount",
"reason_text": "below_min_order_amount",
"side": "buy",
"suppressed_reason": "below_min_order_amount",
"symbol": "sh517170",
"w_capped": 0.017845020000000007
},
{
"amount": 1764.8,
"amount_disp": "1,764.80 元",
"emitted": false,
"name": "华安创业板50ETF",
"price": 1.103,
"qty": 1600,
"qty_disp": "1,600",
"reason": "below_min_order_amount",
"reason_text": "below_min_order_amount",
"side": "buy",
"suppressed_reason": "below_min_order_amount",
"symbol": "sz159949",
"w_capped": 0.017845020000000007
},
{
"amount": 1782.0,
"amount_disp": "1,782.00 元",
"emitted": false,
"name": "华泰柏瑞中证科技100ETF",
"price": 1.188,
"qty": 1500,
"qty_disp": "1,500",
"reason": "below_min_order_amount",
"reason_text": "below_min_order_amount",
"side": "buy",
"suppressed_reason": "below_min_order_amount",
"symbol": "sh515580",
"w_capped": 0.017845020000000007
},
{
"amount": 1770.0,
"amount_disp": "1,770.00 元",
"emitted": false,
"name": "天弘中证全指证券公司ETF",
"price": 0.885,
"qty": 2000,
"qty_disp": "2,000",
"reason": "below_min_order_amount",
"reason_text": "below_min_order_amount",
"side": "buy",
"suppressed_reason": "below_min_order_amount",
"symbol": "sz159841",
"w_capped": 0.017845020000000007
},
{
"amount": 1768.0,
"amount_disp": "1,768.00 元",
"emitted": false,
"name": "汇添富中证沪港深500ETF",
"price": 0.884,
"qty": 2000,
"qty_disp": "2,000",
"reason": "below_min_order_amount",
"reason_text": "below_min_order_amount",
"side": "buy",
"suppressed_reason": "below_min_order_amount",
"symbol": "sh517080",
"w_capped": 0.017845020000000007
},
{
"amount": 1752.5,
"amount_disp": "1,752.50 元",
"emitted": false,
"name": "富国中证农业主题ETF",
"price": 0.701,
"qty": 2500,
"qty_disp": "2,500",
"reason": "below_min_order_amount",
"reason_text": "below_min_order_amount",
"side": "buy",
"suppressed_reason": "below_min_order_amount",
"symbol": "sz159825",
"w_capped": 0.017845020000000007
},
{
"amount": 1774.6000000000001,
"amount_disp": "1,774.60 元",
"emitted": false,
"name": "华宝中证全指证券公司ETF",
"price": 0.467,
"qty": 3800,
"qty_disp": "3,800",
"reason": "below_min_order_amount",
"reason_text": "below_min_order_amount",
"side": "buy",
"suppressed_reason": "below_min_order_amount",
"symbol": "sh512000",
"w_capped": 0.017845020000000007
},
{
"amount": 1721.6000000000001,
"amount_disp": "1,721.60 元",
"emitted": false,
"name": "景顺长城创业板50ETF",
"price": 1.076,
"qty": 1600,
"qty_disp": "1,600",
"reason": "below_min_order_amount",
"reason_text": "below_min_order_amount",
"side": "buy",
"suppressed_reason": "below_min_order_amount",
"symbol": "sz159682",
"w_capped": 0.017845020000000007
},
{
"amount": 1770.0,
"amount_disp": "1,770.00 元",
"emitted": false,
"name": "银华中证沪港深500ETF",
"price": 0.885,
"qty": 2000,
"qty_disp": "2,000",
"reason": "below_min_order_amount",
"reason_text": "below_min_order_amount",
"side": "buy",
"suppressed_reason": "below_min_order_amount",
"symbol": "sh517000",
"w_capped": 0.017845020000000007
},
{
"amount": 1736.5,
"amount_disp": "1,736.50 元",
"emitted": false,
"name": "银华中证农业主题ETF",
"price": 0.755,
"qty": 2300,
"qty_disp": "2,300",
"reason": "below_min_order_amount",
"reason_text": "below_min_order_amount",
"side": "buy",
"suppressed_reason": "below_min_order_amount",
"symbol": "sz159827",
"w_capped": 0.017845020000000007
},
{
"amount": 1733.3999999999999,
"amount_disp": "1,733.40 元",
"emitted": false,
"name": "融通创业板ETF",
"price": 0.963,
"qty": 1800,
"qty_disp": "1,800",
"reason": "below_min_order_amount",
"reason_text": "below_min_order_amount",
"side": "buy",
"suppressed_reason": "below_min_order_amount",
"symbol": "sz159808",
"w_capped": 0.017845020000000007
},
{
"amount": 1782.0,
"amount_disp": "1,782.00 元",
"emitted": false,
"name": "富国中证沪港深500ETF",
"price": 0.891,
"qty": 2000,
"qty_disp": "2,000",
"reason": "below_min_order_amount",
"reason_text": "below_min_order_amount",
"side": "buy",
"suppressed_reason": "below_min_order_amount",
"symbol": "sh517100",
"w_capped": 0.017845020000000007
},
{
"amount": 1728.0,
"amount_disp": "1,728.00 元",
"emitted": false,
"name": "西部利得深证红利ETF",
"price": 0.72,
"qty": 2400,
"qty_disp": "2,400",
"reason": "below_min_order_amount",
"reason_text": "below_min_order_amount",
"side": "buy",
"suppressed_reason": "below_min_order_amount",
"symbol": "sz159708",
"w_capped": 0.017845020000000007
},
{
"amount": 1611.6,
"amount_disp": "1,611.60 元",
"emitted": false,
"name": "华泰柏瑞中证1000ETF",
"price": 2.686,
"qty": 600,
"qty_disp": "600",
"reason": "below_min_order_amount",
"reason_text": "below_min_order_amount",
"side": "buy",
"suppressed_reason": "below_min_order_amount",
"symbol": "sh516300",
"w_capped": 0.017845020000000007
},
{
"amount": 1689.6000000000001,
"amount_disp": "1,689.60 元",
"emitted": false,
"name": "汇安上证证券ETF",
"price": 1.056,
"qty": 1600,
"qty_disp": "1,600",
"reason": "below_min_order_amount",
"reason_text": "below_min_order_amount",
"side": "buy",
"suppressed_reason": "below_min_order_amount",
"symbol": "sh510200",
"w_capped": 0.017845020000000007
},
{
"amount": 1754.3999999999999,
"amount_disp": "1,754.40 元",
"emitted": false,
"name": "平安中证医药及医疗器械创新ETF",
"price": 0.344,
"qty": 5100,
"qty_disp": "5,100",
"reason": "below_min_order_amount",
"reason_text": "below_min_order_amount",
"side": "buy",
"suppressed_reason": "below_min_order_amount",
"symbol": "sh516820",
"w_capped": 0.017845020000000007
},
{
"amount": 1750.0,
"amount_disp": "1,750.00 元",
"emitted": false,
"name": "易方达中证军工ETF",
"price": 0.625,
"qty": 2800,
"qty_disp": "2,800",
"reason": "below_min_order_amount",
"reason_text": "below_min_order_amount",
"side": "buy",
"suppressed_reason": "below_min_order_amount",
"symbol": "sh512560",
"w_capped": 0.017845020000000007
},
{
"amount": 1693.8,
"amount_disp": "1,693.80 元",
"emitted": false,
"name": "汇添富中证中药ETF",
"price": 0.941,
"qty": 1800,
"qty_disp": "1,800",
"reason": "below_min_order_amount",
"reason_text": "below_min_order_amount",
"side": "buy",
"suppressed_reason": "below_min_order_amount",
"symbol": "sh560080",
"w_capped": 0.017845020000000007
},
{
"amount": 1720.4,
"amount_disp": "1,720.40 元",
"emitted": false,
"name": "广发中证军工ETF",
"price": 1.012,
"qty": 1700,
"qty_disp": "1,700",
"reason": "below_min_order_amount",
"reason_text": "below_min_order_amount",
"side": "buy",
"suppressed_reason": "below_min_order_amount",
"symbol": "sh512680",
"w_capped": 0.017845020000000007
},
{
"amount": 1779.3999999999999,
"amount_disp": "1,779.40 元",
"emitted": false,
"name": "华宝中证军工ETF",
"price": 0.574,
"qty": 3100,
"qty_disp": "3,100",
"reason": "below_min_order_amount",
"reason_text": "below_min_order_amount",
"side": "buy",
"suppressed_reason": "below_min_order_amount",
"symbol": "sh512810",
"w_capped": 0.017845020000000007
},
{
"amount": 1667.4,
"amount_disp": "1,667.40 元",
"emitted": false,
"name": "华夏医药ETF",
"price": 2.382,
"qty": 700,
"qty_disp": "700",
"reason": "below_min_order_amount",
"reason_text": "below_min_order_amount",
"side": "buy",
"suppressed_reason": "below_min_order_amount",
"symbol": "sh510660",
"w_capped": 0.017845020000000007
},
{
"amount": 1582.2,
"amount_disp": "1,582.20 元",
"emitted": false,
"name": "华夏中证1000ETF",
"price": 2.637,
"qty": 600,
"qty_disp": "600",
"reason": "below_min_order_amount",
"reason_text": "below_min_order_amount",
"side": "buy",
"suppressed_reason": "below_min_order_amount",
"symbol": "sz159845",
"w_capped": 0.017845020000000007
},
{
"amount": 1778.4,
"amount_disp": "1,778.40 元",
"emitted": false,
"name": "国泰中证军工ETF",
"price": 0.988,
"qty": 1800,
"qty_disp": "1,800",
"reason": "below_min_order_amount",
"reason_text": "below_min_order_amount",
"side": "buy",
"suppressed_reason": "below_min_order_amount",
"symbol": "sh512660",
"w_capped": 0.017845020000000007
},
{
"amount": 1726.2,
"amount_disp": "1,726.20 元",
"emitted": false,
"name": "银华中证1000增强策略ETF",
"price": 1.233,
"qty": 1400,
"qty_disp": "1,400",
"reason": "below_min_order_amount",
"reason_text": "below_min_order_amount",
"side": "buy",
"suppressed_reason": "below_min_order_amount",
"symbol": "sz159677",
"w_capped": 0.017845020000000007
},
{
"amount": 1784.2,
"amount_disp": "1,784.20 元",
"emitted": false,
"name": "华宝新材料ETF",
"price": 0.811,
"qty": 2200,
"qty_disp": "2,200",
"reason": "below_min_order_amount",
"reason_text": "below_min_order_amount",
"side": "buy",
"suppressed_reason": "below_min_order_amount",
"symbol": "sh516360",
"w_capped": 0.017845020000000007
},
{
"amount": 1749.6,
"amount_disp": "1,749.60 元",
"emitted": false,
"name": "广发中证基建工程ETF",
"price": 0.972,
"qty": 1800,
"qty_disp": "1,800",
"reason": "below_min_order_amount",
"reason_text": "below_min_order_amount",
"side": "buy",
"suppressed_reason": "below_min_order_amount",
"symbol": "sh516970",
"w_capped": 0.017845020000000007
},
{
"amount": 1773.0,
"amount_disp": "1,773.00 元",
"emitted": false,
"name": "国泰中证生物医药ETF",
"price": 0.985,
"qty": 1800,
"qty_disp": "1,800",
"reason": "below_min_order_amount",
"reason_text": "below_min_order_amount",
"side": "buy",
"suppressed_reason": "below_min_order_amount",
"symbol": "sh512290",
"w_capped": 0.017845020000000007
},
{
"amount": 1765.0,
"amount_disp": "1,765.00 元",
"emitted": false,
"name": "天弘中证新材料主题ETF",
"price": 0.706,
"qty": 2500,
"qty_disp": "2,500",
"reason": "below_min_order_amount",
"reason_text": "below_min_order_amount",
"side": "buy",
"suppressed_reason": "below_min_order_amount",
"symbol": "sz159703",
"w_capped": 0.017845020000000007
},
{
"amount": 1780.0,
"amount_disp": "1,780.00 元",
"emitted": false,
"name": "华安中证细分医药ETF",
"price": 0.445,
"qty": 4000,
"qty_disp": "4,000",
"reason": "below_min_order_amount",
"reason_text": "below_min_order_amount",
"side": "buy",
"suppressed_reason": "below_min_order_amount",
"symbol": "sh512120",
"w_capped": 0.017845020000000007
},
{
"amount": 1776.5,
"amount_disp": "1,776.50 元",
"emitted": false,
"name": "银华中证基建ETF",
"price": 0.935,
"qty": 1900,
"qty_disp": "1,900",
"reason": "below_min_order_amount",
"reason_text": "below_min_order_amount",
"side": "buy",
"suppressed_reason": "below_min_order_amount",
"symbol": "sh516950",
"w_capped": 0.017845020000000007
},
{
"amount": 1678.3,
"amount_disp": "1,678.30 元",
"emitted": false,
"name": "汇添富中证医药卫生ETF",
"price": 1.291,
"qty": 1300,
"qty_disp": "1,300",
"reason": "below_min_order_amount",
"reason_text": "below_min_order_amount",
"side": "buy",
"suppressed_reason": "below_min_order_amount",
"symbol": "sz159929",
"w_capped": 0.017845020000000007
},
{
"amount": 1502.8,
"amount_disp": "1,502.80 元",
"emitted": false,
"name": "华夏中小企业100ETF",
"price": 3.757,
"qty": 400,
"qty_disp": "400",
"reason": "below_min_order_amount",
"reason_text": "below_min_order_amount",
"side": "buy",
"suppressed_reason": "below_min_order_amount",
"symbol": "sz159902",
"w_capped": 0.017845020000000007
},
{
"amount": 1763.0,
"amount_disp": "1,763.00 元",
"emitted": false,
"name": "华夏创业板低波价值ETF",
"price": 0.43,
"qty": 4100,
"qty_disp": "4,100",
"reason": "below_min_order_amount",
"reason_text": "below_min_order_amount",
"side": "buy",
"suppressed_reason": "below_min_order_amount",
"symbol": "sz159966",
"w_capped": 0.017845020000000007
},
{
"amount": 1783.2,
"amount_disp": "1,783.20 元",
"emitted": false,
"name": "弘毅远方国证民企领先100ETF",
"price": 1.486,
"qty": 1200,
"qty_disp": "1,200",
"reason": "below_min_order_amount",
"reason_text": "below_min_order_amount",
"side": "buy",
"suppressed_reason": "below_min_order_amount",
"symbol": "sz159973",
"w_capped": 0.017845020000000007
},
{
"amount": 1615.2,
"amount_disp": "1,615.20 元",
"emitted": false,
"name": "嘉实中证500ETF",
"price": 2.692,
"qty": 600,
"qty_disp": "600",
"reason": "below_min_order_amount",
"reason_text": "below_min_order_amount",
"side": "buy",
"suppressed_reason": "below_min_order_amount",
"symbol": "sz159922",
"w_capped": 0.017845020000000007
},
{
"amount": 1715.7,
"amount_disp": "1,715.70 元",
"emitted": false,
"name": "广发国证2000ETF",
"price": 0.903,
"qty": 1900,
"qty_disp": "1,900",
"reason": "below_min_order_amount",
"reason_text": "below_min_order_amount",
"side": "buy",
"suppressed_reason": "below_min_order_amount",
"symbol": "sz159907",
"w_capped": 0.017845020000000007
},
{
"amount": 1753.4,
"amount_disp": "1,753.40 元",
"emitted": false,
"name": "嘉实医药健康100ETF",
"price": 0.797,
"qty": 2200,
"qty_disp": "2,200",
"reason": "below_min_order_amount",
"reason_text": "below_min_order_amount",
"side": "buy",
"suppressed_reason": "below_min_order_amount",
"symbol": "sh515960",
"w_capped": 0.017845020000000007
},
{
"amount": 1736.5,
"amount_disp": "1,736.50 元",
"emitted": false,
"name": "鹏华中证车联网主题ETF",
"price": 0.755,
"qty": 2300,
"qty_disp": "2,300",
"reason": "below_min_order_amount",
"reason_text": "below_min_order_amount",
"side": "buy",
"suppressed_reason": "below_min_order_amount",
"symbol": "sz159872",
"w_capped": 0.017845020000000007
},
{
"amount": 1714.5,
"amount_disp": "1,714.50 元",
"emitted": false,
"name": "国联安上证商品ETF",
"price": 1.143,
"qty": 1500,
"qty_disp": "1,500",
"reason": "below_min_order_amount",
"reason_text": "below_min_order_amount",
"side": "buy",
"suppressed_reason": "below_min_order_amount",
"symbol": "sh510170",
"w_capped": 0.017845020000000007
},
{
"amount": 1744.4,
"amount_disp": "1,744.40 元",
"emitted": false,
"name": "广发中证全指医药卫生ETF",
"price": 0.623,
"qty": 2800,
"qty_disp": "2,800",
"reason": "below_min_order_amount",
"reason_text": "below_min_order_amount",
"side": "buy",
"suppressed_reason": "below_min_order_amount",
"symbol": "sz159938",
"w_capped": 0.017845020000000007
},
{
"amount": 1715.6999999999998,
"amount_disp": "1,715.70 元",
"emitted": false,
"name": "华安中证沪港深科技100ETF",
"price": 0.817,
"qty": 2100,
"qty_disp": "2,100",
"reason": "below_min_order_amount",
"reason_text": "below_min_order_amount",
"side": "buy",
"suppressed_reason": "below_min_order_amount",
"symbol": "sh517360",
"w_capped": 0.017845020000000007
},
{
"amount": 1665.6,
"amount_disp": "1,665.60 元",
"emitted": false,
"name": "国寿安保创精选88ETF",
"price": 1.388,
"qty": 1200,
"qty_disp": "1,200",
"reason": "below_min_order_amount",
"reason_text": "below_min_order_amount",
"side": "buy",
"suppressed_reason": "below_min_order_amount",
"symbol": "sz159804",
"w_capped": 0.017845020000000007
},
{
"amount": 1676.4,
"amount_disp": "1,676.40 元",
"emitted": false,
"name": "易方达深证100ETF",
"price": 2.794,
"qty": 600,
"qty_disp": "600",
"reason": "below_min_order_amount",
"reason_text": "below_min_order_amount",
"side": "buy",
"suppressed_reason": "below_min_order_amount",
"symbol": "sz159901",
"w_capped": 0.017845020000000007
},
{
"amount": 1753.7,
"amount_disp": "1,753.70 元",
"emitted": false,
"name": "华泰柏瑞中证智能汽车主题ETF",
"price": 0.923,
"qty": 1900,
"qty_disp": "1,900",
"reason": "below_min_order_amount",
"reason_text": "below_min_order_amount",
"side": "buy",
"suppressed_reason": "below_min_order_amount",
"symbol": "sh516520",
"w_capped": 0.017845020000000007
},
{
"amount": 1711.9,
"amount_disp": "1,711.90 元",
"emitted": false,
"name": "易方达中证石化产业ETF",
"price": 0.901,
"qty": 1900,
"qty_disp": "1,900",
"reason": "below_min_order_amount",
"reason_text": "below_min_order_amount",
"side": "buy",
"suppressed_reason": "below_min_order_amount",
"symbol": "sh516570",
"w_capped": 0.017845020000000007
},
{
"amount": 1722.0,
"amount_disp": "1,722.00 元",
"emitted": false,
"name": "富国中证智能汽车主题ETF",
"price": 0.82,
"qty": 2100,
"qty_disp": "2,100",
"reason": "below_min_order_amount",
"reason_text": "below_min_order_amount",
"side": "buy",
"suppressed_reason": "below_min_order_amount",
"symbol": "sh515250",
"w_capped": 0.017845020000000007
},
{
"amount": 1729.8000000000002,
"amount_disp": "1,729.80 元",
"emitted": false,
"name": "工银瑞信中证创新药产业ETF",
"price": 0.558,
"qty": 3100,
"qty_disp": "3,100",
"reason": "below_min_order_amount",
"reason_text": "below_min_order_amount",
"side": "buy",
"suppressed_reason": "below_min_order_amount",
"symbol": "sh516060",
"w_capped": 0.017845020000000007
},
{
"amount": 1749.0,
"amount_disp": "1,749.00 元",
"emitted": false,
"name": "银华中证创新药产业ETF",
"price": 0.795,
"qty": 2200,
"qty_disp": "2,200",
"reason": "below_min_order_amount",
"reason_text": "below_min_order_amount",
"side": "buy",
"suppressed_reason": "below_min_order_amount",
"symbol": "sz159992",
"w_capped": 0.017845020000000007
},
{
"amount": 1760.2,
"amount_disp": "1,760.20 元",
"emitted": false,
"name": "鹏华中证国防ETF",
"price": 0.677,
"qty": 2600,
"qty_disp": "2,600",
"reason": "below_min_order_amount",
"reason_text": "below_min_order_amount",
"side": "buy",
"suppressed_reason": "below_min_order_amount",
"symbol": "sh512670",
"w_capped": 0.017845020000000007
},
{
"amount": 1720.8,
"amount_disp": "1,720.80 元",
"emitted": false,
"name": "广发中证沪港深科技龙头ETF",
"price": 0.717,
"qty": 2400,
"qty_disp": "2,400",
"reason": "below_min_order_amount",
"reason_text": "below_min_order_amount",
"side": "buy",
"suppressed_reason": "below_min_order_amount",
"symbol": "sh517350",
"w_capped": 0.017845020000000007
},
{
"amount": 1782.0,
"amount_disp": "1,782.00 元",
"emitted": false,
"name": "广发中证创新药产业ETF",
"price": 0.594,
"qty": 3000,
"qty_disp": "3,000",
"reason": "below_min_order_amount",
"reason_text": "below_min_order_amount",
"side": "buy",
"suppressed_reason": "below_min_order_amount",
"symbol": "sh515120",
"w_capped": 0.017845020000000007
},
{
"amount": 1696.7,
"amount_disp": "1,696.70 元",
"emitted": false,
"name": "华夏中证智能汽车主题ETF",
"price": 0.893,
"qty": 1900,
"qty_disp": "1,900",
"reason": "below_min_order_amount",
"reason_text": "below_min_order_amount",
"side": "buy",
"suppressed_reason": "below_min_order_amount",
"symbol": "sz159888",
"w_capped": 0.017845020000000007
},
{
"amount": 1778.4,
"amount_disp": "1,778.40 元",
"emitted": false,
"name": "工银瑞信中证稀有金属主题ETF",
"price": 0.988,
"qty": 1800,
"qty_disp": "1,800",
"reason": "below_min_order_amount",
"reason_text": "below_min_order_amount",
"side": "buy",
"suppressed_reason": "below_min_order_amount",
"symbol": "sz159671",
"w_capped": 0.017845020000000007
},
{
"amount": 1738.8,
"amount_disp": "1,738.80 元",
"emitted": false,
"name": "南方中证创新药产业ETF",
"price": 0.644,
"qty": 2700,
"qty_disp": "2,700",
"reason": "below_min_order_amount",
"reason_text": "below_min_order_amount",
"side": "buy",
"suppressed_reason": "below_min_order_amount",
"symbol": "sz159858",
"w_capped": 0.017845020000000007
},
{
"amount": 1783.5,
"amount_disp": "1,783.50 元",
"emitted": false,
"name": "建信中证创新药产业ETF",
"price": 0.615,
"qty": 2900,
"qty_disp": "2,900",
"reason": "below_min_order_amount",
"reason_text": "below_min_order_amount",
"side": "buy",
"suppressed_reason": "below_min_order_amount",
"symbol": "sz159835",
"w_capped": 0.017845020000000007
},
{
"amount": 1765.4,
"amount_disp": "1,765.40 元",
"emitted": false,
"name": "华泰柏瑞中证稀土产业ETF",
"price": 0.679,
"qty": 2600,
"qty_disp": "2,600",
"reason": "below_min_order_amount",
"reason_text": "below_min_order_amount",
"side": "buy",
"suppressed_reason": "below_min_order_amount",
"symbol": "sh516780",
"w_capped": 0.017845020000000007
},
{
"amount": 1778.0,
"amount_disp": "1,778.00 元",
"emitted": false,
"name": "易方达中证创新药产业ETF",
"price": 0.635,
"qty": 2800,
"qty_disp": "2,800",
"reason": "below_min_order_amount",
"reason_text": "below_min_order_amount",
"side": "buy",
"suppressed_reason": "below_min_order_amount",
"symbol": "sh516080",
"w_capped": 0.017845020000000007
},
{
"amount": 1746.3999999999999,
"amount_disp": "1,746.40 元",
"emitted": false,
"name": "招商中证生物科技主题ETF",
"price": 0.472,
"qty": 3700,
"qty_disp": "3,700",
"reason": "below_min_order_amount",
"reason_text": "below_min_order_amount",
"side": "buy",
"suppressed_reason": "below_min_order_amount",
"symbol": "sz159849",
"w_capped": 0.017845020000000007
},
{
"amount": 1660.8,
"amount_disp": "1,660.80 元",
"emitted": false,
"name": "嘉实中证稀土产业ETF",
"price": 1.384,
"qty": 1200,
"qty_disp": "1,200",
"reason": "below_min_order_amount",
"reason_text": "below_min_order_amount",
"side": "buy",
"suppressed_reason": "below_min_order_amount",
"symbol": "sh516150",
"w_capped": 0.017845020000000007
},
{
"amount": 1778.4,
"amount_disp": "1,778.40 元",
"emitted": false,
"name": "易方达中证生物科技主题ETF",
"price": 0.468,
"qty": 3800,
"qty_disp": "3,800",
"reason": "below_min_order_amount",
"reason_text": "below_min_order_amount",
"side": "buy",
"suppressed_reason": "below_min_order_amount",
"symbol": "sz159837",
"w_capped": 0.017845020000000007
},
{
"amount": 0.0,
"amount_disp": "0.00 元",
"emitted": false,
"name": "华夏中证生物科技主题ETF",
"price": 0.598,
"qty": 0,
"qty_disp": "0",
"reason": "zero_weight",
"reason_text": "zero_weight",
"side": "buy",
"suppressed_reason": "zero_weight",
"symbol": "sh516500",
"w_capped": 0.0
},
{
"amount": 0.0,
"amount_disp": "0.00 元",
"emitted": false,
"name": "易方达中证医疗ETF",
"price": 0.397,
"qty": 0,
"qty_disp": "0",
"reason": "zero_weight",
"reason_text": "zero_weight",
"side": "buy",
"suppressed_reason": "zero_weight",
"symbol": "sz159847",
"w_capped": 0.0
},
{
"amount": 0.0,
"amount_disp": "0.00 元",
"emitted": false,
"name": "华宝中证医疗ETF",
"price": 0.331,
"qty": 0,
"qty_disp": "0",
"reason": "zero_weight",
"reason_text": "zero_weight",
"side": "buy",
"suppressed_reason": "zero_weight",
"symbol": "sh512170",
"w_capped": 0.0
},
{
"amount": 0.0,
"amount_disp": "0.00 元",
"emitted": false,
"name": "国泰中证800汽车与零部件ETF",
"price": 1.014,
"qty": 0,
"qty_disp": "0",
"reason": "zero_weight",
"reason_text": "zero_weight",
"side": "buy",
"suppressed_reason": "zero_weight",
"symbol": "sh516110",
"w_capped": 0.0
},
{
"amount": 0.0,
"amount_disp": "0.00 元",
"emitted": false,
"name": "国泰中证医疗ETF",
"price": 0.412,
"qty": 0,
"qty_disp": "0",
"reason": "zero_weight",
"reason_text": "zero_weight",
"side": "buy",
"suppressed_reason": "zero_weight",
"symbol": "sz159828",
"w_capped": 0.0
},
{
"amount": 0.0,
"amount_disp": "0.00 元",
"emitted": false,
"name": "招商中证全指医疗器械ETF",
"price": 0.474,
"qty": 0,
"qty_disp": "0",
"reason": "zero_weight",
"reason_text": "zero_weight",
"side": "buy",
"suppressed_reason": "zero_weight",
"symbol": "sz159898",
"w_capped": 0.0
},
{
"amount": 0.0,
"amount_disp": "0.00 元",
"emitted": false,
"name": "易方达沪深300ETF",
"price": 4.011,
"qty": 0,
"qty_disp": "0",
"reason": "zero_weight",
"reason_text": "zero_weight",
"side": "buy",
"suppressed_reason": "zero_weight",
"symbol": "sh510310",
"w_capped": 0.0
},
{
"amount": 0.0,
"amount_disp": "0.00 元",
"emitted": false,
"name": "建信中证全指医疗保健设备与服务ETF",
"price": 0.365,
"qty": 0,
"qty_disp": "0",
"reason": "zero_weight",
"reason_text": "zero_weight",
"side": "buy",
"suppressed_reason": "zero_weight",
"symbol": "sz159891",
"w_capped": 0.0
},
{
"amount": 0.0,
"amount_disp": "0.00 元",
"emitted": false,
"name": "国泰中证细分化工产业主题ETF",
"price": 0.742,
"qty": 0,
"qty_disp": "0",
"reason": "zero_weight",
"reason_text": "zero_weight",
"side": "buy",
"suppressed_reason": "zero_weight",
"symbol": "sh516220",
"w_capped": 0.0
},
{
"amount": 0.0,
"amount_disp": "0.00 元",
"emitted": false,
"name": "南方中证500ETF",
"price": 6.639,
"qty": 0,
"qty_disp": "0",
"reason": "zero_weight",
"reason_text": "zero_weight",
"side": "buy",
"suppressed_reason": "zero_weight",
"symbol": "sh510500",
"w_capped": 0.0
},
{
"amount": 0.0,
"amount_disp": "0.00 元",
"emitted": false,
"name": "永赢中证全指医疗器械ETF",
"price": 0.421,
"qty": 0,
"qty_disp": "0",
"reason": "zero_weight",
"reason_text": "zero_weight",
"side": "buy",
"suppressed_reason": "zero_weight",
"symbol": "sz159883",
"w_capped": 0.0
},
{
"amount": 0.0,
"amount_disp": "0.00 元",
"emitted": false,
"name": "富国中证军工龙头ETF",
"price": 0.572,
"qty": 0,
"qty_disp": "0",
"reason": "zero_weight",
"reason_text": "zero_weight",
"side": "buy",
"suppressed_reason": "zero_weight",
"symbol": "sh512710",
"w_capped": 0.0
},
{
"amount": 0.0,
"amount_disp": "0.00 元",
"emitted": false,
"name": "南方中证1000ETF",
"price": 2.57,
"qty": 0,
"qty_disp": "0",
"reason": "zero_weight",
"reason_text": "zero_weight",
"side": "buy",
"suppressed_reason": "zero_weight",
"symbol": "sh512100",
"w_capped": 0.0
},
{
"amount": 0.0,
"amount_disp": "0.00 元",
"emitted": false,
"name": "华夏中证全指房地产ETF",
"price": 0.515,
"qty": 0,
"qty_disp": "0",
"reason": "zero_weight",
"reason_text": "zero_weight",
"side": "buy",
"suppressed_reason": "zero_weight",
"symbol": "sh515060",
"w_capped": 0.0
},
{
"amount": 0.0,
"amount_disp": "0.00 元",
"emitted": false,
"name": "天弘中证全指医疗保健设备与服务ETF",
"price": 0.503,
"qty": 0,
"qty_disp": "0",
"reason": "zero_weight",
"reason_text": "zero_weight",
"side": "buy",
"suppressed_reason": "zero_weight",
"symbol": "sz159873",
"w_capped": 0.0
},
{
"amount": 0.0,
"amount_disp": "0.00 元",
"emitted": false,
"name": "大成中证全指医疗保健设备与服务ETF",
"price": 0.409,
"qty": 0,
"qty_disp": "0",
"reason": "zero_weight",
"reason_text": "zero_weight",
"side": "buy",
"suppressed_reason": "zero_weight",
"symbol": "sh516610",
"w_capped": 0.0
},
{
"amount": 0.0,
"amount_disp": "0.00 元",
"emitted": false,
"name": "广发中证全指原材料ETF",
"price": 1.174,
"qty": 0,
"qty_disp": "0",
"reason": "zero_weight",
"reason_text": "zero_weight",
"side": "buy",
"suppressed_reason": "zero_weight",
"symbol": "sz159944",
"w_capped": 0.0
},
{
"amount": 0.0,
"amount_disp": "0.00 元",
"emitted": false,
"name": "南方中证房地产ETF",
"price": 1.068,
"qty": 0,
"qty_disp": "0",
"reason": "zero_weight",
"reason_text": "zero_weight",
"side": "buy",
"suppressed_reason": "zero_weight",
"symbol": "sh512200",
"w_capped": 0.0
},
{
"amount": 0.0,
"amount_disp": "0.00 元",
"emitted": false,
"name": "富国中证细分化工产业主题ETF",
"price": 0.72,
"qty": 0,
"qty_disp": "0",
"reason": "zero_weight",
"reason_text": "zero_weight",
"side": "buy",
"suppressed_reason": "zero_weight",
"symbol": "sh516120",
"w_capped": 0.0
},
{
"amount": 0.0,
"amount_disp": "0.00 元",
"emitted": false,
"name": "华宝化工ETF",
"price": 0.702,
"qty": 0,
"qty_disp": "0",
"reason": "zero_weight",
"reason_text": "zero_weight",
"side": "buy",
"suppressed_reason": "zero_weight",
"symbol": "sh516020",
"w_capped": 0.0
},
{
"amount": 0.0,
"amount_disp": "0.00 元",
"emitted": false,
"name": "易方达中证内地低碳经济主题ETF",
"price": 0.483,
"qty": 0,
"qty_disp": "0",
"reason": "zero_weight",
"reason_text": "zero_weight",
"side": "buy",
"suppressed_reason": "zero_weight",
"symbol": "sh516070",
"w_capped": 0.0
},
{
"amount": 0.0,
"amount_disp": "0.00 元",
"emitted": false,
"name": "华夏中证装备产业ETF",
"price": 0.751,
"qty": 0,
"qty_disp": "0",
"reason": "zero_weight",
"reason_text": "zero_weight",
"side": "buy",
"suppressed_reason": "zero_weight",
"symbol": "sh516320",
"w_capped": 0.0
},
{
"amount": 0.0,
"amount_disp": "0.00 元",
"emitted": false,
"name": "鹏华中证细分化工产业ETF",
"price": 0.656,
"qty": 0,
"qty_disp": "0",
"reason": "zero_weight",
"reason_text": "zero_weight",
"side": "buy",
"suppressed_reason": "zero_weight",
"symbol": "sz159870",
"w_capped": 0.0
},
{
"amount": 0.0,
"amount_disp": "0.00 元",
"emitted": false,
"name": "鹏华中证内地低碳经济主题ETF",
"price": 0.589,
"qty": 0,
"qty_disp": "0",
"reason": "zero_weight",
"reason_text": "zero_weight",
"side": "buy",
"suppressed_reason": "zero_weight",
"symbol": "sz159885",
"w_capped": 0.0
},
{
"amount": 0.0,
"amount_disp": "0.00 元",
"emitted": false,
"name": "鹏华国证疫苗与生物科技ETF",
"price": 0.539,
"qty": 0,
"qty_disp": "0",
"reason": "zero_weight",
"reason_text": "zero_weight",
"side": "buy",
"suppressed_reason": "zero_weight",
"symbol": "sz159657",
"w_capped": 0.0
},
{
"amount": 0.0,
"amount_disp": "0.00 元",
"emitted": false,
"name": "富国国证疫苗与生物科技ETF",
"price": 0.56,
"qty": 0,
"qty_disp": "0",
"reason": "zero_weight",
"reason_text": "zero_weight",
"side": "buy",
"suppressed_reason": "zero_weight",
"symbol": "sz159645",
"w_capped": 0.0
},
{
"amount": 0.0,
"amount_disp": "0.00 元",
"emitted": false,
"name": "国泰中证细分机械设备产业主题ETF",
"price": 0.704,
"qty": 0,
"qty_disp": "0",
"reason": "zero_weight",
"reason_text": "zero_weight",
"side": "buy",
"suppressed_reason": "zero_weight",
"symbol": "sh516960",
"w_capped": 0.0
},
{
"amount": 0.0,
"amount_disp": "0.00 元",
"emitted": false,
"name": "富国中证细分机械设备产业主题ETF",
"price": 0.719,
"qty": 0,
"qty_disp": "0",
"reason": "zero_weight",
"reason_text": "zero_weight",
"side": "buy",
"suppressed_reason": "zero_weight",
"symbol": "sz159886",
"w_capped": 0.0
},
{
"amount": 0.0,
"amount_disp": "0.00 元",
"emitted": false,
"name": "汇添富国证生物医药ETF",
"price": 0.331,
"qty": 0,
"qty_disp": "0",
"reason": "zero_weight",
"reason_text": "zero_weight",
"side": "buy",
"suppressed_reason": "zero_weight",
"symbol": "sz159839",
"w_capped": 0.0
},
{
"amount": 0.0,
"amount_disp": "0.00 元",
"emitted": false,
"name": "广发中证环保ETF",
"price": 0.973,
"qty": 0,
"qty_disp": "0",
"reason": "zero_weight",
"reason_text": "zero_weight",
"side": "buy",
"suppressed_reason": "zero_weight",
"symbol": "sh512580",
"w_capped": 0.0
},
{
"amount": 0.0,
"amount_disp": "0.00 元",
"emitted": false,
"name": "易方达上证50ETF",
"price": 2.903,
"qty": 0,
"qty_disp": "0",
"reason": "zero_weight",
"reason_text": "zero_weight",
"side": "buy",
"suppressed_reason": "zero_weight",
"symbol": "sh510100",
"w_capped": 0.0
},
{
"amount": 0.0,
"amount_disp": "0.00 元",
"emitted": false,
"name": "南方沪深300ETF",
"price": 4.058,
"qty": 0,
"qty_disp": "0",
"reason": "zero_weight",
"reason_text": "zero_weight",
"side": "buy",
"suppressed_reason": "zero_weight",
"symbol": "sz159925",
"w_capped": 0.0
},
{
"amount": 0.0,
"amount_disp": "0.00 元",
"emitted": false,
"name": "广发中证国新央企股东回报ETF",
"price": 1.214,
"qty": 0,
"qty_disp": "0",
"reason": "zero_weight",
"reason_text": "zero_weight",
"side": "buy",
"suppressed_reason": "zero_weight",
"symbol": "sh560700",
"w_capped": 0.0
},
{
"amount": 0.0,
"amount_disp": "0.00 元",
"emitted": false,
"name": "银华中证有色金属ETF",
"price": 0.722,
"qty": 0,
"qty_disp": "0",
"reason": "zero_weight",
"reason_text": "zero_weight",
"side": "buy",
"suppressed_reason": "zero_weight",
"symbol": "sz159871",
"w_capped": 0.0
},
{
"amount": 0.0,
"amount_disp": "0.00 元",
"emitted": false,
"name": "国泰中证计算机主题ETF",
"price": 1.024,
"qty": 0,
"qty_disp": "0",
"reason": "zero_weight",
"reason_text": "zero_weight",
"side": "buy",
"suppressed_reason": "zero_weight",
"symbol": "sh512720",
"w_capped": 0.0
},
{
"amount": 0.0,
"amount_disp": "0.00 元",
"emitted": false,
"name": "天弘国证生物医药ETF",
"price": 0.354,
"qty": 0,
"qty_disp": "0",
"reason": "zero_weight",
"reason_text": "zero_weight",
"side": "buy",
"suppressed_reason": "zero_weight",
"symbol": "sz159859",
"w_capped": 0.0
},
{
"amount": 0.0,
"amount_disp": "0.00 元",
"emitted": false,
"name": "招商中证疫苗与生物技术ETF",
"price": 0.572,
"qty": 0,
"qty_disp": "0",
"reason": "zero_weight",
"reason_text": "zero_weight",
"side": "buy",
"suppressed_reason": "zero_weight",
"symbol": "sh561920",
"w_capped": 0.0
},
{
"amount": 0.0,
"amount_disp": "0.00 元",
"emitted": false,
"name": "国泰中证有色金属ETF",
"price": 0.689,
"qty": 0,
"qty_disp": "0",
"reason": "zero_weight",
"reason_text": "zero_weight",
"side": "buy",
"suppressed_reason": "zero_weight",
"symbol": "sz159881",
"w_capped": 0.0
},
{
"amount": 0.0,
"amount_disp": "0.00 元",
"emitted": false,
"name": "华宝有色金属ETF",
"price": 0.733,
"qty": 0,
"qty_disp": "0",
"reason": "zero_weight",
"reason_text": "zero_weight",
"side": "buy",
"suppressed_reason": "zero_weight",
"symbol": "sz159876",
"w_capped": 0.0
},
{
"amount": 0.0,
"amount_disp": "0.00 元",
"emitted": false,
"name": "国泰中证环保产业50ETF",
"price": 0.855,
"qty": 0,
"qty_disp": "0",
"reason": "zero_weight",
"reason_text": "zero_weight",
"side": "buy",
"suppressed_reason": "zero_weight",
"symbol": "sz159861",
"w_capped": 0.0
},
{
"amount": 0.0,
"amount_disp": "0.00 元",
"emitted": false,
"name": "嘉实中证疫苗与生物技术ETF",
"price": 0.57,
"qty": 0,
"qty_disp": "0",
"reason": "zero_weight",
"reason_text": "zero_weight",
"side": "buy",
"suppressed_reason": "zero_weight",
"symbol": "sh562860",
"w_capped": 0.0
},
{
"amount": 0.0,
"amount_disp": "0.00 元",
"emitted": false,
"name": "工银瑞信中证线上消费ETF",
"price": 0.703,
"qty": 0,
"qty_disp": "0",
"reason": "zero_weight",
"reason_text": "zero_weight",
"side": "buy",
"suppressed_reason": "zero_weight",
"symbol": "sz159725",
"w_capped": 0.0
},
{
"amount": 0.0,
"amount_disp": "0.00 元",
"emitted": false,
"name": "万家中证工业有色金属主题ETF",
"price": 1.195,
"qty": 0,
"qty_disp": "0",
"reason": "zero_weight",
"reason_text": "zero_weight",
"side": "buy",
"suppressed_reason": "zero_weight",
"symbol": "sh560860",
"w_capped": 0.0
},
{
"amount": 0.0,
"amount_disp": "0.00 元",
"emitted": false,
"name": "工银沪深300ETF",
"price": 4.354,
"qty": 0,
"qty_disp": "0",
"reason": "zero_weight",
"reason_text": "zero_weight",
"side": "buy",
"suppressed_reason": "zero_weight",
"symbol": "sh510350",
"w_capped": 0.0
},
{
"amount": 0.0,
"amount_disp": "0.00 元",
"emitted": false,
"name": "易方达中证智能电动汽车ETF",
"price": 0.87,
"qty": 0,
"qty_disp": "0",
"reason": "zero_weight",
"reason_text": "zero_weight",
"side": "buy",
"suppressed_reason": "zero_weight",
"symbol": "sh516590",
"w_capped": 0.0
},
{
"amount": 0.0,
"amount_disp": "0.00 元",
"emitted": false,
"name": "嘉实沪深300ETF",
"price": 4.313,
"qty": 0,
"qty_disp": "0",
"reason": "zero_weight",
"reason_text": "zero_weight",
"side": "buy",
"suppressed_reason": "zero_weight",
"symbol": "sz159919",
"w_capped": 0.0
},
{
"amount": 0.0,
"amount_disp": "0.00 元",
"emitted": false,
"name": "国泰中证有色金属矿业主题ETF",
"price": 0.71,
"qty": 0,
"qty_disp": "0",
"reason": "zero_weight",
"reason_text": "zero_weight",
"side": "buy",
"suppressed_reason": "zero_weight",
"symbol": "sh561330",
"w_capped": 0.0
},
{
"amount": 0.0,
"amount_disp": "0.00 元",
"emitted": false,
"name": "华宝智能电动汽车ETF",
"price": 0.689,
"qty": 0,
"qty_disp": "0",
"reason": "zero_weight",
"reason_text": "zero_weight",
"side": "buy",
"suppressed_reason": "zero_weight",
"symbol": "sh516380",
"w_capped": 0.0
},
{
"amount": 0.0,
"amount_disp": "0.00 元",
"emitted": false,
"name": "汇添富中证国新央企股东回报ETF",
"price": 1.146,
"qty": 0,
"qty_disp": "0",
"reason": "zero_weight",
"reason_text": "zero_weight",
"side": "buy",
"suppressed_reason": "zero_weight",
"symbol": "sh560070",
"w_capped": 0.0
},
{
"amount": 0.0,
"amount_disp": "0.00 元",
"emitted": false,
"name": "泰康中证智能电动汽车ETF",
"price": 0.566,
"qty": 0,
"qty_disp": "0",
"reason": "zero_weight",
"reason_text": "zero_weight",
"side": "buy",
"suppressed_reason": "zero_weight",
"symbol": "sz159720",
"w_capped": 0.0
},
{
"amount": 0.0,
"amount_disp": "0.00 元",
"emitted": false,
"name": "华夏中证细分有色金属产业主题ETF",
"price": 1.376,
"qty": 0,
"qty_disp": "0",
"reason": "zero_weight",
"reason_text": "zero_weight",
"side": "buy",
"suppressed_reason": "zero_weight",
"symbol": "sh516650",
"w_capped": 0.0
},
{
"amount": 0.0,
"amount_disp": "0.00 元",
"emitted": false,
"name": "汇添富中证细分有色金属产业主题ETF",
"price": 1.221,
"qty": 0,
"qty_disp": "0",
"reason": "zero_weight",
"reason_text": "zero_weight",
"side": "buy",
"suppressed_reason": "zero_weight",
"symbol": "sz159652",
"w_capped": 0.0
},
{
"amount": 0.0,
"amount_disp": "0.00 元",
"emitted": false,
"name": "华宝中证绿色能源ETF",
"price": 0.688,
"qty": 0,
"qty_disp": "0",
"reason": "zero_weight",
"reason_text": "zero_weight",
"side": "buy",
"suppressed_reason": "zero_weight",
"symbol": "sh562010",
"w_capped": 0.0
},
{
"amount": 0.0,
"amount_disp": "0.00 元",
"emitted": false,
"name": "鹏华国证有色金属行业ETF",
"price": 0.72,
"qty": 0,
"qty_disp": "0",
"reason": "zero_weight",
"reason_text": "zero_weight",
"side": "buy",
"suppressed_reason": "zero_weight",
"symbol": "sz159880",
"w_capped": 0.0
},
{
"amount": 0.0,
"amount_disp": "0.00 元",
"emitted": false,
"name": "银华中证影视主题ETF",
"price": 0.787,
"qty": 0,
"qty_disp": "0",
"reason": "zero_weight",
"reason_text": "zero_weight",
"side": "buy",
"suppressed_reason": "zero_weight",
"symbol": "sz159855",
"w_capped": 0.0
},
{
"amount": 0.0,
"amount_disp": "0.00 元",
"emitted": false,
"name": "华泰柏瑞中证中央企业红利ETF",
"price": 1.292,
"qty": 0,
"qty_disp": "0",
"reason": "zero_weight",
"reason_text": "zero_weight",
"side": "buy",
"suppressed_reason": "zero_weight",
"symbol": "sh561580",
"w_capped": 0.0
},
{
"amount": 0.0,
"amount_disp": "0.00 元",
"emitted": false,
"name": "汇添富中证银行ETF",
"price": 1.58,
"qty": 0,
"qty_disp": "0",
"reason": "zero_weight",
"reason_text": "zero_weight",
"side": "buy",
"suppressed_reason": "zero_weight",
"symbol": "sh512820",
"w_capped": 0.0
},
{
"amount": 0.0,
"amount_disp": "0.00 元",
"emitted": false,
"name": "国泰中证全指建筑材料ETF",
"price": 0.47,
"qty": 0,
"qty_disp": "0",
"reason": "zero_weight",
"reason_text": "zero_weight",
"side": "buy",
"suppressed_reason": "zero_weight",
"symbol": "sz159745",
"w_capped": 0.0
},
{
"amount": 0.0,
"amount_disp": "0.00 元",
"emitted": false,
"name": "平安沪深300ETF",
"price": 4.701,
"qty": 0,
"qty_disp": "0",
"reason": "zero_weight",
"reason_text": "zero_weight",
"side": "buy",
"suppressed_reason": "zero_weight",
"symbol": "sh510390",
"w_capped": 0.0
},
{
"amount": 0.0,
"amount_disp": "0.00 元",
"emitted": false,
"name": "国泰中证新能源汽车ETF",
"price": 0.548,
"qty": 0,
"qty_disp": "0",
"reason": "zero_weight",
"reason_text": "zero_weight",
"side": "buy",
"suppressed_reason": "zero_weight",
"symbol": "sz159806",
"w_capped": 0.0
},
{
"amount": 0.0,
"amount_disp": "0.00 元",
"emitted": false,
"name": "华夏中证新能源汽车ETF",
"price": 1.25,
"qty": 0,
"qty_disp": "0",
"reason": "zero_weight",
"reason_text": "zero_weight",
"side": "buy",
"suppressed_reason": "zero_weight",
"symbol": "sh515030",
"w_capped": 0.0
},
{
"amount": 0.0,
"amount_disp": "0.00 元",
"emitted": false,
"name": "华安中证新能源汽车ETF",
"price": 0.757,
"qty": 0,
"qty_disp": "0",
"reason": "zero_weight",
"reason_text": "zero_weight",
"side": "buy",
"suppressed_reason": "zero_weight",
"symbol": "sh516660",
"w_capped": 0.0
},
{
"amount": 0.0,
"amount_disp": "0.00 元",
"emitted": false,
"name": "博时新能源汽车ETF",
"price": 0.842,
"qty": 0,
"qty_disp": "0",
"reason": "zero_weight",
"reason_text": "zero_weight",
"side": "buy",
"suppressed_reason": "zero_weight",
"symbol": "sz159824",
"w_capped": 0.0
},
{
"amount": 0.0,
"amount_disp": "0.00 元",
"emitted": false,
"name": "平安中证新能源汽车产业ETF",
"price": 1.674,
"qty": 0,
"qty_disp": "0",
"reason": "zero_weight",
"reason_text": "zero_weight",
"side": "buy",
"suppressed_reason": "zero_weight",
"symbol": "sh515700",
"w_capped": 0.0
},
{
"amount": 0.0,
"amount_disp": "0.00 元",
"emitted": false,
"name": "广发中证光伏龙头30ETF",
"price": 0.514,
"qty": 0,
"qty_disp": "0",
"reason": "zero_weight",
"reason_text": "zero_weight",
"side": "buy",
"suppressed_reason": "zero_weight",
"symbol": "sh560980",
"w_capped": 0.0
},
{
"amount": 0.0,
"amount_disp": "0.00 元",
"emitted": false,
"name": "汇添富中证新能源汽车产业ETF",
"price": 0.664,
"qty": 0,
"qty_disp": "0",
"reason": "zero_weight",
"reason_text": "zero_weight",
"side": "buy",
"suppressed_reason": "zero_weight",
"symbol": "sh516390",
"w_capped": 0.0
},
{
"amount": 0.0,
"amount_disp": "0.00 元",
"emitted": false,
"name": "广发中证传媒ETF",
"price": 0.755,
"qty": 0,
"qty_disp": "0",
"reason": "zero_weight",
"reason_text": "zero_weight",
"side": "buy",
"suppressed_reason": "zero_weight",
"symbol": "sh512980",
"w_capped": 0.0
},
{
"amount": 0.0,
"amount_disp": "0.00 元",
"emitted": false,
"name": "鹏华中证传媒ETF",
"price": 1.058,
"qty": 0,
"qty_disp": "0",
"reason": "zero_weight",
"reason_text": "zero_weight",
"side": "buy",
"suppressed_reason": "zero_weight",
"symbol": "sz159805",
"w_capped": 0.0
},
{
"amount": 0.0,
"amount_disp": "0.00 元",
"emitted": false,
"name": "南方中证新能源ETF",
"price": 1.898,
"qty": 0,
"qty_disp": "0",
"reason": "zero_weight",
"reason_text": "zero_weight",
"side": "buy",
"suppressed_reason": "zero_weight",
"symbol": "sh516160",
"w_capped": 0.0
},
{
"amount": 0.0,
"amount_disp": "0.00 元",
"emitted": false,
"name": "易方达中证新能源ETF",
"price": 0.378,
"qty": 0,
"qty_disp": "0",
"reason": "zero_weight",
"reason_text": "zero_weight",
"side": "buy",
"suppressed_reason": "zero_weight",
"symbol": "sh516090",
"w_capped": 0.0
},
{
"amount": 0.0,
"amount_disp": "0.00 元",
"emitted": false,
"name": "华夏中证新能源ETF",
"price": 0.697,
"qty": 0,
"qty_disp": "0",
"reason": "zero_weight",
"reason_text": "zero_weight",
"side": "buy",
"suppressed_reason": "zero_weight",
"symbol": "sh516850",
"w_capped": 0.0
},
{
"amount": 0.0,
"amount_disp": "0.00 元",
"emitted": false,
"name": "华泰柏瑞中证沪港深互联网ETF",
"price": 0.572,
"qty": 0,
"qty_disp": "0",
"reason": "zero_weight",
"reason_text": "zero_weight",
"side": "buy",
"suppressed_reason": "zero_weight",
"symbol": "sh517050",
"w_capped": 0.0
},
{
"amount": 0.0,
"amount_disp": "0.00 元",
"emitted": false,
"name": "银华中证光伏产业ETF",
"price": 0.57,
"qty": 0,
"qty_disp": "0",
"reason": "zero_weight",
"reason_text": "zero_weight",
"side": "buy",
"suppressed_reason": "zero_weight",
"symbol": "sh516880",
"w_capped": 0.0
},
{
"amount": 0.0,
"amount_disp": "0.00 元",
"emitted": false,
"name": "天弘中证光伏产业ETF",
"price": 0.572,
"qty": 0,
"qty_disp": "0",
"reason": "zero_weight",
"reason_text": "zero_weight",
"side": "buy",
"suppressed_reason": "zero_weight",
"symbol": "sz159857",
"w_capped": 0.0
},
{
"amount": 0.0,
"amount_disp": "0.00 元",
"emitted": false,
"name": "华泰柏瑞中证光伏产业ETF",
"price": 0.667,
"qty": 0,
"qty_disp": "0",
"reason": "zero_weight",
"reason_text": "zero_weight",
"side": "buy",
"suppressed_reason": "zero_weight",
"symbol": "sh515790",
"w_capped": 0.0
},
{
"amount": 0.0,
"amount_disp": "0.00 元",
"emitted": false,
"name": "平安中证光伏产业ETF",
"price": 0.553,
"qty": 0,
"qty_disp": "0",
"reason": "zero_weight",
"reason_text": "zero_weight",
"side": "buy",
"suppressed_reason": "zero_weight",
"symbol": "sh516180",
"w_capped": 0.0
},
{
"amount": 0.0,
"amount_disp": "0.00 元",
"emitted": false,
"name": "嘉实中证沪港深互联网ETF",
"price": 0.501,
"qty": 0,
"qty_disp": "0",
"reason": "zero_weight",
"reason_text": "zero_weight",
"side": "buy",
"suppressed_reason": "zero_weight",
"symbol": "sh517200",
"w_capped": 0.0
},
{
"amount": 0.0,
"amount_disp": "0.00 元",
"emitted": false,
"name": "添富中证800ETF",
"price": 1.125,
"qty": 0,
"qty_disp": "0",
"reason": "zero_weight",
"reason_text": "zero_weight",
"side": "buy",
"suppressed_reason": "zero_weight",
"symbol": "sh515800",
"w_capped": 0.0
},
{
"amount": 0.0,
"amount_disp": "0.00 元",
"emitted": false,
"name": "工银瑞信中证沪港深互联网ETF",
"price": 0.497,
"qty": 0,
"qty_disp": "0",
"reason": "zero_weight",
"reason_text": "zero_weight",
"side": "buy",
"suppressed_reason": "zero_weight",
"symbol": "sz159856",
"w_capped": 0.0
},
{
"amount": 0.0,
"amount_disp": "0.00 元",
"emitted": false,
"name": "广发国证新能源车电池ETF",
"price": 0.708,
"qty": 0,
"qty_disp": "0",
"reason": "zero_weight",
"reason_text": "zero_weight",
"side": "buy",
"suppressed_reason": "zero_weight",
"symbol": "sz159755",
"w_capped": 0.0
},
{
"amount": 0.0,
"amount_disp": "0.00 元",
"emitted": false,
"name": "鹏华中证光伏产业ETF",
"price": 0.449,
"qty": 0,
"qty_disp": "0",
"reason": "zero_weight",
"reason_text": "zero_weight",
"side": "buy",
"suppressed_reason": "zero_weight",
"symbol": "sz159863",
"w_capped": 0.0
},
{
"amount": 0.0,
"amount_disp": "0.00 元",
"emitted": false,
"name": "平安人工智能ETF",
"price": 0.507,
"qty": 0,
"qty_disp": "0",
"reason": "zero_weight",
"reason_text": "zero_weight",
"side": "buy",
"suppressed_reason": "zero_weight",
"symbol": "sh512930",
"w_capped": 0.0
},
{
"amount": 0.0,
"amount_disp": "0.00 元",
"emitted": false,
"name": "汇添富中证上海国企ETF",
"price": 0.807,
"qty": 0,
"qty_disp": "0",
"reason": "zero_weight",
"reason_text": "zero_weight",
"side": "buy",
"suppressed_reason": "zero_weight",
"symbol": "sh510810",
"w_capped": 0.0
},
{
"amount": 0.0,
"amount_disp": "0.00 元",
"emitted": false,
"name": "富国中证价值ETF",
"price": 1.188,
"qty": 0,
"qty_disp": "0",
"reason": "zero_weight",
"reason_text": "zero_weight",
"side": "buy",
"suppressed_reason": "zero_weight",
"symbol": "sh512040",
"w_capped": 0.0
},
{
"amount": 0.0,
"amount_disp": "0.00 元",
"emitted": false,
"name": "平安中证500ETF",
"price": 7.202,
"qty": 0,
"qty_disp": "0",
"reason": "zero_weight",
"reason_text": "zero_weight",
"side": "buy",
"suppressed_reason": "zero_weight",
"symbol": "sh510590",
"w_capped": 0.0
},
{
"amount": 0.0,
"amount_disp": "0.00 元",
"emitted": false,
"name": "国泰上证综合交易ETF",
"price": 1.278,
"qty": 0,
"qty_disp": "0",
"reason": "zero_weight",
"reason_text": "zero_weight",
"side": "buy",
"suppressed_reason": "zero_weight",
"symbol": "sh510760",
"w_capped": 0.0
},
{
"amount": 0.0,
"amount_disp": "0.00 元",
"emitted": false,
"name": "华泰柏瑞中证动漫游戏ETF",
"price": 0.975,
"qty": 0,
"qty_disp": "0",
"reason": "zero_weight",
"reason_text": "zero_weight",
"side": "buy",
"suppressed_reason": "zero_weight",
"symbol": "sh516770",
"w_capped": 0.0
},
{
"amount": 0.0,
"amount_disp": "0.00 元",
"emitted": false,
"name": "国泰中证动漫游戏ETF",
"price": 0.917,
"qty": 0,
"qty_disp": "0",
"reason": "zero_weight",
"reason_text": "zero_weight",
"side": "buy",
"suppressed_reason": "zero_weight",
"symbol": "sh516010",
"w_capped": 0.0
},
{
"amount": 0.0,
"amount_disp": "0.00 元",
"emitted": false,
"name": "华夏中证动漫游戏ETF",
"price": 0.925,
"qty": 0,
"qty_disp": "0",
"reason": "zero_weight",
"reason_text": "zero_weight",
"side": "buy",
"suppressed_reason": "zero_weight",
"symbol": "sz159869",
"w_capped": 0.0
},
{
"amount": 0.0,
"amount_disp": "0.00 元",
"emitted": false,
"name": "富国中证医药50ETF",
"price": 0.946,
"qty": 0,
"qty_disp": "0",
"reason": "zero_weight",
"reason_text": "zero_weight",
"side": "buy",
"suppressed_reason": "zero_weight",
"symbol": "sh515950",
"w_capped": 0.0
},
{
"amount": 0.0,
"amount_disp": "0.00 元",
"emitted": false,
"name": "广发中证A100ETF",
"price": 1.162,
"qty": 0,
"qty_disp": "0",
"reason": "zero_weight",
"reason_text": "zero_weight",
"side": "buy",
"suppressed_reason": "zero_weight",
"symbol": "sh512910",
"w_capped": 0.0
},
{
"amount": 0.0,
"amount_disp": "0.00 元",
"emitted": false,
"name": "南方中证申万有色金属ETF",
"price": 1.342,
"qty": 0,
"qty_disp": "0",
"reason": "zero_weight",
"reason_text": "zero_weight",
"side": "buy",
"suppressed_reason": "zero_weight",
"symbol": "sh512400",
"w_capped": 0.0
},
{
"amount": 0.0,
"amount_disp": "0.00 元",
"emitted": false,
"name": "国泰中证煤炭ETF",
"price": 1.144,
"qty": 0,
"qty_disp": "0",
"reason": "zero_weight",
"reason_text": "zero_weight",
"side": "buy",
"suppressed_reason": "zero_weight",
"symbol": "sh515220",
"w_capped": 0.0
},
{
"amount": 0.0,
"amount_disp": "0.00 元",
"emitted": false,
"name": "上证综指ETF",
"price": 0.954,
"qty": 0,
"qty_disp": "0",
"reason": "zero_weight",
"reason_text": "zero_weight",
"side": "buy",
"suppressed_reason": "zero_weight",
"symbol": "sh510210",
"w_capped": 0.0
},
{
"amount": 0.0,
"amount_disp": "0.00 元",
"emitted": false,
"name": "工银深证红利ETF",
"price": 1.49,
"qty": 0,
"qty_disp": "0",
"reason": "zero_weight",
"reason_text": "zero_weight",
"side": "buy",
"suppressed_reason": "zero_weight",
"symbol": "sz159905",
"w_capped": 0.0
},
{
"amount": 0.0,
"amount_disp": "0.00 元",
"emitted": false,
"name": "南方MSCI中国A股国际通ETF",
"price": 1.34,
"qty": 0,
"qty_disp": "0",
"reason": "zero_weight",
"reason_text": "zero_weight",
"side": "buy",
"suppressed_reason": "zero_weight",
"symbol": "sh512160",
"w_capped": 0.0
},
{
"amount": 0.0,
"amount_disp": "0.00 元",
"emitted": false,
"name": "嘉实沪深300红利低波动ETF",
"price": 1.4,
"qty": 0,
"qty_disp": "0",
"reason": "zero_weight",
"reason_text": "zero_weight",
"side": "buy",
"suppressed_reason": "zero_weight",
"symbol": "sh515300",
"w_capped": 0.0
},
{
"amount": 0.0,
"amount_disp": "0.00 元",
"emitted": false,
"name": "国泰上证180金融ETF",
"price": 1.378,
"qty": 0,
"qty_disp": "0",
"reason": "zero_weight",
"reason_text": "zero_weight",
"side": "buy",
"suppressed_reason": "zero_weight",
"symbol": "sh510230",
"w_capped": 0.0
},
{
"amount": 0.0,
"amount_disp": "0.00 元",
"emitted": false,
"name": "国泰中证钢铁ETF",
"price": 1.012,
"qty": 0,
"qty_disp": "0",
"reason": "zero_weight",
"reason_text": "zero_weight",
"side": "buy",
"suppressed_reason": "zero_weight",
"symbol": "sh515210",
"w_capped": 0.0
},
{
"amount": 0.0,
"amount_disp": "0.00 元",
"emitted": false,
"name": "华夏沪深300ETF",
"price": 4.305,
"qty": 0,
"qty_disp": "0",
"reason": "zero_weight",
"reason_text": "zero_weight",
"side": "buy",
"suppressed_reason": "zero_weight",
"symbol": "sh510330",
"w_capped": 0.0
},
{
"amount": 0.0,
"amount_disp": "0.00 元",
"emitted": false,
"name": "华泰柏瑞MSCI中国A股国际通ETF",
"price": 1.291,
"qty": 0,
"qty_disp": "0",
"reason": "zero_weight",
"reason_text": "zero_weight",
"side": "buy",
"suppressed_reason": "zero_weight",
"symbol": "sh512520",
"w_capped": 0.0
},
{
"amount": 0.0,
"amount_disp": "0.00 元",
"emitted": false,
"name": "华泰柏瑞沪深300ETF",
"price": 4.129,
"qty": 0,
"qty_disp": "0",
"reason": "zero_weight",
"reason_text": "zero_weight",
"side": "buy",
"suppressed_reason": "zero_weight",
"symbol": "sh510300",
"w_capped": 0.0
},
{
"amount": 0.0,
"amount_disp": "0.00 元",
"emitted": false,
"name": "博时中证红利ETF",
"price": 1.459,
"qty": 0,
"qty_disp": "0",
"reason": "zero_weight",
"reason_text": "zero_weight",
"side": "buy",
"suppressed_reason": "zero_weight",
"symbol": "sh515890",
"w_capped": 0.0
},
{
"amount": 0.0,
"amount_disp": "0.00 元",
"emitted": false,
"name": "南方中证银行ETF",
"price": 1.565,
"qty": 0,
"qty_disp": "0",
"reason": "zero_weight",
"reason_text": "zero_weight",
"side": "buy",
"suppressed_reason": "zero_weight",
"symbol": "sh512700",
"w_capped": 0.0
},
{
"amount": 0.0,
"amount_disp": "0.00 元",
"emitted": false,
"name": "华夏上证50ETF",
"price": 2.895,
"qty": 0,
"qty_disp": "0",
"reason": "zero_weight",
"reason_text": "zero_weight",
"side": "buy",
"suppressed_reason": "zero_weight",
"symbol": "sh510050",
"w_capped": 0.0
},
{
"amount": 0.0,
"amount_disp": "0.00 元",
"emitted": false,
"name": "华安上证180ETF",
"price": 3.706,
"qty": 0,
"qty_disp": "0",
"reason": "zero_weight",
"reason_text": "zero_weight",
"side": "buy",
"suppressed_reason": "zero_weight",
"symbol": "sh510180",
"w_capped": 0.0
},
{
"amount": 0.0,
"amount_disp": "0.00 元",
"emitted": false,
"name": "招商中证红利ETF",
"price": 1.542,
"qty": 0,
"qty_disp": "0",
"reason": "zero_weight",
"reason_text": "zero_weight",
"side": "buy",
"suppressed_reason": "zero_weight",
"symbol": "sh515080",
"w_capped": 0.0
},
{
"amount": 0.0,
"amount_disp": "0.00 元",
"emitted": false,
"name": "易方达中证红利ETF",
"price": 1.352,
"qty": 0,
"qty_disp": "0",
"reason": "zero_weight",
"reason_text": "zero_weight",
"side": "buy",
"suppressed_reason": "zero_weight",
"symbol": "sh515180",
"w_capped": 0.0
},
{
"amount": 0.0,
"amount_disp": "0.00 元",
"emitted": false,
"name": "鹏华中证酒ETF",
"price": 0.448,
"qty": 0,
"qty_disp": "0",
"reason": "zero_weight",
"reason_text": "zero_weight",
"side": "buy",
"suppressed_reason": "zero_weight",
"symbol": "sh512690",
"w_capped": 0.0
},
{
"amount": 0.0,
"amount_disp": "0.00 元",
"emitted": false,
"name": "景顺长城中证红利低波动100ETF",
"price": 1.464,
"qty": 0,
"qty_disp": "0",
"reason": "zero_weight",
"reason_text": "zero_weight",
"side": "buy",
"suppressed_reason": "zero_weight",
"symbol": "sh515100",
"w_capped": 0.0
},
{
"amount": 0.0,
"amount_disp": "0.00 元",
"emitted": false,
"name": "华泰柏瑞上证红利ETF",
"price": 3.379,
"qty": 0,
"qty_disp": "0",
"reason": "zero_weight",
"reason_text": "zero_weight",
"side": "buy",
"suppressed_reason": "zero_weight",
"symbol": "sh510880",
"w_capped": 0.0
},
{
"amount": 0.0,
"amount_disp": "0.00 元",
"emitted": false,
"name": "景顺长城中证科技传媒通信150ETF",
"price": 0.951,
"qty": 0,
"qty_disp": "0",
"reason": "zero_weight",
"reason_text": "zero_weight",
"side": "buy",
"suppressed_reason": "zero_weight",
"symbol": "sh512220",
"w_capped": 0.0
}
],
"suppressed_count": 432,
"suppressed_count_disp": "432",
"total_amount": 36937.8,
"total_amount_disp": "36,937.80 元"
},
"endpoint": "d/orders",
"job_id": null,
"job_started_at": null,
"method": "GET",
"ok": true,
"source": "real",
"ts": "2026-12-04 15:47:16"
},
"/api/e/interventions": {
"data": {
"_adapter": "e/out/interventions.json",
"account": "sim",
"as_of": "2026-11-16",
"count_disp": "3",
"counts": {
"executed": 0,
"pending": 3,
"proposed": 3,
"suppressed": 3
},
"generated_at": "2026-12-04T07:41:35+00:00",
"locked": false,
"note": "队列来自 e/out/interventions.json（generated_at=2026-12-04T07:41:35+00:00）。冷却阈值取 e/config.py::COOLDOWN_HOURS；配额与三闸门明细产物未落盘，对应位置显式留空，不填样例数。",
"queue": [
{
"action": "adjust_weight",
"channel_label": "paper（纸上记账）",
"checks": [
{
"key": "channel",
"label": "来源可驱动干预",
"note": "source_channel 非空即通过",
"ok": true
},
{
"key": "cooling",
"label": "冷却期已满",
"note": "按 created_at 实时计算",
"ok": false
},
{
"key": "quota",
"label": "配额未超限",
"note": "产物无配额记录，无法判定",
"ok": null
}
],
"cooling": {
"elapsed": 0.1,
"elapsed_disp": "0",
"need": 4.0,
"need_disp": "4",
"note": "阈值 e/config.py::COOLDOWN_HOURS=4.0h",
"ok": false,
"unit": "hour"
},
"created_at": "2026-12-04T07:41:35+00:00",
"expire_at": "2026-12-05T07:41:35+00:00",
"id": "IV-3d3d043995b4",
"params": {
"from": 1.0,
"verdict": "broken",
"weight_coeff": 0.0
},
"quota": {
"limit": null,
"limit_disp": null,
"note": "interventions.json 未落盘配额字段",
"ok": null,
"used": null,
"used_disp": null
},
"reason": "verdict=broken，已于 2026-12-04T07:41:34+00:00 判 broken，需人工恢复（写 operator 执行 resume）后才回升",
"source_channel": "paper",
"status": "pending",
"status_badge": "pending",
"status_label": "待人工",
"strategy_id": "P20260803-A-0004",
"trigger": "R2/broken"
},
{
"action": "adjust_weight",
"channel_label": "paper（纸上记账）",
"checks": [
{
"key": "channel",
"label": "来源可驱动干预",
"note": "source_channel 非空即通过",
"ok": true
},
{
"key": "cooling",
"label": "冷却期已满",
"note": "按 created_at 实时计算",
"ok": false
},
{
"key": "quota",
"label": "配额未超限",
"note": "产物无配额记录，无法判定",
"ok": null
}
],
"cooling": {
"elapsed": 0.1,
"elapsed_disp": "0",
"need": 4.0,
"need_disp": "4",
"note": "阈值 e/config.py::COOLDOWN_HOURS=4.0h",
"ok": false,
"unit": "hour"
},
"created_at": "2026-12-04T07:41:35+00:00",
"expire_at": "2026-12-05T07:41:35+00:00",
"id": "IV-4a3c8d81bd3a",
"params": {
"from": 1.0,
"verdict": "watch",
"weight_coeff": 0.7
},
"quota": {
"limit": null,
"limit_disp": null,
"note": "interventions.json 未落盘配额字段",
"ok": null,
"used": null,
"used_disp": null
},
"reason": "verdict=watch，连亏2笔",
"source_channel": "paper",
"status": "pending",
"status_badge": "pending",
"status_label": "待人工",
"strategy_id": "P20260803-B-0002",
"trigger": "R2/watch"
},
{
"action": "adjust_weight",
"channel_label": "paper（纸上记账）",
"checks": [
{
"key": "channel",
"label": "来源可驱动干预",
"note": "source_channel 非空即通过",
"ok": true
},
{
"key": "cooling",
"label": "冷却期已满",
"note": "按 created_at 实时计算",
"ok": false
},
{
"key": "quota",
"label": "配额未超限",
"note": "产物无配额记录，无法判定",
"ok": null
}
],
"cooling": {
"elapsed": 0.1,
"elapsed_disp": "0",
"need": 4.0,
"need_disp": "4",
"note": "阈值 e/config.py::COOLDOWN_HOURS=4.0h",
"ok": false,
"unit": "hour"
},
"created_at": "2026-12-04T07:41:35+00:00",
"expire_at": "2026-12-05T07:41:35+00:00",
"id": "IV-4945fa97572e",
"params": {
"from": 1.0,
"verdict": "degraded",
"weight_coeff": 0.4
},
"quota": {
"limit": null,
"limit_disp": null,
"note": "interventions.json 未落盘配额字段",
"ok": null,
"used": null,
"used_disp": null
},
"reason": "verdict=degraded，连亏4笔",
"source_channel": "paper",
"status": "pending",
"status_badge": "pending",
"status_label": "待人工",
"strategy_id": "P20260803-C-0003",
"trigger": "R2/degraded"
}
],
"suppressed": [
{
"reason": "healthy 且权重已满 1.0",
"strategy_id": "P20260803-A-0001"
},
{
"reason": "冷启动 warmup：样本不足，不降权",
"strategy_id": "PKG-A-001"
},
{
"reason": "冷启动 warmup：样本不足，不降权",
"strategy_id": "PKG-B-002"
}
]
},
"endpoint": "e/interventions",
"job_id": null,
"job_started_at": null,
"method": "GET",
"ok": true,
"source": "real",
"ts": "2026-12-04 15:47:17"
},
"/api/e/report": {
"data": {
"_adapter": "e.db + e/metrics/perf.metrics",
"_generated_at": "2026-12-04 15:47:17",
"accounting_warning": {
"basis": "e/e.db trades(account='sim', side='buy') 只读汇总 + e.config.INIT_CAPITAL",
"capital": 100000.0,
"capital_disp": "100,000.00",
"cum_buy": 404362.2,
"cum_buy_disp": "404,362.20",
"note": "累计买入 404,362 元 > 本金 100,000 元：账户含 3 批独立 dry run 与 2024-01-02 未平仓仓位，收益率/回撤/盈亏比是混合账本的会计残值，不可用于判断策略。",
"overdrawn": true
},
"as_of": "2026-11-19",
"counts": {
"interventions": 3,
"pending": 3
},
"counts_disp": {
"interventions": "3",
"pending": "3"
},
"data_note": "净值与指标由 e.db 成交明细实算（e/metrics/perf.py 同一口径）；trades 字段 = 已平仓笔数，与胜率/盈亏比同分母；filled_trades = 含未平仓的成交笔数",
"denominator_note": "胜率/盈亏比分母 = 已平仓 98 笔；成交 213 笔（含未平仓，比已平仓多 115）；e.db 原始 218 行（同笔合并去重 5 行）。三个数不是矛盾，是三种口径。",
"fee_basis": {
"commission_rate": 0.0003,
"commission_rate_bp": 3,
"formula": "每笔手续费 = max(成交额 × 0.0003, 5.0) 元；滑点按 1 tick （1 tick = 0.001 元）滑动成交价；成交额取自 e/e.db trades 每笔成交金额（e/ingest/paper.py / e/run_daily.py 同一记账口径）",
"min_commission": 5.0,
"slippage_ticks": 1,
"source": "d/config.yaml::cost（权威源）",
"status": "ok",
"tick": 0.001
},
"interval": {
"applied": false,
"from": null,
"to": null
},
"interval_error": null,
"lock_note": "全局锁未开启：自动干预按规则执行（信号照常产出）",
"nav": [
{
"date": "2024-01-02",
"live": null,
"live_disp": null,
"sim": 0.999705,
"sim_disp": "0.9997"
},
{
"date": "2026-08-07",
"live": null,
"live_disp": null,
"sim": 0.999655,
"sim_disp": "0.9997"
},
{
"date": "2026-08-10",
"live": null,
"live_disp": null,
"sim": 1.000105,
"sim_disp": "1.0001"
},
{
"date": "2026-08-11",
"live": null,
"live_disp": null,
"sim": 1.000055,
"sim_disp": "1.0001"
},
{
"date": "2026-08-12",
"live": null,
"live_disp": null,
"sim": 1.000505,
"sim_disp": "1.0005"
},
{
"date": "2026-08-13",
"live": null,
"live_disp": null,
"sim": 1.000455,
"sim_disp": "1.0005"
},
{
"date": "2026-08-14",
"live": null,
"live_disp": null,
"sim": 1.000105,
"sim_disp": "1.0001"
},
{
"date": "2026-08-17",
"live": null,
"live_disp": null,
"sim": 1.000055,
"sim_disp": "1.0001"
},
{
"date": "2026-08-18",
"live": null,
"live_disp": null,
"sim": 1.000505,
"sim_disp": "1.0005"
},
{
"date": "2026-08-19",
"live": null,
"live_disp": null,
"sim": 1.000455,
"sim_disp": "1.0005"
},
{
"date": "2026-08-20",
"live": null,
"live_disp": null,
"sim": 1.000905,
"sim_disp": "1.0009"
},
{
"date": "2026-08-21",
"live": null,
"live_disp": null,
"sim": 1.000855,
"sim_disp": "1.0009"
},
{
"date": "2026-08-24",
"live": null,
"live_disp": null,
"sim": 1.000505,
"sim_disp": "1.0005"
},
{
"date": "2026-08-25",
"live": null,
"live_disp": null,
"sim": 1.000455,
"sim_disp": "1.0005"
},
{
"date": "2026-08-26",
"live": null,
"live_disp": null,
"sim": 1.000905,
"sim_disp": "1.0009"
},
{
"date": "2026-08-27",
"live": null,
"live_disp": null,
"sim": 1.000855,
"sim_disp": "1.0009"
},
{
"date": "2026-08-28",
"live": null,
"live_disp": null,
"sim": 1.001305,
"sim_disp": "1.0013"
},
{
"date": "2026-08-31",
"live": null,
"live_disp": null,
"sim": 1.001255,
"sim_disp": "1.0013"
},
{
"date": "2026-09-01",
"live": null,
"live_disp": null,
"sim": 1.000905,
"sim_disp": "1.0009"
},
{
"date": "2026-09-02",
"live": null,
"live_disp": null,
"sim": 1.000855,
"sim_disp": "1.0009"
},
{
"date": "2026-09-03",
"live": null,
"live_disp": null,
"sim": 1.001305,
"sim_disp": "1.0013"
},
{
"date": "2026-09-04",
"live": null,
"live_disp": null,
"sim": 1.001255,
"sim_disp": "1.0013"
},
{
"date": "2026-09-07",
"live": null,
"live_disp": null,
"sim": 1.001705,
"sim_disp": "1.0017"
},
{
"date": "2026-09-08",
"live": null,
"live_disp": null,
"sim": 1.001655,
"sim_disp": "1.0017"
},
{
"date": "2026-09-09",
"live": null,
"live_disp": null,
"sim": 1.001305,
"sim_disp": "1.0013"
},
{
"date": "2026-09-10",
"live": null,
"live_disp": null,
"sim": 1.001255,
"sim_disp": "1.0013"
},
{
"date": "2026-09-11",
"live": null,
"live_disp": null,
"sim": 1.001705,
"sim_disp": "1.0017"
},
{
"date": "2026-09-14",
"live": null,
"live_disp": null,
"sim": 1.001505,
"sim_disp": "1.0015"
},
{
"date": "2026-09-15",
"live": null,
"live_disp": null,
"sim": 1.003305,
"sim_disp": "1.0033"
},
{
"date": "2026-09-16",
"live": null,
"live_disp": null,
"sim": 1.003105,
"sim_disp": "1.0031"
},
{
"date": "2026-09-17",
"live": null,
"live_disp": null,
"sim": 1.004105,
"sim_disp": "1.0041"
},
{
"date": "2026-09-18",
"live": null,
"live_disp": null,
"sim": 1.003905,
"sim_disp": "1.0039"
},
{
"date": "2026-09-21",
"live": null,
"live_disp": null,
"sim": 1.005705,
"sim_disp": "1.0057"
},
{
"date": "2026-09-22",
"live": null,
"live_disp": null,
"sim": 1.005505,
"sim_disp": "1.0055"
},
{
"date": "2026-09-23",
"live": null,
"live_disp": null,
"sim": 1.007305,
"sim_disp": "1.0073"
},
{
"date": "2026-09-24",
"live": null,
"live_disp": null,
"sim": 1.007105,
"sim_disp": "1.0071"
},
{
"date": "2026-09-28",
"live": null,
"live_disp": null,
"sim": 1.008105,
"sim_disp": "1.0081"
},
{
"date": "2026-09-29",
"live": null,
"live_disp": null,
"sim": 1.007905,
"sim_disp": "1.0079"
},
{
"date": "2026-09-30",
"live": null,
"live_disp": null,
"sim": 1.009705,
"sim_disp": "1.0097"
},
{
"date": "2026-10-08",
"live": null,
"live_disp": null,
"sim": 1.009505,
"sim_disp": "1.0095"
},
{
"date": "2026-10-09",
"live": null,
"live_disp": null,
"sim": 1.011305,
"sim_disp": "1.0113"
},
{
"date": "2026-10-12",
"live": null,
"live_disp": null,
"sim": 1.011105,
"sim_disp": "1.0111"
},
{
"date": "2026-10-13",
"live": null,
"live_disp": null,
"sim": 1.012105,
"sim_disp": "1.0121"
},
{
"date": "2026-10-14",
"live": null,
"live_disp": null,
"sim": 1.011905,
"sim_disp": "1.0119"
},
{
"date": "2026-10-15",
"live": null,
"live_disp": null,
"sim": 1.013705,
"sim_disp": "1.0137"
},
{
"date": "2026-10-16",
"live": null,
"live_disp": null,
"sim": 1.013505,
"sim_disp": "1.0135"
},
{
"date": "2026-10-19",
"live": null,
"live_disp": null,
"sim": 1.015305,
"sim_disp": "1.0153"
},
{
"date": "2026-10-20",
"live": null,
"live_disp": null,
"sim": 1.015105,
"sim_disp": "1.0151"
},
{
"date": "2026-10-21",
"live": null,
"live_disp": null,
"sim": 1.016105,
"sim_disp": "1.0161"
},
{
"date": "2026-10-22",
"live": null,
"live_disp": null,
"sim": 1.015905,
"sim_disp": "1.0159"
},
{
"date": "2026-10-23",
"live": null,
"live_disp": null,
"sim": 1.017705,
"sim_disp": "1.0177"
},
{
"date": "2026-10-26",
"live": null,
"live_disp": null,
"sim": 1.017505,
"sim_disp": "1.0175"
},
{
"date": "2026-10-27",
"live": null,
"live_disp": null,
"sim": 1.019305,
"sim_disp": "1.0193"
},
{
"date": "2026-10-28",
"live": null,
"live_disp": null,
"sim": 1.019105,
"sim_disp": "1.0191"
},
{
"date": "2026-10-29",
"live": null,
"live_disp": null,
"sim": 1.019305,
"sim_disp": "1.0193"
},
{
"date": "2026-10-30",
"live": null,
"live_disp": null,
"sim": 1.019105,
"sim_disp": "1.0191"
},
{
"date": "2026-11-02",
"live": null,
"live_disp": null,
"sim": 1.020105,
"sim_disp": "1.0201"
},
{
"date": "2026-11-03",
"live": null,
"live_disp": null,
"sim": 1.019905,
"sim_disp": "1.0199"
},
{
"date": "2026-11-04",
"live": null,
"live_disp": null,
"sim": 1.020905,
"sim_disp": "1.0209"
},
{
"date": "2026-11-05",
"live": null,
"live_disp": null,
"sim": 1.020705,
"sim_disp": "1.0207"
},
{
"date": "2026-11-06",
"live": null,
"live_disp": null,
"sim": 1.020105,
"sim_disp": "1.0201"
},
{
"date": "2026-11-09",
"live": null,
"live_disp": null,
"sim": 1.019905,
"sim_disp": "1.0199"
},
{
"date": "2026-11-10",
"live": null,
"live_disp": null,
"sim": 1.020105,
"sim_disp": "1.0201"
},
{
"date": "2026-11-11",
"live": 0.9998,
"live_disp": "0.9998",
"sim": 1.019705,
"sim_disp": "1.0197"
},
{
"date": "2026-11-12",
"live": 1.000209,
"live_disp": "1.0002",
"sim": 1.019514,
"sim_disp": "1.0195"
},
{
"date": "2026-11-13",
"live": 0.999599,
"live_disp": "0.9996",
"sim": 1.018704,
"sim_disp": "1.0187"
},
{
"date": "2026-11-16",
"live": 0.998613,
"live_disp": "0.9986",
"sim": 1.016318,
"sim_disp": "1.0163"
},
{
"date": "2026-11-17",
"live": null,
"live_disp": null,
"sim": 1.016019,
"sim_disp": "1.0160"
},
{
"date": "2026-11-19",
"live": null,
"live_disp": null,
"sim": 1.017649,
"sim_disp": "1.0176"
}
],
"summary": {
"live": {
"_unavailable": false,
"closed_trades": 5,
"equity_end": 99861.3,
"filled_trades": 12,
"mdd": -0.001596,
"mdd_disp": "-0.16%",
"metrics_usable": false,
"pl_ratio": 0.165,
"pl_ratio_disp": "0.17",
"return": -0.001387,
"return_disp": "-0.14%",
"total_pnl": -103.2,
"trades": 5,
"trades_disp": "5",
"unavailable_reason": "累计买入 404,362 元 > 本金 100,000 元：账户含 3 批独立 dry run 与 2024-01-02 未平仓仓位，收益率/回撤/盈亏比是混合账本的会计残值，不可用于判断策略。",
"win_rate": 0.2,
"win_rate_disp": "20.00%"
},
"sim": {
"_unavailable": false,
"closed_trades": 98,
"equity_end": 101764.95,
"filled_trades": 213,
"mdd": -0.004786,
"mdd_disp": "-0.48%",
"metrics_usable": false,
"pl_ratio": 2.5659,
"pl_ratio_disp": "2.57",
"return": 0.017649,
"return_disp": "+1.76%",
"total_pnl": 1696.8,
"trades": 98,
"trades_disp": "98",
"unavailable_reason": "累计买入 404,362 元 > 本金 100,000 元：账户含 3 批独立 dry run 与 2024-01-02 未平仓仓位，收益率/回撤/盈亏比是混合账本的会计残值，不可用于判断策略。",
"win_rate": 0.7143,
"win_rate_disp": "71.43%"
}
}
},
"endpoint": "e/report",
"job_id": null,
"job_started_at": null,
"method": "GET",
"ok": true,
"source": "real",
"ts": "2026-12-04 15:47:17"
},
"/api/exposure/chain": {
"data": {
"conclusion": "扫描 0.02–0.50 后，reject 模式最深欠量出现在 target 26%（2026-11-16）：实际敞口 0.0%，欠 26.0pp，当日成交 0 笔——因为单票目标就超过该上限，第 3 道门整笔拒且不削减，于是敞口归零。同一天 trim 模式敞口 26.0%（欠 0.0pp），按剩余 room 削减到贴着目标。",
"gates": [
{
"kind": "reject_always",
"n": 1,
"name": "杠杆硬顶",
"rule": "持仓市值 / 权益 > max_total_pos → 整笔拒（不许削减）"
},
{
"kind": "reject_always",
"n": 2,
"name": "行业未知",
"rule": "industry == unknown → 整笔拒（保守分支，不许削减放行）"
},
{
"kind": "mode_dependent",
"n": 3,
"name": "总敞口门",
"rule": "已用 + 本笔 > 目标敞口 → reject 整笔拒 / trim 按剩余 room 削减"
}
],
"ladder": [
{
"cap_binding": "lambda",
"effective_cap_pct": 40.0,
"lambda": 0.4,
"modes": {
"reject": {
"days": 7,
"exposure_pct": 39.96,
"undershoot_pp": 0.03999999999999915
},
"trim": {
"days": 7,
"exposure_pct": 40.0,
"undershoot_pp": 0.0
}
}
},
{
"cap_binding": "lambda",
"effective_cap_pct": 30.0,
"lambda": 0.3,
"modes": {
"reject": {
"days": 7,
"exposure_pct": 29.89,
"undershoot_pp": 0.10999999999999943
},
"trim": {
"days": 7,
"exposure_pct": 30.0,
"undershoot_pp": 0.0
}
}
},
{
"cap_binding": "lambda",
"effective_cap_pct": 20.0,
"lambda": 0.2,
"modes": {
"reject": {
"days": 7,
"exposure_pct": 0.0,
"undershoot_pp": 20.0
},
"trim": {
"days": 7,
"exposure_pct": 20.0,
"undershoot_pp": 0.0
}
}
},
{
"cap_binding": "lambda",
"effective_cap_pct": 10.0,
"lambda": 0.1,
"modes": {
"reject": {
"days": 7,
"exposure_pct": 0.0,
"undershoot_pp": 10.0
},
"trim": {
"days": 7,
"exposure_pct": 10.0,
"undershoot_pp": 0.0
}
}
},
{
"cap_binding": "lambda",
"effective_cap_pct": 0.0,
"lambda": 0.0,
"modes": {
"reject": {
"days": 7,
"exposure_pct": 0.0,
"undershoot_pp": 0.0
},
"trim": {
"days": 7,
"exposure_pct": 0.0,
"undershoot_pp": 0.0
}
}
}
],
"limits": {
"max_industry_pos": 0.4,
"max_total_pos": 1.0,
"missing": false,
"src": "d/gate/limits.py::load_limits()"
},
"note": "每一步都指到文件/函数，不给「综合来看」这类没有中间步骤的结论。",
"ok": true,
"repro": "curl 'http://127.0.0.1:8877/api/exposure/chain'",
"src": "docs/exposure_levels_bench.json + d/gate/limits.py",
"steps": [
{
"detail": "老板/配置给出的目标敞口（0–1）",
"src": "config → target_exposure 入参",
"step": 1,
"title": "档位系数 λ"
},
{
"detail": "组合敞口上限 max_industry_pos=0.40 与 λ 取小；λ 更大时上限被 0.40 咬住",
"src": "d/gate/limits.py::load_limits()（load_limits 实测 max_industry_pos=0.4）",
"step": 2,
"title": "生效上限 = min(max_industry_pos, λ)"
},
{
"detail": "1. 杠杆硬顶：持仓市值 / 权益 > max_total_pos → 整笔拒（不许削减）；2. 行业未知：industry == unknown → 整笔拒（保守分支，不许削减放行）；3. 总敞口门：已用 + 本笔 > 目标敞口 → reject 整笔拒 / trim 按剩余 room 削减",
"src": "d/gate/limits.py:128-136（互斥与优先级写死在该段注释，有单测断言）",
"step": 3,
"title": "过三道门（顺序固定）"
},
{
"detail": "逐笔下单，累计 total_used / 权益 → 组合敞口%",
"src": "scripts/bench_exposure_levels.py::simulate（重跑第 5–9 步）",
"step": 4,
"title": "成交与敞口"
}
],
"worst_case": {
"date": "2026-11-16",
"reject_emit": 0,
"reject_pct": 0.0,
"target_pct": 26.0,
"trim_emit": 1,
"trim_pct": 26.0,
"undershoot_reject_pp": 26.0,
"undershoot_trim_pp": 0.0
}
},
"endpoint": "exposure/chain",
"job_id": null,
"job_started_at": null,
"method": "GET",
"ok": true,
"source": "real",
"ts": "2026-12-04 15:47:18"
},
"/api/exposure/levels": {
"data": {
"days_observed": 7,
"generated_at": "2026-12-04T15:45:36",
"levels": [
0.4,
0.3,
0.2,
0.1,
0.0
],
"max_adjacent_pp": 10.0,
"modes": {
"reject": [
{
"adjacent_diff_pp": null,
"adjacent_ok": null,
"lambda": 0.4,
"max_pct": 40.0,
"mean_pct": 39.96,
"min_pct": 39.82,
"n_days": 7
},
{
"adjacent_diff_pp": 10.07,
"adjacent_ok": false,
"lambda": 0.3,
"max_pct": 29.98,
"mean_pct": 29.89,
"min_pct": 29.82,
"n_days": 7
},
{
"adjacent_diff_pp": 29.89,
"adjacent_ok": false,
"lambda": 0.2,
"max_pct": 0.0,
"mean_pct": 0.0,
"min_pct": 0.0,
"n_days": 7
},
{
"adjacent_diff_pp": 0.0,
"adjacent_ok": true,
"lambda": 0.1,
"max_pct": 0.0,
"mean_pct": 0.0,
"min_pct": 0.0,
"n_days": 7
},
{
"adjacent_diff_pp": 0.0,
"adjacent_ok": true,
"lambda": 0.0,
"max_pct": 0.0,
"mean_pct": 0.0,
"min_pct": 0.0,
"n_days": 7
}
],
"reject_verdict": {
"declared_levels": 5,
"degenerate_pairs": [
{
"diff_pp": 0.0,
"lambda_hi": 0.2,
"lambda_lo": 0.1,
"pct_hi": 0.0,
"pct_lo": 0.0
},
{
"diff_pp": 0.0,
"lambda_hi": 0.1,
"lambda_lo": 0.0,
"pct_hi": 0.0,
"pct_lo": 0.0
}
],
"distinct_pcts": [
0.0,
29.9,
40.0
],
"effective_levels": 3,
"ladder_note": "5 档声明值里只有 3 档产出不同敞口；退化区间：λ0.2→0.1（0.0% vs 0.0%）、λ0.1→0.0（0.0% vs 0.0%）",
"max_adjacent_diff_pp": 29.89,
"ok": false,
"violations": [
{
"diff_pp": 10.07,
"lambda": 0.3
},
{
"diff_pp": 29.89,
"lambda": 0.2
}
]
},
"trim": [
{
"adjacent_diff_pp": null,
"adjacent_ok": null,
"lambda": 0.4,
"max_pct": 40.0,
"mean_pct": 40.0,
"min_pct": 40.0,
"n_days": 7
},
{
"adjacent_diff_pp": 10.0,
"adjacent_ok": true,
"lambda": 0.3,
"max_pct": 30.0,
"mean_pct": 30.0,
"min_pct": 30.0,
"n_days": 7
},
{
"adjacent_diff_pp": 10.0,
"adjacent_ok": true,
"lambda": 0.2,
"max_pct": 20.0,
"mean_pct": 20.0,
"min_pct": 20.0,
"n_days": 7
},
{
"adjacent_diff_pp": 10.0,
"adjacent_ok": true,
"lambda": 0.1,
"max_pct": 10.0,
"mean_pct": 10.0,
"min_pct": 10.0,
"n_days": 7
},
{
"adjacent_diff_pp": 10.0,
"adjacent_ok": true,
"lambda": 0.0,
"max_pct": 0.0,
"mean_pct": 0.0,
"min_pct": 0.0,
"n_days": 7
}
],
"trim_verdict": {
"declared_levels": 5,
"degenerate_pairs": [],
"distinct_pcts": [
0.0,
10.0,
20.0,
30.0,
40.0
],
"effective_levels": 5,
"ladder_note": "5 档声明值里只有 5 档产出不同敞口，每档都不同",
"max_adjacent_diff_pp": 10.0,
"ok": true,
"violations": []
}
},
"note": "相邻档差按「各档 7 日均值」的差算，不是设计值之差。reject 模式在 λ=0.2 断崖为 0 是语义结果（单票全拒），不是算错；低敞口只能用 trim。",
"observed_from": "2026-11-16",
"observed_to": "2026-12-01",
"ok": true,
"repro": "cd quant && .venv/Scripts/python.exe scripts/bench_exposure_levels.py  # 重算 docs/exposure_levels_bench.json",
"src": "docs/exposure_levels_bench.json"
},
"endpoint": "exposure/levels",
"job_id": null,
"job_started_at": null,
"method": "GET",
"ok": true,
"source": "real",
"ts": "2026-12-04 15:47:17"
},
"/api/factor/analyze": {
"data": {
"available_factors": 18,
"count": 5,
"dataset_days": 313,
"horizon": 1,
"min_ic": 0.0,
"ok": true,
"requested": null,
"rows": [
{
"computable": true,
"factor": "f_total",
"from": "2026-06-05",
"horizon": 1,
"ic": 0.0969,
"provenance": {
"factor_src": "d\\out\\f_daily.parquet",
"method": "spearman(factor_t, close[t+1]/close[t]-1)",
"note": "只用两边都非空的交易日；样本 <20 不给 IC",
"return_src": "d\\data\\index_ext\\sh000300.parquet"
},
"samples": 120,
"to": "2026-11-30",
"verdict": "pass",
"window": 120
},
{
"computable": true,
"factor": "f_raw",
"from": "2026-06-05",
"horizon": 1,
"ic": 0.0969,
"provenance": {
"factor_src": "d\\out\\f_daily.parquet",
"method": "spearman(factor_t, close[t+1]/close[t]-1)",
"note": "只用两边都非空的交易日；样本 <20 不给 IC",
"return_src": "d\\data\\index_ext\\sh000300.parquet"
},
"samples": 120,
"to": "2026-11-30",
"verdict": "pass",
"window": 120
},
{
"computable": true,
"factor": "F_volume",
"from": "2026-06-05",
"horizon": 1,
"ic": 0.0883,
"provenance": {
"factor_src": "d\\out\\f_daily.parquet",
"method": "spearman(factor_t, close[t+1]/close[t]-1)",
"note": "只用两边都非空的交易日；样本 <20 不给 IC",
"return_src": "d\\data\\index_ext\\sh000300.parquet"
},
"samples": 120,
"to": "2026-11-30",
"verdict": "pass",
"window": 120
},
{
"computable": true,
"factor": "F_breadth",
"from": "2026-06-05",
"horizon": 1,
"ic": -0.0255,
"provenance": {
"factor_src": "d\\out\\f_daily.parquet",
"method": "spearman(factor_t, close[t+1]/close[t]-1)",
"note": "只用两边都非空的交易日；样本 <20 不给 IC",
"return_src": "d\\data\\index_ext\\sh000300.parquet"
},
"samples": 120,
"to": "2026-11-30",
"verdict": "suspect",
"window": 120
},
{
"computable": true,
"factor": "F_limit",
"from": "2026-06-05",
"horizon": 1,
"ic": -0.0048,
"provenance": {
"factor_src": "d\\out\\f_daily.parquet",
"method": "spearman(factor_t, close[t+1]/close[t]-1)",
"note": "只用两边都非空的交易日；样本 <20 不给 IC",
"return_src": "d\\data\\index_ext\\sh000300.parquet"
},
"samples": 120,
"to": "2026-11-30",
"verdict": "weak",
"window": 120
}
],
"window": 120
},
"endpoint": "factor/analyze",
"job_id": null,
"job_started_at": null,
"method": "GET",
"ok": true,
"source": "real",
"ts": "2026-12-04 15:47:17"
},
"/api/factor/series": {
"data": {
"count": 0,
"error_code": "NO_FACTOR",
"message": "缺必填参数 factor（例：/api/factor/series?factor=f_total）",
"ok": false,
"rows": []
},
"endpoint": "factor/series",
"job_id": null,
"job_started_at": null,
"method": "GET",
"ok": true,
"source": "real",
"ts": "2026-12-04 15:47:17"
},
"/api/job": {
"actions": [
"a/task",
"a/run",
"a/stop",
"a/finalize",
"b/parse",
"b/translate",
"b/verify",
"b/package",
"c/mode",
"c/answer",
"c/draft",
"c/finalize",
"d/liquidate"
],
"jobs": [
{
"action": "a/task",
"argv": [
"E:\\Deepseek Harness Project\\纳佳量化工作台\\quant\\.venv\\Scripts\\python.exe",
"-m",
"d.pipeline",
"--as-of",
"2026-12-04",
"--dry-run"
],
"created_at": "2026-12-04T15:17:31",
"date": "2026-12-04",
"exclusive": false,
"exit_code": 0,
"finished_at": "2026-12-04T15:17:31",
"job_id": "a-task-20261204-151731-f655",
"label": "生成九步执行计划（dry-run）",
"log_path": "state\\jobs\\a-task-20261204-151731-f655.log",
"pid": 40324,
"requested_by": "ui/api/job",
"started_at": "2026-12-04T15:17:31",
"status": "success",
"timeout": 120
},
{
"action": "a/run",
"argv": [
"E:\\Deepseek Harness Project\\纳佳量化工作台\\quant\\.venv\\Scripts\\python.exe",
"-m",
"d.pipeline",
"--as-of",
"2026-12-01"
],
"created_at": "2026-12-01T07:55:03",
"date": "2026-12-01",
"error_summary": "breadth  ok            22.7s     328  \nfactors  ok            39.0s     300  \nconfig   ok             0.0s      54  \nchain    failed         5.2s       -  RuntimeError: 盘后包 20261201 不可用：status=404\naccept   skipped        0.0s       -  依赖未完成：chain\n------------------------------------------------------------------------------\n合计 ok=7 failed=1 skipped=1  耗时 113.7s  → state\\pipeline\\2026-12-01.json\n[job] status=failed exit_code=1 finished_at=2026-12-01T07:56:57",
"exclusive": true,
"exit_code": 1,
"finished_at": "2026-12-01T07:56:57",
"job_id": "a-run-20261201-075503-d037",
"label": "跑 A 线九步（真实执行）",
"log_path": "state\\jobs\\a-run-20261201-075503-d037.log",
"pid": 23960,
"requested_by": "ui/api/job",
"started_at": "2026-12-01T07:55:03",
"status": "failed",
"timeout": 900
},
{
"action": "a/run",
"exit_code": -1,
"finished_at": "2026-12-01T07:56:25",
"job_id": "a-run-20261201-075625-7a28",
"label": "跑 A 线九步（真实执行）",
"params": {},
"payload_keys": [
"task_id"
],
"requested_by": "ui/post-adapter",
"result": "a/run 已有作业在跑：a-run-20261201-075503-d037",
"started_at": "2026-12-01T07:56:25",
"status": "rejected"
},
{
"action": "a/run",
"exit_code": -1,
"finished_at": "2026-12-01T07:56:01",
"job_id": "a-run-20261201-075601-9a48",
"label": "跑 A 线九步（真实执行）",
"params": {},
"payload_keys": [
"task_id"
],
"requested_by": "ui/post-adapter",
"result": "a/run 已有作业在跑：a-run-20261201-075503-d037",
"started_at": "2026-12-01T07:56:01",
"status": "rejected"
},
{
"action": "a/run",
"exit_code": 0,
"finished_at": "2026-12-01T07:55:03",
"job_id": "a-run-20261201-075503-5972",
"label": "跑 A 线九步（真实执行）",
"params": {},
"payload_keys": [
"task_id"
],
"requested_by": "ui/post-adapter",
"result": "a/run 已提交：job_id=a-run-20261201-075503-d037（GET /api/job/<id> 查状态）",
"started_at": "2026-12-01T07:55:03",
"status": "success"
},
{
"action": "a/stop",
"exit_code": 0,
"finished_at": "2026-12-01T07:55:02",
"job_id": "a-stop-20261201-075502-b311",
"label": "停止正在跑的 a/run",
"params": {},
"payload_keys": [],
"requested_by": "ui/post-adapter",
"result": "a/stop 已提交：job_id=a-stop-20261201-075502-6b83（GET /api/job/<id> 查状态）",
"started_at": "2026-12-01T07:55:02",
"status": "success"
},
{
"action": "a/stop",
"argv": [
"builtin:a/stop"
],
"created_at": "2026-12-01T07:55:02",
"date": "2026-12-01",
"exclusive": false,
"exit_code": 0,
"finished_at": "2026-12-01T07:55:02",
"job_id": "a-stop-20261201-075502-6b83",
"label": "停止正在跑的 a/run",
"log_path": "state\\jobs\\a-stop-20261201-075502-6b83.log",
"pid": null,
"requested_by": "ui/api/job",
"started_at": "2026-12-01T07:55:02",
"status": "success",
"timeout": 120
},
{
"action": "a/run",
"argv": [
"E:\\Deepseek Harness Project\\纳佳量化工作台\\quant\\.venv\\Scripts\\python.exe",
"-m",
"d.pipeline",
"--as-of",
"2026-12-01"
],
"created_at": "2026-12-01T07:54:42",
"date": "2026-12-01",
"exclusive": true,
"exit_code": -15,
"finished_at": "2026-12-01T07:55:02",
"finished_reason": "人工停止（a-stop-20261201-075502-6b83）",
"job_id": "a-run-20261201-075442-2799",
"label": "跑 A 线九步（真实执行）",
"log_path": "state\\jobs\\a-run-20261201-075442-2799.log",
"pid": 29384,
"requested_by": "ui/api/job",
"started_at": "2026-12-01T07:54:42",
"status": "stopped",
"timeout": 900
},
{
"action": "a/run",
"exit_code": -1,
"finished_at": "2026-12-01T07:55:01",
"job_id": "a-run-20261201-075501-007f",
"label": "跑 A 线九步（真实执行）",
"params": {},
"payload_keys": [
"task_id"
],
"requested_by": "ui/post-adapter",
"result": "a/run 已有作业在跑：a-run-20261201-075442-2799",
"started_at": "2026-12-01T07:55:01",
"status": "rejected"
},
{
"action": "a/task",
"argv": [
"E:\\Deepseek Harness Project\\纳佳量化工作台\\quant\\.venv\\Scripts\\python.exe",
"-m",
"d.pipeline",
"--as-of",
"2026-12-01",
"--dry-run"
],
"created_at": "2026-12-01T07:54:56",
"date": "2026-12-01",
"exclusive": false,
"exit_code": 0,
"finished_at": "2026-12-01T07:54:56",
"job_id": "a-task-20261201-075456-7e71",
"label": "生成九步执行计划（dry-run）",
"log_path": "state\\jobs\\a-task-20261201-075456-7e71.log",
"pid": 14224,
"requested_by": "ui/api/job",
"started_at": "2026-12-01T07:54:56",
"status": "success",
"timeout": 120
},
{
"action": "a/task",
"exit_code": 0,
"finished_at": "2026-12-01T07:54:56",
"job_id": "a-task-20261201-075456-517a",
"label": "生成九步执行计划（dry-run）",
"params": {},
"payload_keys": [
"COMMISSION_RATE",
"INIT_CAPITAL",
"MIN_COMMISSION",
"SLIPPAGE_TICKS",
"W_L0",
"W_L1",
"W_L2",
"W_L3",
"alerts_prefix",
"blacklist_block_buy",
"blacklist_force_liquidate",
"cap_ratio",
"cash_budget",
"cusum_h",
"cusum_k",
"cutover_date",
"daily_base",
"daily_days",
"decay_unit",
"drift_n",
"drift_threshold",
"enforce_monotone",
"etf_daily_path",
"f_daily_path",
"f_dry_run",
"h_regime",
"h_strategy",
"industry_cap",
"lot",
"max_industry_pos",
"max_symbol_pos",
"max_total_pos",
"min_history",
"min_order_amount",
"momentum_window",
"name",
"orders_prefix",
"out_dir",
"pool_category",
"recur_base",
"scores_prefix",
"source",
"sources_registry",
"strategy_type",
"t_low",
"top_n",
"total_asset",
"total_rule",
"tracking_fast",
"tracking_mid",
"tracking_slow",
"tracking_very_slow",
"w_min",
"watch_coeff",
"z_threshold",
"z_window"
],
"requested_by": "ui/post-adapter",
"result": "a/task 已提交：job_id=a-task-20261201-075456-7e71（GET /api/job/<id> 查状态）",
"started_at": "2026-12-01T07:54:56",
"status": "success"
},
{
"action": "a/run",
"exit_code": -1,
"finished_at": "2026-12-01T07:54:47",
"job_id": "a-run-20261201-075447-8759",
"label": "跑 A 线九步（真实执行）",
"params": {},
"payload_keys": [
"task_id"
],
"requested_by": "ui/post-adapter",
"result": "a/run 已有作业在跑：a-run-20261201-075442-2799",
"started_at": "2026-12-01T07:54:47",
"status": "rejected"
},
{
"action": "a/run",
"exit_code": -1,
"finished_at": "2026-12-01T07:54:46",
"job_id": "a-run-20261201-075446-a020",
"label": "跑 A 线九步（真实执行）",
"params": {},
"payload_keys": [
"task_id"
],
"requested_by": "ui/post-adapter",
"result": "a/run 已有作业在跑：a-run-20261201-075442-2799",
"started_at": "2026-12-01T07:54:46",
"status": "rejected"
},
{
"action": "a/run",
"exit_code": -1,
"finished_at": "2026-12-01T07:54:43",
"job_id": "a-run-20261201-075443-7437",
"label": "跑 A 线九步（真实执行）",
"params": {},
"payload_keys": [
"task_id"
],
"requested_by": "ui/post-adapter",
"result": "a/run 已有作业在跑：a-run-20261201-075442-2799",
"started_at": "2026-12-01T07:54:43",
"status": "rejected"
},
{
"action": "a/run",
"exit_code": 0,
"finished_at": "2026-12-01T07:54:42",
"job_id": "a-run-20261201-075442-3bb4",
"label": "跑 A 线九步（真实执行）",
"params": {},
"payload_keys": [
"task_id"
],
"requested_by": "ui/post-adapter",
"result": "a/run 已提交：job_id=a-run-20261201-075442-2799（GET /api/job/<id> 查状态）",
"started_at": "2026-12-01T07:54:42",
"status": "success"
},
{
"action": "a/stop",
"argv": [
"builtin:a/stop"
],
"created_at": "2026-12-01T05:03:26",
"date": "2026-12-01",
"exclusive": false,
"exit_code": 0,
"finished_at": "2026-12-01T05:03:26",
"job_id": "a-stop-20261201-050326-b2fe",
"label": "停止正在跑的 a/run",
"log_path": "state\\jobs\\a-stop-20261201-050326-b2fe.log",
"pid": null,
"requested_by": "ui/api/job",
"started_at": "2026-12-01T05:03:26",
"status": "success",
"timeout": 120
},
{
"action": "a/stop",
"argv": [
"builtin:a/stop"
],
"created_at": "2026-12-01T05:03:26",
"date": "2026-12-01",
"exclusive": false,
"exit_code": 0,
"finished_at": "2026-12-01T05:03:26",
"job_id": "a-stop-20261201-050326-a912",
"label": "停止正在跑的 a/run",
"log_path": "state\\jobs\\a-stop-20261201-050326-a912.log",
"pid": null,
"requested_by": "ui/api/job",
"started_at": "2026-12-01T05:03:26",
"status": "success",
"timeout": 120
},
{
"action": "a/stop",
"argv": [
"builtin:a/stop"
],
"created_at": "2026-12-01T05:03:13",
"date": "2026-12-01",
"exclusive": false,
"exit_code": 0,
"finished_at": "2026-12-01T05:03:14",
"job_id": "a-stop-20261201-050313-7a1a",
"label": "停止正在跑的 a/run",
"log_path": "state\\jobs\\a-stop-20261201-050313-7a1a.log",
"pid": null,
"requested_by": "ui/api/job",
"started_at": "2026-12-01T05:03:13",
"status": "success",
"timeout": 120
},
{
"action": "a/run",
"argv": [
"E:\\Deepseek Harness Project\\纳佳量化工作台\\quant\\.venv\\Scripts\\python.exe",
"-m",
"d.pipeline",
"--as-of",
"2026-12-01"
],
"created_at": "2026-12-01T05:03:05",
"date": "2026-12-01",
"exclusive": true,
"exit_code": -15,
"finished_at": "2026-12-01T05:03:13",
"finished_reason": "人工停止（a-stop-20261201-050313-7a1a）",
"job_id": "a-run-20261201-050305-de65",
"label": "跑 A 线九步（真实执行）",
"log_path": "state\\jobs\\a-run-20261201-050305-de65.log",
"pid": 6128,
"requested_by": "ui/api/job",
"started_at": "2026-12-01T05:03:05",
"status": "stopped",
"timeout": 900
},
{
"action": "a/stop",
"argv": [
"builtin:a/stop"
],
"created_at": "2026-12-01T04:34:38",
"date": "2026-12-01",
"exclusive": false,
"exit_code": 0,
"finished_at": "2026-12-01T04:34:38",
"job_id": "a-stop-20261201-043438-75ee",
"label": "停止正在跑的 a/run",
"log_path": "state\\jobs\\a-stop-20261201-043438-75ee.log",
"pid": null,
"requested_by": "ui/api/job",
"started_at": "2026-12-01T04:34:38",
"status": "success",
"timeout": 120
}
],
"ok": true
},
"/api/loop/quality": {
"data": {
"missing": [],
"note": "本卡只陈述机器判据：探针 exit 由 red/blocked 现场推、裁定欠账只数机读清单、TU 只报体检结论。缺源显示 null 与 missing，不显示任何默认绿。",
"probe": {
"blocked": 0,
"exit": 0,
"green": 37,
"red": 0,
"round": 57,
"src": "state\\loop\\probe_report_57.json",
"total": 37
},
"rulings": {
"applied": 81,
"bad_ids": [
"HR-64",
"HR-65",
"HR-70",
"HR-71",
"HR-73",
"HR-96",
"HR-107",
"HR-108",
"HR-109",
"HR-110",
"HR-112"
],
"bad_total": 11,
"decision_only": 39,
"implemented": 39,
"src": "state\\loop\\ruling_evidence_57.json",
"unapplied": 44
},
"tu": {
"blocked_reasons": [],
"distinct_config_sha": 20,
"distinct_strategy_type": 3,
"pkg_dirs": 24,
"src": "state\\loop\\tu_preflight_55.json",
"strategy_counts": {
"breakout": 6,
"ma_cross": 14,
"pool_rotation": 4
},
"verdict": "TU_READY"
}
},
"endpoint": "loop/quality",
"job_id": null,
"job_started_at": null,
"method": "GET",
"ok": true,
"source": "real",
"ts": "2026-12-04 15:47:17"
},
"/api/meta/enums": {
"data": {
"_adapter": "d/f/registry.yaml + c/templates/registry.yaml",
"as_of": "2026-11-16",
"count": 13,
"enums": {
"alert_level": [
{
"label": "提示",
"value": "info"
},
{
"label": "警告",
"value": "warn"
},
{
"label": "严重",
"value": "bad"
}
],
"channel": [
{
"label": "paper（纸上记账）",
"note": "可通过三重校验驱动自动干预",
"value": "paper"
},
{
"label": "csv_export（券商交割单）",
"note": "可驱动自动干预",
"value": "csv_export"
},
{
"label": "ocr_screenshot（截图 OCR）",
"note": "仅对账，永久不可触发干预",
"value": "ocr_screenshot"
},
{
"label": "manual_external（手工补录）",
"note": "仅对账，永久不可触发干预",
"value": "manual_external"
}
],
"factor": [
{
"category": "量能",
"enabled": true,
"label": "F_volume 量能",
"n_params": 5,
"value": "F_volume"
},
{
"category": "宽度",
"enabled": true,
"label": "F_breadth 宽度",
"n_params": 1,
"value": "F_breadth"
},
{
"category": "涨停/情绪",
"enabled": true,
"label": "F_limit 涨停/情绪",
"n_params": 2,
"value": "F_limit"
},
{
"category": "商品",
"enabled": false,
"label": "F_oil 商品",
"n_params": 0,
"value": "F_oil"
},
{
"category": "汇率",
"enabled": false,
"label": "F_fx 汇率",
"n_params": 0,
"value": "F_fx"
},
{
"category": "利率",
"enabled": false,
"label": "F_rate 利率",
"n_params": 0,
"value": "F_rate"
},
{
"category": "信用",
"enabled": false,
"label": "F_credit 信用",
"n_params": 0,
"value": "F_credit"
},
{
"category": "波动率",
"enabled": false,
"label": "F_vix 波动率",
"n_params": 0,
"value": "F_vix"
},
{
"category": "商品",
"enabled": false,
"label": "F_commodity 商品",
"n_params": 0,
"value": "F_commodity"
},
{
"category": "资金",
"enabled": false,
"label": "F_north 资金",
"n_params": 0,
"value": "F_north"
},
{
"category": "资金",
"enabled": false,
"label": "F_margin 资金",
"n_params": 0,
"value": "F_margin"
},
{
"category": "事件/情绪",
"enabled": false,
"label": "F_news 事件/情绪",
"n_params": 0,
"value": "F_news"
},
{
"category": "流动性",
"enabled": false,
"label": "F_liquid 流动性",
"n_params": 3,
"value": "F_liquid"
},
{
"category": "份额",
"enabled": false,
"label": "F_share 份额",
"n_params": 0,
"value": "F_share"
},
{
"category": "估值",
"enabled": false,
"label": "F_valuation 估值",
"n_params": 0,
"value": "F_valuation"
},
{
"category": "基差",
"enabled": false,
"label": "F_basis 基差",
"n_params": 0,
"value": "F_basis"
}
],
"gate": [
{
"label": "gate_t（t 统计量 > 3.5 且有效天数 ≥ 120）",
"value": "gate_t"
},
{
"label": "gate_dsr（> 0.95）",
"value": "gate_dsr"
},
{
"label": "gate_pbo（< 0.40）",
"value": "gate_pbo"
},
{
"label": "gate_corr（与已有因子相关 < 0.75）",
"value": "gate_corr"
},
{
"label": "gate_segment（≥ 3/4 季度同号）",
"value": "gate_segment"
}
],
"level": [
{
"label": "L0 系统级",
"note": "权重上限最高，一票压制全仓",
"value": "L0"
},
{
"label": "L1 市场级",
"note": "全局风险，影响所有标的",
"value": "L1"
},
{
"label": "L2 板块级",
"note": "主题/行业相关",
"value": "L2"
},
{
"label": "L3 个券级",
"note": "单标的公告类",
"value": "L3"
}
],
"mode": [
{
"label": "引导问答",
"value": "guided"
},
{
"label": "自由草稿",
"value": "freeform"
}
],
"rank": [
{
"label": "draft（草稿包）",
"value": "draft"
},
{
"label": "official（正式包）",
"value": "official"
}
],
"side": [
{
"label": "买入",
"value": "buy"
},
{
"label": "卖出",
"value": "sell"
},
{
"label": "持有",
"value": "hold"
}
],
"status": [
{
"badge": "draft",
"label": "草稿",
"note": "绿：未过闸门，只能看不能上实盘",
"value": "draft"
},
{
"badge": "official",
"label": "正式",
"note": "蓝：五闸门全过，可进风控",
"value": "official"
},
{
"badge": "pending",
"label": "待人工",
"note": "黄：需要人确认，系统不自动推进",
"value": "pending"
},
{
"badge": "frozen",
"label": "已冻结",
"note": "红：参数已锁或干预已冻结",
"value": "frozen"
},
{
"badge": "official",
"label": "运行中",
"note": "挖掘/回测进行中",
"value": "running"
},
{
"badge": "pending",
"label": "已中止",
"note": "当前轮跑完后停止",
"value": "interrupted"
}
],
"strategy_type": [
{
"desc": "两条均线金叉买、死叉卖（P-C §4.3 示例一）",
"label": "均线交叉",
"skeleton": "single_timing",
"value": "ma_cross"
},
{
"desc": "突破前 N 日高点买、跌破出场条件卖（P-C §4.3 示例二）",
"label": "突破",
"skeleton": "single_timing",
"value": "breakout"
},
{
"desc": "在标的池里按条件筛选，每天买入触发的前 N 只，仓位按持仓数均分",
"label": "池内轮动",
"skeleton": "pool_selection",
"value": "pool_rotation"
}
],
"suppressed_reason": [
{
"label": "低于最小发单金额",
"value": "below_min_amount"
},
{
"label": "黑名单（只拦买入）",
"value": "black_list"
},
{
"label": "无有效信号",
"value": "no_signal"
},
{
"label": "不在当日池",
"value": "not_in_pool"
},
{
"label": "价格源 suspect，不入 D",
"value": "price_suspect"
},
{
"label": "整手取整后为 0",
"value": "lot_zero"
}
],
"timeframe": [
{
"label": "日线",
"value": "1d"
},
{
"label": "周线",
"value": "1w"
},
{
"label": "月线",
"value": "1M"
}
],
"verdict": [
{
"label": "通过",
"value": "pass"
},
{
"label": "未过",
"value": "fail"
},
{
"label": "存疑",
"value": "suspect"
},
{
"label": "待定",
"value": "pending"
},
{
"label": "字段缺失",
"value": "invalid"
}
]
},
"groups_missing": [],
"note": "factor 与 strategy_type 从 registry 真读；其余分组是界面契约常量（徽章语义 / 通道权限），provenance 里逐组标注来源。",
"provenance": {
"alert_level": "ui_contract",
"channel": "ui_contract",
"factor": "d/f/registry.yaml",
"gate": "ui_contract",
"level": "ui_contract",
"mode": "ui_contract",
"rank": "ui_contract",
"side": "ui_contract",
"status": "ui_contract",
"strategy_type": "c/templates/registry.yaml",
"suppressed_reason": "ui_contract",
"timeframe": "ui_contract",
"verdict": "ui_contract"
}
},
"endpoint": "meta/enums",
"job_id": null,
"job_started_at": null,
"method": "GET",
"ok": true,
"source": "real",
"ts": "2026-12-04 15:47:16"
},
"/api/meta/health": {
"data": {
"adapters": [
{
"adapter": "adapt_d_orders",
"available": true,
"endpoint": "d/orders",
"note": "d/out/orders_*.csv + limits_*.json + sells_*.csv"
},
{
"adapter": "adapt_provenance",
"available": true,
"endpoint": "provenance",
"note": ""
},
{
"adapter": "adapt_e_report",
"available": true,
"endpoint": "e/report",
"note": "e.db + e/metrics/perf.metrics"
},
{
"adapter": "adapt_d_conflicts",
"available": true,
"endpoint": "d/conflicts",
"note": "e.db 三通道持仓（口径 = perf.reconcile_rate）"
},
{
"adapter": "adapt_a_round",
"available": true,
"endpoint": "a/round",
"note": "runs/RUN-001/rounds/round_06.json"
},
{
"adapter": "adapt_d_config_with_docs",
"available": true,
"endpoint": "d/config",
"note": "config_bridge: d/config.yaml + d/f/registry.yaml + e/config.py"
},
{
"adapter": "adapt_e_interventions",
"available": true,
"endpoint": "e/interventions",
"note": "e/out/interventions.json"
},
{
"adapter": "handle_get",
"available": true,
"endpoint": "ask",
"note": ""
},
{
"adapter": "get_tiers",
"available": true,
"endpoint": "params/tiers",
"note": ""
},
{
"adapter": "get_audit",
"available": true,
"endpoint": "params/audit",
"note": ""
},
{
"adapter": "get_explain",
"available": true,
"endpoint": "params/explain",
"note": "需要参数（空调用无法判，端点本身可用）"
},
{
"adapter": "get_cutover",
"available": true,
"endpoint": "params/cutover",
"note": "d.data_root.cutover_date + data/_split_history.csv"
},
{
"adapter": "get_trace",
"available": true,
"endpoint": "trace",
"note": ""
},
{
"adapter": "get_runs",
"available": true,
"endpoint": "trace/runs",
"note": ""
},
{
"adapter": "handle_get",
"available": true,
"endpoint": "overview/analysis",
"note": ""
},
{
"adapter": "adapt_inspect",
"available": true,
"endpoint": "admin/inspect",
"note": ""
},
{
"adapter": "adapt_pipeline",
"available": true,
"endpoint": "admin/pipeline",
"note": ""
},
{
"adapter": "adapt_params",
"available": true,
"endpoint": "admin/params",
"note": ""
},
{
"adapter": "adapt_runs",
"available": true,
"endpoint": "runs",
"note": "state/pipeline/*.json + accept/_last_check.json + data/_test/_LOCK.json"
},
{
"adapter": "adapt_meta_enums",
"available": true,
"endpoint": "meta/enums",
"note": "d/f/registry.yaml + c/templates/registry.yaml"
},
{
"adapter": "adapt_b_report",
"available": true,
"endpoint": "b/report",
"note": "b/work/*/06_compare.json"
},
{
"adapter": "adapt_c_types",
"available": true,
"endpoint": "c/types",
"note": "c/templates/registry.yaml + c/methods/*.yaml"
},
{
"adapter": "adapt_c_template",
"available": true,
"endpoint": "c/template",
"note": "c/slots/schema.py + c/templates/registry.yaml"
},
{
"adapter": "adapt_c_preview",
"available": true,
"endpoint": "c/preview",
"note": "c/work/<cfg_id>/config.json + strategy.py"
},
{
"adapter": "get_methods",
"available": true,
"endpoint": "c/methods",
"note": ""
},
{
"adapter": "get_tools",
"available": true,
"endpoint": "mining/tools",
"note": ""
},
{
"adapter": "get_pipeline",
"available": true,
"endpoint": "mining/pipeline",
"note": ""
},
{
"adapter": "get_six",
"available": true,
"endpoint": "params/six",
"note": ""
},
{
"adapter": "get_graph",
"available": true,
"endpoint": "params/graph",
"note": ""
},
{
"adapter": "analyze",
"available": true,
"endpoint": "factor/analyze",
"note": ""
},
{
"adapter": "series",
"available": true,
"endpoint": "factor/series",
"note": ""
},
{
"adapter": "get_levels",
"available": true,
"endpoint": "exposure/levels",
"note": ""
},
{
"adapter": "chain",
"available": true,
"endpoint": "exposure/chain",
"note": ""
},
{
"adapter": "preflight_all",
"available": true,
"endpoint": "actions/preflight",
"note": ""
},
{
"adapter": "adapt_a_tasks",
"available": true,
"endpoint": "a/tasks",
"note": "ledger.duckdb:trials"
},
{
"adapter": "adapt_overview",
"available": true,
"endpoint": "overview",
"note": "overview_today.build_real + state/pipeline + d.data_root.etf_daily"
},
{
"adapter": "adapt_meta_health",
"available": true,
"endpoint": "meta/health",
"note": ""
},
{
"adapter": "adapt_a_form",
"available": true,
"endpoint": "a/form",
"note": "config_bridge.read_config_yaml + d.data_root.cutover_date"
},
{
"adapter": "not_wired_catalog",
"available": true,
"endpoint": "meta/not_wired",
"note": "adapt_actions.not_wired_catalog（动作清单来自 api/jobs.ACTIONS）"
},
{
"adapter": "<lambda>",
"available": true,
"endpoint": "job",
"note": ""
},
{
"adapter": "get_theme_list",
"available": true,
"endpoint": "theme/list",
"note": ""
},
{
"adapter": "get_pref",
"available": true,
"endpoint": "pref",
"note": ""
},
{
"adapter": "get_latest",
"available": true,
"endpoint": "probes/latest",
"note": ""
},
{
"adapter": "get_quality",
"available": true,
"endpoint": "loop/quality",
"note": ""
},
{
"adapter": "e/out/health_report.json",
"available": true,
"endpoint": "e/report(health)",
"note": "健康度报告文件（供 E 屏健康度块使用，不是 e/report 的数据源）"
},
{
"adapter": "e/out/health_report_live.json",
"available": true,
"endpoint": "e/report(health.live)",
"note": "live 账户健康度报告"
},
{
"adapter": "<lambda>",
"available": true,
"endpoint": "d/preview",
"note": "试算预览，真读 scores parquet"
},
{
"adapter": "adapt_d_config_save",
"available": true,
"endpoint": "d/config_save",
"note": "唯一写路径：真写 d/config.yaml（备份→改写→自校验→回滚）"
},
{
"adapter": "api/overview_today.py",
"available": true,
"endpoint": "overview.today",
"note": "端口契约壳 today-shell/0.3.0（pending/demo 两态，非真数据）"
}
],
"backend": "http.server（标准库）",
"build_files": 41,
"build_id": "20261204-151318-0a6f85e3",
"build_id_now": "20261204-154212-235bdffe",
"build_latest_mtime": "2026-12-04T15:13:18",
"build_stale": true,
"calendar_source": "trade_cal",
"checks": [
{
"detail": "ok",
"id": "freshness",
"label": "数据新鲜度可读",
"ok": true
},
{
"detail": "见 /api/meta/enums",
"id": "enums",
"label": "枚举已下发",
"ok": true
},
{
"detail": "1 步，失败 0 步",
"id": "pipeline",
"label": "九步流水线无失败步",
"ok": true
}
],
"dsh": {
"_source": "real",
"banner": false,
"detail": "浮层可用（status 探通，心跳 7 秒前）",
"heartbeat_age_s": 6.5,
"heartbeat_stale": false,
"probe_error": null,
"reachable": true,
"text": ""
},
"endpoints": 75,
"freshness": {
"calendar_end": "2026-12-04",
"calendar_expired": false,
"calendar_lag_days": 0,
"calendar_source": "trade_cal",
"checked_at": "2026-12-04T15:47:16",
"evidence": {
"daily_ext": "2026-12-03",
"scores": "2026-12-03",
"strategy": "2026-12-03"
},
"lag_trading_days": 0,
"last_trade_date": "2026-12-03",
"latest_available": "2026-12-03",
"latest_source": "strategy_product",
"message": "可用于当日决策",
"rejects_available": true,
"rejects_count": 0,
"sla_hours": 17,
"status": "ok"
},
"glob_routes": 4,
"ok": true,
"pages": [
"/",
"/a",
"/admin",
"/b",
"/c",
"/d",
"/e",
"/help",
"/params",
"/trace"
],
"pid": 13460,
"process_start": "2026-12-04T15:13:51",
"python": "3.x",
"routes": 70,
"service": "纳佳量化工作台 · UI",
"stub_mode": false
},
"endpoint": "meta/health",
"job_id": null,
"job_started_at": null,
"method": "GET",
"ok": true,
"source": "real",
"ts": "2026-12-04 15:47:16"
},
"/api/meta/not_wired": {
"data": {
"_adapter": "adapt_actions.not_wired_catalog（动作清单来自 api/jobs.ACTIONS）",
"channels": [
{
"endpoint": "/api/e/import",
"key": "e/import(csv_export / ocr / manual)",
"real_entry": "python -m e.run_daily（csv_export / ocr 走它的入库步骤）",
"why": "只有 paper 通道接通；其余通道返回 CHANNEL_NOT_WIRED"
}
],
"channels_count": 1,
"count": 0,
"items": [],
"note": "13 个动作已全部接通 POST /api/job/<action>；作业状态落 state/jobs/，前端轮询 GET /api/job/<id>。"
},
"endpoint": "meta/not_wired",
"job_id": null,
"job_started_at": null,
"method": "GET",
"ok": true,
"source": "real",
"ts": "2026-12-04 15:47:16"
},
"/api/mining/pipeline": {
"data": {
"as_of": "2026-12-04",
"days_on_record": 11,
"note": "状态与耗时读 state/pipeline 真实记录；产物只用于加严（记录 ok 但文件不在 → 判 failed 并点名缺哪个）",
"source_file": "state/pipeline/2026-12-04.partial.json",
"steps": [
{
"artifact": {
"exists": true,
"lines": 407,
"missing_files": [],
"mtime": "2026-12-04 15:44:18",
"path": "d/config.yaml"
},
"artifact_broken": false,
"elapsed_ms": 157,
"error": null,
"key": "config",
"last_fail": null,
"last_ok_date": "2026-12-04",
"missing_files": [],
"name": "配置闸门",
"record_status": "ok",
"rows": 57,
"started_at": "2026-12-04T09:21:26",
"state": "ok",
"status_source": "state/pipeline/2026-12-04.partial.json"
}
],
"summary": {
"bad": [],
"by_state": {
"ok": 1
},
"steps": 1,
"verdict": "九步全部 ok"
},
"updated_at": "2026-12-04T09:21:27"
},
"endpoint": "mining/pipeline",
"job_id": null,
"job_started_at": null,
"method": "GET",
"ok": true,
"source": "real",
"ts": "2026-12-04 15:47:17"
},
"/api/mining/tools": {
"data": {
"as_of": "2026-12-04 15:47:17",
"doc_missing": 52,
"files": [
{
"file": "engine/__init__.py",
"functions": 0,
"lines": 1
},
{
"file": "engine/backtest.py",
"functions": 2,
"lines": 133
},
{
"file": "engine/dedupe.py",
"functions": 12,
"lines": 319
},
{
"file": "engine/dsl.py",
"functions": 14,
"lines": 379
},
{
"file": "engine/evaluate.py",
"functions": 9,
"lines": 133
},
{
"file": "engine/gates.py",
"functions": 8,
"lines": 378
},
{
"file": "engine/hypotheses.py",
"functions": 1,
"lines": 86
},
{
"file": "engine/hypotheses_r6.py",
"functions": 1,
"lines": 130
},
{
"file": "engine/ledger.py",
"functions": 1,
"lines": 296
},
{
"file": "engine/mutate.py",
"functions": 2,
"lines": 155
},
{
"file": "engine/ops.py",
"functions": 23,
"lines": 179
},
{
"file": "engine/panel.py",
"functions": 3,
"lines": 187
},
{
"file": "engine/pool.py",
"functions": 3,
"lines": 182
},
{
"file": "engine/runner.py",
"functions": 2,
"lines": 296
},
{
"file": "d/f/__init__.py",
"functions": 0,
"lines": 3
},
{
"file": "d/f/_bak_compute_090526.py",
"functions": 11,
"lines": 472
},
{
"file": "d/f/anomaly.py",
"functions": 7,
"lines": 281
},
{
"file": "d/f/backfill_tdx.py",
"functions": 5,
"lines": 213
},
{
"file": "d/f/compute.py",
"functions": 11,
"lines": 531
}
],
"files_scanned": 19,
"note": "本目录由 ast 扫描生成（scripts/gen_mining_tools.py 同一实现）；purpose 为空的条目显式标 doc_missing，不许手补",
"scanned_roots": [
"engine",
"d/f"
],
"tools": [
{
"doc_missing": false,
"failure": "未标注（无显式 raise）",
"file": "engine/backtest.py",
"id": "backtest::build_tradable",
"inputs": "(panel)",
"line": 25,
"module": "engine",
"on_error": "无显式 raise：入参不合法时可能返回空结果而不是抛错，调用前必须自己校验参数（这是已知缺口，不是承诺）",
"output": "tuple[pd.DataFrame, pd.DataFrame]",
"purpose": "entry_open[t] = t+1 日开盘价（t 日信号对应的成交价）",
"raises": [],
"usage": "from engine.backtest import build_tradable\nbuild_tradable(panel)"
},
{
"doc_missing": false,
"failure": "未标注（无显式 raise）",
"file": "engine/backtest.py",
"id": "backtest::run_portfolio",
"inputs": "(factor: pd.DataFrame, panel, top_n: int=5, min_n: int=MIN_CROSS_SECTION, mask: pd.DataFrame | None=None, commission: float=COMMISSION, slippage: float=SLIPPAGE_TICK)",
"line": 50,
"module": "engine",
"on_error": "无显式 raise：入参不合法时可能返回空结果而不是抛错，调用前必须自己校验参数（这是已知缺口，不是承诺）",
"output": "dict",
"purpose": "每日按因子值取 Top-N 等权，持有 1 日。返回净值与指标。",
"raises": [],
"usage": "from engine.backtest import run_portfolio\nrun_portfolio(factor, panel, top_n, min_n, mask, commission, slippage)"
},
{
"doc_missing": false,
"failure": "未标注（无显式 raise）",
"file": "engine/dedupe.py",
"id": "dedupe::strip_outer_cross",
"inputs": "(node: dsl.Node)",
"line": 48,
"module": "engine",
"on_error": "无显式 raise：入参不合法时可能返回空结果而不是抛错，调用前必须自己校验参数（这是已知缺口，不是承诺）",
"output": "tuple[dsl.Node, int]",
"purpose": "只剥最外层连续的截面算子链，返回 (剥后 AST, 剥掉的层数)。",
"raises": [],
"usage": "from engine.dedupe import strip_outer_cross\nstrip_outer_cross(node)"
},
{
"doc_missing": false,
"failure": "抛 TypeError",
"file": "engine/dedupe.py",
"id": "dedupe::serialize",
"inputs": "(node: dsl.Node)",
"line": 57,
"module": "engine",
"on_error": "捕获 TypeError；按 docstring 的 Raises 段处理",
"output": "str",
"purpose": "规范序列化：列名保留，常量（窗口）一律替换为 N。",
"raises": [
"TypeError"
],
"usage": "from engine.dedupe import serialize\nserialize(node)"
},
{
"doc_missing": false,
"failure": "未标注（无显式 raise）",
"file": "engine/dedupe.py",
"id": "dedupe::skeleton",
"inputs": "(expr: str)",
"line": 68,
"module": "engine",
"on_error": "无显式 raise：入参不合法时可能返回空结果而不是抛错，调用前必须自己校验参数（这是已知缺口，不是承诺）",
"output": "str",
"purpose": "表达式骨架字符串（剥截面链 + 窗口抹 N）。",
"raises": [],
"usage": "from engine.dedupe import skeleton\nskeleton(expr)"
},
{
"doc_missing": true,
"failure": "未标注（无显式 raise）",
"file": "engine/dedupe.py",
"id": "dedupe::skeleton_hash",
"inputs": "(expr: str)",
"line": 74,
"module": "engine",
"on_error": "无显式 raise：入参不合法时可能返回空结果而不是抛错，调用前必须自己校验参数（这是已知缺口，不是承诺）",
"output": "str",
"purpose": "未标注（函数无 docstring）",
"raises": [],
"usage": "from engine.dedupe import skeleton_hash\nskeleton_hash(expr)"
},
{
"doc_missing": false,
"failure": "未标注（无显式 raise）",
"file": "engine/dedupe.py",
"id": "dedupe::main_operator",
"inputs": "(expr: str)",
"line": 79,
"module": "engine",
"on_error": "无显式 raise：入参不合法时可能返回空结果而不是抛错，调用前必须自己校验参数（这是已知缺口，不是承诺）",
"output": "str",
"purpose": "剥掉截面链后 AST 中最外层的算子（就是主算子）。",
"raises": [],
"usage": "from engine.dedupe import main_operator\nmain_operator(expr)"
},
{
"doc_missing": false,
"failure": "未标注（无显式 raise）",
"file": "engine/dedupe.py",
"id": "dedupe::base_columns",
"inputs": "(expr: str)",
"line": 87,
"module": "engine",
"on_error": "无显式 raise：入参不合法时可能返回空结果而不是抛错，调用前必须自己校验参数（这是已知缺口，不是承诺）",
"output": "str",
"purpose": "表达式里所有基础列，字母序用 + 拼接。",
"raises": [],
"usage": "from engine.dedupe import base_columns\nbase_columns(expr)"
},
{
"doc_missing": true,
"failure": "未标注（无显式 raise）",
"file": "engine/dedupe.py",
"id": "dedupe::base_key",
"inputs": "(expr: str)",
"line": 94,
"module": "engine",
"on_error": "无显式 raise：入参不合法时可能返回空结果而不是抛错，调用前必须自己校验参数（这是已知缺口，不是承诺）",
"output": "str",
"purpose": "未标注（函数无 docstring）",
"raises": [],
"usage": "from engine.dedupe import base_key\nbase_key(expr)"
},
{
"doc_missing": false,
"failure": "未标注（无显式 raise）",
"file": "engine/dedupe.py",
"id": "dedupe::ic_equivalent",
"inputs": "(a: pd.Series, b: pd.Series, tol: float=1e-09, min_overlap: float=0.8, rho_min: float=0.9995)",
"line": 122,
"module": "engine",
"on_error": "无显式 raise：入参不合法时可能返回空结果而不是抛错，调用前必须自己校验参数（这是已知缺口，不是承诺）",
"output": "bool",
"purpose": "两条 IC 序列是否等价。",
"raises": [],
"usage": "from engine.dedupe import ic_equivalent\nic_equivalent(a, b, tol, min_overlap, rho_min)"
},
{
"doc_missing": false,
"failure": "未标注（无显式 raise）",
"file": "engine/dedupe.py",
"id": "dedupe::build",
"inputs": "(trials: pd.DataFrame, ic_loader, t_map: dict[str, float] | None=None)",
"line": 191,
"module": "engine",
"on_error": "无显式 raise：入参不合法时可能返回空结果而不是抛错，调用前必须自己校验参数（这是已知缺口，不是承诺）",
"output": "dict",
"purpose": "输入带 trial_id / expr 的账本，返回 L0 / L1 / L2 三层计数与明细。",
"raises": [],
"usage": "from engine.dedupe import build\nbuild(trials, ic_loader, t_map)"
},
{
"doc_missing": false,
"failure": "未标注（无显式 raise）",
"file": "engine/dedupe.py",
"id": "dedupe::load_ic",
"inputs": "(trial_id: str, ic_dir: Path=IC_DIR)",
"line": 258,
"module": "engine",
"on_error": "无显式 raise：入参不合法时可能返回空结果而不是抛错，调用前必须自己校验参数（这是已知缺口，不是承诺）",
"output": "pd.Series | None",
"purpose": "读日频 RankIC 序列，**按 date 列建索引**（不是行号）。",
"raises": [],
"usage": "from engine.dedupe import load_ic\nload_ic(trial_id, ic_dir)"
},
{
"doc_missing": false,
"failure": "未标注（无显式 raise）",
"file": "engine/dedupe.py",
"id": "dedupe::reconcile",
"inputs": "(result: dict)",
"line": 274,
"module": "engine",
"on_error": "无显式 raise：入参不合法时可能返回空结果而不是抛错，调用前必须自己校验参数（这是已知缺口，不是承诺）",
"output": "list[str]",
"purpose": "三数对账：L0 / L1 / sum(L2)。返回问题清单（空 = 通过）。",
"raises": [],
"usage": "from engine.dedupe import reconcile\nreconcile(result)"
},
{
"doc_missing": true,
"failure": "未标注（无显式 raise）",
"file": "engine/dedupe.py",
"id": "dedupe::selftest",
"inputs": "(verbose: bool=True)",
"line": 285,
"module": "engine",
"on_error": "无显式 raise：入参不合法时可能返回空结果而不是抛错，调用前必须自己校验参数（这是已知缺口，不是承诺）",
"output": "bool",
"purpose": "未标注（函数无 docstring）",
"raises": [],
"usage": "from engine.dedupe import selftest\nselftest(verbose)"
},
{
"doc_missing": true,
"failure": "未标注（无显式 raise）",
"file": "engine/dsl.py",
"id": "dsl::walk",
"inputs": "(node: Node)",
"line": 115,
"module": "engine",
"on_error": "无显式 raise：入参不合法时可能返回空结果而不是抛错，调用前必须自己校验参数（这是已知缺口，不是承诺）",
"output": "Iterator[Node]",
"purpose": "未标注（函数无 docstring）",
"raises": [],
"usage": "from engine.dsl import walk\nwalk(node)"
},
{
"doc_missing": true,
"failure": "未标注（无显式 raise）",
"file": "engine/dsl.py",
"id": "dsl::count_ops",
"inputs": "(node: Node)",
"line": 122,
"module": "engine",
"on_error": "无显式 raise：入参不合法时可能返回空结果而不是抛错，调用前必须自己校验参数（这是已知缺口，不是承诺）",
"output": "int",
"purpose": "未标注（函数无 docstring）",
"raises": [],
"usage": "from engine.dsl import count_ops\ncount_ops(node)"
},
{
"doc_missing": false,
"failure": "未标注（无显式 raise）",
"file": "engine/dsl.py",
"id": "dsl::depth_of",
"inputs": "(node: Node)",
"line": 126,
"module": "engine",
"on_error": "无显式 raise：入参不合法时可能返回空结果而不是抛错，调用前必须自己校验参数（这是已知缺口，不是承诺）",
"output": "int",
"purpose": "叶子 = 0；每次套一层函数 +1。rank(ts_delta(close,5)) → 2。",
"raises": [],
"usage": "from engine.dsl import depth_of\ndepth_of(node)"
},
{
"doc_missing": true,
"failure": "未标注（无显式 raise）",
"file": "engine/dsl.py",
"id": "dsl::max_ifelse_nesting",
"inputs": "(node: Node, cur: int=0)",
"line": 133,
"module": "engine",
"on_error": "无显式 raise：入参不合法时可能返回空结果而不是抛错，调用前必须自己校验参数（这是已知缺口，不是承诺）",
"output": "int",
"purpose": "未标注（函数无 docstring）",
"raises": [],
"usage": "from engine.dsl import max_ifelse_nesting\nmax_ifelse_nesting(node, cur)"
},
{
"doc_missing": true,
"failure": "未标注（无显式 raise）",
"file": "engine/dsl.py",
"id": "dsl::referenced_columns",
"inputs": "(node: Node)",
"line": 140,
"module": "engine",
"on_error": "无显式 raise：入参不合法时可能返回空结果而不是抛错，调用前必须自己校验参数（这是已知缺口，不是承诺）",
"output": "set[str]",
"purpose": "未标注（函数无 docstring）",
"raises": [],
"usage": "from engine.dsl import referenced_columns\nreferenced_columns(node)"
},
{
"doc_missing": true,
"failure": "抛 ParseError",
"file": "engine/dsl.py",
"id": "dsl::tokenize",
"inputs": "(expr: str)",
"line": 153,
"module": "engine",
"on_error": "捕获 ParseError；按 docstring 的 Raises 段处理",
"output": "list[Token]",
"purpose": "未标注（函数无 docstring）",
"raises": [
"ParseError"
],
"usage": "from engine.dsl import tokenize\ntokenize(expr)"
},
{
"doc_missing": false,
"failure": "未标注（无显式 raise）",
"file": "engine/dsl.py",
"id": "dsl::parse_raw",
"inputs": "(expr: str)",
"line": 236,
"module": "engine",
"on_error": "无显式 raise：入参不合法时可能返回空结果而不是抛错，调用前必须自己校验参数（这是已知缺口，不是承诺）",
"output": "Node",
"purpose": "只做语法解析，不做白名单/复杂度校验（自检与调试用）。",
"raises": [],
"usage": "from engine.dsl import parse_raw\nparse_raw(expr)"
},
{
"doc_missing": false,
"failure": "未标注（无显式 raise）",
"file": "engine/dsl.py",
"id": "dsl::parse",
"inputs": "(expr: str)",
"line": 241,
"module": "engine",
"on_error": "无显式 raise：入参不合法时可能返回空结果而不是抛错，调用前必须自己校验参数（这是已知缺口，不是承诺）",
"output": "Node",
"purpose": "解析 + 静态校验，返回 AST。",
"raises": [],
"usage": "from engine.dsl import parse\nparse(expr)"
},
{
"doc_missing": true,
"failure": "抛 ComplexityError / FutureFunctionError / WhiteListError",
"file": "engine/dsl.py",
"id": "dsl::validate",
"inputs": "(ast: Node, expr: str)",
"line": 250,
"module": "engine",
"on_error": "捕获 ComplexityError / FutureFunctionError / WhiteListError；按 docstring 的 Raises 段处理",
"output": "None",
"purpose": "未标注（函数无 docstring）",
"raises": [
"ComplexityError",
"FutureFunctionError",
"WhiteListError"
],
"usage": "from engine.dsl import validate\nvalidate(ast, expr)"
},
{
"doc_missing": false,
"failure": "抛 ParseError",
"file": "engine/dsl.py",
"id": "dsl::bind_windows",
"inputs": "(ast: Node, expr: str='')",
"line": 303,
"module": "engine",
"on_error": "捕获 ParseError；按 docstring 的 Raises 段处理",
"output": "Node",
"purpose": "把 ts_* 的最后一个参数（数字）抽成 window 字段，并校验 8 档。",
"raises": [
"ParseError"
],
"usage": "from engine.dsl import bind_windows\nbind_windows(ast, expr)"
},
{
"doc_missing": false,
"failure": "抛 RankInputError",
"file": "engine/dsl.py",
"id": "dsl::check_rank_inputs",
"inputs": "(ast: Node, n_codes: int | None=None, expr: str='')",
"line": 335,
"module": "engine",
"on_error": "捕获 RankInputError；按 docstring 的 Raises 段处理",
"output": "None",
"purpose": "rank 的输入边界。",
"raises": [
"RankInputError"
],
"usage": "from engine.dsl import check_rank_inputs\ncheck_rank_inputs(ast, n_codes, expr)"
},
{
"doc_missing": false,
"failure": "未标注（无显式 raise）",
"file": "engine/dsl.py",
"id": "dsl::compile_expr",
"inputs": "(expr: str, n_codes: int | None=None)",
"line": 357,
"module": "engine",
"on_error": "无显式 raise：入参不合法时可能返回空结果而不是抛错，调用前必须自己校验参数（这是已知缺口，不是承诺）",
"output": "Node",
"purpose": "解析 → 绑窗口 → rank 输入边界检查，返回可执行的 AST。",
"raises": [],
"usage": "from engine.dsl import compile_expr\ncompile_expr(expr, n_codes)"
},
{
"doc_missing": false,
"failure": "未标注（无显式 raise）",
"file": "engine/dsl.py",
"id": "dsl::expr_hash",
"inputs": "(expr: str)",
"line": 365,
"module": "engine",
"on_error": "无显式 raise：入参不合法时可能返回空结果而不是抛错，调用前必须自己校验参数（这是已知缺口，不是承诺）",
"output": "str",
"purpose": "表达式规范化后的 sha256（去空白、小写），用于去重与可复现。",
"raises": [],
"usage": "from engine.dsl import expr_hash\nexpr_hash(expr)"
},
{
"doc_missing": false,
"failure": "未标注（无显式 raise）",
"file": "engine/dsl.py",
"id": "dsl::canonical",
"inputs": "(expr: str)",
"line": 374,
"module": "engine",
"on_error": "无显式 raise：入参不合法时可能返回空结果而不是抛错，调用前必须自己校验参数（这是已知缺口，不是承诺）",
"output": "str",
"purpose": "规范化字符串：去空白 + 小写。",
"raises": [],
"usage": "from engine.dsl import canonical\ncanonical(expr)"
},
{
"doc_missing": false,
"failure": "未标注（无显式 raise）",
"file": "engine/evaluate.py",
"id": "evaluate::forward_return",
"inputs": "(open_adj: pd.DataFrame)",
"line": 18,
"module": "engine",
"on_error": "无显式 raise：入参不合法时可能返回空结果而不是抛错，调用前必须自己校验参数（这是已知缺口，不是承诺）",
"output": "pd.DataFrame",
"purpose": "ret[t] = open[t+2] / open[t+1] - 1，记在信号日 t 上。",
"raises": [],
"usage": "from engine.evaluate import forward_return\nforward_return(open_adj)"
},
{
"doc_missing": false,
"failure": "未标注（无显式 raise）",
"file": "engine/evaluate.py",
"id": "evaluate::winsorize",
"inputs": "(x: pd.DataFrame, lower: float=0.01, upper: float=0.99)",
"line": 23,
"module": "engine",
"on_error": "无显式 raise：入参不合法时可能返回空结果而不是抛错，调用前必须自己校验参数（这是已知缺口，不是承诺）",
"output": "pd.DataFrame",
"purpose": "按日截面缩尾。",
"raises": [],
"usage": "from engine.evaluate import winsorize\nwinsorize(x, lower, upper)"
},
{
"doc_missing": true,
"failure": "未标注（无显式 raise）",
"file": "engine/evaluate.py",
"id": "evaluate::ic_series",
"inputs": "(factor: pd.DataFrame, ret: pd.DataFrame, min_n: int=MIN_CROSS_SECTION)",
"line": 48,
"module": "engine",
"on_error": "无显式 raise：入参不合法时可能返回空结果而不是抛错，调用前必须自己校验参数（这是已知缺口，不是承诺）",
"output": "pd.Series",
"purpose": "未标注（函数无 docstring）",
"raises": [],
"usage": "from engine.evaluate import ic_series\nic_series(factor, ret, min_n)"
},
{
"doc_missing": true,
"failure": "未标注（无显式 raise）",
"file": "engine/evaluate.py",
"id": "evaluate::rank_ic_series",
"inputs": "(factor: pd.DataFrame, ret: pd.DataFrame, min_n: int=MIN_CROSS_SECTION)",
"line": 53,
"module": "engine",
"on_error": "无显式 raise：入参不合法时可能返回空结果而不是抛错，调用前必须自己校验参数（这是已知缺口，不是承诺）",
"output": "pd.Series",
"purpose": "未标注（函数无 docstring）",
"raises": [],
"usage": "from engine.evaluate import rank_ic_series\nrank_ic_series(factor, ret, min_n)"
},
{
"doc_missing": true,
"failure": "未标注（无显式 raise）",
"file": "engine/evaluate.py",
"id": "evaluate::icir",
"inputs": "(ic: pd.Series)",
"line": 58,
"module": "engine",
"on_error": "无显式 raise：入参不合法时可能返回空结果而不是抛错，调用前必须自己校验参数（这是已知缺口，不是承诺）",
"output": "float",
"purpose": "未标注（函数无 docstring）",
"raises": [],
"usage": "from engine.evaluate import icir\nicir(ic)"
},
{
"doc_missing": false,
"failure": "未标注（无显式 raise）",
"file": "engine/evaluate.py",
"id": "evaluate::layer_returns",
"inputs": "(factor: pd.DataFrame, ret: pd.DataFrame, n_layers: int=5, min_n: int=MIN_CROSS_SECTION)",
"line": 65,
"module": "engine",
"on_error": "无显式 raise：入参不合法时可能返回空结果而不是抛错，调用前必须自己校验参数（这是已知缺口，不是承诺）",
"output": "pd.DataFrame",
"purpose": "按因子值分 n_layers 组（1 = 因子最小），返回每组每日等权收益。",
"raises": [],
"usage": "from engine.evaluate import layer_returns\nlayer_returns(factor, ret, n_layers, min_n)"
},
{
"doc_missing": true,
"failure": "未标注（无显式 raise）",
"file": "engine/evaluate.py",
"id": "evaluate::top_set",
"inputs": "(factor: pd.DataFrame, t: pd.Timestamp, top_n: int)",
"line": 84,
"module": "engine",
"on_error": "无显式 raise：入参不合法时可能返回空结果而不是抛错，调用前必须自己校验参数（这是已知缺口，不是承诺）",
"output": "list[str]",
"purpose": "未标注（函数无 docstring）",
"raises": [],
"usage": "from engine.evaluate import top_set\ntop_set(factor, t, top_n)"
},
{
"doc_missing": false,
"failure": "未标注（无显式 raise）",
"file": "engine/evaluate.py",
"id": "evaluate::turnover",
"inputs": "(factor: pd.DataFrame, top_n: int=5)",
"line": 91,
"module": "engine",
"on_error": "无显式 raise：入参不合法时可能返回空结果而不是抛错，调用前必须自己校验参数（这是已知缺口，不是承诺）",
"output": "pd.Series",
"purpose": "相邻两日 Top-N 组合的单边换手率。",
"raises": [],
"usage": "from engine.evaluate import turnover\nturnover(factor, top_n)"
},
{
"doc_missing": false,
"failure": "未标注（无显式 raise）",
"file": "engine/evaluate.py",
"id": "evaluate::evaluate_factor",
"inputs": "(factor: pd.DataFrame, panel, mask: pd.DataFrame | None=None, top_n: int=5, min_n: int=MIN_CROSS_SECTION)",
"line": 104,
"module": "engine",
"on_error": "无显式 raise：入参不合法时可能返回空结果而不是抛错，调用前必须自己校验参数（这是已知缺口，不是承诺）",
"output": "dict",
"purpose": "一体化评价。返回全部指标 + 序列（模型只读，不算）。",
"raises": [],
"usage": "from engine.evaluate import evaluate_factor\nevaluate_factor(factor, panel, mask, top_n, min_n)"
},
{
"doc_missing": false,
"failure": "未标注（无显式 raise）",
"file": "engine/gates.py",
"id": "gates::nw_bandwidth",
"inputs": "(T: int)",
"line": 45,
"module": "engine",
"on_error": "无显式 raise：入参不合法时可能返回空结果而不是抛错，调用前必须自己校验参数（这是已知缺口，不是承诺）",
"output": "int",
"purpose": "L = floor(4 × (T/100)^(2/9))，下限 1。P-A §四 逐字公式，无自由参数。",
"raises": [],
"usage": "from engine.gates import nw_bandwidth\nnw_bandwidth(T)"
},
{
"doc_missing": true,
"failure": "未标注（无显式 raise）",
"file": "engine/gates.py",
"id": "gates::nw_tstat",
"inputs": "(x, L: int | None=None)",
"line": 52,
"module": "engine",
"on_error": "无显式 raise：入参不合法时可能返回空结果而不是抛错，调用前必须自己校验参数（这是已知缺口，不是承诺）",
"output": "tuple[float, int, float]",
"purpose": "未标注（函数无 docstring）",
"raises": [],
"usage": "from engine.gates import nw_tstat\nnw_tstat(x, L)"
},
{
"doc_missing": false,
"failure": "未标注（无显式 raise）",
"file": "engine/gates.py",
"id": "gates::deflated_sharpe_ratio",
"inputs": "(sr: float, n_obs: int, n_trials: int, skew: float=0.0, kurt: float=3.0, sr_variance: float | None=None)",
"line": 117,
"module": "engine",
"on_error": "无显式 raise：入参不合法时可能返回空结果而不是抛错，调用前必须自己校验参数（这是已知缺口，不是承诺）",
"output": "float",
"purpose": "Bailey & López de Prado 的 Deflated Sharpe Ratio。",
"raises": [],
"usage": "from engine.gates import deflated_sharpe_ratio\ndeflated_sharpe_ratio(sr, n_obs, n_trials, skew, kurt, sr_variance)"
},
{
"doc_missing": false,
"failure": "未标注（无显式 raise）",
"file": "engine/gates.py",
"id": "gates::pbo_cscv",
"inputs": "(returns_matrix: np.ndarray, n_blocks: int=16, max_combos: int=4000, seed: int=7)",
"line": 146,
"module": "engine",
"on_error": "无显式 raise：入参不合法时可能返回空结果而不是抛错，调用前必须自己校验参数（这是已知缺口，不是承诺）",
"output": "float",
"purpose": "Combinatorially Symmetric Cross Validation 估计 PBO。",
"raises": [],
"usage": "from engine.gates import pbo_cscv\npbo_cscv(returns_matrix, n_blocks, max_combos, seed)"
},
{
"doc_missing": false,
"failure": "未标注（无显式 raise）",
"file": "engine/gates.py",
"id": "gates::g5_recompute",
"inputs": "(daily_returns: pd.Series, trial_sharpes: np.ndarray, n_trials: int)",
"line": 250,
"module": "engine",
"on_error": "无显式 raise：入参不合法时可能返回空结果而不是抛错，调用前必须自己校验参数（这是已知缺口，不是承诺）",
"output": "GateResult",
"purpose": "批次收尾用「本轮全部 trial 的 Sharpe 分布」重算 G5（R1-04）。",
"raises": [],
"usage": "from engine.gates import g5_recompute\ng5_recompute(daily_returns, trial_sharpes, n_trials)"
},
{
"doc_missing": false,
"failure": "未标注（无显式 raise）",
"file": "engine/gates.py",
"id": "gates::g8_recompute",
"inputs": "(factor_values: pd.DataFrame, others: dict[str, pd.DataFrame])",
"line": 351,
"module": "engine",
"on_error": "无显式 raise：入参不合法时可能返回空结果而不是抛错，调用前必须自己校验参数（这是已知缺口，不是承诺）",
"output": "GateResult",
"purpose": "批次收尾补算 G8（ruling_8 DR8-01=C）。",
"raises": [],
"usage": "from engine.gates import g8_recompute\ng8_recompute(factor_values, others)"
},
{
"doc_missing": true,
"failure": "未标注（无显式 raise）",
"file": "engine/gates.py",
"id": "gates::run_gates",
"inputs": "(ctx: GateContext)",
"line": 363,
"module": "engine",
"on_error": "无显式 raise：入参不合法时可能返回空结果而不是抛错，调用前必须自己校验参数（这是已知缺口，不是承诺）",
"output": "list[GateResult]",
"purpose": "未标注（函数无 docstring）",
"raises": [],
"usage": "from engine.gates import run_gates\nrun_gates(ctx)"
},
{
"doc_missing": false,
"failure": "未标注（无显式 raise）",
"file": "engine/gates.py",
"id": "gates::all_passed",
"inputs": "(results: list[GateResult])",
"line": 367,
"module": "engine",
"on_error": "无显式 raise：入参不合法时可能返回空结果而不是抛错，调用前必须自己校验参数（这是已知缺口，不是承诺）",
"output": "bool",
"purpose": "全 ACTIVE 门都过才算过。",
"raises": [],
"usage": "from engine.gates import all_passed\nall_passed(results)"
},
{
"doc_missing": true,
"failure": "未标注（无显式 raise）",
"file": "engine/hypotheses.py",
"id": "hypotheses::round_01",
"inputs": "()",
"line": 84,
"module": "engine",
"on_error": "无显式 raise：入参不合法时可能返回空结果而不是抛错，调用前必须自己校验参数（这是已知缺口，不是承诺）",
"output": "list[dict]",
"purpose": "未标注（函数无 docstring）",
"raises": [],
"usage": "from engine.hypotheses import round_01\nround_01()"
},
{
"doc_missing": true,
"failure": "未标注（无显式 raise）",
"file": "engine/hypotheses_r6.py",
"id": "hypotheses_r6::round_06",
"inputs": "()",
"line": 128,
"module": "engine",
"on_error": "无显式 raise：入参不合法时可能返回空结果而不是抛错，调用前必须自己校验参数（这是已知缺口，不是承诺）",
"output": "list[dict]",
"purpose": "未标注（函数无 docstring）",
"raises": [],
"usage": "from engine.hypotheses_r6 import round_06\nround_06()"
},
{
"doc_missing": true,
"failure": "未标注（无显式 raise）",
"file": "engine/ledger.py",
"id": "ledger::utcnow",
"inputs": "()",
"line": 38,
"module": "engine",
"on_error": "无显式 raise：入参不合法时可能返回空结果而不是抛错，调用前必须自己校验参数（这是已知缺口，不是承诺）",
"output": "str",
"purpose": "未标注（函数无 docstring）",
"raises": [],
"usage": "from engine.ledger import utcnow\nutcnow()"
},
{
"doc_missing": false,
"failure": "未标注（无显式 raise）",
"file": "engine/mutate.py",
"id": "mutate::mutate",
"inputs": "(expr: str, rng: random.Random | None=None)",
"line": 89,
"module": "engine",
"on_error": "无显式 raise：入参不合法时可能返回空结果而不是抛错，调用前必须自己校验参数（这是已知缺口，不是承诺）",
"output": "str | None",
"purpose": "对一条表达式做一次变异，返回新表达式（可能 None = 无合法变异）。",
"raises": [],
"usage": "from engine.mutate import mutate\nmutate(expr, rng)"
},
{
"doc_missing": false,
"failure": "未标注（无显式 raise）",
"file": "engine/mutate.py",
"id": "mutate::breed",
"inputs": "(parents: list[str], n_target: int=20, seed: int=0, max_attempts: int=600)",
"line": 136,
"module": "engine",
"on_error": "无显式 raise：入参不合法时可能返回空结果而不是抛错，调用前必须自己校验参数（这是已知缺口，不是承诺）",
"output": "list[str]",
"purpose": "精英 top-5 各变异出子代，补齐到 n_target 条（按 expr_hash 去重）。",
"raises": [],
"usage": "from engine.mutate import breed\nbreed(parents, n_target, seed, max_attempts)"
},
{
"doc_missing": true,
"failure": "未标注（无显式 raise）",
"file": "engine/ops.py",
"id": "ops::ts_mean",
"inputs": "(x: pd.DataFrame, n: int)",
"line": 21,
"module": "engine",
"on_error": "无显式 raise：入参不合法时可能返回空结果而不是抛错，调用前必须自己校验参数（这是已知缺口，不是承诺）",
"output": "pd.DataFrame",
"purpose": "未标注（函数无 docstring）",
"raises": [],
"usage": "from engine.ops import ts_mean\nts_mean(x, n)"
},
{
"doc_missing": true,
"failure": "未标注（无显式 raise）",
"file": "engine/ops.py",
"id": "ops::ts_std",
"inputs": "(x: pd.DataFrame, n: int)",
"line": 25,
"module": "engine",
"on_error": "无显式 raise：入参不合法时可能返回空结果而不是抛错，调用前必须自己校验参数（这是已知缺口，不是承诺）",
"output": "pd.DataFrame",
"purpose": "未标注（函数无 docstring）",
"raises": [],
"usage": "from engine.ops import ts_std\nts_std(x, n)"
},
{
"doc_missing": true,
"failure": "未标注（无显式 raise）",
"file": "engine/ops.py",
"id": "ops::ts_sum",
"inputs": "(x: pd.DataFrame, n: int)",
"line": 29,
"module": "engine",
"on_error": "无显式 raise：入参不合法时可能返回空结果而不是抛错，调用前必须自己校验参数（这是已知缺口，不是承诺）",
"output": "pd.DataFrame",
"purpose": "未标注（函数无 docstring）",
"raises": [],
"usage": "from engine.ops import ts_sum\nts_sum(x, n)"
},
{
"doc_missing": true,
"failure": "未标注（无显式 raise）",
"file": "engine/ops.py",
"id": "ops::ts_min",
"inputs": "(x: pd.DataFrame, n: int)",
"line": 33,
"module": "engine",
"on_error": "无显式 raise：入参不合法时可能返回空结果而不是抛错，调用前必须自己校验参数（这是已知缺口，不是承诺）",
"output": "pd.DataFrame",
"purpose": "未标注（函数无 docstring）",
"raises": [],
"usage": "from engine.ops import ts_min\nts_min(x, n)"
},
{
"doc_missing": true,
"failure": "未标注（无显式 raise）",
"file": "engine/ops.py",
"id": "ops::ts_max",
"inputs": "(x: pd.DataFrame, n: int)",
"line": 37,
"module": "engine",
"on_error": "无显式 raise：入参不合法时可能返回空结果而不是抛错，调用前必须自己校验参数（这是已知缺口，不是承诺）",
"output": "pd.DataFrame",
"purpose": "未标注（函数无 docstring）",
"raises": [],
"usage": "from engine.ops import ts_max\nts_max(x, n)"
},
{
"doc_missing": false,
"failure": "未标注（无显式 raise）",
"file": "engine/ops.py",
"id": "ops::ts_delta",
"inputs": "(x: pd.DataFrame, n: int)",
"line": 41,
"module": "engine",
"on_error": "无显式 raise：入参不合法时可能返回空结果而不是抛错，调用前必须自己校验参数（这是已知缺口，不是承诺）",
"output": "pd.DataFrame",
"purpose": "x - x.shift(n)，绝对差。不是收益率 —— 收益率用 ts_pctchange。",
"raises": [],
"usage": "from engine.ops import ts_delta\nts_delta(x, n)"
},
{
"doc_missing": true,
"failure": "未标注（无显式 raise）",
"file": "engine/ops.py",
"id": "ops::ts_pctchange",
"inputs": "(x: pd.DataFrame, n: int)",
"line": 46,
"module": "engine",
"on_error": "无显式 raise：入参不合法时可能返回空结果而不是抛错，调用前必须自己校验参数（这是已知缺口，不是承诺）",
"output": "pd.DataFrame",
"purpose": "未标注（函数无 docstring）",
"raises": [],
"usage": "from engine.ops import ts_pctchange\nts_pctchange(x, n)"
},
{
"doc_missing": true,
"failure": "未标注（无显式 raise）",
"file": "engine/ops.py",
"id": "ops::ts_corr",
"inputs": "(x: pd.DataFrame, y: pd.DataFrame, n: int)",
"line": 50,
"module": "engine",
"on_error": "无显式 raise：入参不合法时可能返回空结果而不是抛错，调用前必须自己校验参数（这是已知缺口，不是承诺）",
"output": "pd.DataFrame",
"purpose": "未标注（函数无 docstring）",
"raises": [],
"usage": "from engine.ops import ts_corr\nts_corr(x, y, n)"
},
{
"doc_missing": true,
"failure": "未标注（无显式 raise）",
"file": "engine/ops.py",
"id": "ops::ts_cov",
"inputs": "(x: pd.DataFrame, y: pd.DataFrame, n: int)",
"line": 54,
"module": "engine",
"on_error": "无显式 raise：入参不合法时可能返回空结果而不是抛错，调用前必须自己校验参数（这是已知缺口，不是承诺）",
"output": "pd.DataFrame",
"purpose": "未标注（函数无 docstring）",
"raises": [],
"usage": "from engine.ops import ts_cov\nts_cov(x, y, n)"
},
{
"doc_missing": true,
"failure": "未标注（无显式 raise）",
"file": "engine/ops.py",
"id": "ops::ts_rank",
"inputs": "(x: pd.DataFrame, n: int)",
"line": 67,
"module": "engine",
"on_error": "无显式 raise：入参不合法时可能返回空结果而不是抛错，调用前必须自己校验参数（这是已知缺口，不是承诺）",
"output": "pd.DataFrame",
"purpose": "未标注（函数无 docstring）",
"raises": [],
"usage": "from engine.ops import ts_rank\nts_rank(x, n)"
},
{
"doc_missing": true,
"failure": "未标注（无显式 raise）",
"file": "engine/ops.py",
"id": "ops::ts_skew",
"inputs": "(x: pd.DataFrame, n: int)",
"line": 71,
"module": "engine",
"on_error": "无显式 raise：入参不合法时可能返回空结果而不是抛错，调用前必须自己校验参数（这是已知缺口，不是承诺）",
"output": "pd.DataFrame",
"purpose": "未标注（函数无 docstring）",
"raises": [],
"usage": "from engine.ops import ts_skew\nts_skew(x, n)"
},
{
"doc_missing": true,
"failure": "未标注（无显式 raise）",
"file": "engine/ops.py",
"id": "ops::ts_kurt",
"inputs": "(x: pd.DataFrame, n: int)",
"line": 75,
"module": "engine",
"on_error": "无显式 raise：入参不合法时可能返回空结果而不是抛错，调用前必须自己校验参数（这是已知缺口，不是承诺）",
"output": "pd.DataFrame",
"purpose": "未标注（函数无 docstring）",
"raises": [],
"usage": "from engine.ops import ts_kurt\nts_kurt(x, n)"
},
{
"doc_missing": false,
"failure": "未标注（无显式 raise）",
"file": "engine/ops.py",
"id": "ops::ts_argmax",
"inputs": "(x: pd.DataFrame, n: int)",
"line": 79,
"module": "engine",
"on_error": "无显式 raise：入参不合法时可能返回空结果而不是抛错，调用前必须自己校验参数（这是已知缺口，不是承诺）",
"output": "pd.DataFrame",
"purpose": "窗口内最大值的位置，0 = 窗口最早，n-1 = 当日。",
"raises": [],
"usage": "from engine.ops import ts_argmax\nts_argmax(x, n)"
},
{
"doc_missing": true,
"failure": "未标注（无显式 raise）",
"file": "engine/ops.py",
"id": "ops::ts_argmin",
"inputs": "(x: pd.DataFrame, n: int)",
"line": 84,
"module": "engine",
"on_error": "无显式 raise：入参不合法时可能返回空结果而不是抛错，调用前必须自己校验参数（这是已知缺口，不是承诺）",
"output": "pd.DataFrame",
"purpose": "未标注（函数无 docstring）",
"raises": [],
"usage": "from engine.ops import ts_argmin\nts_argmin(x, n)"
},
{
"doc_missing": false,
"failure": "未标注（无显式 raise）",
"file": "engine/ops.py",
"id": "ops::decay_linear",
"inputs": "(x: pd.DataFrame, n: int)",
"line": 88,
"module": "engine",
"on_error": "无显式 raise：入参不合法时可能返回空结果而不是抛错，调用前必须自己校验参数（这是已知缺口，不是承诺）",
"output": "pd.DataFrame",
"purpose": "线性衰减加权平均：越新权重越大，权重 1..n 归一化。",
"raises": [],
"usage": "from engine.ops import decay_linear\ndecay_linear(x, n)"
},
{
"doc_missing": false,
"failure": "未标注（无显式 raise）",
"file": "engine/ops.py",
"id": "ops::rank",
"inputs": "(x: pd.DataFrame)",
"line": 97,
"module": "engine",
"on_error": "无显式 raise：入参不合法时可能返回空结果而不是抛错，调用前必须自己校验参数（这是已知缺口，不是承诺）",
"output": "pd.DataFrame",
"purpose": "横截面升序百分位 (order-1)/(N-1)，并列取平均序，N=1 → 0.5。",
"raises": [],
"usage": "from engine.ops import rank\nrank(x)"
},
{
"doc_missing": true,
"failure": "未标注（无显式 raise）",
"file": "engine/ops.py",
"id": "ops::zscore",
"inputs": "(x: pd.DataFrame)",
"line": 112,
"module": "engine",
"on_error": "无显式 raise：入参不合法时可能返回空结果而不是抛错，调用前必须自己校验参数（这是已知缺口，不是承诺）",
"output": "pd.DataFrame",
"purpose": "未标注（函数无 docstring）",
"raises": [],
"usage": "from engine.ops import zscore\nzscore(x)"
},
{
"doc_missing": true,
"failure": "未标注（无显式 raise）",
"file": "engine/ops.py",
"id": "ops::min_max",
"inputs": "(x: pd.DataFrame)",
"line": 118,
"module": "engine",
"on_error": "无显式 raise：入参不合法时可能返回空结果而不是抛错，调用前必须自己校验参数（这是已知缺口，不是承诺）",
"output": "pd.DataFrame",
"purpose": "未标注（函数无 docstring）",
"raises": [],
"usage": "from engine.ops import min_max\nmin_max(x)"
},
{
"doc_missing": true,
"failure": "未标注（无显式 raise）",
"file": "engine/ops.py",
"id": "ops::log",
"inputs": "(x: pd.DataFrame)",
"line": 127,
"module": "engine",
"on_error": "无显式 raise：入参不合法时可能返回空结果而不是抛错，调用前必须自己校验参数（这是已知缺口，不是承诺）",
"output": "pd.DataFrame",
"purpose": "未标注（函数无 docstring）",
"raises": [],
"usage": "from engine.ops import log\nlog(x)"
},
{
"doc_missing": true,
"failure": "未标注（无显式 raise）",
"file": "engine/ops.py",
"id": "ops::abs_",
"inputs": "(x: pd.DataFrame)",
"line": 131,
"module": "engine",
"on_error": "无显式 raise：入参不合法时可能返回空结果而不是抛错，调用前必须自己校验参数（这是已知缺口，不是承诺）",
"output": "pd.DataFrame",
"purpose": "未标注（函数无 docstring）",
"raises": [],
"usage": "from engine.ops import abs_\nabs_(x)"
},
{
"doc_missing": true,
"failure": "未标注（无显式 raise）",
"file": "engine/ops.py",
"id": "ops::sign",
"inputs": "(x: pd.DataFrame)",
"line": 135,
"module": "engine",
"on_error": "无显式 raise：入参不合法时可能返回空结果而不是抛错，调用前必须自己校验参数（这是已知缺口，不是承诺）",
"output": "pd.DataFrame",
"purpose": "未标注（函数无 docstring）",
"raises": [],
"usage": "from engine.ops import sign\nsign(x)"
},
{
"doc_missing": false,
"failure": "未标注（无显式 raise）",
"file": "engine/ops.py",
"id": "ops::if_else",
"inputs": "(cond: pd.DataFrame, a: pd.DataFrame, b: pd.DataFrame)",
"line": 141,
"module": "engine",
"on_error": "无显式 raise：入参不合法时可能返回空结果而不是抛错，调用前必须自己校验参数（这是已知缺口，不是承诺）",
"output": "pd.DataFrame",
"purpose": "cond 非 0 且非 NaN 取 a，否则取 b。",
"raises": [],
"usage": "from engine.ops import if_else\nif_else(cond, a, b)"
},
{
"doc_missing": false,
"failure": "抛 ValueError / TypeError / KeyError",
"file": "engine/ops.py",
"id": "ops::evaluate",
"inputs": "(node: Node, data: dict[str, pd.DataFrame])",
"line": 160,
"module": "engine",
"on_error": "捕获 ValueError / TypeError / KeyError；按 docstring 的 Raises 段处理",
"output": "pd.DataFrame",
"purpose": "递归求值，返回宽表。data 的列必须已复权。",
"raises": [
"ValueError",
"TypeError",
"KeyError"
],
"usage": "from engine.ops import evaluate\nevaluate(node, data)"
},
{
"doc_missing": false,
"failure": "未标注（无显式 raise）",
"file": "engine/panel.py",
"id": "panel::adjust_factor",
"inputs": "(adj: pd.DataFrame)",
"line": 139,
"module": "engine",
"on_error": "无显式 raise：入参不合法时可能返回空结果而不是抛错，调用前必须自己校验参数（这是已知缺口，不是承诺）",
"output": "pd.DataFrame",
"purpose": "乘法复权因子（后复权）：ffill 补中间断档 → fillna(1.0) 补整列 null。",
"raises": [],
"usage": "from engine.panel import adjust_factor\nadjust_factor(adj)"
},
{
"doc_missing": false,
"failure": "未标注（无显式 raise）",
"file": "engine/panel.py",
"id": "panel::apply_adjust",
"inputs": "(data: dict[str, pd.DataFrame])",
"line": 150,
"module": "engine",
"on_error": "无显式 raise：入参不合法时可能返回空结果而不是抛错，调用前必须自己校验参数（这是已知缺口，不是承诺）",
"output": "dict[str, pd.DataFrame]",
"purpose": "对价格类列做强制的乘法复权，原地返回新 dict。",
"raises": [],
"usage": "from engine.panel import apply_adjust\napply_adjust(data)"
},
{
"doc_missing": false,
"failure": "未标注（无显式 raise）",
"file": "engine/panel.py",
"id": "panel::load_panel",
"inputs": "(codes: list[str] | None=None, start: pd.Timestamp | str | None=None, end: pd.Timestamp | str=TRAIN_END, apply_adj: bool=True, data_dir: Path=DATA)",
"line": 163,
"module": "engine",
"on_error": "无显式 raise：入参不合法时可能返回空结果而不是抛错，调用前必须自己校验参数（这是已知缺口，不是承诺）",
"output": "Panel",
"purpose": "从磁盘加载面板。",
"raises": [],
"usage": "from engine.panel import load_panel\nload_panel(codes, start, end, apply_adj, data_dir)"
},
{
"doc_missing": false,
"failure": "未标注（无显式 raise）",
"file": "engine/pool.py",
"id": "pool::load_inputs",
"inputs": "(end: pd.Timestamp=OUT_END)",
"line": 53,
"module": "engine",
"on_error": "无显式 raise：入参不合法时可能返回空结果而不是抛错，调用前必须自己校验参数（这是已知缺口，不是承诺）",
"output": "tuple[pd.DataFrame, pd.DataFrame]",
"purpose": "读元数据与日线（只读 <= end 的行，2024+ 物理上不进内存）。",
"raises": [],
"usage": "from engine.pool import load_inputs\nload_inputs(end)"
},
{
"doc_missing": false,
"failure": "未标注（无显式 raise）",
"file": "engine/pool.py",
"id": "pool::eligible_date_map",
"inputs": "(list_dates: pd.Series, calendar: pd.DatetimeIndex)",
"line": 65,
"module": "engine",
"on_error": "无显式 raise：入参不合法时可能返回空结果而不是抛错，调用前必须自己校验参数（这是已知缺口，不是承诺）",
"output": "pd.Series",
"purpose": "每只票「上市满 250 个交易日」后第一个可入池的交易日。",
"raises": [],
"usage": "from engine.pool import eligible_date_map\neligible_date_map(list_dates, calendar)"
},
{
"doc_missing": true,
"failure": "未标注（无显式 raise）",
"file": "engine/pool.py",
"id": "pool::build_pool_snapshot",
"inputs": "(out_start: pd.Timestamp=OUT_START, out_end: pd.Timestamp=OUT_END, out_path: Path | None=None, verbose: bool=True)",
"line": 81,
"module": "engine",
"on_error": "无显式 raise：入参不合法时可能返回空结果而不是抛错，调用前必须自己校验参数（这是已知缺口，不是承诺）",
"output": "tuple[pd.DataFrame, dict]",
"purpose": "未标注（函数无 docstring）",
"raises": [],
"usage": "from engine.pool import build_pool_snapshot\nbuild_pool_snapshot(out_start, out_end, out_path, verbose)"
},
{
"doc_missing": false,
"failure": "未标注（无显式 raise）",
"file": "engine/runner.py",
"id": "runner::load_pool_mask",
"inputs": "(pool_path: Path, panel)",
"line": 42,
"module": "engine",
"on_error": "无显式 raise：入参不合法时可能返回空结果而不是抛错，调用前必须自己校验参数（这是已知缺口，不是承诺）",
"output": "pd.DataFrame",
"purpose": "把 pool_snapshot 的 in_pool 转成 date × code 的布尔宽表。",
"raises": [],
"usage": "from engine.runner import load_pool_mask\nload_pool_mask(pool_path, panel)"
},
{
"doc_missing": false,
"failure": "未标注（无显式 raise）",
"file": "engine/runner.py",
"id": "runner::write_round_file",
"inputs": "(out_dir: Path, result: dict)",
"line": 268,
"module": "engine",
"on_error": "无显式 raise：入参不合法时可能返回空结果而不是抛错，调用前必须自己校验参数（这是已知缺口，不是承诺）",
"output": "Path",
"purpose": "把本轮结果落 round_NN.json（不含收益装饰，只记事实）。",
"raises": [],
"usage": "from engine.runner import write_round_file\nwrite_round_file(out_dir, result)"
},
{
"doc_missing": true,
"failure": "未标注（无显式 raise）",
"file": "d/f/_bak_compute_090526.py",
"id": "_bak_compute_090526::load_cfg",
"inputs": "()",
"line": 47,
"module": "d/f",
"on_error": "无显式 raise：入参不合法时可能返回空结果而不是抛错，调用前必须自己校验参数（这是已知缺口，不是承诺）",
"output": "dict",
"purpose": "未标注（函数无 docstring）",
"raises": [],
"usage": "from d.f._bak_compute_090526 import load_cfg\nload_cfg()"
},
{
"doc_missing": true,
"failure": "未标注（无显式 raise）",
"file": "d/f/_bak_compute_090526.py",
"id": "_bak_compute_090526::factors",
"inputs": "(cfg: dict)",
"line": 52,
"module": "d/f",
"on_error": "无显式 raise：入参不合法时可能返回空结果而不是抛错，调用前必须自己校验参数（这是已知缺口，不是承诺）",
"output": "list[dict]",
"purpose": "未标注（函数无 docstring）",
"raises": [],
"usage": "from d.f._bak_compute_090526 import factors\nfactors(cfg)"
},
{
"doc_missing": true,
"failure": "未标注（无显式 raise）",
"file": "d/f/_bak_compute_090526.py",
"id": "_bak_compute_090526::enabled_ids",
"inputs": "(cfg: dict)",
"line": 56,
"module": "d/f",
"on_error": "无显式 raise：入参不合法时可能返回空结果而不是抛错，调用前必须自己校验参数（这是已知缺口，不是承诺）",
"output": "list[str]",
"purpose": "未标注（函数无 docstring）",
"raises": [],
"usage": "from d.f._bak_compute_090526 import enabled_ids\nenabled_ids(cfg)"
},
{
"doc_missing": true,
"failure": "抛 KeyError",
"file": "d/f/_bak_compute_090526.py",
"id": "_bak_compute_090526::params",
"inputs": "(cfg: dict, fid: str)",
"line": 60,
"module": "d/f",
"on_error": "捕获 KeyError；按 docstring 的 Raises 段处理",
"output": "dict",
"purpose": "未标注（函数无 docstring）",
"raises": [
"KeyError"
],
"usage": "from d.f._bak_compute_090526 import params\nparams(cfg, fid)"
},
{
"doc_missing": false,
"failure": "抛 RuntimeError",
"file": "d/f/_bak_compute_090526.py",
"id": "_bak_compute_090526::build_market_frame",
"inputs": "(start: str, end: str)",
"line": 136,
"module": "d/f",
"on_error": "捕获 RuntimeError；按 docstring 的 Raises 段处理",
"output": "pd.DataFrame",
"purpose": "两市成交额 + 择时指数收盘。锚点来自 registry.anchors。",
"raises": [
"RuntimeError"
],
"usage": "from d.f._bak_compute_090526 import build_market_frame\nbuild_market_frame(start, end)"
},
{
"doc_missing": true,
"failure": "未标注（无显式 raise）",
"file": "d/f/_bak_compute_090526.py",
"id": "_bak_compute_090526::load_breadth",
"inputs": "()",
"line": 225,
"module": "d/f",
"on_error": "无显式 raise：入参不合法时可能返回空结果而不是抛错，调用前必须自己校验参数（这是已知缺口，不是承诺）",
"output": "pd.DataFrame",
"purpose": "未标注（函数无 docstring）",
"raises": [],
"usage": "from d.f._bak_compute_090526 import load_breadth\nload_breadth()"
},
{
"doc_missing": false,
"failure": "未标注（无显式 raise）",
"file": "d/f/_bak_compute_090526.py",
"id": "_bak_compute_090526::compute_volume",
"inputs": "(df: pd.DataFrame, p: dict)",
"line": 233,
"module": "d/f",
"on_error": "无显式 raise：入参不合法时可能返回空结果而不是抛错，调用前必须自己校验参数（这是已知缺口，不是承诺）",
"output": "tuple[pd.Series, pd.Series]",
"purpose": "F_volume：M1 地量 / M2 缩量 / M3 背离 / M4 极端，取 min。",
"raises": [],
"usage": "from d.f._bak_compute_090526 import compute_volume\ncompute_volume(df, p)"
},
{
"doc_missing": false,
"failure": "未标注（无显式 raise）",
"file": "d/f/_bak_compute_090526.py",
"id": "_bak_compute_090526::compute_breadth",
"inputs": "(df: pd.DataFrame, p: dict)",
"line": 266,
"module": "d/f",
"on_error": "无显式 raise：入参不合法时可能返回空结果而不是抛错，调用前必须自己校验参数（这是已知缺口，不是承诺）",
"output": "tuple[pd.Series, pd.Series]",
"purpose": "F_breadth：5 日「涨跌家数比」均值 < breadth_ratio → 0.85。",
"raises": [],
"usage": "from d.f._bak_compute_090526 import compute_breadth\ncompute_breadth(df, p)"
},
{
"doc_missing": false,
"failure": "未标注（无显式 raise）",
"file": "d/f/_bak_compute_090526.py",
"id": "_bak_compute_090526::compute_limit",
"inputs": "(df: pd.DataFrame, p: dict)",
"line": 284,
"module": "d/f",
"on_error": "无显式 raise：入参不合法时可能返回空结果而不是抛错，调用前必须自己校验参数（这是已知缺口，不是承诺）",
"output": "tuple[pd.Series, pd.Series]",
"purpose": "F_limit：涨停家数 < N → 0.90；炸板率 > R → 0.90；取 min。",
"raises": [],
"usage": "from d.f._bak_compute_090526 import compute_limit\ncompute_limit(df, p)"
},
{
"doc_missing": true,
"failure": "抛 RuntimeError",
"file": "d/f/_bak_compute_090526.py",
"id": "_bak_compute_090526::run",
"inputs": "(days: int=300, dry: bool | None=None, end: str | None=None)",
"line": 300,
"module": "d/f",
"on_error": "捕获 RuntimeError；按 docstring 的 Raises 段处理",
"output": "pd.DataFrame",
"purpose": "未标注（函数无 docstring）",
"raises": [
"RuntimeError"
],
"usage": "from d.f._bak_compute_090526 import run\nrun(days, dry, end)"
},
{
"doc_missing": true,
"failure": "未标注（无显式 raise）",
"file": "d/f/_bak_compute_090526.py",
"id": "_bak_compute_090526::main",
"inputs": "(argv: list[str] | None=None)",
"line": 391,
"module": "d/f",
"on_error": "无显式 raise：入参不合法时可能返回空结果而不是抛错，调用前必须自己校验参数（这是已知缺口，不是承诺）",
"output": "int",
"purpose": "未标注（函数无 docstring）",
"raises": [],
"usage": "from d.f._bak_compute_090526 import main\nmain(argv)"
},
{
"doc_missing": false,
"failure": "未标注（无显式 raise）",
"file": "d/f/anomaly.py",
"id": "anomaly::load_source_tiers",
"inputs": "(path: Path | str | None=None, cfg: dict | None=None)",
"line": 59,
"module": "d/f",
"on_error": "无显式 raise：入参不合法时可能返回空结果而不是抛错，调用前必须自己校验参数（这是已知缺口，不是承诺）",
"output": "dict[str, int]",
"purpose": "34 源 → tracking_days（只读 registry.yaml，不改它）。",
"raises": [],
"usage": "from d.f.anomaly import load_source_tiers\nload_source_tiers(path, cfg)"
},
{
"doc_missing": false,
"failure": "未标注（无显式 raise）",
"file": "d/f/anomaly.py",
"id": "anomaly::three_layer",
"inputs": "(s: pd.Series, cfg: dict | None=None, n_window: int | None=None, z_threshold: float | None=None, cusum_k: float | None=None, cusum_h: float | None=None, drift_n: int | None=None, drift_threshold: float | None=None)",
"line": 92,
"module": "d/f",
"on_error": "无显式 raise：入参不合法时可能返回空结果而不是抛错，调用前必须自己校验参数（这是已知缺口，不是承诺）",
"output": "pd.DataFrame",
"purpose": "逐日算三层指标与触发标记。输入 index 必须是按时间升序的日期。",
"raises": [],
"usage": "from d.f.anomaly import three_layer\nthree_layer(s, cfg, n_window, z_threshold, cusum_k, cusum_h, drift_n, drift_threshold)"
},
{
"doc_missing": false,
"failure": "未标注（无显式 raise）",
"file": "d/f/anomaly.py",
"id": "anomaly::tracking_state",
"inputs": "(dates: pd.Index, hit: pd.Series, tier_days: int)",
"line": 154,
"module": "d/f",
"on_error": "无显式 raise：入参不合法时可能返回空结果而不是抛错，调用前必须自己校验参数（这是已知缺口，不是承诺）",
"output": "dict",
"purpose": "触发日起 tier_days 个交易日为该源的 tracking 期（含触发日）。",
"raises": [],
"usage": "from d.f.anomaly import tracking_state\ntracking_state(dates, hit, tier_days)"
},
{
"doc_missing": false,
"failure": "未标注（无显式 raise）",
"file": "d/f/anomaly.py",
"id": "anomaly::tracking_span",
"inputs": "(theme_tiers: dict[str, int])",
"line": 181,
"module": "d/f",
"on_error": "无显式 raise：入参不合法时可能返回空结果而不是抛错，调用前必须自己校验参数（这是已知缺口，不是承诺）",
"output": "int",
"purpose": "同一 theme 快慢共存 → 取最长（P-D §5.2）。",
"raises": [],
"usage": "from d.f.anomaly import tracking_span\ntracking_span(theme_tiers)"
},
{
"doc_missing": false,
"failure": "未标注（无显式 raise）",
"file": "d/f/anomaly.py",
"id": "anomaly::detect_series",
"inputs": "(name: str, s: pd.Series, cfg: dict | None=None, tier_days: int | None=None, desc: str='', recent_days: int=90, max_hits: int=200)",
"line": 187,
"module": "d/f",
"on_error": "无显式 raise：入参不合法时可能返回空结果而不是抛错，调用前必须自己校验参数（这是已知缺口，不是承诺）",
"output": "dict",
"purpose": "一条序列的三层检测 + tracking 状态，输出可直接写 alerts_*.json。",
"raises": [],
"usage": "from d.f.anomaly import detect_series\ndetect_series(name, s, cfg, tier_days, desc, recent_days, max_hits)"
},
{
"doc_missing": false,
"failure": "未标注（无显式 raise）",
"file": "d/f/anomaly.py",
"id": "anomaly::synthetic_spike",
"inputs": "(n: int=200, base: float=100.0, amp: float=0.5, jump: float=0.1, daily: float=0.03, jump_at: int=180)",
"line": 239,
"module": "d/f",
"on_error": "无显式 raise：入参不合法时可能返回空结果而不是抛错，调用前必须自己校验参数（这是已知缺口，不是承诺）",
"output": "pd.Series",
"purpose": "§5.2 指定假数据：前段平稳（正弦微幅波动，保证 σ>0），",
"raises": [],
"usage": "from d.f.anomaly import synthetic_spike\nsynthetic_spike(n, base, amp, jump, daily, jump_at)"
},
{
"doc_missing": true,
"failure": "未标注（无显式 raise）",
"file": "d/f/anomaly.py",
"id": "anomaly::main",
"inputs": "(argv: list[str] | None=None)",
"line": 256,
"module": "d/f",
"on_error": "无显式 raise：入参不合法时可能返回空结果而不是抛错，调用前必须自己校验参数（这是已知缺口，不是承诺）",
"output": "int",
"purpose": "未标注（函数无 docstring）",
"raises": [],
"usage": "from d.f.anomaly import main\nmain(argv)"
},
{
"doc_missing": false,
"failure": "未标注（无显式 raise）",
"file": "d/f/backfill_tdx.py",
"id": "backfill_tdx::trading_days",
"inputs": "(start: str, end: str)",
"line": 36,
"module": "d/f",
"on_error": "无显式 raise：入参不合法时可能返回空结果而不是抛错，调用前必须自己校验参数（这是已知缺口，不是承诺）",
"output": "list[str]",
"purpose": "从深交所月历取交易日。start/end 形如 'YYYY-MM-DD'。",
"raises": [],
"usage": "from d.f.backfill_tdx import trading_days\ntrading_days(start, end)"
},
{
"doc_missing": false,
"failure": "未标注（无显式 raise）",
"file": "d/f/backfill_tdx.py",
"id": "backfill_tdx::last_n_trading_days",
"inputs": "(n: int, end: str | None=None)",
"line": 56,
"module": "d/f",
"on_error": "无显式 raise：入参不合法时可能返回空结果而不是抛错，调用前必须自己校验参数（这是已知缺口，不是承诺）",
"output": "list[str]",
"purpose": "往前推 n 个交易日（按自然日 1.6 倍窗口取日历再截断，遇长假自动补）。",
"raises": [],
"usage": "from d.f.backfill_tdx import last_n_trading_days\nlast_n_trading_days(n, end)"
},
{
"doc_missing": false,
"failure": "未标注（无显式 raise）",
"file": "d/f/backfill_tdx.py",
"id": "backfill_tdx::aggregate",
"inputs": "(rows: list[dict])",
"line": 94,
"module": "d/f",
"on_error": "无显式 raise：入参不合法时可能返回空结果而不是抛错，调用前必须自己校验参数（这是已知缺口，不是承诺）",
"output": "dict",
"purpose": "把一天的盘后包行聚合成广度指标。",
"raises": [],
"usage": "from d.f.backfill_tdx import aggregate\naggregate(rows)"
},
{
"doc_missing": false,
"failure": "未标注（无显式 raise）",
"file": "d/f/backfill_tdx.py",
"id": "backfill_tdx::backfill",
"inputs": "(days: list[str], force: bool=False, flush_every: int=25, gap: float=0.2)",
"line": 147,
"module": "d/f",
"on_error": "无显式 raise：入参不合法时可能返回空结果而不是抛错，调用前必须自己校验参数（这是已知缺口，不是承诺）",
"output": "dict",
"purpose": "逐日回溯。已落盘的日期默认跳过（断点续跑）。",
"raises": [],
"usage": "from d.f.backfill_tdx import backfill\nbackfill(days, force, flush_every, gap)"
},
{
"doc_missing": true,
"failure": "未标注（无显式 raise）",
"file": "d/f/backfill_tdx.py",
"id": "backfill_tdx::main",
"inputs": "(argv: list[str] | None=None)",
"line": 187,
"module": "d/f",
"on_error": "无显式 raise：入参不合法时可能返回空结果而不是抛错，调用前必须自己校验参数（这是已知缺口，不是承诺）",
"output": "int",
"purpose": "未标注（函数无 docstring）",
"raises": [],
"usage": "from d.f.backfill_tdx import main\nmain(argv)"
},
{
"doc_missing": true,
"failure": "未标注（无显式 raise）",
"file": "d/f/compute.py",
"id": "compute::load_cfg",
"inputs": "()",
"line": 47,
"module": "d/f",
"on_error": "无显式 raise：入参不合法时可能返回空结果而不是抛错，调用前必须自己校验参数（这是已知缺口，不是承诺）",
"output": "dict",
"purpose": "未标注（函数无 docstring）",
"raises": [],
"usage": "from d.f.compute import load_cfg\nload_cfg()"
},
{
"doc_missing": true,
"failure": "未标注（无显式 raise）",
"file": "d/f/compute.py",
"id": "compute::factors",
"inputs": "(cfg: dict)",
"line": 52,
"module": "d/f",
"on_error": "无显式 raise：入参不合法时可能返回空结果而不是抛错，调用前必须自己校验参数（这是已知缺口，不是承诺）",
"output": "list[dict]",
"purpose": "未标注（函数无 docstring）",
"raises": [],
"usage": "from d.f.compute import factors\nfactors(cfg)"
},
{
"doc_missing": true,
"failure": "未标注（无显式 raise）",
"file": "d/f/compute.py",
"id": "compute::enabled_ids",
"inputs": "(cfg: dict)",
"line": 56,
"module": "d/f",
"on_error": "无显式 raise：入参不合法时可能返回空结果而不是抛错，调用前必须自己校验参数（这是已知缺口，不是承诺）",
"output": "list[str]",
"purpose": "未标注（函数无 docstring）",
"raises": [],
"usage": "from d.f.compute import enabled_ids\nenabled_ids(cfg)"
},
{
"doc_missing": true,
"failure": "抛 KeyError",
"file": "d/f/compute.py",
"id": "compute::params",
"inputs": "(cfg: dict, fid: str)",
"line": 60,
"module": "d/f",
"on_error": "捕获 KeyError；按 docstring 的 Raises 段处理",
"output": "dict",
"purpose": "未标注（函数无 docstring）",
"raises": [
"KeyError"
],
"usage": "from d.f.compute import params\nparams(cfg, fid)"
},
{
"doc_missing": false,
"failure": "抛 RuntimeError",
"file": "d/f/compute.py",
"id": "compute::build_market_frame",
"inputs": "(start: str, end: str)",
"line": 136,
"module": "d/f",
"on_error": "捕获 RuntimeError；按 docstring 的 Raises 段处理",
"output": "pd.DataFrame",
"purpose": "两市成交额 + 择时指数收盘。锚点来自 registry.anchors。",
"raises": [
"RuntimeError"
],
"usage": "from d.f.compute import build_market_frame\nbuild_market_frame(start, end)"
},
{
"doc_missing": true,
"failure": "未标注（无显式 raise）",
"file": "d/f/compute.py",
"id": "compute::load_breadth",
"inputs": "()",
"line": 225,
"module": "d/f",
"on_error": "无显式 raise：入参不合法时可能返回空结果而不是抛错，调用前必须自己校验参数（这是已知缺口，不是承诺）",
"output": "pd.DataFrame",
"purpose": "未标注（函数无 docstring）",
"raises": [],
"usage": "from d.f.compute import load_breadth\nload_breadth()"
},
{
"doc_missing": false,
"failure": "未标注（无显式 raise）",
"file": "d/f/compute.py",
"id": "compute::compute_volume",
"inputs": "(df: pd.DataFrame, p: dict)",
"line": 233,
"module": "d/f",
"on_error": "无显式 raise：入参不合法时可能返回空结果而不是抛错，调用前必须自己校验参数（这是已知缺口，不是承诺）",
"output": "tuple[pd.Series, pd.Series]",
"purpose": "F_volume：M1 地量 / M2 缩量 / M3 背离 / M4 极端，取 min。",
"raises": [],
"usage": "from d.f.compute import compute_volume\ncompute_volume(df, p)"
},
{
"doc_missing": false,
"failure": "未标注（无显式 raise）",
"file": "d/f/compute.py",
"id": "compute::compute_breadth",
"inputs": "(df: pd.DataFrame, p: dict)",
"line": 266,
"module": "d/f",
"on_error": "无显式 raise：入参不合法时可能返回空结果而不是抛错，调用前必须自己校验参数（这是已知缺口，不是承诺）",
"output": "tuple[pd.Series, pd.Series]",
"purpose": "F_breadth：5 日「涨跌家数比」均值 < breadth_ratio → 0.85。",
"raises": [],
"usage": "from d.f.compute import compute_breadth\ncompute_breadth(df, p)"
},
{
"doc_missing": false,
"failure": "未标注（无显式 raise）",
"file": "d/f/compute.py",
"id": "compute::compute_limit",
"inputs": "(df: pd.DataFrame, p: dict)",
"line": 284,
"module": "d/f",
"on_error": "无显式 raise：入参不合法时可能返回空结果而不是抛错，调用前必须自己校验参数（这是已知缺口，不是承诺）",
"output": "tuple[pd.Series, pd.Series]",
"purpose": "F_limit：涨停家数 < N → 0.90；炸板率 > R → 0.90；取 min。",
"raises": [],
"usage": "from d.f.compute import compute_limit\ncompute_limit(df, p)"
},
{
"doc_missing": true,
"failure": "抛 RuntimeError",
"file": "d/f/compute.py",
"id": "compute::run",
"inputs": "(days: int=300, dry: bool | None=None, end: str | None=None)",
"line": 300,
"module": "d/f",
"on_error": "捕获 RuntimeError；按 docstring 的 Raises 段处理",
"output": "pd.DataFrame",
"purpose": "未标注（函数无 docstring）",
"raises": [
"RuntimeError"
],
"usage": "from d.f.compute import run\nrun(days, dry, end)"
},
{
"doc_missing": true,
"failure": "未标注（无显式 raise）",
"file": "d/f/compute.py",
"id": "compute::main",
"inputs": "(argv: list[str] | None=None)",
"line": 441,
"module": "d/f",
"on_error": "无显式 raise：入参不合法时可能返回空结果而不是抛错，调用前必须自己校验参数（这是已知缺口，不是承诺）",
"output": "int",
"purpose": "未标注（函数无 docstring）",
"raises": [],
"usage": "from d.f.compute import main\nmain(argv)"
}
],
"tools_n": 115
},
"endpoint": "mining/tools",
"job_id": null,
"job_started_at": null,
"method": "GET",
"ok": true,
"source": "real",
"ts": "2026-12-04 15:47:17"
},
"/api/overview": {
"data": {
"_adapter": "overview_today.build_real + state/pipeline + d.data_root.etf_daily",
"alert_count": 4,
"alert_count_disp": "4",
"alerts": [
{
"at": "2026-11-16",
"href": "/e",
"id": "P20260803-A-0004",
"level": "broken",
"level_label": "broken",
"title": "sim · P20260803-A-0004：已于 2026-12-04T07:41:34+00:00 判 broken，需人工恢复（写 operator 执行 resume）后才回升",
"tone": "bad"
},
{
"at": "2026-11-16",
"href": "/e",
"id": "P20260803-B-0002",
"level": "watch",
"level_label": "watch",
"title": "sim · P20260803-B-0002：连亏2笔",
"tone": "warn"
},
{
"at": "2026-11-16",
"href": "/e",
"id": "P20260803-C-0003",
"level": "degraded",
"level_label": "degraded",
"title": "sim · P20260803-C-0003：连亏4笔",
"tone": "warn"
},
{
"at": "2026-12-01T04:34:20",
"href": "/admin#job-b-package-20261201-043419-0cf3",
"id": "job:b/package",
"level": "broken",
"level_label": "broken",
"title": "动作 b/package 上次作业失败：[job] status=failed exit_code=3 finished_at=2026-12-01T04:34:20",
"tone": "bad"
}
],
"analysis": {
"as_of": "2026-12-03",
"note": "当日尚未生成研判。点「生成研判」会把快照写成工单交给 dsh。",
"status": "absent"
},
"as_of": "2026-12-03",
"as_of_range": "2026-12-03",
"cards": [
{
"disp": "-28.00",
"href": "/e",
"key": "pnl",
"label": "最近交易日盈亏（sim·2026-11-16）",
"sub": "策略日 2026-12-03（落后 1 个交易日，盘中·应收日 2026-12-03·今日数据未到 · 行情块 参考·非策略日（切片 2026-12-03）） · -0.03% · 估值日 2026-11-16（滞后 18 天，mark_to_last）",
"tone": "num-down",
"unit": "元"
},
{
"disp": "3534 / 1868",
"href": "/d",
"key": "breadth",
"label": "涨跌家数",
"sub": "策略日 2026-12-03（落后 1 个交易日，盘中·应收日 2026-12-03·今日数据未到 · 行情块 参考·非策略日（切片 2026-12-03）） · 涨跌比 1.89 · 涨停 105 · 炸板率 +36.0% · as_of 2026-12-03",
"tone": "num-up",
"unit": ""
},
{
"disp": "3 / 16",
"href": "/d",
"key": "factors",
"label": "F 因子覆盖",
"sub": "策略日 2026-12-03（落后 1 个交易日，盘中·应收日 2026-12-03·今日数据未到 · 行情块 参考·非策略日（切片 2026-12-03）） · f_total 0.9 · 13 个源无数据",
"tone": "bad",
"unit": "个"
},
{
"disp": "4",
"href": "/e",
"key": "alerts",
"label": "告警条数",
"sub": "策略日 2026-12-03（落后 1 个交易日，盘中·应收日 2026-12-03·今日数据未到 · 行情块 参考·非策略日（切片 2026-12-03）） · 2 条需人工处理 · 其余为观察/降权",
"tone": "bad",
"unit": "条"
}
],
"data_state": "latest_available",
"headline": "今日 20261204 无产物，以下为策略日 2026-12-03（落后 1 个交易日，盘中·应收日 2026-12-03·今日数据未到 · 行情块 参考·非策略日（切片 2026-12-03））：4 条告警（2 条需人工处理）；sim 盈亏 -28.00 元；涨跌 3534 / 1868",
"latest_artifact_date": "2026-12-03",
"market": [
{
"code": "flow",
"disp_chg": "",
"disp_last": "最新 -9.28（15:00，源未标注）",
"name": "沪股通",
"tone": "num-flat"
},
{
"code": "flow",
"disp_chg": "",
"disp_last": "最新 379.75（09:44，源未标注）",
"name": "深股通",
"tone": "num-flat"
},
{
"code": "flow",
"disp_chg": "",
"disp_last": "启明星辰 2.80亿",
"name": "龙虎榜",
"tone": "num-flat"
},
{
"code": "flow",
"disp_chg": "",
"disp_last": "建设工业 1.44亿",
"name": "龙虎榜",
"tone": "num-flat"
},
{
"code": "flow",
"disp_chg": "",
"disp_last": "多氟多 -2232.90万",
"name": "龙虎榜",
"tone": "num-flat"
},
{
"code": "flow",
"disp_chg": "",
"disp_last": "933.90亿 元",
"name": "上证指数",
"tone": "num-flat"
},
{
"code": "flow",
"disp_chg": "",
"disp_last": "1154.13亿 元",
"name": "深证综指",
"tone": "num-flat"
},
{
"code": "flow",
"disp_chg": "",
"disp_last": "2088.03亿 元",
"name": "两市成交额合计",
"tone": "num-flat"
}
],
"market_reason": null,
"missing_blocks": [],
"mode": "live",
"note": "四指标 / 行情 / 告警 / 流转全部来自真产物（source=real 指来源不是桩，新鲜度看 data_state/staleness）；读不到的块 disp=None 显示「暂无」，绝不填 0。数据来源见 ui/api/adapt_overview.py 头注。",
"pipeline": [
{
"bar": null,
"href": "/params",
"key": "config",
"name": "配置闸门",
"progress_disp": null,
"progress_total_disp": null,
"stage": "S1",
"status": "ok",
"status_badge": "plain",
"status_label": "ok",
"summary": "耗时 0.2s · 产出 57 行"
}
],
"pipeline_reason": null,
"snapshot_id": null,
"snapshot_label": "快照 未记录（无快照登记表）",
"snapshot_state": "not_recorded",
"source": "real",
"sources": {
"as_of": "2026-12-04T15:47:16",
"blocks": {
"ov-advice": {
"behind_days": 6,
"data_date": "2026-11-27",
"date_src": "path",
"fields": [
"strategies",
"account_level",
"freshness.lag_trading_days"
],
"freshness": "lagged",
"label": "今日建议",
"source": "d/out/<date>/health_report.json + /api/meta/health.freshness",
"source_path": "E:\\Deepseek Harness Project\\纳佳量化工作台\\quant\\d\\out\\2026-11-27\\health_report.json",
"status": "ok",
"today_data": false,
"updated_at": "2026-11-28T08:32:42"
},
"ov-event-analysis": {
"behind_days": 8,
"data_date": "2026-11-25",
"date_src": "mtime",
"fields": [
"E_score",
"funnel",
"levels"
],
"freshness": "lagged",
"label": "事件分析",
"source": "d/events/resolve.py → today.events.escore/levels",
"source_path": "E:\\Deepseek Harness Project\\纳佳量化工作台\\quant\\d\\events\\resolve.py",
"status": "ok",
"today_data": false,
"updated_at": "2026-11-25T16:30:30"
},
"ov-events": {
"behind_days": -1,
"data_date": "2026-12-04",
"date_src": "path",
"fields": [
"candidates",
"clustered",
"themes",
"items"
],
"freshness": "today",
"label": "事件",
"source": "d/out/events_<date>.parquet（d/events/resolve.py）",
"source_path": "E:\\Deepseek Harness Project\\纳佳量化工作台\\quant\\d\\out\\events_20261204.parquet",
"status": "ok",
"today_data": true,
"updated_at": "2026-12-04T09:35:44"
},
"ov-market": {
"behind_days": -1,
"data_date": "2026-12-04",
"date_src": "mtime",
"fields": [
"up",
"down",
"limit_up",
"zhaban_ratio"
],
"freshness": "today",
"label": "今日市场数据",
"source": "d/out/breadth_daily.parquet",
"source_path": "E:\\Deepseek Harness Project\\纳佳量化工作台\\quant\\d\\out\\breadth_daily.parquet",
"status": "ok",
"today_data": true,
"updated_at": "2026-12-04T09:06:50"
},
"ov-market-analysis": {
"behind_days": -1,
"data_date": "2026-12-04",
"date_src": "mtime",
"fields": [
"f_total",
"covered",
"universe"
],
"freshness": "today",
"label": "市场数据分析",
"source": "d/out/f_daily.parquet",
"source_path": "E:\\Deepseek Harness Project\\纳佳量化工作台\\quant\\d\\out\\f_daily.parquet",
"status": "ok",
"today_data": true,
"updated_at": "2026-12-04T09:15:35"
},
"ov-strategy-brief": {
"behind_days": 6,
"data_date": "2026-11-27",
"date_src": "path",
"fields": [
"strategies",
"account_level",
"interventions"
],
"freshness": "lagged",
"label": "策略简述",
"source": "d/out/<date>/health_report.json",
"source_path": "E:\\Deepseek Harness Project\\纳佳量化工作台\\quant\\d\\out\\2026-11-27\\health_report.json",
"status": "ok",
"today_data": false,
"updated_at": "2026-11-28T08:32:42"
},
"ov-strategy-run": {
"behind_days": -1,
"data_date": "2026-12-04",
"date_src": "path",
"fields": [
"steps",
"status"
],
"freshness": "today",
"label": "策略运行情况",
"source": "state/pipeline/<date>.json",
"source_path": "E:\\Deepseek Harness Project\\纳佳量化工作台\\quant\\state\\pipeline\\2026-12-04.partial.json",
"status": "ok",
"today_data": true,
"updated_at": "2026-12-04T09:21:27"
}
},
"blocks_without_today": [
"ov-advice",
"ov-event-analysis",
"ov-strategy-brief"
],
"count": 7,
"lagged_blocks": [
"ov-advice",
"ov-event-analysis",
"ov-strategy-brief"
],
"ref_date": "2026-12-03",
"schema": "r53+per-block-staleness",
"status_semantics": "ok = 源声明存在且可读，不代表今天有数据；判断今天请读 today_data",
"today_data_blocks": [
"ov-events",
"ov-market",
"ov-market-analysis",
"ov-strategy-run"
],
"today_data_count": 4,
"today_note": "4/7 块有今日数据；其余按最新可用日显示，不冒充今天",
"worst_behind_days": 8,
"worst_block": "ov-event-analysis"
},
"staleness": {
"behind_days": 1,
"latest_available": "2026-12-03",
"market_date": "2026-12-03",
"reason": "今日无数据：d/out 下没有 scores_20261204.parquet，e/e.db 也没有今天的成交；最新可用数据 2026-12-03，各块按该日显示，不冒充今天",
"render_available": "2026-12-03",
"strategy_date": "2026-12-03",
"today": "20261204"
},
"strategy_verdict": {
"account_level": {
"exposure": 2.9514,
"mdd": -0.004786
},
"as_of": "2026-11-27",
"counts": {
"broken": 1,
"degraded": 1,
"healthy": 2,
"warmup": 2,
"watch": 1
},
"interventions": {
"counts": {
"executed": 2,
"pending": 10,
"proposed": 3,
"suppressed": 7
},
"pending_ids": [
"IV-d48f6a7c4dd2",
"IV-28d89c8d24be",
"IV-84e6da3040cc",
"IV-cbdaf5b49728",
"IV-956b8c0a3dbd",
"IV-65da98a9d94d",
"IV-99a54af3bc67",
"IV-940feb534f96",
"IV-11f10452ee47",
"IV-d52dbb196805"
],
"scan_note": "本次 2026-11-27 扫描：proposals 3 条 / suppressed 7 条"
},
"note": null,
"source": "E:\\Deepseek Harness Project\\纳佳量化工作台\\quant\\d\\out\\2026-11-27\\health_report.json",
"status": "ok",
"strategies": [
{
"consecutive_losses": 7,
"mdd_60d": -0.0028,
"reasons": [
"已于 2026-11-17T06:58:08+00:00 判 broken，需人工恢复（写 operator 执行 resume）后才回升"
],
"rolling_ir_20d": -4.7456,
"rolling_ir_60d": 3.35,
"strategy_id": "P20260803-A-0004",
"verdict": "broken",
"verdict_label": "已失效",
"weight_coeff": 0.0
},
{
"consecutive_losses": 4,
"mdd_60d": -0.0016,
"reasons": [
"连亏4笔"
],
"rolling_ir_20d": 2.1281,
"rolling_ir_60d": 6.8411,
"strategy_id": "P20260803-C-0003",
"verdict": "degraded",
"verdict_label": "降权",
"weight_coeff": 0.4
},
{
"consecutive_losses": 2,
"mdd_60d": -0.0008,
"reasons": [
"连亏2笔"
],
"rolling_ir_20d": 6.5662,
"rolling_ir_60d": 9.5611,
"strategy_id": "P20260803-B-0002",
"verdict": "watch",
"verdict_label": "观察",
"weight_coeff": 0.7
},
{
"consecutive_losses": 2,
"mdd_60d": -0.0007,
"reasons": [
"样本不足 N=12，暂不判定（阈值 20 个交易日）"
],
"rolling_ir_20d": null,
"rolling_ir_60d": null,
"strategy_id": "PKG-A-001",
"verdict": "warmup",
"verdict_label": "预热中",
"weight_coeff": 1.0
},
{
"consecutive_losses": 2,
"mdd_60d": -0.0009,
"reasons": [
"样本不足 N=12，暂不判定（阈值 20 个交易日）"
],
"rolling_ir_20d": null,
"rolling_ir_60d": null,
"strategy_id": "PKG-B-002",
"verdict": "warmup",
"verdict_label": "预热中",
"weight_coeff": 1.0
},
{
"consecutive_losses": 0,
"mdd_60d": -0.0003,
"reasons": [
"20日IR +7.75，60日IR +7.75，连亏0笔（<2 阈），60日MDD -0.03%（未破 -6% 阈）"
],
"rolling_ir_20d": 7.7485,
"rolling_ir_60d": 7.7485,
"strategy_id": "D-GATE",
"verdict": "healthy",
"verdict_label": "健康",
"weight_coeff": 1.0
},
{
"consecutive_losses": 1,
"mdd_60d": -0.0004,
"reasons": [
"20日IR +2.13，60日IR +3.61，连亏1笔（<2 阈），60日MDD -0.04%（未破 -6% 阈）"
],
"rolling_ir_20d": 2.1261,
"rolling_ir_60d": 3.6083,
"strategy_id": "P20260803-A-0001",
"verdict": "healthy",
"verdict_label": "健康",
"weight_coeff": 1.0
}
]
},
"today": {
"as_of": null,
"data_state": "no_data",
"events": {
"escore": {
"as_of": "2026-12-04",
"disp": "1.0000",
"effective": false,
"note": "当日无生效事件 → E_score=1.0（无事件的层从乘积省略）",
"value": 1.0
},
"funnel": {
"candidates": 20,
"clustered": 0,
"themes": 0
},
"items": [
{
"at": "09:35",
"source": "cls",
"title": "国家消防工作“十五五”规划发布"
},
{
"at": "09:35",
"source": "cls",
"title": "电子特气概念震荡走弱 华特气体跌超10%"
},
{
"at": "09:31",
"source": "cls",
"title": "存储芯片概念震荡反弹 国芯科技涨超10%"
},
{
"at": "09:31",
"source": "cls",
"title": "财联社12月4日电，港股Minimax涨幅迅速扩大至40%。"
},
{
"at": "09:31",
"source": "cls",
"title": "【盘中宝·记者一线】AI算力需求驱动需求增加，该行业扩产积极，这家企业产品满产满销，新产线预计年底投产试用"
},
{
"at": "09:28",
"source": "cls",
"title": "港股AI相关个股走强 MINIMAX涨近15%"
},
{
"at": "09:27",
"source": "cls",
"title": "竞价看龙头"
},
{
"at": "09:26",
"source": "cls",
"title": "网络安全、量子科技概念大幅高开 格尔软件等多股涨停"
},
{
"at": "09:25",
"source": "cls",
"title": "三大指数集体高开"
},
{
"at": "09:21",
"source": "cls",
"title": "财联社12月4日电，央行今日进行2,230亿元人民币隔夜逆回购操作，操作利率1.25%。"
},
{
"at": "09:21",
"source": "cls",
"title": "香港恒生指数开盘跌0.34% MIniMax大涨超14%"
},
{
"at": "09:19",
"source": "cls",
"title": "今起中东部大范围雨雪上线 南方“先暖后冷”前后温差极大"
},
{
"at": "09:16",
"source": "cls",
"title": "财联社12月4日电，人民币兑美元中间价报6.7050，上调2点。"
},
{
"at": "09:14",
"source": "cls",
"title": "12月3日股票型ETF份额变动前三"
},
{
"at": "09:13",
"source": "cls",
"title": "12月3日ETF资金整体净申购69.87亿元"
},
{
"at": "09:12",
"source": "cls",
"title": "ETF两市融资融券余额1228.92亿元 增加0.31亿元"
},
{
"at": "09:08",
"source": "cls",
"title": "MiniMax发布3T级开源旗舰M4 已在国产芯片超节点上推理部署"
},
{
"at": "09:06",
"source": "cls",
"title": "11月中国物流业景气指数为50.9% 连续7个月保持扩张"
},
{
"at": "09:01",
"source": "cls",
"title": "Anthropic将于12月21日纳入纳斯达克100指数"
},
{
"at": "09:00",
"source": "cls",
"title": "财联社12月4日电，台交所加权股价指数上涨1%至42,466.63点。"
}
],
"levels": [],
"mode": "candidate_only",
"not_for_escore": true,
"reason": "今日实时采集 events_20261204.parquet",
"status": "ok"
},
"flow": {
"date_source": "源未提供日期",
"items": [
{
"title": "沪股通 最新 -9.28（15:00，源未标注）"
},
{
"title": "深股通 最新 379.75（09:44，源未标注）"
},
{
"title": "龙虎榜 启明星辰 2.80亿"
},
{
"title": "龙虎榜 建设工业 1.44亿"
},
{
"title": "龙虎榜 多氟多 -2232.90万"
},
{
"title": "上证指数 933.90亿 元"
},
{
"title": "深证综指 1154.13亿 元"
},
{
"title": "两市成交额合计 2088.03亿 元"
}
],
"not_for_escore": false,
"reason": "今日实时采集 flow_20261204.parquet",
"status": "ok"
},
"is_demo": false,
"is_today": false,
"latest_artifact_date": "20261203",
"market": {
"as_of": null,
"breadth": {
"down": null,
"down_disp": null,
"flat": null,
"flat_disp": null,
"limit_up": null,
"limit_up_disp": null,
"total": null,
"total_disp": null,
"up": null,
"up_disp": null,
"up_ratio": null,
"up_ratio_disp": null,
"zhaban": null,
"zhaban_disp": null,
"zhaban_ratio": null,
"zhaban_ratio_disp": null
},
"degraded": [
"F_oil",
"F_fx",
"F_rate",
"F_credit",
"F_vix",
"F_commodity",
"F_north",
"F_margin",
"F_news",
"F_liquid",
"F_share",
"F_valuation",
"F_basis"
],
"f_dry_run": null,
"f_factors": {
"covered": null,
"covered_disp": null,
"items": [],
"summary": null,
"universe": 16,
"universe_disp": "16"
},
"f_raw": null,
"f_raw_disp": null,
"f_total": null,
"f_total_disp": null,
"reason": "今日无数据：d/out 下没有 scores_20261204.parquet，e/e.db 也没有今天的成交；最新可用数据 2026-12-03，各块按该日显示，不冒充今天",
"status": "empty"
},
"pnl": {
"live": {
"amount": null,
"amount_disp": null,
"as_of": null,
"cum_amount": null,
"cum_amount_disp": null,
"cum_pct": null,
"cum_pct_disp": null,
"equity": null,
"equity_disp": null,
"fee": null,
"fee_disp": null,
"init_capital": null,
"pct": null,
"pct_disp": null,
"stale_days": null,
"tone": "num-flat",
"trading_days": null,
"valuation": "mark_to_last"
},
"note": "按最后成交价估值（mark_to_last），非收盘价；无成交日不建净值点",
"reason": "今日无数据：d/out 下没有 scores_20261204.parquet，e/e.db 也没有今天的成交；最新可用数据 2026-12-03，各块按该日显示，不冒充今天",
"sim": {
"amount": null,
"amount_disp": null,
"as_of": null,
"cum_amount": null,
"cum_amount_disp": null,
"cum_pct": null,
"cum_pct_disp": null,
"equity": null,
"equity_disp": null,
"fee": null,
"fee_disp": null,
"init_capital": null,
"pct": null,
"pct_disp": null,
"stale_days": null,
"tone": "num-flat",
"trading_days": null,
"valuation": "mark_to_last"
},
"status": "empty"
},
"reason": "今日无数据：d/out 下没有 scores_20261204.parquet，e/e.db 也没有今天的成交；最新可用数据 2026-12-03，各块按该日显示，不冒充今天",
"shell_version": "today-shell/0.3.0",
"source": "empty",
"status": "empty",
"strategy": {
"attention": [],
"live": {
"as_of": null,
"by_verdict": {},
"dist_text": null,
"exposure": null,
"exposure_disp": null,
"mdd": null,
"mdd_disp": null,
"total": null,
"total_disp": null
},
"reason": "今日无数据：d/out 下没有 scores_20261204.parquet，e/e.db 也没有今天的成交；最新可用数据 2026-12-03，各块按该日显示，不冒充今天",
"sim": {
"as_of": null,
"by_verdict": {},
"dist_text": null,
"exposure": null,
"exposure_disp": null,
"mdd": null,
"mdd_disp": null,
"total": null,
"total_disp": null
},
"status": "empty"
}
},
"today_artifact": "missing"
},
"endpoint": "overview",
"job_id": null,
"job_started_at": null,
"method": "GET",
"ok": true,
"source": "real",
"ts": "2026-12-04 15:47:16"
},
"/api/overview/analysis": {
"data": {
"as_of": "2026-12-03",
"history": [
{
"analysis": null,
"as_of": "2026-11-19",
"finished_at": "2026-11-25T07:53:41.027Z",
"model": "deepseek-flash",
"raw": "(agent 没有产出文本，可能被中断)",
"snapshot_sha256": "e56b37da51e834dc",
"status": "done",
"structured": false,
"ticket_id": "20261120-161612-d412",
"want_format": [
"verdict",
"risks",
"chances",
"actions",
"confidence",
"missing_data"
]
},
{
"analysis": null,
"as_of": "2026-11-18",
"finished_at": "2026-11-25T07:53:34.190Z",
"model": "deepseek-flash",
"raw": "(agent 没有产出文本，可能被中断)",
"snapshot_sha256": "9e0e829c0e09b08b",
"status": "done",
"structured": false,
"ticket_id": "20261119-145901-4b2d",
"want_format": [
"verdict",
"risks",
"chances",
"actions",
"confidence",
"missing_data"
]
},
{
"analysis": null,
"as_of": "2026-11-16",
"finished_at": "2026-11-30T11:56:57.555Z",
"model": "deepseek-flash",
"raw": "(agent 没有产出文本，可能被中断)",
"snapshot_sha256": "08ff6a1df4a68012",
"status": "done",
"structured": false,
"ticket_id": "20261130-195609-aac4",
"want_format": [
"verdict",
"risks",
"chances",
"actions",
"confidence",
"missing_data"
]
}
],
"note": "当日尚未生成研判。点「生成研判」会把快照写成工单交给 dsh。",
"status": "absent"
},
"endpoint": "overview/analysis",
"job_id": null,
"job_started_at": null,
"method": "GET",
"ok": true,
"source": "real",
"ts": "2026-12-04 15:47:16"
},
"/api/params/audit": {
"data": {
"approvals": [],
"approvals_path": "E:\\Deepseek Harness Project\\纳佳量化工作台\\quant\\d\\param_approvals.jsonl",
"counts": {
"approvals": 0,
"p0_pending": 0,
"pending_approvals": 0
},
"ok": true,
"p0_path": "E:\\Deepseek Harness Project\\纳佳量化工作台\\quant\\d\\p0_pending.jsonl",
"p0_pending": []
},
"endpoint": "params/audit",
"job_id": null,
"job_started_at": null,
"method": "GET",
"ok": true,
"source": "real",
"ts": "2026-12-04 15:47:17"
},
"/api/params/cutover": {
"data": {
"_adapter": "d.data_root.cutover_date + data/_split_history.csv",
"cutover_date": "2023-12-29",
"history": [
{
"by": "workbuddy-agent",
"changed_at": "2026-11-20T14:19:18+08:00",
"new": "2023-12-29",
"old": "2023-12-30",
"reason": "回滚 12:35 的留痕 drill：drill 已验证留痕落盘，但漏了回滚，切分点被遗留在 2023-12-30"
},
{
"by": "selftest-drill",
"changed_at": "2026-11-20T12:35:29+08:00",
"new": "2023-12-30",
"old": "2023-12-29",
"reason": "验证留痕是否真写盘，验完立即回滚"
}
],
"history_count": 2,
"max_date": "2023-12-29",
"mode": "dev",
"note": "切分点 = 开发时能看多远（不是删数据）。改动必须留「谁改的 + 为什么」，每次改动会自动追加到 data/_split_history.csv。",
"ok": true
},
"endpoint": "params/cutover",
"job_id": null,
"job_started_at": null,
"method": "GET",
"ok": true,
"source": "real",
"ts": "2026-12-04 15:47:17"
},
"/api/params/graph": {
"data": {
"dangling": [
{
"edge": "signal.pool_category->signal.exclude_cross_border",
"kind": "declared",
"missing": "signal.exclude_cross_border"
},
{
"edge": "signal.pool_category->signal.exclude_qdii_name",
"kind": "declared",
"missing": "signal.exclude_qdii_name"
}
],
"dangling_n": 2,
"edges": [
{
"a": "chain.t_low",
"b": "chain.max_symbol_pos",
"kind": "declared",
"why": "pairs_with"
},
{
"a": "chain.t_low",
"b": "chain.min_order_amount",
"kind": "declared",
"why": "pairs_with"
},
{
"a": "chain.t_low",
"b": "chain.cash_budget",
"kind": "declared",
"why": "pairs_with"
},
{
"a": "chain.max_symbol_pos",
"b": "chain.cash_budget",
"kind": "declared",
"why": "pairs_with"
},
{
"a": "chain.max_symbol_pos",
"b": "chain.industry_cap",
"kind": "declared",
"why": "pairs_with"
},
{
"a": "chain.max_symbol_pos",
"b": "chain.min_order_amount",
"kind": "declared",
"why": "pairs_with"
},
{
"a": "chain.min_order_amount",
"b": "chain.lot",
"kind": "declared",
"why": "pairs_with"
},
{
"a": "chain.min_order_amount",
"b": "chain.total_asset",
"kind": "declared",
"why": "pairs_with"
},
{
"a": "chain.lot",
"b": "chain.total_asset",
"kind": "declared",
"why": "pairs_with"
},
{
"a": "chain.total_asset",
"b": "chain.cash_budget",
"kind": "declared",
"why": "pairs_with"
},
{
"a": "chain.total_asset",
"b": "chain.max_symbol_pos",
"kind": "declared",
"why": "pairs_with"
},
{
"a": "chain.cash_budget",
"b": "chain.industry_cap",
"kind": "declared",
"why": "pairs_with"
},
{
"a": "chain.max_total_pos",
"b": "chain.max_industry_pos",
"kind": "declared",
"why": "pairs_with"
},
{
"a": "chain.max_total_pos",
"b": "chain.max_symbol_pos",
"kind": "declared",
"why": "pairs_with"
},
{
"a": "chain.max_industry_pos",
"b": "chain.max_symbol_pos",
"kind": "declared",
"why": "pairs_with"
},
{
"a": "chain.top_n",
"b": "chain.t_low",
"kind": "declared",
"why": "pairs_with"
},
{
"a": "chain.top_n",
"b": "chain.min_order_amount",
"kind": "declared",
"why": "pairs_with"
},
{
"a": "dry.f_dry_run",
"b": "f_factors.total_rule",
"kind": "declared",
"why": "pairs_with"
},
{
"a": "dry.f_dry_run",
"b": "f.__enabled__",
"kind": "declared",
"why": "pairs_with"
},
{
"a": "dry.f_apply_mode",
"b": "dry.f_dry_run",
"kind": "declared",
"why": "pairs_with"
},
{
"a": "dry.f_apply_mode",
"b": "chain.max_industry_pos",
"kind": "declared",
"why": "pairs_with"
},
{
"a": "levels.W_L0",
"b": "levels.W_L1",
"kind": "declared",
"why": "pairs_with"
},
{
"a": "levels.W_L0",
"b": "levels.W_L2",
"kind": "declared",
"why": "pairs_with"
},
{
"a": "levels.W_L0",
"b": "levels.W_L3",
"kind": "declared",
"why": "pairs_with"
},
{
"a": "levels.W_L0",
"b": "levels.enforce_monotone",
"kind": "declared",
"why": "pairs_with"
},
{
"a": "levels.W_L1",
"b": "levels.W_L2",
"kind": "declared",
"why": "pairs_with"
},
{
"a": "levels.W_L1",
"b": "levels.enforce_monotone",
"kind": "declared",
"why": "pairs_with"
},
{
"a": "levels.W_L2",
"b": "levels.W_L3",
"kind": "declared",
"why": "pairs_with"
},
{
"a": "levels.W_L2",
"b": "levels.enforce_monotone",
"kind": "declared",
"why": "pairs_with"
},
{
"a": "levels.W_L3",
"b": "levels.enforce_monotone",
"kind": "declared",
"why": "pairs_with"
},
{
"a": "events.decay_unit",
"b": "events.daily_base",
"kind": "declared",
"why": "pairs_with"
},
{
"a": "events.decay_unit",
"b": "events.recur_base",
"kind": "declared",
"why": "pairs_with"
},
{
"a": "events.decay_unit",
"b": "events.cap_ratio",
"kind": "declared",
"why": "pairs_with"
},
{
"a": "events.cap_ratio",
"b": "levels.W_L0",
"kind": "declared",
"why": "pairs_with"
},
{
"a": "events.cap_ratio",
"b": "levels.W_L1",
"kind": "declared",
"why": "pairs_with"
},
{
"a": "events.cap_ratio",
"b": "levels.W_L2",
"kind": "declared",
"why": "pairs_with"
},
{
"a": "events.cap_ratio",
"b": "levels.W_L3",
"kind": "declared",
"why": "pairs_with"
},
{
"a": "events.recur_base",
"b": "events.daily_base",
"kind": "declared",
"why": "pairs_with"
},
{
"a": "events.recur_base",
"b": "events.cap_ratio",
"kind": "declared",
"why": "pairs_with"
},
{
"a": "events.w_min",
"b": "levels.W_L0",
"kind": "declared",
"why": "pairs_with"
},
{
"a": "events.w_min",
"b": "events.cap_ratio",
"kind": "declared",
"why": "pairs_with"
},
{
"a": "signal.source",
"b": "signal.momentum_window",
"kind": "declared",
"why": "pairs_with"
},
{
"a": "signal.source",
"b": "signal.min_history",
"kind": "declared",
"why": "pairs_with"
},
{
"a": "signal.source",
"b": "signal.pool_category",
"kind": "declared",
"why": "pairs_with"
},
{
"a": "signal.momentum_window",
"b": "signal.min_history",
"kind": "declared",
"why": "pairs_with"
},
{
"a": "watchlist.source",
"b": "watchlist.watch_coeff",
"kind": "declared",
"why": "pairs_with"
},
{
"a": "watchlist.source",
"b": "watchlist.blacklist_block_buy",
"kind": "declared",
"why": "pairs_with"
},
{
"a": "watchlist.blacklist_block_buy",
"b": "watchlist.blacklist_force_liquidate",
"kind": "declared",
"why": "pairs_with"
},
{
"a": "watchlist.blacklist_force_liquidate",
"b": "watchlist.source",
"kind": "declared",
"why": "pairs_with"
},
{
"a": "health.h_strategy",
"b": "health.h_regime",
"kind": "declared",
"why": "pairs_with"
},
{
"a": "health.h_strategy",
"b": "chain.t_low",
"kind": "declared",
"why": "pairs_with"
},
{
"a": "f_factors.total_rule",
"b": "f.__enabled__",
"kind": "declared",
"why": "pairs_with"
},
{
"a": "f_factors.f_daily_path",
"b": "f_factors.daily_days",
"kind": "declared",
"why": "pairs_with"
},
{
"a": "anomaly.z_window",
"b": "anomaly.z_threshold",
"kind": "declared",
"why": "pairs_with"
},
{
"a": "anomaly.z_window",
"b": "anomaly.cusum_k",
"kind": "declared",
"why": "pairs_with"
},
{
"a": "anomaly.z_threshold",
"b": "anomaly.cusum_h",
"kind": "declared",
"why": "pairs_with"
},
{
"a": "anomaly.z_threshold",
"b": "anomaly.drift_threshold",
"kind": "declared",
"why": "pairs_with"
},
{
"a": "anomaly.cusum_k",
"b": "anomaly.cusum_h",
"kind": "declared",
"why": "pairs_with"
},
{
"a": "anomaly.drift_n",
"b": "anomaly.drift_threshold",
"kind": "declared",
"why": "pairs_with"
},
{
"a": "anomaly.tracking_fast",
"b": "anomaly.tracking_mid",
"kind": "declared",
"why": "pairs_with"
},
{
"a": "anomaly.tracking_fast",
"b": "anomaly.tracking_slow",
"kind": "declared",
"why": "pairs_with"
},
{
"a": "anomaly.tracking_fast",
"b": "anomaly.tracking_very_slow",
"kind": "declared",
"why": "pairs_with"
},
{
"a": "anomaly.tracking_mid",
"b": "anomaly.tracking_slow",
"kind": "declared",
"why": "pairs_with"
},
{
"a": "anomaly.tracking_slow",
"b": "anomaly.tracking_very_slow",
"kind": "declared",
"why": "pairs_with"
},
{
"a": "anomaly.sources_registry",
"b": "anomaly.tracking_fast",
"kind": "declared",
"why": "pairs_with"
},
{
"a": "anomaly.sources_registry",
"b": "anomaly.tracking_mid",
"kind": "declared",
"why": "pairs_with"
},
{
"a": "anomaly.sources_registry",
"b": "anomaly.tracking_slow",
"kind": "declared",
"why": "pairs_with"
},
{
"a": "anomaly.sources_registry",
"b": "anomaly.tracking_very_slow",
"kind": "declared",
"why": "pairs_with"
},
{
"a": "data.etf_daily_path",
"b": "signal.min_history",
"kind": "declared",
"why": "pairs_with"
},
{
"a": "data.etf_daily_path",
"b": "f_factors.daily_days",
"kind": "declared",
"why": "pairs_with"
},
{
"a": "io.out_dir",
"b": "io.scores_prefix",
"kind": "declared",
"why": "pairs_with"
},
{
"a": "io.out_dir",
"b": "io.orders_prefix",
"kind": "declared",
"why": "pairs_with"
},
{
"a": "io.out_dir",
"b": "io.alerts_prefix",
"kind": "declared",
"why": "pairs_with"
},
{
"a": "io.scores_prefix",
"b": "io.orders_prefix",
"kind": "declared",
"why": "pairs_with"
},
{
"a": "io.alerts_prefix",
"b": "io.scores_prefix",
"kind": "declared",
"why": "pairs_with"
},
{
"a": "f.F_volume.vol_pct",
"b": "f.F_volume.vol_drop",
"kind": "declared",
"why": "pairs_with"
},
{
"a": "f.F_volume.vol_pct",
"b": "f.F_volume.vol_diverge",
"kind": "declared",
"why": "pairs_with"
},
{
"a": "f.F_volume.vol_pct",
"b": "f.F_volume.vol_panic_pct",
"kind": "declared",
"why": "pairs_with"
},
{
"a": "f.F_volume.vol_diverge",
"b": "f.F_volume.vol_drop",
"kind": "declared",
"why": "pairs_with"
},
{
"a": "f.F_volume.vol_panic_pct",
"b": "f.F_volume.vol_panic_drop",
"kind": "declared",
"why": "pairs_with"
},
{
"a": "f.F_breadth.breadth_ratio",
"b": "f.F_limit.limit_up_cnt",
"kind": "declared",
"why": "pairs_with"
},
{
"a": "f.F_breadth.breadth_ratio",
"b": "f.F_limit.zhaban_rate",
"kind": "declared",
"why": "pairs_with"
},
{
"a": "f.F_limit.limit_up_cnt",
"b": "f.F_limit.zhaban_rate",
"kind": "declared",
"why": "pairs_with"
},
{
"a": "f.F_liquid.L1_pct",
"b": "f.F_liquid.L2_ratio",
"kind": "declared",
"why": "pairs_with"
},
{
"a": "f.F_liquid.L1_pct",
"b": "f.F_liquid.L3_vs_median",
"kind": "declared",
"why": "pairs_with"
},
{
"a": "f.F_liquid.L2_ratio",
"b": "f.F_liquid.L3_vs_median",
"kind": "declared",
"why": "pairs_with"
},
{
"a": "cost.COMMISSION_RATE",
"b": "cost.MIN_COMMISSION",
"kind": "declared",
"why": "pairs_with"
},
{
"a": "cost.COMMISSION_RATE",
"b": "cost.SLIPPAGE_TICKS",
"kind": "declared",
"why": "pairs_with"
},
{
"a": "chain.holdings_n",
"b": "chain.max_symbol_pos",
"kind": "declared",
"why": "pairs_with"
},
{
"a": "chain.holdings_n",
"b": "chain.full_exposure_base",
"kind": "declared",
"why": "pairs_with"
},
{
"a": "chain.holdings_n",
"b": "chain.max_industry_pos",
"kind": "declared",
"why": "pairs_with"
},
{
"a": "chain.full_exposure_base",
"b": "chain.max_industry_pos",
"kind": "declared",
"why": "pairs_with"
},
{
"a": "chain.max_symbol_pos",
"b": "chain.t_low",
"kind": "co_site",
"why": "d/gate/score.py:17"
},
{
"a": "signal.source",
"b": "watchlist.source",
"kind": "co_site",
"why": "d/data_root.py:109"
},
{
"a": "anomaly.sources_registry",
"b": "signal.source",
"kind": "co_site",
"why": "d/f/anomaly.py:39"
},
{
"a": "anomaly.sources_registry",
"b": "watchlist.source",
"kind": "co_site",
"why": "d/f/anomaly.py:39"
},
{
"a": "data.etf_daily_path",
"b": "f_factors.f_daily_path",
"kind": "co_site",
"why": "d/gate/__init__.py:66"
},
{
"a": "anomaly.tracking_fast",
"b": "anomaly.tracking_mid",
"kind": "co_site",
"why": "d/f/anomaly.py:264"
}
],
"edges_by_kind": {
"co_site": 6,
"declared": 92
},
"edges_n": 98,
"isolated": [
"cost.INIT_CAPITAL"
],
"isolated_n": 1,
"nodes": [
{
"degree": 2,
"id": "anomaly.cusum_h",
"locked": false,
"name": "anomaly.cusum_h",
"tier": "free"
},
{
"degree": 2,
"id": "anomaly.cusum_k",
"locked": true,
"name": "anomaly.cusum_k",
"tier": "hard"
},
{
"degree": 1,
"id": "anomaly.drift_n",
"locked": true,
"name": "anomaly.drift_n",
"tier": "hard"
},
{
"degree": 2,
"id": "anomaly.drift_threshold",
"locked": false,
"name": "anomaly.drift_threshold",
"tier": "free"
},
{
"degree": 6,
"id": "anomaly.sources_registry",
"locked": false,
"name": "anomaly.sources_registry",
"tier": "free"
},
{
"degree": 5,
"id": "anomaly.tracking_fast",
"locked": false,
"name": "anomaly.tracking_fast",
"tier": "free"
},
{
"degree": 4,
"id": "anomaly.tracking_mid",
"locked": false,
"name": "anomaly.tracking_mid",
"tier": "free"
},
{
"degree": 4,
"id": "anomaly.tracking_slow",
"locked": false,
"name": "anomaly.tracking_slow",
"tier": "free"
},
{
"degree": 3,
"id": "anomaly.tracking_very_slow",
"locked": false,
"name": "anomaly.tracking_very_slow",
"tier": "free"
},
{
"degree": 3,
"id": "anomaly.z_threshold",
"locked": false,
"name": "anomaly.z_threshold",
"tier": "free"
},
{
"degree": 2,
"id": "anomaly.z_window",
"locked": true,
"name": "anomaly.z_window",
"tier": "hard"
},
{
"degree": 4,
"id": "chain.cash_budget",
"locked": false,
"name": "chain.cash_budget",
"tier": "free"
},
{
"degree": 2,
"id": "chain.full_exposure_base",
"locked": false,
"name": "chain.full_exposure_base",
"tier": "free"
},
{
"degree": 3,
"id": "chain.holdings_n",
"locked": false,
"name": "持仓只数 N",
"tier": "free"
},
{
"degree": 2,
"id": "chain.industry_cap",
"locked": false,
"name": "行业上限",
"tier": "free"
},
{
"degree": 2,
"id": "chain.lot",
"locked": false,
"name": "chain.lot",
"tier": "free"
},
{
"degree": 5,
"id": "chain.max_industry_pos",
"locked": false,
"name": "总敞口门",
"tier": "free"
},
{
"degree": 9,
"id": "chain.max_symbol_pos",
"locked": false,
"name": "单票权重上限（兜底）",
"tier": "free"
},
{
"degree": 2,
"id": "chain.max_total_pos",
"locked": false,
"name": "组合总仓位上限",
"tier": "free"
},
{
"degree": 5,
"id": "chain.min_order_amount",
"locked": true,
"name": "chain.min_order_amount",
"tier": "hard"
},
{
"degree": 6,
"id": "chain.t_low",
"locked": true,
"name": "准入门槛",
"tier": "hard"
},
{
"degree": 2,
"id": "chain.top_n",
"locked": false,
"name": "chain.top_n",
"tier": "free"
},
{
"degree": 4,
"id": "chain.total_asset",
"locked": false,
"name": "chain.total_asset",
"tier": "free"
},
{
"degree": 2,
"id": "cost.COMMISSION_RATE",
"locked": true,
"name": "cost.COMMISSION_RATE",
"tier": "hard"
},
{
"degree": 0,
"id": "cost.INIT_CAPITAL",
"locked": true,
"name": "cost.INIT_CAPITAL",
"tier": "hard"
},
{
"degree": 1,
"id": "cost.MIN_COMMISSION",
"locked": true,
"name": "cost.MIN_COMMISSION",
"tier": "hard"
},
{
"degree": 1,
"id": "cost.SLIPPAGE_TICKS",
"locked": true,
"name": "cost.SLIPPAGE_TICKS",
"tier": "hard"
},
{
"degree": 3,
"id": "data.etf_daily_path",
"locked": false,
"name": "data.etf_daily_path",
"tier": "free"
},
{
"degree": 2,
"id": "dry.f_apply_mode",
"locked": false,
"name": "F 折减乘法位置",
"tier": "free"
},
{
"degree": 3,
"id": "dry.f_dry_run",
"locked": true,
"name": "dry.f_dry_run",
"tier": "hard"
},
{
"degree": 7,
"id": "events.cap_ratio",
"locked": true,
"name": "events.cap_ratio",
"tier": "hard"
},
{
"degree": 2,
"id": "events.daily_base",
"locked": true,
"name": "events.daily_base",
"tier": "hard"
},
{
"degree": 3,
"id": "events.decay_unit",
"locked": false,
"name": "events.decay_unit",
"tier": "free"
},
{
"degree": 3,
"id": "events.recur_base",
"locked": true,
"name": "events.recur_base",
"tier": "hard"
},
{
"degree": 2,
"id": "events.w_min",
"locked": false,
"name": "events.w_min",
"tier": "free"
},
{
"degree": 2,
"id": "f.F_breadth.breadth_ratio",
"locked": false,
"name": "f.F_breadth.breadth_ratio",
"tier": "free"
},
{
"degree": 2,
"id": "f.F_limit.limit_up_cnt",
"locked": false,
"name": "f.F_limit.limit_up_cnt",
"tier": "free"
},
{
"degree": 2,
"id": "f.F_limit.zhaban_rate",
"locked": false,
"name": "f.F_limit.zhaban_rate",
"tier": "free"
},
{
"degree": 2,
"id": "f.F_liquid.L1_pct",
"locked": false,
"name": "f.F_liquid.L1_pct",
"tier": "free"
},
{
"degree": 2,
"id": "f.F_liquid.L2_ratio",
"locked": false,
"name": "f.F_liquid.L2_ratio",
"tier": "free"
},
{
"degree": 2,
"id": "f.F_liquid.L3_vs_median",
"locked": false,
"name": "f.F_liquid.L3_vs_median",
"tier": "free"
},
{
"degree": 2,
"id": "f.F_volume.vol_diverge",
"locked": false,
"name": "M3 背离阈值",
"tier": "free"
},
{
"degree": 2,
"id": "f.F_volume.vol_drop",
"locked": false,
"name": "M2 缩量阈值",
"tier": "free"
},
{
"degree": 1,
"id": "f.F_volume.vol_panic_drop",
"locked": false,
"name": "M4 极端跌幅阈值",
"tier": "free"
},
{
"degree": 2,
"id": "f.F_volume.vol_panic_pct",
"locked": false,
"name": "M4 极端分位阈值",
"tier": "free"
},
{
"degree": 3,
"id": "f.F_volume.vol_pct",
"locked": false,
"name": "M1 地量阈值",
"tier": "free"
},
{
"degree": 2,
"id": "f.__enabled__",
"locked": false,
"name": "f.__enabled__",
"tier": "free"
},
{
"degree": 2,
"id": "f_factors.daily_days",
"locked": false,
"name": "f_factors.daily_days",
"tier": "free"
},
{
"degree": 2,
"id": "f_factors.f_daily_path",
"locked": false,
"name": "f_factors.f_daily_path",
"tier": "free"
},
{
"degree": 2,
"id": "f_factors.total_rule",
"locked": false,
"name": "f_factors.total_rule",
"tier": "free"
},
{
"degree": 1,
"id": "health.h_regime",
"locked": false,
"name": "health.h_regime",
"tier": "free"
},
{
"degree": 2,
"id": "health.h_strategy",
"locked": false,
"name": "health.h_strategy",
"tier": "free"
},
{
"degree": 2,
"id": "io.alerts_prefix",
"locked": false,
"name": "io.alerts_prefix",
"tier": "free"
},
{
"degree": 2,
"id": "io.orders_prefix",
"locked": false,
"name": "io.orders_prefix",
"tier": "free"
},
{
"degree": 3,
"id": "io.out_dir",
"locked": false,
"name": "io.out_dir",
"tier": "free"
},
{
"degree": 3,
"id": "io.scores_prefix",
"locked": false,
"name": "io.scores_prefix",
"tier": "free"
},
{
"degree": 6,
"id": "levels.W_L0",
"locked": true,
"name": "L0 层级折减上限",
"tier": "hard"
},
{
"degree": 4,
"id": "levels.W_L1",
"locked": true,
"name": "L1 层级折减上限",
"tier": "hard"
},
{
"degree": 5,
"id": "levels.W_L2",
"locked": true,
"name": "L2 层级折减上限",
"tier": "hard"
},
{
"degree": 4,
"id": "levels.W_L3",
"locked": true,
"name": "L3 层级折减上限",
"tier": "hard"
},
{
"degree": 4,
"id": "levels.enforce_monotone",
"locked": false,
"name": "层级单调校验",
"tier": "free"
},
{
"degree": 3,
"id": "signal.min_history",
"locked": false,
"name": "signal.min_history",
"tier": "free"
},
{
"degree": 2,
"id": "signal.momentum_window",
"locked": false,
"name": "signal.momentum_window",
"tier": "free"
},
{
"degree": 1,
"id": "signal.pool_category",
"locked": false,
"name": "ETF 池类别过滤",
"tier": "free"
},
{
"degree": 5,
"id": "signal.source",
"locked": false,
"name": "signal.source",
"tier": "free"
},
{
"degree": 2,
"id": "watchlist.blacklist_block_buy",
"locked": false,
"name": "watchlist.blacklist_block_buy",
"tier": "free"
},
{
"degree": 2,
"id": "watchlist.blacklist_force_liquidate",
"locked": false,
"name": "watchlist.blacklist_force_liquidate",
"tier": "free"
},
{
"degree": 5,
"id": "watchlist.source",
"locked": false,
"name": "watchlist.source",
"tier": "free"
},
{
"degree": 1,
"id": "watchlist.watch_coeff",
"locked": false,
"name": "watchlist.watch_coeff",
"tier": "free"
}
],
"nodes_n": 69,
"note": "declared=设计上的配合；co_site=同一行代码共读（共现非因果）。悬空边计数不为 0 说明 param_docs 有端点不存在",
"prose_skipped": [
"dry.f_apply_mode: chain.max_symbol_pos（单票上限",
"dry.f_apply_mode: 正是它把",
"dry.f_apply_mode: score",
"dry.f_apply_mode: 口径的乘数吃掉）",
"cost.SLIPPAGE_TICKS: cost.COMMISSION_RATE（同为成交成本",
"cost.SLIPPAGE_TICKS: 一个按比例一个按价格档位）",
"cost.MIN_COMMISSION: cost.COMMISSION_RATE（两者取大：max(成交额×费率",
"cost.MIN_COMMISSION: 本值)）"
],
"prose_skipped_n": 10
},
"endpoint": "params/graph",
"job_id": null,
"job_started_at": null,
"method": "GET",
"ok": true,
"source": "real",
"ts": "2026-12-04 15:47:17"
},
"/api/params/six": {
"data": {
"count": 69,
"hint": "带 ?path=<参数路径> 取六段",
"params": [
{
"name": "anomaly.cusum_h",
"path": "anomaly.cusum_h",
"tier": "free"
},
{
"name": "anomaly.cusum_k",
"path": "anomaly.cusum_k",
"tier": "hard"
},
{
"name": "anomaly.drift_n",
"path": "anomaly.drift_n",
"tier": "hard"
},
{
"name": "anomaly.drift_threshold",
"path": "anomaly.drift_threshold",
"tier": "free"
},
{
"name": "anomaly.sources_registry",
"path": "anomaly.sources_registry",
"tier": "free"
},
{
"name": "anomaly.tracking_fast",
"path": "anomaly.tracking_fast",
"tier": "free"
},
{
"name": "anomaly.tracking_mid",
"path": "anomaly.tracking_mid",
"tier": "free"
},
{
"name": "anomaly.tracking_slow",
"path": "anomaly.tracking_slow",
"tier": "free"
},
{
"name": "anomaly.tracking_very_slow",
"path": "anomaly.tracking_very_slow",
"tier": "free"
},
{
"name": "anomaly.z_threshold",
"path": "anomaly.z_threshold",
"tier": "free"
},
{
"name": "anomaly.z_window",
"path": "anomaly.z_window",
"tier": "hard"
},
{
"name": "chain.cash_budget",
"path": "chain.cash_budget",
"tier": "free"
},
{
"name": "chain.full_exposure_base",
"path": "chain.full_exposure_base",
"tier": "free"
},
{
"name": "持仓只数 N",
"path": "chain.holdings_n",
"tier": "free"
},
{
"name": "行业上限",
"path": "chain.industry_cap",
"tier": "free"
},
{
"name": "chain.lot",
"path": "chain.lot",
"tier": "free"
},
{
"name": "总敞口门",
"path": "chain.max_industry_pos",
"tier": "free"
},
{
"name": "单票权重上限（兜底）",
"path": "chain.max_symbol_pos",
"tier": "free"
},
{
"name": "组合总仓位上限",
"path": "chain.max_total_pos",
"tier": "free"
},
{
"name": "chain.min_order_amount",
"path": "chain.min_order_amount",
"tier": "hard"
},
{
"name": "准入门槛",
"path": "chain.t_low",
"tier": "hard"
},
{
"name": "chain.top_n",
"path": "chain.top_n",
"tier": "free"
},
{
"name": "chain.total_asset",
"path": "chain.total_asset",
"tier": "free"
},
{
"name": "cost.COMMISSION_RATE",
"path": "cost.COMMISSION_RATE",
"tier": "hard"
},
{
"name": "cost.INIT_CAPITAL",
"path": "cost.INIT_CAPITAL",
"tier": "hard"
},
{
"name": "cost.MIN_COMMISSION",
"path": "cost.MIN_COMMISSION",
"tier": "hard"
},
{
"name": "cost.SLIPPAGE_TICKS",
"path": "cost.SLIPPAGE_TICKS",
"tier": "hard"
},
{
"name": "data.etf_daily_path",
"path": "data.etf_daily_path",
"tier": "free"
},
{
"name": "F 折减乘法位置",
"path": "dry.f_apply_mode",
"tier": "free"
},
{
"name": "dry.f_dry_run",
"path": "dry.f_dry_run",
"tier": "hard"
},
{
"name": "events.cap_ratio",
"path": "events.cap_ratio",
"tier": "hard"
},
{
"name": "events.daily_base",
"path": "events.daily_base",
"tier": "hard"
},
{
"name": "events.decay_unit",
"path": "events.decay_unit",
"tier": "free"
},
{
"name": "events.recur_base",
"path": "events.recur_base",
"tier": "hard"
},
{
"name": "events.w_min",
"path": "events.w_min",
"tier": "free"
},
{
"name": "f.F_breadth.breadth_ratio",
"path": "f.F_breadth.breadth_ratio",
"tier": "free"
},
{
"name": "f.F_limit.limit_up_cnt",
"path": "f.F_limit.limit_up_cnt",
"tier": "free"
},
{
"name": "f.F_limit.zhaban_rate",
"path": "f.F_limit.zhaban_rate",
"tier": "free"
},
{
"name": "f.F_liquid.L1_pct",
"path": "f.F_liquid.L1_pct",
"tier": "free"
},
{
"name": "f.F_liquid.L2_ratio",
"path": "f.F_liquid.L2_ratio",
"tier": "free"
},
{
"name": "f.F_liquid.L3_vs_median",
"path": "f.F_liquid.L3_vs_median",
"tier": "free"
},
{
"name": "M3 背离阈值",
"path": "f.F_volume.vol_diverge",
"tier": "free"
},
{
"name": "M2 缩量阈值",
"path": "f.F_volume.vol_drop",
"tier": "free"
},
{
"name": "M4 极端跌幅阈值",
"path": "f.F_volume.vol_panic_drop",
"tier": "free"
},
{
"name": "M4 极端分位阈值",
"path": "f.F_volume.vol_panic_pct",
"tier": "free"
},
{
"name": "M1 地量阈值",
"path": "f.F_volume.vol_pct",
"tier": "free"
},
{
"name": "f.__enabled__",
"path": "f.__enabled__",
"tier": "free"
},
{
"name": "f_factors.daily_days",
"path": "f_factors.daily_days",
"tier": "free"
},
{
"name": "f_factors.f_daily_path",
"path": "f_factors.f_daily_path",
"tier": "free"
},
{
"name": "f_factors.total_rule",
"path": "f_factors.total_rule",
"tier": "free"
},
{
"name": "health.h_regime",
"path": "health.h_regime",
"tier": "free"
},
{
"name": "health.h_strategy",
"path": "health.h_strategy",
"tier": "free"
},
{
"name": "io.alerts_prefix",
"path": "io.alerts_prefix",
"tier": "free"
},
{
"name": "io.orders_prefix",
"path": "io.orders_prefix",
"tier": "free"
},
{
"name": "io.out_dir",
"path": "io.out_dir",
"tier": "free"
},
{
"name": "io.scores_prefix",
"path": "io.scores_prefix",
"tier": "free"
},
{
"name": "L0 层级折减上限",
"path": "levels.W_L0",
"tier": "hard"
},
{
"name": "L1 层级折减上限",
"path": "levels.W_L1",
"tier": "hard"
},
{
"name": "L2 层级折减上限",
"path": "levels.W_L2",
"tier": "hard"
},
{
"name": "L3 层级折减上限",
"path": "levels.W_L3",
"tier": "hard"
},
{
"name": "层级单调校验",
"path": "levels.enforce_monotone",
"tier": "free"
},
{
"name": "signal.min_history",
"path": "signal.min_history",
"tier": "free"
},
{
"name": "signal.momentum_window",
"path": "signal.momentum_window",
"tier": "free"
},
{
"name": "ETF 池类别过滤",
"path": "signal.pool_category",
"tier": "free"
},
{
"name": "signal.source",
"path": "signal.source",
"tier": "free"
},
{
"name": "watchlist.blacklist_block_buy",
"path": "watchlist.blacklist_block_buy",
"tier": "free"
},
{
"name": "watchlist.blacklist_force_liquidate",
"path": "watchlist.blacklist_force_liquidate",
"tier": "free"
},
{
"name": "watchlist.source",
"path": "watchlist.source",
"tier": "free"
},
{
"name": "watchlist.watch_coeff",
"path": "watchlist.watch_coeff",
"tier": "free"
}
]
},
"endpoint": "params/six",
"job_id": null,
"job_started_at": null,
"method": "GET",
"ok": true,
"source": "real",
"ts": "2026-12-04 15:47:17"
},
"/api/params/tiers": {
"data": {
"counts": {
"free": 40,
"hard": 17,
"soft": 15
},
"decision_basis_stat": {
"by_status": {
"contract": 19,
"documented": 47,
"ruling": 6
},
"lineage_path": "state\\params_lineage.json",
"ratio": 1.0,
"recorded": 72,
"total": 72,
"unrecorded": 0,
"yaml_path": "accept\\params.yaml"
},
"items": [
{
"decision_basis": {
"decision_ref": "W-1",
"label": "裁定",
"quote": "定夺（W-1）：t_low 是准入门槛",
"rationale": "P-D §五 定夺 W-1 明确 t_low 与 H 折减职责不同、折减后不再判第二次；0.26 取自该定夺；裁定原文：「定夺（W-1）：t_low 是准入门槛」",
"recorded": true,
"sources": [
"state/params_lineage.json",
"accept/params.yaml"
],
"status": "ruling"
},
"editable": false,
"has_locked_value": true,
"label": "chain.t_low",
"path": "chain.t_low",
"range": [
0.2,
0.35
],
"source": "d/config.yaml",
"tier": "hard",
"value": 0.26
},
{
"decision_basis": {
"decision_ref": "39-参数主表 #max_symbol_pos（05-提示词/P0-公共宪法.md；现行值 0.20（20%））",
"label": "真源口径说明",
"quote": "39-参数主表 #max_symbol_pos（05-提示词/P0-公共宪法.md；现行值 0.20（20%））",
"rationale": "真源取值口径说明（非 HR/DR/W 裁定）——取值口径：单标的权重上限【v2.8.29 / HR-110 派生值】。运行时由 exposure.effective_limits 按 base×λ÷N 覆盖；此处 default 是未开启档位时的兜底上限。老板授权改宪法：原；依据契约条款：39-参数主表 #max_symbol_pos（05-提示词/P0-公共宪法.md；现行值 0.20（20%））；依据分类：master（params_six_fields.json 真源）",
"recorded": true,
"sources": [
"state/params_lineage.json",
"accept/params.yaml",
"state/params_six_fields.json"
],
"status": "documented"
},
"editable": true,
"has_locked_value": false,
"label": "chain.max_symbol_pos",
"path": "chain.max_symbol_pos",
"range": [
0.05,
1.0
],
"source": "d/config.yaml",
"tier": "free",
"value": 0.5
},
{
"decision_basis": {
"decision_ref": "desc:d/config.yaml",
"label": "真源口径说明",
"quote": "desc:d/config.yaml",
"rationale": "真源取值口径说明（非 HR/DR/W 裁定）——取值口径：持仓只数 N【v2.8.29 / HR-110 老板要求控制台可调】。单票上限 = 满仓基准 × 档位系数 ÷ N；N=2 满仓→50%，N=4 满仓→25%。；依据真源文件：d/config.yaml 的 desc；依据分类：doc（params_six_fields.json 真源）",
"recorded": true,
"sources": [
"state/params_lineage.json",
"accept/params.yaml",
"state/params_six_fields.json"
],
"status": "documented"
},
"editable": true,
"has_locked_value": false,
"label": "chain.holdings_n",
"path": "chain.holdings_n",
"range": [
1,
20
],
"source": "d/config.yaml",
"tier": "free",
"value": 4
},
{
"decision_basis": {
"decision_ref": "desc:d/config.yaml",
"label": "真源口径说明",
"quote": "desc:d/config.yaml",
"rationale": "真源取值口径说明（非 HR/DR/W 裁定）——取值口径：满仓基准【v2.8.29 / HR-106 老板声明账户最多可用 100% 资金】。档位系数 λ 是相对该基准的百分比，1.0 = 100%。；依据真源文件：d/config.yaml 的 desc；依据分类：doc（params_six_fields.json 真源）",
"recorded": true,
"sources": [
"state/params_lineage.json",
"accept/params.yaml",
"state/params_six_fields.json"
],
"status": "documented"
},
"editable": true,
"has_locked_value": false,
"label": "chain.full_exposure_base",
"path": "chain.full_exposure_base",
"range": [
0.1,
1.0
],
"source": "d/config.yaml",
"tier": "free",
"value": 1.0
},
{
"decision_basis": {
"decision_ref": "契约·P0 第 10 项",
"label": "契约锁定",
"quote": "39-参数主表 #min_order_amount（05-提示词/P0-公共宪法.md；现行值 2000 元）；P0-公共宪法 §2 第 10 项；分水岭 F5",
"rationale": "值由契约钉死（39-参数主表 #min_order_amount（05-提示词/P0-公共宪法.md；现行值 2000 元）；P0-公共宪法 §2 第 10 项；分水岭 F5）；契约条款 P0 第 10 项 + d/config.yaml locked=true；改这个值不是调参，是改契约口径：须先改契约条款并重走评审，台账才会跟着变",
"recorded": true,
"sources": [
"state/params_lineage.json",
"accept/params.yaml"
],
"status": "contract"
},
"editable": false,
"has_locked_value": true,
"label": "chain.min_order_amount",
"path": "chain.min_order_amount",
"range": [
1000,
5000
],
"source": "d/config.yaml",
"tier": "hard",
"value": 2000
},
{
"decision_basis": {
"decision_ref": "39-参数主表 #lot_size（09-契约-统一Schema.md；现行值 100 份/手（ETF））",
"label": "真源口径说明",
"quote": "39-参数主表 #lot_size（09-契约-统一Schema.md；现行值 100 份/手（ETF））",
"rationale": "真源取值口径说明（非 HR/DR/W 裁定）——取值口径：最小交易单位（份）。ETF 一级申赎 100 份起，场内交易 1 份起，下单按 100 份对齐；依据契约条款：39-参数主表 #lot_size（09-契约-统一Schema.md；现行值 100 份/手（ETF））；依据分类：master（params_six_fields.json 真源）",
"recorded": true,
"sources": [
"state/params_lineage.json",
"accept/params.yaml",
"state/params_six_fields.json"
],
"status": "documented"
},
"editable": true,
"has_locked_value": false,
"label": "chain.lot",
"path": "chain.lot",
"range": [
1,
1000
],
"source": "d/config.yaml",
"tier": "free",
"value": 100
},
{
"decision_basis": {
"decision_ref": "P0-公共宪法 §1",
"label": "真源口径说明",
"quote": "P0-公共宪法 §1",
"rationale": "真源取值口径说明（非 HR/DR/W 裁定）——取值口径：账户总资产（元）。本金 10 万（P0 §1）；依据契约条款：P0-公共宪法 §1；依据分类：constitution（params_six_fields.json 真源）",
"recorded": true,
"sources": [
"state/params_lineage.json",
"accept/params.yaml",
"state/params_six_fields.json"
],
"status": "documented"
},
"editable": true,
"has_locked_value": false,
"label": "chain.total_asset",
"path": "chain.total_asset",
"range": [
10000,
100000000
],
"source": "d/config.yaml",
"tier": "free",
"value": 100000
},
{
"decision_basis": {
"decision_ref": "desc:d/config.yaml",
"label": "真源口径说明",
"quote": "desc:d/config.yaml",
"rationale": "真源取值口径说明（非 HR/DR/W 裁定）——取值口径：第 7 步「账户剩余」预算上限占总资产比例。1.0 = 允许满仓；依据真源文件：d/config.yaml 的 desc；依据分类：doc（params_six_fields.json 真源）",
"recorded": true,
"sources": [
"state/params_lineage.json",
"accept/params.yaml",
"state/params_six_fields.json"
],
"status": "documented"
},
"editable": true,
"has_locked_value": false,
"label": "chain.cash_budget",
"path": "chain.cash_budget",
"range": [
0.0,
1.0
],
"source": "d/config.yaml",
"tier": "free",
"value": 1.0
},
{
"decision_basis": {
"decision_ref": "desc:d/config.yaml",
"label": "真源口径说明",
"quote": "desc:d/config.yaml",
"rationale": "真源取值口径说明（非 HR/DR/W 裁定）——取值口径：行业上限（第 7 步 min 的第 3 项）。一期 ETF 无行业分类字段（etf_list 只有 category=股票/债券/商品），取 1.0 = 不启用；启用需先有权威行业分类源；依据真源文件：d/config.yaml 的 desc；依据分类：doc（params_six_fields.json 真源）",
"recorded": true,
"sources": [
"state/params_lineage.json",
"accept/params.yaml",
"state/params_six_fields.json"
],
"status": "documented"
},
"editable": true,
"has_locked_value": false,
"label": "chain.industry_cap",
"path": "chain.industry_cap",
"range": [
0.1,
1.0
],
"source": "d/config.yaml",
"tier": "free",
"value": 1.0
},
{
"decision_basis": {
"decision_ref": "desc:d/config.yaml",
"label": "真源口径说明",
"quote": "desc:d/config.yaml",
"rationale": "真源取值口径说明（非 HR/DR/W 裁定）——取值口径：组合总仓位上限（M2 / R18-01，06-契约-D网关-v3 §9.4）。持仓市值/账户权益超过该值即拒单；1.0 = 不允许加杠杆；依据真源文件：d/config.yaml 的 desc；依据分类：doc（params_six_fields.json 真源）",
"recorded": true,
"sources": [
"state/params_lineage.json",
"accept/params.yaml",
"state/params_six_fields.json"
],
"status": "documented"
},
"editable": true,
"has_locked_value": false,
"label": "chain.max_total_pos",
"path": "chain.max_total_pos",
"range": [
0.2,
1.0
],
"source": "d/config.yaml",
"tier": "free",
"value": 1.0
},
{
"decision_basis": {
"decision_ref": "desc:d/config.yaml",
"label": "真源口径说明",
"quote": "desc:d/config.yaml",
"rationale": "真源取值口径说明（非 HR/DR/W 裁定）——取值口径：单行业仓位上限（M2 / R18-01，06-契约-D网关-v3 §9.4）。同一行业持仓权重之和超过该值即拒单；默认 40%，行业口径见 d/gate/limits.py；依据真源文件：d/config.yaml 的 desc；依据分类：doc（params_six_fields.json 真源）",
"recorded": true,
"sources": [
"state/params_lineage.json",
"accept/params.yaml",
"state/params_six_fields.json"
],
"status": "documented"
},
"editable": true,
"has_locked_value": false,
"label": "chain.max_industry_pos",
"path": "chain.max_industry_pos",
"range": [
0.1,
1.0
],
"source": "d/config.yaml",
"tier": "free",
"value": 0.4
},
{
"decision_basis": {
"decision_ref": "desc:d/config.yaml",
"label": "真源口径说明",
"quote": "desc:d/config.yaml",
"rationale": "真源取值口径说明（非 HR/DR/W 裁定）——取值口径：指令表最多 N 条（第 9 步与 Top-5 调仓粒度对齐）。按 w_capped 降序截断，被截断的记 suppressed_reason=out_of_top_n；依据真源文件：d/config.yaml 的 desc；依据分类：doc（params_six_fields.json 真源）",
"recorded": true,
"sources": [
"state/params_lineage.json",
"accept/params.yaml",
"state/params_six_fields.json"
],
"status": "documented"
},
"editable": true,
"has_locked_value": false,
"label": "chain.top_n",
"path": "chain.top_n",
"range": [
1,
20
],
"source": "d/config.yaml",
"tier": "free",
"value": 5
},
{
"decision_basis": {
"decision_ref": "契约·P0 第 25 项",
"label": "契约锁定",
"quote": "39-参数主表 #F_total（05-提示词/P-D-风控网关.md；现行值 min(所有启用的 F_i)，dry 期强制 1.0）",
"rationale": "值由契约钉死（39-参数主表 #F_total（05-提示词/P-D-风控网关.md；现行值 min(所有启用的 F_i)，dry 期强制 1.0））；契约条款 P0 第 25 项 + d/config.yaml locked=true；改这个值不是调参，是改契约口径：须先改契约条款并重走评审，台账才会跟着变",
"recorded": true,
"sources": [
"state/params_lineage.json",
"accept/params.yaml"
],
"status": "contract"
},
"editable": false,
"has_locked_value": true,
"label": "dry.f_dry_run",
"path": "dry.f_dry_run",
"range": [
true,
false
],
"source": "d/config.yaml",
"tier": "hard",
"value": false
},
{
"decision_basis": {
"decision_ref": "desc:d/config.yaml",
"label": "真源口径说明",
"quote": "desc:d/config.yaml",
"rationale": "真源取值口径说明（非 HR/DR/W 裁定）——取值口径：F 折减乘在哪一层。score=旧口径，F 乘进 S_final（会连带影响 t_low 准入）； post_cap=新口径，S_final 只含 alpha，F 在单票/总敞口截断**之后**乘到；依据真源文件：d/config.yaml 的 desc；依据分类：doc（params_six_fields.json 真源）",
"recorded": true,
"sources": [
"state/params_lineage.json",
"accept/params.yaml",
"state/params_six_fields.json"
],
"status": "documented"
},
"editable": true,
"has_locked_value": false,
"label": "dry.f_apply_mode",
"path": "dry.f_apply_mode",
"range": [
"score",
"post_cap"
],
"source": "d/config.yaml",
"tier": "free",
"value": "post_cap"
},
{
"decision_basis": {
"decision_ref": "契约·P0 第 8 项",
"label": "契约锁定",
"quote": "39-参数主表 #W_L0_L3（05-提示词/P0-公共宪法.md；现行值 0.80 / 0.40 / 0.20 / 0.10）",
"rationale": "值由契约钉死（39-参数主表 #W_L0_L3（05-提示词/P0-公共宪法.md；现行值 0.80 / 0.40 / 0.20 / 0.10））；契约条款 P0 第 8 项 + d/config.yaml locked=true；改这个值不是调参，是改契约口径：须先改契约条款并重走评审，台账才会跟着变",
"recorded": true,
"sources": [
"state/params_lineage.json",
"accept/params.yaml"
],
"status": "contract"
},
"editable": false,
"has_locked_value": true,
"label": "levels.W_L0",
"path": "levels.W_L0",
"range": [
0.0,
1.0
],
"source": "d/config.yaml",
"tier": "hard",
"value": 0.8
},
{
"decision_basis": {
"decision_ref": "契约·P0 第 8 项",
"label": "契约锁定",
"quote": "39-参数主表 #W_L0_L3（05-提示词/P0-公共宪法.md；现行值 0.80 / 0.40 / 0.20 / 0.10）",
"rationale": "值由契约钉死（39-参数主表 #W_L0_L3（05-提示词/P0-公共宪法.md；现行值 0.80 / 0.40 / 0.20 / 0.10））；契约条款 P0 第 8 项 + d/config.yaml locked=true；改这个值不是调参，是改契约口径：须先改契约条款并重走评审，台账才会跟着变",
"recorded": true,
"sources": [
"state/params_lineage.json",
"accept/params.yaml"
],
"status": "contract"
},
"editable": false,
"has_locked_value": true,
"label": "levels.W_L1",
"path": "levels.W_L1",
"range": [
0.0,
1.0
],
"source": "d/config.yaml",
"tier": "hard",
"value": 0.4
},
{
"decision_basis": {
"decision_ref": "契约·P0 第 8 项",
"label": "契约锁定",
"quote": "39-参数主表 #W_L0_L3（05-提示词/P0-公共宪法.md；现行值 0.80 / 0.40 / 0.20 / 0.10）",
"rationale": "值由契约钉死（39-参数主表 #W_L0_L3（05-提示词/P0-公共宪法.md；现行值 0.80 / 0.40 / 0.20 / 0.10））；契约条款 P0 第 8 项 + d/config.yaml locked=true；改这个值不是调参，是改契约口径：须先改契约条款并重走评审，台账才会跟着变",
"recorded": true,
"sources": [
"state/params_lineage.json",
"accept/params.yaml"
],
"status": "contract"
},
"editable": false,
"has_locked_value": true,
"label": "levels.W_L2",
"path": "levels.W_L2",
"range": [
0.0,
1.0
],
"source": "d/config.yaml",
"tier": "hard",
"value": 0.2
},
{
"decision_basis": {
"decision_ref": "契约·P0 第 8 项",
"label": "契约锁定",
"quote": "39-参数主表 #W_L0_L3（05-提示词/P0-公共宪法.md；现行值 0.80 / 0.40 / 0.20 / 0.10）",
"rationale": "值由契约钉死（39-参数主表 #W_L0_L3（05-提示词/P0-公共宪法.md；现行值 0.80 / 0.40 / 0.20 / 0.10））；契约条款 P0 第 8 项 + d/config.yaml locked=true；改这个值不是调参，是改契约口径：须先改契约条款并重走评审，台账才会跟着变",
"recorded": true,
"sources": [
"state/params_lineage.json",
"accept/params.yaml"
],
"status": "contract"
},
"editable": false,
"has_locked_value": true,
"label": "levels.W_L3",
"path": "levels.W_L3",
"range": [
0.0,
1.0
],
"source": "d/config.yaml",
"tier": "hard",
"value": 0.1
},
{
"decision_basis": {
"decision_ref": "HR-15",
"label": "裁定",
"quote": "enforce_monotone 改为 True 才校验",
"rationale": "HR-15 裁定开关语义改为「True 才校验」，默认 False 由此而来；裁定原文：「enforce_monotone 改为 True 才校验」",
"recorded": true,
"sources": [
"state/params_lineage.json",
"accept/params.yaml"
],
"status": "ruling"
},
"editable": true,
"has_locked_value": false,
"label": "levels.enforce_monotone",
"path": "levels.enforce_monotone",
"range": [
true,
false
],
"source": "d/config.yaml",
"tier": "free",
"value": true
},
{
"decision_basis": {
"decision_ref": "desc:d/config.yaml",
"label": "真源口径说明",
"quote": "desc:d/config.yaml",
"rationale": "真源取值口径说明（非 HR/DR/W 裁定）——取值口径：衰减天数口径。natural_day = 自然日（含周末长假，国庆后首日 0.9^7≈0.478）；与 events/resolve.py 一致；依据真源文件：d/config.yaml 的 desc；依据分类：doc（params_six_fields.json 真源）",
"recorded": true,
"sources": [
"state/params_lineage.json",
"accept/params.yaml",
"state/params_six_fields.json"
],
"status": "documented"
},
"editable": true,
"has_locked_value": false,
"label": "events.decay_unit",
"path": "events.decay_unit",
"range": [
"natural_day",
"trading_day"
],
"source": "d/config.yaml",
"tier": "free",
"value": "natural_day"
},
{
"decision_basis": {
"decision_ref": "契约·P0 第 18 项",
"label": "契约锁定",
"quote": "P0-公共宪法 §2 第 18 项",
"rationale": "值由契约钉死（P0-公共宪法 §2 第 18 项）；契约条款 P0 第 18 项 + d/config.yaml locked=true；改这个值不是调参，是改契约口径：须先改契约条款并重走评审，台账才会跟着变",
"recorded": true,
"sources": [
"state/params_lineage.json",
"accept/params.yaml"
],
"status": "contract"
},
"editable": false,
"has_locked_value": true,
"label": "events.cap_ratio",
"path": "events.cap_ratio",
"range": [
1.0,
2.0
],
"source": "d/config.yaml",
"tier": "hard",
"value": 1.2
},
{
"decision_basis": {
"decision_ref": "契约·P0 第 18 项",
"label": "契约锁定",
"quote": "desc:d/config.yaml",
"rationale": "值由契约钉死（desc:d/config.yaml）；契约条款 P0 第 18 项 + d/config.yaml locked=true；改这个值不是调参，是改契约口径：须先改契约条款并重走评审，台账才会跟着变",
"recorded": true,
"sources": [
"state/params_lineage.json",
"accept/params.yaml"
],
"status": "contract"
},
"editable": false,
"has_locked_value": true,
"label": "events.recur_base",
"path": "events.recur_base",
"range": [
0.5,
1.0
],
"source": "d/config.yaml",
"tier": "hard",
"value": 0.8
},
{
"decision_basis": {
"decision_ref": "契约·P0 第 18 项",
"label": "契约锁定",
"quote": "desc:d/config.yaml",
"rationale": "值由契约钉死（desc:d/config.yaml）；契约条款 P0 第 18 项 + d/config.yaml locked=true；改这个值不是调参，是改契约口径：须先改契约条款并重走评审，台账才会跟着变",
"recorded": true,
"sources": [
"state/params_lineage.json",
"accept/params.yaml"
],
"status": "contract"
},
"editable": false,
"has_locked_value": true,
"label": "events.daily_base",
"path": "events.daily_base",
"range": [
0.5,
1.0
],
"source": "d/config.yaml",
"tier": "hard",
"value": 0.9
},
{
"decision_basis": {
"decision_ref": "HR-15",
"label": "裁定",
"quote": "events.w_min 在事件权重计算后加下限钳制",
"rationale": "HR-15 裁定 w_min 的语义是「计算后钳制 max(w,w_min)」，值随该语义落地；裁定原文：「events.w_min 在事件权重计算后加下限钳制」",
"recorded": true,
"sources": [
"state/params_lineage.json",
"accept/params.yaml"
],
"status": "ruling"
},
"editable": true,
"has_locked_value": false,
"label": "events.w_min",
"path": "events.w_min",
"range": [
0.0,
1.0
],
"source": "d/config.yaml",
"tier": "free",
"value": 0.0
},
{
"decision_basis": {
"decision_ref": "desc:d/config.yaml",
"label": "真源口径说明",
"quote": "desc:d/config.yaml",
"rationale": "真源取值口径说明（非 HR/DR/W 裁定）——取值口径：S₀ 来源。upstream = 读 A/B/C 信号表（scores.csv）；proxy_momentum_rank = 用动量横截面分位占位。占位会写进 scores 的 s0_source；依据真源文件：d/config.yaml 的 desc；依据分类：doc（params_six_fields.json 真源）",
"recorded": true,
"sources": [
"state/params_lineage.json",
"accept/params.yaml",
"state/params_six_fields.json"
],
"status": "documented"
},
"editable": true,
"has_locked_value": false,
"label": "signal.source",
"path": "signal.source",
"range": [
"upstream",
"proxy_momentum_rank"
],
"source": "d/config.yaml",
"tier": "free",
"value": "proxy_momentum_rank"
},
{
"decision_basis": {
"decision_ref": "desc:d/config.yaml",
"label": "真源口径说明",
"quote": "desc:d/config.yaml",
"rationale": "真源取值口径说明（非 HR/DR/W 裁定）——取值口径：占位 S₀ 的动量窗口（交易日）：adj_close_t / adj_close_(t-N) − 1 的横截面百分位；依据真源文件：d/config.yaml 的 desc；依据分类：doc（params_six_fields.json 真源）",
"recorded": true,
"sources": [
"state/params_lineage.json",
"accept/params.yaml",
"state/params_six_fields.json"
],
"status": "documented"
},
"editable": true,
"has_locked_value": false,
"label": "signal.momentum_window",
"path": "signal.momentum_window",
"range": [
5,
120
],
"source": "d/config.yaml",
"tier": "free",
"value": 20
},
{
"decision_basis": {
"decision_ref": "P0-公共宪法 §2 第 16 项",
"label": "真源口径说明",
"quote": "P0-公共宪法 §2 第 16 项",
"rationale": "真源取值口径说明（非 HR/DR/W 裁定）——取值口径：ETF 池类别过滤（P0 第 16 项：宽基 + 行业主题）。跨境/QDII 已从 data/etf_list.parquet 删行，不设开关（老板 HR-07：不是过滤，是不碰）；依据契约条款：P0-公共宪法 §2 第 16 项；依据分类：constitution（params_six_fields.json 真源）",
"recorded": true,
"sources": [
"state/params_lineage.json",
"accept/params.yaml",
"state/params_six_fields.json"
],
"status": "documented"
},
"editable": true,
"has_locked_value": false,
"label": "signal.pool_category",
"path": "signal.pool_category",
"range": [
"股票",
"全部"
],
"source": "d/config.yaml",
"tier": "free",
"value": "股票"
},
{
"decision_basis": {
"decision_ref": "desc:d/config.yaml",
"label": "真源口径说明",
"quote": "desc:d/config.yaml",
"rationale": "真源取值口径说明（非 HR/DR/W 裁定）——取值口径：计算占位 S₀ 所需最小历史条数；不足 → S₀=NULL 并从池中剔除（不编造）；依据真源文件：d/config.yaml 的 desc；依据分类：doc（params_six_fields.json 真源）",
"recorded": true,
"sources": [
"state/params_lineage.json",
"accept/params.yaml",
"state/params_six_fields.json"
],
"status": "documented"
},
"editable": true,
"has_locked_value": false,
"label": "signal.min_history",
"path": "signal.min_history",
"range": [
5,
260
],
"source": "d/config.yaml",
"tier": "free",
"value": 21
},
{
"decision_basis": {
"decision_ref": "desc:d/config.yaml",
"label": "真源口径说明",
"quote": "desc:d/config.yaml",
"rationale": "真源取值口径说明（非 HR/DR/W 裁定）——取值口径：观察名单来源。none = 无名单 → watch=1.0、block_buy=false（黑名单永不清仓）；依据真源文件：d/config.yaml 的 desc；依据分类：doc（params_six_fields.json 真源）",
"recorded": true,
"sources": [
"state/params_lineage.json",
"accept/params.yaml",
"state/params_six_fields.json"
],
"status": "documented"
},
"editable": true,
"has_locked_value": false,
"label": "watchlist.source",
"path": "watchlist.source",
"range": [
"none",
"d/out/watchlist.csv"
],
"source": "d/config.yaml",
"tier": "free",
"value": "none"
},
{
"decision_basis": {
"decision_ref": "desc:d/config.yaml",
"label": "真源口径说明",
"quote": "desc:d/config.yaml",
"rationale": "真源取值口径说明（非 HR/DR/W 裁定）——取值口径：观察名单折减系数（第 3 步 WatchList_coeff，1.0 / 0.5）。黑名单走 blacklist_block_buy，不折减分数；依据真源文件：d/config.yaml 的 desc；依据分类：doc（params_six_fields.json 真源）",
"recorded": true,
"sources": [
"state/params_lineage.json",
"accept/params.yaml",
"state/params_six_fields.json"
],
"status": "documented"
},
"editable": true,
"has_locked_value": false,
"label": "watchlist.watch_coeff",
"path": "watchlist.watch_coeff",
"range": [
0.0,
1.0
],
"source": "d/config.yaml",
"tier": "free",
"value": 0.5
},
{
"decision_basis": {
"decision_ref": "HR-15",
"label": "裁定",
"quote": "改为读 cfg['watchlist']['blacklist_block_buy'|'blacklist_force_liquidate']['default']",
"rationale": "HR-15 裁定该开关不再写死、改读 config 默认值；裁定原文：「改为读 cfg['watchlist']['blacklist_block_buy'|'blacklist_force_liquidate']['default']」",
"recorded": true,
"sources": [
"state/params_lineage.json",
"accept/params.yaml"
],
"status": "ruling"
},
"editable": true,
"has_locked_value": false,
"label": "watchlist.blacklist_block_buy",
"path": "watchlist.blacklist_block_buy",
"range": [
true,
false
],
"source": "d/config.yaml",
"tier": "free",
"value": true
},
{
"decision_basis": {
"decision_ref": "HR-15",
"label": "裁定",
"quote": "改为读 cfg['watchlist']['blacklist_block_buy'|'blacklist_force_liquidate']['default']",
"rationale": "HR-15 裁定该开关不再写死、改读 config 默认值（HR-30 只推迟了它的验证，不改取值）；裁定原文：「改为读 cfg['watchlist']['blacklist_block_buy'|'blacklist_force_liquidate']['default']」",
"recorded": true,
"sources": [
"state/params_lineage.json",
"accept/params.yaml"
],
"status": "ruling"
},
"editable": true,
"has_locked_value": false,
"label": "watchlist.blacklist_force_liquidate",
"path": "watchlist.blacklist_force_liquidate",
"range": [
true,
false
],
"source": "d/config.yaml",
"tier": "free",
"value": false
},
{
"decision_basis": {
"decision_ref": "desc:d/config.yaml",
"label": "真源口径说明",
"quote": "desc:d/config.yaml",
"rationale": "真源取值口径说明（非 HR/DR/W 裁定）——取值口径：策略健康度 H_strategy（第 6b 步乘入，**不进 S_final**）。W6 策略健康度未接，1.0 = 中性不折减；接上后按 W6 证据下调，禁止拍脑袋；依据真源文件：d/config.yaml 的 desc；依据分类：doc（params_six_fields.json 真源）",
"recorded": true,
"sources": [
"state/params_lineage.json",
"accept/params.yaml",
"state/params_six_fields.json"
],
"status": "documented"
},
"editable": true,
"has_locked_value": false,
"label": "health.h_strategy",
"path": "health.h_strategy",
"range": [
0.0,
1.0
],
"source": "d/config.yaml",
"tier": "free",
"value": 1.0
},
{
"decision_basis": {
"decision_ref": "desc:d/config.yaml",
"label": "真源口径说明",
"quote": "desc:d/config.yaml",
"rationale": "真源取值口径说明（非 HR/DR/W 裁定）——取值口径：择时健康度 H_regime（第 6b 步乘入）。W6 未接，1.0 = 中性占位；依据真源文件：d/config.yaml 的 desc；依据分类：doc（params_six_fields.json 真源）",
"recorded": true,
"sources": [
"state/params_lineage.json",
"accept/params.yaml",
"state/params_six_fields.json"
],
"status": "documented"
},
"editable": true,
"has_locked_value": false,
"label": "health.h_regime",
"path": "health.h_regime",
"range": [
0.0,
1.0
],
"source": "d/config.yaml",
"tier": "free",
"value": 1.0
},
{
"decision_basis": {
"decision_ref": "39-参数主表 #F_total（05-提示词/P-D-风控网关.md；现行值 min(所有启用的 F_i)，dry 期强制 1.0）；P-D-风控网关 §八；契约 §八",
"label": "真源口径说明",
"quote": "39-参数主表 #F_total（05-提示词/P-D-风控网关.md；现行值 min(所有启用的 F_i)，dry 期强制 1.0）；P-D-风控网关 §八；契约 §八",
"rationale": "真源取值口径说明（非 HR/DR/W 裁定）——取值口径：F_total 合成规则。**硬锁 min**，禁止连乘、禁止按顺序截断、禁止设下限（P-D §八 第 2 条）；依据契约条款：39-参数主表 #F_total（05-提示词/P-D-风控网关.md；现行值 min(所有启用的 F_i)，dry 期强制 1.0）；P-D-风控网关 §八；契约 §八；依据分类：master（params_six_fields.json 真源）",
"recorded": true,
"sources": [
"state/params_lineage.json",
"accept/params.yaml",
"state/params_six_fields.json"
],
"status": "documented"
},
"editable": true,
"has_locked_value": false,
"label": "f_factors.total_rule",
"path": "f_factors.total_rule",
"range": [
"min"
],
"source": "d/config.yaml",
"tier": "free",
"value": "min"
},
{
"decision_basis": {
"decision_ref": "desc:d/config.yaml",
"label": "真源口径说明",
"quote": "desc:d/config.yaml",
"rationale": "真源取值口径说明（非 HR/DR/W 裁定）——取值口径：F 因子每日结果路径（compute.py 产出），scores 从这里取当日 f_total / f_raw；依据真源文件：d/config.yaml 的 desc；依据分类：doc（params_six_fields.json 真源）",
"recorded": true,
"sources": [
"state/params_lineage.json",
"accept/params.yaml",
"state/params_six_fields.json"
],
"status": "documented"
},
"editable": true,
"has_locked_value": false,
"label": "f_factors.f_daily_path",
"path": "f_factors.f_daily_path",
"range": [
"d/out/f_daily.parquet"
],
"source": "d/config.yaml",
"tier": "free",
"value": "d/out/f_daily.parquet"
},
{
"decision_basis": {
"decision_ref": "desc:d/config.yaml",
"label": "真源口径说明",
"quote": "desc:d/config.yaml",
"rationale": "真源取值口径说明（非 HR/DR/W 裁定）——取值口径：f_daily 输出多少交易日。**临时值 300**（够 250 日分位 + 50 缓冲）；全历史（约 1900 日）另行作为独立后台任务，不应改这里来跑全量；依据真源文件：d/config.yaml 的 desc；依据分类：doc（params_six_fields.json 真源）",
"recorded": true,
"sources": [
"state/params_lineage.json",
"accept/params.yaml",
"state/params_six_fields.json"
],
"status": "documented"
},
"editable": true,
"has_locked_value": false,
"label": "f_factors.daily_days",
"path": "f_factors.daily_days",
"range": [
60,
3000
],
"source": "d/config.yaml",
"tier": "free",
"value": 300
},
{
"decision_basis": {
"decision_ref": "契约·P-D §五",
"label": "契约锁定",
"quote": "desc:d/config.yaml",
"rationale": "值由契约钉死（desc:d/config.yaml）；契约条款 P-D §五 + d/config.yaml locked=true；改这个值不是调参，是改契约口径：须先改契约条款并重走评审，台账才会跟着变",
"recorded": true,
"sources": [
"state/params_lineage.json",
"accept/params.yaml"
],
"status": "contract"
},
"editable": false,
"has_locked_value": true,
"label": "anomaly.z_window",
"path": "anomaly.z_window",
"range": [
20,
250
],
"source": "d/config.yaml",
"tier": "hard",
"value": 60
},
{
"decision_basis": {
"decision_ref": "desc:d/config.yaml",
"label": "真源口径说明",
"quote": "desc:d/config.yaml",
"rationale": "真源取值口径说明（非 HR/DR/W 裁定）——取值口径：|z| ≥ 此值 → 触发 single（单日突变）。**触发阈值**：dry 期可用真实序列校准误报率；依据真源文件：d/config.yaml 的 desc；依据分类：doc（params_six_fields.json 真源）",
"recorded": true,
"sources": [
"state/params_lineage.json",
"accept/params.yaml",
"state/params_six_fields.json"
],
"status": "documented"
},
"editable": true,
"has_locked_value": false,
"label": "anomaly.z_threshold",
"path": "anomaly.z_threshold",
"range": [
1.5,
10.0
],
"source": "d/config.yaml",
"tier": "free",
"value": 3.0
},
{
"decision_basis": {
"decision_ref": "契约·P-D §五",
"label": "契约锁定",
"quote": "desc:d/config.yaml",
"rationale": "值由契约钉死（desc:d/config.yaml）；契约条款 P-D §五 + d/config.yaml locked=true；改这个值不是调参，是改契约口径：须先改契约条款并重走评审，台账才会跟着变",
"recorded": true,
"sources": [
"state/params_lineage.json",
"accept/params.yaml"
],
"status": "contract"
},
"editable": false,
"has_locked_value": true,
"label": "anomaly.cusum_k",
"path": "anomaly.cusum_k",
"range": [
0.0,
3.0
],
"source": "d/config.yaml",
"tier": "hard",
"value": 0.5
},
{
"decision_basis": {
"decision_ref": "desc:d/config.yaml",
"label": "真源口径说明",
"quote": "desc:d/config.yaml",
"rationale": "真源取值口径说明（非 HR/DR/W 裁定）——取值口径：CUSUM ≥ 此值 → 触发 cusum（持续漂移）。**触发阈值**（公式原值），dry 期可校准；依据真源文件：d/config.yaml 的 desc；依据分类：doc（params_six_fields.json 真源）",
"recorded": true,
"sources": [
"state/params_lineage.json",
"accept/params.yaml",
"state/params_six_fields.json"
],
"status": "documented"
},
"editable": true,
"has_locked_value": false,
"label": "anomaly.cusum_h",
"path": "anomaly.cusum_h",
"range": [
1.0,
20.0
],
"source": "d/config.yaml",
"tier": "free",
"value": 4.0
},
{
"decision_basis": {
"decision_ref": "契约·P-D §五",
"label": "契约锁定",
"quote": "desc:d/config.yaml",
"rationale": "值由契约钉死（desc:d/config.yaml）；契约条款 P-D §五 + d/config.yaml locked=true；改这个值不是调参，是改契约口径：须先改契约条款并重走评审，台账才会跟着变",
"recorded": true,
"sources": [
"state/params_lineage.json",
"accept/params.yaml"
],
"status": "contract"
},
"editable": false,
"has_locked_value": true,
"label": "anomaly.drift_n",
"path": "anomaly.drift_n",
"range": [
5,
120
],
"source": "d/config.yaml",
"tier": "hard",
"value": 20
},
{
"decision_basis": {
"decision_ref": "desc:d/config.yaml",
"label": "真源口径说明",
"quote": "desc:d/config.yaml",
"rationale": "真源取值口径说明（非 HR/DR/W 裁定）——取值口径：N 日累积 ≥ 此值 → 触发 drift。**触发阈值**，dry 期可校准；依据真源文件：d/config.yaml 的 desc；依据分类：doc（params_six_fields.json 真源）",
"recorded": true,
"sources": [
"state/params_lineage.json",
"accept/params.yaml",
"state/params_six_fields.json"
],
"status": "documented"
},
"editable": true,
"has_locked_value": false,
"label": "anomaly.drift_threshold",
"path": "anomaly.drift_threshold",
"range": [
1.5,
10.0
],
"source": "d/config.yaml",
"tier": "free",
"value": 3.0
},
{
"decision_basis": {
"decision_ref": "P0-公共宪法 §2 第 22 项",
"label": "真源口径说明",
"quote": "P0-公共宪法 §2 第 22 项",
"rationale": "真源取值口径说明（非 HR/DR/W 裁定）——取值口径：快档 tracking 天数（P0 第 22 项）：原油/商品期货、北向、涨跌家数、热点情绪、全市场成交额；依据契约条款：P0-公共宪法 §2 第 22 项；依据分类：constitution（params_six_fields.json 真源）",
"recorded": true,
"sources": [
"state/params_lineage.json",
"accept/params.yaml",
"state/params_six_fields.json"
],
"status": "documented"
},
"editable": true,
"has_locked_value": false,
"label": "anomaly.tracking_fast",
"path": "anomaly.tracking_fast",
"range": [
1,
60
],
"source": "d/config.yaml",
"tier": "free",
"value": 3
},
{
"decision_basis": {
"decision_ref": "desc:d/config.yaml",
"label": "真源口径说明",
"quote": "desc:d/config.yaml",
"rationale": "真源取值口径说明（非 HR/DR/W 裁定）——取值口径：中档 tracking 天数：VIX/期权 IV、新闻密度、ETF 份额、基差、ETF 成交额；依据真源文件：d/config.yaml 的 desc；依据分类：doc（params_six_fields.json 真源）",
"recorded": true,
"sources": [
"state/params_lineage.json",
"accept/params.yaml",
"state/params_six_fields.json"
],
"status": "documented"
},
"editable": true,
"has_locked_value": false,
"label": "anomaly.tracking_mid",
"path": "anomaly.tracking_mid",
"range": [
1,
60
],
"source": "d/config.yaml",
"tier": "free",
"value": 5
},
{
"decision_basis": {
"decision_ref": "desc:d/config.yaml",
"label": "真源口径说明",
"quote": "desc:d/config.yaml",
"rationale": "真源取值口径说明（非 HR/DR/W 裁定）——取值口径：慢档 tracking 天数：汇率、10Y 国债、DR007、信用利差、指数估值；依据真源文件：d/config.yaml 的 desc；依据分类：doc（params_six_fields.json 真源）",
"recorded": true,
"sources": [
"state/params_lineage.json",
"accept/params.yaml",
"state/params_six_fields.json"
],
"status": "documented"
},
"editable": true,
"has_locked_value": false,
"label": "anomaly.tracking_slow",
"path": "anomaly.tracking_slow",
"range": [
1,
60
],
"source": "d/config.yaml",
"tier": "free",
"value": 10
},
{
"decision_basis": {
"decision_ref": "desc:d/config.yaml",
"label": "真源口径说明",
"quote": "desc:d/config.yaml",
"rationale": "真源取值口径说明（非 HR/DR/W 裁定）——取值口径：极慢档 tracking 天数：社融、PMI、LPR、季报；依据真源文件：d/config.yaml 的 desc；依据分类：doc（params_six_fields.json 真源）",
"recorded": true,
"sources": [
"state/params_lineage.json",
"accept/params.yaml",
"state/params_six_fields.json"
],
"status": "documented"
},
"editable": true,
"has_locked_value": false,
"label": "anomaly.tracking_very_slow",
"path": "anomaly.tracking_very_slow",
"range": [
1,
60
],
"source": "d/config.yaml",
"tier": "free",
"value": 20
},
{
"decision_basis": {
"decision_ref": "HR-15",
"label": "裁定",
"quote": "anomaly.sources_registry 改读 config（默认 34 源 vs 指到探测文件 1 源）",
"rationale": "HR-15 裁定改读 config，34 源是裁定里写明的默认值；裁定原文：「anomaly.sources_registry 改读 config（默认 34 源 vs 指到探测文件 1 源）」",
"recorded": true,
"sources": [
"state/params_lineage.json",
"accept/params.yaml"
],
"status": "ruling"
},
"editable": true,
"has_locked_value": false,
"label": "anomaly.sources_registry",
"path": "anomaly.sources_registry",
"range": [
"d/sources/registry.yaml"
],
"source": "d/config.yaml",
"tier": "free",
"value": "d/sources/registry.yaml"
},
{
"decision_basis": {
"decision_ref": "desc:d/config.yaml",
"label": "真源口径说明",
"quote": "desc:d/config.yaml",
"rationale": "真源取值口径说明（非 HR/DR/W 裁定）——取值口径：ETF 日线数据源（基础）。正式集到 2023-12-29（712,503 行）；as_of 超出时 trading_dates 自动切 full_archive（到 2026-11-13），当日仍缺再由；依据真源文件：d/config.yaml 的 desc；依据分类：doc（params_six_fields.json 真源）",
"recorded": true,
"sources": [
"state/params_lineage.json",
"accept/params.yaml",
"state/params_six_fields.json"
],
"status": "documented"
},
"editable": true,
"has_locked_value": false,
"label": "data.etf_daily_path",
"path": "data.etf_daily_path",
"range": [
"data/etf_daily.parquet",
"data/etf_daily_full_archive.parquet"
],
"source": "d/config.yaml",
"tier": "free",
"value": "data/etf_daily.parquet"
},
{
"decision_basis": {
"decision_ref": "P0-公共宪法 §0",
"label": "真源口径说明",
"quote": "P0-公共宪法 §0",
"rationale": "真源取值口径说明（非 HR/DR/W 裁定）——取值口径：产物目录（相对 quant/）。所有产物必须写在工作根内（P0 §0 第 4 条）；依据契约条款：P0-公共宪法 §0；依据分类：constitution（params_six_fields.json 真源）",
"recorded": true,
"sources": [
"state/params_lineage.json",
"accept/params.yaml",
"state/params_six_fields.json"
],
"status": "documented"
},
"editable": true,
"has_locked_value": false,
"label": "io.out_dir",
"path": "io.out_dir",
"range": [
"d/out"
],
"source": "d/config.yaml",
"tier": "free",
"value": "d/out"
},
{
"decision_basis": {
"decision_ref": "desc:d/config.yaml",
"label": "真源口径说明",
"quote": "desc:d/config.yaml",
"rationale": "真源取值口径说明（非 HR/DR/W 裁定）——取值口径：分值文件前缀 → scores_YYYYMMDD.parquet；依据真源文件：d/config.yaml 的 desc；依据分类：doc（params_six_fields.json 真源）",
"recorded": true,
"sources": [
"state/params_lineage.json",
"accept/params.yaml",
"state/params_six_fields.json"
],
"status": "documented"
},
"editable": true,
"has_locked_value": false,
"label": "io.scores_prefix",
"path": "io.scores_prefix",
"range": [
"scores_"
],
"source": "d/config.yaml",
"tier": "free",
"value": "scores_"
},
{
"decision_basis": {
"decision_ref": "desc:d/config.yaml",
"label": "真源口径说明",
"quote": "desc:d/config.yaml",
"rationale": "真源取值口径说明（非 HR/DR/W 裁定）——取值口径：指令表前缀 → orders_YYYYMMDD.csv；依据真源文件：d/config.yaml 的 desc；依据分类：doc（params_six_fields.json 真源）",
"recorded": true,
"sources": [
"state/params_lineage.json",
"accept/params.yaml",
"state/params_six_fields.json"
],
"status": "documented"
},
"editable": true,
"has_locked_value": false,
"label": "io.orders_prefix",
"path": "io.orders_prefix",
"range": [
"orders_"
],
"source": "d/config.yaml",
"tier": "free",
"value": "orders_"
},
{
"decision_basis": {
"decision_ref": "desc:d/config.yaml",
"label": "真源口径说明",
"quote": "desc:d/config.yaml",
"rationale": "真源取值口径说明（非 HR/DR/W 裁定）——取值口径：告警文件前缀 → alerts_YYYYMMDD.json；依据真源文件：d/config.yaml 的 desc；依据分类：doc（params_six_fields.json 真源）",
"recorded": true,
"sources": [
"state/params_lineage.json",
"accept/params.yaml",
"state/params_six_fields.json"
],
"status": "documented"
},
"editable": true,
"has_locked_value": false,
"label": "io.alerts_prefix",
"path": "io.alerts_prefix",
"range": [
"alerts_"
],
"source": "d/config.yaml",
"tier": "free",
"value": "alerts_"
},
{
"decision_basis": {
"decision_ref": "契约·P0（参数表 desc 提到 P0，未标具体项号）",
"label": "契约锁定",
"quote": "desc:d/config.yaml",
"rationale": "值由契约钉死（desc:d/config.yaml）；契约条款 P0（参数表 desc 提到 P0，未标具体项号） + d/config.yaml locked=true；改这个值不是调参，是改契约口径：须先改契约条款并重走评审，台账才会跟着变",
"recorded": true,
"sources": [
"state/params_lineage.json",
"accept/params.yaml"
],
"status": "contract"
},
"editable": false,
"has_locked_value": true,
"label": "cost.COMMISSION_RATE",
"path": "cost.COMMISSION_RATE",
"range": [
0.0,
0.01
],
"source": "d/config.yaml",
"tier": "hard",
"value": 0.0003
},
{
"decision_basis": {
"decision_ref": "契约·P0（参数表 desc 提到 P0，未标具体项号）",
"label": "契约锁定",
"quote": "desc:d/config.yaml",
"rationale": "值由契约钉死（desc:d/config.yaml）；契约条款 P0（参数表 desc 提到 P0，未标具体项号） + d/config.yaml locked=true；改这个值不是调参，是改契约口径：须先改契约条款并重走评审，台账才会跟着变",
"recorded": true,
"sources": [
"state/params_lineage.json",
"accept/params.yaml"
],
"status": "contract"
},
"editable": false,
"has_locked_value": true,
"label": "cost.SLIPPAGE_TICKS",
"path": "cost.SLIPPAGE_TICKS",
"range": [
0,
10
],
"source": "d/config.yaml",
"tier": "hard",
"value": 1
},
{
"decision_basis": {
"decision_ref": "契约·P0（参数表 desc 提到 P0，未标具体项号）",
"label": "契约锁定",
"quote": "desc:d/config.yaml",
"rationale": "值由契约钉死（desc:d/config.yaml）；契约条款 P0（参数表 desc 提到 P0，未标具体项号） + d/config.yaml locked=true；改这个值不是调参，是改契约口径：须先改契约条款并重走评审，台账才会跟着变",
"recorded": true,
"sources": [
"state/params_lineage.json",
"accept/params.yaml"
],
"status": "contract"
},
"editable": false,
"has_locked_value": true,
"label": "cost.MIN_COMMISSION",
"path": "cost.MIN_COMMISSION",
"range": [
0.0,
50.0
],
"source": "d/config.yaml",
"tier": "hard",
"value": 5.0
},
{
"decision_basis": {
"decision_ref": "契约·P0（参数表 desc 提到 P0，未标具体项号）",
"label": "契约锁定",
"quote": "契约 §五",
"rationale": "值由契约钉死（契约 §五）；契约条款 P0（参数表 desc 提到 P0，未标具体项号） + d/config.yaml locked=true；改这个值不是调参，是改契约口径：须先改契约条款并重走评审，台账才会跟着变",
"recorded": true,
"sources": [
"state/params_lineage.json",
"accept/params.yaml"
],
"status": "contract"
},
"editable": false,
"has_locked_value": true,
"label": "cost.INIT_CAPITAL",
"path": "cost.INIT_CAPITAL",
"range": [
10000.0,
100000000.0
],
"source": "d/config.yaml",
"tier": "hard",
"value": 100000.0
},
{
"decision_basis": {
"decision_ref": "desc:d/f/registry.yaml",
"label": "真源口径说明",
"quote": "desc:d/f/registry.yaml",
"rationale": "真源取值口径说明（非 HR/DR/W 裁定）——取值口径：两市成交额 250 日分位低于此值 → M1 地量；依据真源文件：d/f/registry.yaml 的 desc；依据分类：doc（params_six_fields.json 真源）",
"recorded": true,
"sources": [
"state/params_lineage.json",
"accept/params.yaml",
"state/params_six_fields.json"
],
"status": "documented"
},
"editable": false,
"has_locked_value": false,
"label": "f.F_volume.vol_pct",
"path": "f.F_volume.vol_pct",
"range": [
0.05,
0.4
],
"source": "d/f/registry.yaml",
"tier": "soft",
"value": 0.2
},
{
"decision_basis": {
"decision_ref": "desc:d/f/registry.yaml",
"label": "真源口径说明",
"quote": "desc:d/f/registry.yaml",
"rationale": "真源取值口径说明（非 HR/DR/W 裁定）——取值口径：5 日均 ÷ 20 日均 − 1 低于此值 → M2 缩量；依据真源文件：d/f/registry.yaml 的 desc；依据分类：doc（params_six_fields.json 真源）",
"recorded": true,
"sources": [
"state/params_lineage.json",
"accept/params.yaml",
"state/params_six_fields.json"
],
"status": "documented"
},
"editable": false,
"has_locked_value": false,
"label": "f.F_volume.vol_drop",
"path": "f.F_volume.vol_drop",
"range": [
-0.6,
-0.1
],
"source": "d/f/registry.yaml",
"tier": "soft",
"value": -0.3
},
{
"decision_basis": {
"decision_ref": "desc:d/f/registry.yaml",
"label": "真源口径说明",
"quote": "desc:d/f/registry.yaml",
"rationale": "真源取值口径说明（非 HR/DR/W 裁定）——取值口径：成交额 +20% 且 指数 20 日 < 0 → M3 背离；依据真源文件：d/f/registry.yaml 的 desc；依据分类：doc（params_six_fields.json 真源）",
"recorded": true,
"sources": [
"state/params_lineage.json",
"accept/params.yaml",
"state/params_six_fields.json"
],
"status": "documented"
},
"editable": false,
"has_locked_value": false,
"label": "f.F_volume.vol_diverge",
"path": "f.F_volume.vol_diverge",
"range": [
0.1,
0.5
],
"source": "d/f/registry.yaml",
"tier": "soft",
"value": 0.2
},
{
"decision_basis": {
"decision_ref": "desc:d/f/registry.yaml",
"label": "真源口径说明",
"quote": "desc:d/f/registry.yaml",
"rationale": "真源取值口径说明（非 HR/DR/W 裁定）——取值口径：分位高于此值 且 指数 5 日 <−3% → M4 极端；依据真源文件：d/f/registry.yaml 的 desc；依据分类：doc（params_six_fields.json 真源）",
"recorded": true,
"sources": [
"state/params_lineage.json",
"accept/params.yaml",
"state/params_six_fields.json"
],
"status": "documented"
},
"editable": false,
"has_locked_value": false,
"label": "f.F_volume.vol_panic_pct",
"path": "f.F_volume.vol_panic_pct",
"range": [
0.9,
0.99
],
"source": "d/f/registry.yaml",
"tier": "soft",
"value": 0.97
},
{
"decision_basis": {
"decision_ref": "desc:d/f/registry.yaml",
"label": "真源口径说明",
"quote": "desc:d/f/registry.yaml",
"rationale": "真源取值口径说明（非 HR/DR/W 裁定）——取值口径：M4 的指数 5 日跌幅阈值；依据真源文件：d/f/registry.yaml 的 desc；依据分类：doc（params_six_fields.json 真源）",
"recorded": true,
"sources": [
"state/params_lineage.json",
"accept/params.yaml",
"state/params_six_fields.json"
],
"status": "documented"
},
"editable": false,
"has_locked_value": false,
"label": "f.F_volume.vol_panic_drop",
"path": "f.F_volume.vol_panic_drop",
"range": [
-0.08,
-0.01
],
"source": "d/f/registry.yaml",
"tier": "soft",
"value": -0.03
},
{
"decision_basis": {
"decision_ref": "desc:d/f/registry.yaml",
"label": "真源口径说明",
"quote": "desc:d/f/registry.yaml",
"rationale": "真源取值口径说明（非 HR/DR/W 裁定）——取值口径：5 日涨跌家数比（涨÷跌）均值低于此值；依据真源文件：d/f/registry.yaml 的 desc；依据分类：doc（params_six_fields.json 真源）",
"recorded": true,
"sources": [
"state/params_lineage.json",
"accept/params.yaml",
"state/params_six_fields.json"
],
"status": "documented"
},
"editable": false,
"has_locked_value": false,
"label": "f.F_breadth.breadth_ratio",
"path": "f.F_breadth.breadth_ratio",
"range": [
0.2,
0.8
],
"source": "d/f/registry.yaml",
"tier": "soft",
"value": 0.5
},
{
"decision_basis": {
"decision_ref": "desc:d/f/registry.yaml",
"label": "真源口径说明",
"quote": "desc:d/f/registry.yaml",
"rationale": "真源取值口径说明（非 HR/DR/W 裁定）——取值口径：全市场涨停家数低于此值；依据真源文件：d/f/registry.yaml 的 desc；依据分类：doc（params_six_fields.json 真源）",
"recorded": true,
"sources": [
"state/params_lineage.json",
"accept/params.yaml",
"state/params_six_fields.json"
],
"status": "documented"
},
"editable": false,
"has_locked_value": false,
"label": "f.F_limit.limit_up_cnt",
"path": "f.F_limit.limit_up_cnt",
"range": [
5.0,
60.0
],
"source": "d/f/registry.yaml",
"tier": "soft",
"value": 20
},
{
"decision_basis": {
"decision_ref": "desc:d/f/registry.yaml",
"label": "真源口径说明",
"quote": "desc:d/f/registry.yaml",
"rationale": "真源取值口径说明（非 HR/DR/W 裁定）——取值口径：炸板率高于此值；依据真源文件：d/f/registry.yaml 的 desc；依据分类：doc（params_six_fields.json 真源）",
"recorded": true,
"sources": [
"state/params_lineage.json",
"accept/params.yaml",
"state/params_six_fields.json"
],
"status": "documented"
},
"editable": false,
"has_locked_value": false,
"label": "f.F_limit.zhaban_rate",
"path": "f.F_limit.zhaban_rate",
"range": [
0.2,
0.7
],
"source": "d/f/registry.yaml",
"tier": "soft",
"value": 0.4
},
{
"decision_basis": {
"decision_ref": "desc:d/f/registry.yaml",
"label": "真源口径说明",
"quote": "desc:d/f/registry.yaml",
"rationale": "真源取值口径说明（非 HR/DR/W 裁定）——取值口径：自身分位低于此值 → 0.70；依据真源文件：d/f/registry.yaml 的 desc；依据分类：doc（params_six_fields.json 真源）",
"recorded": true,
"sources": [
"state/params_lineage.json",
"accept/params.yaml",
"state/params_six_fields.json"
],
"status": "documented"
},
"editable": false,
"has_locked_value": false,
"label": "f.F_liquid.L1_pct",
"path": "f.F_liquid.L1_pct",
"range": [
0.05,
0.2
],
"source": "d/f/registry.yaml",
"tier": "soft",
"value": 0.1
},
{
"decision_basis": {
"decision_ref": "desc:d/f/registry.yaml",
"label": "真源口径说明",
"quote": "desc:d/f/registry.yaml",
"rationale": "真源取值口径说明（非 HR/DR/W 裁定）——取值口径：当日/20 日均 < 此值 → 0.50；依据真源文件：d/f/registry.yaml 的 desc；依据分类：doc（params_six_fields.json 真源）",
"recorded": true,
"sources": [
"state/params_lineage.json",
"accept/params.yaml",
"state/params_six_fields.json"
],
"status": "documented"
},
"editable": false,
"has_locked_value": false,
"label": "f.F_liquid.L2_ratio",
"path": "f.F_liquid.L2_ratio",
"range": [
0.3,
0.7
],
"source": "d/f/registry.yaml",
"tier": "soft",
"value": 0.5
},
{
"decision_basis": {
"decision_ref": "desc:d/f/registry.yaml",
"label": "真源口径说明",
"quote": "desc:d/f/registry.yaml",
"rationale": "真源取值口径说明（非 HR/DR/W 裁定）——取值口径：当日/池内中位 < 此值 → 0.60；依据真源文件：d/f/registry.yaml 的 desc；依据分类：doc（params_six_fields.json 真源）",
"recorded": true,
"sources": [
"state/params_lineage.json",
"accept/params.yaml",
"state/params_six_fields.json"
],
"status": "documented"
},
"editable": false,
"has_locked_value": false,
"label": "f.F_liquid.L3_vs_median",
"path": "f.F_liquid.L3_vs_median",
"range": [
0.1,
0.5
],
"source": "d/f/registry.yaml",
"tier": "soft",
"value": 0.3
},
{
"decision_basis": {
"decision_ref": "39-参数主表 #F_default_on（05-提示词/P0-公共宪法.md；现行值 3 个（F_volume / F_breadth / F）",
"label": "真源口径说明",
"quote": "39-参数主表 #F_default_on（05-提示词/P0-公共宪法.md；现行值 3 个（F_volume / F_breadth / F）",
"rationale": "真源取值口径说明（非 HR/DR/W 裁定）——依据契约条款：39-参数主表 #F_default_on（05-提示词/P0-公共宪法.md；现行值 3 个（F_volume / F_breadth / F）；依据分类：master（params_six_fields.json 真源）",
"recorded": true,
"sources": [
"accept/params.yaml",
"state/params_six_fields.json"
],
"status": "documented"
},
"editable": false,
"has_locked_value": false,
"label": "f.__enabled__",
"path": "f.__enabled__",
"range": [
"F_basis",
"F_breadth",
"F_commodity",
"F_credit",
"F_fx",
"F_limit",
"F_liquid",
"F_margin",
"F_news",
"F_north",
"F_oil",
"F_rate",
"F_share",
"F_valuation",
"F_vix",
"F_volume"
],
"source": "d/f/registry.yaml",
"tier": "soft",
"value": "F_breadth,F_limit,F_volume"
},
{
"decision_basis": {
"decision_ref": "契约·P0（参数表 desc 提到 P0，未标具体项号）",
"label": "契约锁定",
"quote": "desc:d/config.yaml",
"rationale": "值由契约钉死（desc:d/config.yaml）；契约条款 P0（参数表 desc 提到 P0，未标具体项号） + d/config.yaml locked=true；改这个值不是调参，是改契约口径：须先改契约条款并重走评审，台账才会跟着变",
"recorded": true,
"sources": [
"state/params_lineage.json",
"accept/params.yaml"
],
"status": "contract"
},
"editable": false,
"has_locked_value": false,
"label": "e.config.SLIPPAGE_TICKS",
"path": "e.config.SLIPPAGE_TICKS",
"range": null,
"source": "e/config.py",
"tier": "soft",
"value": 1.0
},
{
"decision_basis": {
"decision_ref": "契约·P0（参数表 desc 提到 P0，未标具体项号）",
"label": "契约锁定",
"quote": "desc:d/config.yaml",
"rationale": "值由契约钉死（desc:d/config.yaml）；契约条款 P0（参数表 desc 提到 P0，未标具体项号） + d/config.yaml locked=true；改这个值不是调参，是改契约口径：须先改契约条款并重走评审，台账才会跟着变",
"recorded": true,
"sources": [
"state/params_lineage.json",
"accept/params.yaml"
],
"status": "contract"
},
"editable": false,
"has_locked_value": false,
"label": "e.config.COMMISSION_RATE",
"path": "e.config.COMMISSION_RATE",
"range": null,
"source": "e/config.py",
"tier": "soft",
"value": 0.0003
},
{
"decision_basis": {
"decision_ref": "契约·P0（参数表 desc 提到 P0，未标具体项号）",
"label": "契约锁定",
"quote": "desc:d/config.yaml",
"rationale": "值由契约钉死（desc:d/config.yaml）；契约条款 P0（参数表 desc 提到 P0，未标具体项号） + d/config.yaml locked=true；改这个值不是调参，是改契约口径：须先改契约条款并重走评审，台账才会跟着变",
"recorded": true,
"sources": [
"state/params_lineage.json",
"accept/params.yaml"
],
"status": "contract"
},
"editable": false,
"has_locked_value": false,
"label": "e.config.MIN_COMMISSION",
"path": "e.config.MIN_COMMISSION",
"range": null,
"source": "e/config.py",
"tier": "soft",
"value": 5.0
}
],
"ok": true,
"policy": {
"free": "可编辑：免批准，直接写",
"hard": "硬锁：必须人工批准；写入后向 p0_pending.jsonl 记账，P0 未重跑前闸门不放行",
"soft": "软锁：可写，记入改动账本；真源非 config.yaml，改完需按真源要求重跑"
}
},
"endpoint": "params/tiers",
"job_id": null,
"job_started_at": null,
"method": "GET",
"ok": true,
"source": "real",
"ts": "2026-12-04 15:47:17"
},
"/api/pref": {
"data": {
"from_file": true,
"saved_at": "2026-12-04T11:44:55",
"theme": "ocean",
"themes": [
"ink",
"neon",
"ocean",
"paper",
"tool"
]
},
"endpoint": "pref",
"job_id": null,
"job_started_at": null,
"method": "GET",
"ok": true,
"source": "real",
"ts": "2026-12-04 15:47:16"
},
"/api/probes/latest": {
"data": {
"banner": {
"numbers": null,
"show": true,
"source": "state\\loop\\probe_report_57.json",
"text": "【无法判定】F 折减状态：P11 没给出结构化数字（缺 dry_days, calib, overdue），不拿 fact 中文里的数字凑",
"tone": "unknown"
},
"counts": {
"blocked": 0,
"green": 37,
"red": 0,
"total": 37
},
"generated_at": "2026-12-04T14:42:14+08:00",
"ok": true,
"probes": [
{
"fact": "本金 100,000.00；真成交 69 笔（status=filled）；台账中被风控拦掉 145 笔（status=suppressed，不参与回放）；独立复算现金 61,698.00；负持仓 无；对外声明 cash=61698.0 negative_positions={}",
"facts": null,
"probe": "P01",
"repro": "python scripts/probes/p01_account_truth.py",
"title": "模拟账户真值自洽",
"verdict": "GREEN"
},
{
"fact": "台账 69 条；可比对 68 条；不一致 0 条；不解析 1 条",
"facts": null,
"probe": "P02",
"repro": "python scripts/probes/p02_params_vs_source.py",
"title": "参数台账与真源一致（可比对部分）",
"verdict": "GREEN"
},
{
"fact": "包 24 个 → 已开发 **3 套策略**（strategy_type 3 种：{'ma_cross': 14, 'breakout': 6, 'pool_rotation': 4}）；用途分级：test_scaffold 3 套（测试脚手架）/ production 0 套（可交付）/ 未登记 0 套；包级 logic_class 分布 {'test_scaffold': 24}；distinct config_sha256 = 20；rank 分布 {'official': 15, 'draft': 9}；供给口径：24 个包目录 / 20 份不同配置 / 20 个计供给 / 4 个复制件 ['P20261130-C-0013', 'P20261201-C-0001', 'P20261201-C-0002', 'P20261201-C-0003']；strategy_type 硬编码 0 处 []",
"facts": null,
"probe": "P03",
"repro": "python scripts/probes/p03_strategy_diversity.py",
"title": "24 个包目录 = 20 份计供给配置（另 4 个复制件已标身份），已开发 3 套策略（用途 test_scaffold 测试脚手架），可交付生产 0 套",
"verdict": "GREEN"
},
{
"fact": "第 57 轮：recheck 判 closed 24 条；无非交付条目需剔除，可交付闭环 24 条；result.closed_count = 24；result.closed 数组长度 = 24；probe_report.red 集合 = []；result.probe.red 集合 = []（比对时两侧剔除自指 P04）",
"facts": null,
"probe": "P04",
"repro": "python scripts/probes/p04_ledger_reconcile.py",
"title": "四本账闭环数一致且 probe.red 集合一致",
"verdict": "GREEN"
},
{
"fact": "行情最新日 2023-12-29；日历覆盖到 2026-12-04；日历交易日 3623 天",
"facts": null,
"probe": "P05",
"repro": "python scripts/probes/p05_calendar_freshness.py",
"title": "交易日历覆盖最新行情日",
"verdict": "GREEN"
},
{
"fact": "检查 10 个交易日 state：2026-11-18: ok=9/9；2026-11-20: ok=6/9 failed=['accept'] skipped=['flow', 'ingest']；2026-11-26: ok=6/9 failed=['accept'] skipped=['flow', 'ingest']；2026-11-27: ok=7/9 skipped=['flow', 'ingest']；2026-11-28: ok=6/9 failed=['accept'] skipped=['flow', 'ingest']；2026-11-30: ok=9/9；2026-12-01: ok=9/9；2026-12-02: ok=9/9；2026-12-03: ok=7/9 skipped=['flow', 'ingest']；2026-12-04: ok=6/9 failed=['factors'] skipped=['chain', 'accept']；已登记接受 6 天：2026-11-20（flow/ingest 两步为实时采集步（资金流/财联社快讯），管线 SkipStep 机制按设计拒绝补历史日（强行跑会把今日数据记到别的日期名下），无历史快照可回填；accept 步经 2026-12-01 真实补跑（d.pipeline --resume）仍 failed：D1 审计读取全部历史 logs/ratelimit/*.jsonl，2026-11-30.jsonl 里 6 条修复前违规记录（ok=False）是真实事实不可改写，故 accept 无法通过。limiter 缺陷已于 2026-12-01 修复（P07 已转 GREEN），但 D1 无豁免机制且 accept/check.py 不在修改白名单内。）、2026-11-26（同 2026-11-20：flow/ingest 实时步无历史快照（SkipStep 按设计）；accept 因 D1 读取全部历史限流登记（含 2026-11-30 修复前 6 条真实违规）无法通过，2026-12-01 真实补跑复现同样 FAIL。）、2026-11-27（flow/ingest 两步为实时采集步（SkipStep 按设计，无历史快照）；accept 步本身 ok（7 ok，无 failed）。缺的 2 步与 2026-11-20/26/28 同类：实时数据源（资金流/财联社快讯）不留历史，不可回填。）、2026-11-28（同 2026-11-20：flow/ingest 实时步无历史快照（SkipStep 按设计）；accept 因 D1 读取全部历史限流登记（含 2026-11-30 修复前 6 条真实违规）无法通过，2026-12-01 真实补跑复现同样 FAIL。）、2026-12-03（flow（资金流）/ ingest（财联社快讯）两步是实时采集步，管线 SkipStep 按设计拒绝补历史日（强行跑会把今日快讯记到 12-03 名下，等于造数据）；与已登记的 2026-11-27 同型：accept 步本身 ok。本日其余 7 步全部 ok，chain 出 434 行 / 发单 2 只 / E=1.0000 / F_total=0.9。根因在日更断链：12-03 当天没有跑管线（state/pipeline 最新为 12-02），不是补跑能力问题。）、2026-12-04（盘中源侧当日数据未发布：factors 被 _end_date_gap guard 以 rc=4 正确拦下（请求 end=2026-12-04 但产出末日 2026-12-03），chain/accept 因依赖未完成而 skipped。属 fail-closed 正确行为，非故障；收盘后源数据发布即会自动补齐）｜历史缺口 6 天（其中已登记接受 6 天）/ 当前连续 0 天九步全 ok（基准日 2026-12-04）",
"facts": {
"accepted_days": 6,
"checked_days": 10,
"consecutive_ok_days": 0,
"consecutive_window": [],
"expected_steps": 9,
"gap_days": 6,
"latest_date": "2026-12-04"
},
"probe": "P06",
"repro": "python scripts/probes/p06_pipeline_state_integrity.py",
"title": "日更九步 state 历史完整性",
"verdict": "GREEN"
},
{
"fact": "解析 11 个登记文件 2513 条记录（坏行跳过 0），31 个真源、1756 条可比间隔：baidu_gst: 可比0/最低间隔None/声明1.0, bse: 可比15/最低间隔1.0/声明1.0, cctv: 可比0/最低间隔None/声明1.0, cffex: 可比4/最低间隔1.0/声明1.0, chinabond: 可比0/最低间隔None/声明1.0, chinamoney: 可比15/最低间隔1.0/声明1.0, cls: 可比8/最低间隔17.781/声明1.0, cnindex: 可比30/最低间隔1.0/声明1.0, cninfo: 可比1/最低间隔10.875/声明1.0, csindex: 可比0/最低间隔None/声明1.0, czce: 可比4/最低间隔1.0/声明1.0, em_datacenter: 可比8/最低间隔15.531/声明1.5, em_push2: 可比18/最低间隔1.36/声明1.5/违规2(2026-11-30.jsonl:gap=1.36<mi=1.5;2026-11-30.jsonl:gap=1.391<mi=1.5), em_reportapi: 可比0/最低间隔None/声明1.5, gfex: 可比4/最低间隔1.0/声明1.0, ine: 可比1/最低间隔1.0/声明1.0, pbc: 可比0/最低间隔None/声明1.0, sge: 可比0/最低间隔None/声明1.0, shfe: 可比1/最低间隔1.0/声明1.0, sina: 可比18/最低间隔0.297/声明0.3/违规3(2026-11-30.jsonl:gap=0.297<mi=0.3;2026-11-30.jsonl:gap=0.297<mi=0.3), sse: 可比0/最低间隔None/声明1.0, sseinfo: 可比30/最低间隔1.0/声明1.0, stats: 可比0/最低间隔None/声明1.0, sw: 可比0/最低间隔None/声明1.0, szse: 可比1303/最低间隔0.985/声明1.0/违规1(2026-11-30.jsonl:gap=0.985<mi=1.0), tdx: 可比30/最低间隔0.047/声明0.0, tencent: 可比258/最低间隔0.25/声明0.25, ths_basic: 可比0/最低间隔None/声明1.0, ths_hot: 可比0/最低间隔None/声明1.0, ths_hsgt: 可比8/最低间隔5.594/声明1.0, wallstreetcn: 可比0/最低间隔None/声明1.0；其中 6 条为修复前历史违规，已按（文件名,sid）登记豁免（logs/ratelimit/_historical_waiver.json，条目带 reason+evidence+accepted_by）：em_push2×2（2026-11-30.jsonl:gap=1.36<mi=1.5;2026-11-30.jsonl:gap=1.391<mi=1.5）；sina×3（2026-11-30.jsonl:gap=0.297<mi=0.3;2026-11-30.jsonl:gap=0.297<mi=0.3）；szse×1（2026-11-30.jsonl:gap=0.985<mi=1.0）",
"facts": null,
"probe": "P07",
"repro": "python scripts/probes/p07_ingest_rate_audit.py",
"title": "采集端限速审计（实际间隔 ≥ min_interval）",
"verdict": "GREEN"
},
{
"fact": "最新已收盘交易日 T=2026-12-03（阈值：now > T 15:30，now=2026-12-04 14:41）；f_daily 最新行 2026-12-03（共 313 行）；日历交易日 3623 天",
"facts": null,
"probe": "P08",
"repro": "python scripts/probes/p08_f_daily_freshness.py",
"title": "f_daily 覆盖最新已收盘交易日",
"verdict": "GREEN"
},
{
"fact": "1 个包：b\\packages\\P20261201-B-0002\\package.json: 8键/G2=RETIRED；b/batch.py 源头写入标记存在=True",
"facts": null,
"probe": "P09",
"repro": "python scripts/probes/p09_emit_kh_gates.py",
"title": "emit_kh 出包 8 键 G 门块",
"verdict": "GREEN"
},
{
"fact": "扫描 125 条裁定（阈值 ≥75）；boss_answer 含「待老板」且 applied=true 的违规 0 条",
"facts": null,
"probe": "P10",
"repro": "python scripts/probes/p10_ruling_honesty.py",
"title": "裁定诚实性（待老板却 applied=true）",
"verdict": "GREEN"
},
{
"fact": "f_daily 313 行；dry 持续 12 日；校准期 60；超期 -48 日；已压低未生效 4 日；书面裁定=HR-102；替代控制：5 档 / 最大相邻差 20% / 未标 untested 0 个；新裁定=HR-111（解除 dry，不向券商发单）",
"facts": {
"branch": "released_ok",
"levels": 5,
"max_gap": 0.2,
"release": "HR-111"
},
"probe": "P11",
"repro": "python scripts/probes/p11_f_dry_expiry.py",
"title": "dry 已按新裁定解除（HR-111）+ 替代敞口控制在位",
"verdict": "GREEN"
},
{
"fact": "loop_state.must_carry 19 条（str 形态 19 条）：['HR109-SELL-SIDE', 'HR43-C3-NOEVID', 'HR69-EVIDENCE-RUNTIME', 'LEDGER-C2-INVERSION', 'LEDGER-P04-NONDELIV', 'MC-P11-OBS', 'NF56-HR-56', 'R50-06', 'R50-07', 'R56-CAL-SELFPROOF-REST', 'R56-DAILY-HIST-CAP', 'R56-G28-SELFREF', 'R56-HR107-112-CONTRA', 'R56-HR32-KHPLAN-SHA', 'R56-HR37-FRESH-BYPASS', 'R56-HR68-OVERVIEW-PROOF', 'R56-NEW-SCRIPTS-UNWIRED', 'R56-P11-F-DRY-HIST', 'RULING-EVIDENCE-22']；上轮 result must_carry_next 0 条：[]；check_lost_issues：str 形态分支在（兼容修复已落）；G17 loop_gate：str 形态分支在（兼容修复已落）；端到端：19 条 must_carry 全部在账（issues_57.json 或上轮 closed）",
"facts": null,
"probe": "P12",
"repro": "python scripts/probes/p12_must_carry_wiring.py",
"title": "must_carry 接线完整性（str 形态不被静默忽略）",
"verdict": "GREEN"
},
{
"fact": "登记簿含 human_rulings 全部 125 条 id（含锚点 HR-03/HR-15）；主验 exit=0：PASS：76/76 条参数都有 decision_ref，basis_kind 合法，decision 类引文可在裁定原文逐字搜到；反例必败：decision_ref 改 HR-999999 → exit=1 且点名 anomaly.sources_registry",
"facts": null,
"probe": "P13",
"repro": "python scripts/probes/p13_decision_ref_resolves.py",
"title": "参数 decision_ref 可回搜（登记簿 BOM 假红修复 + 反例必败）",
"verdict": "GREEN"
},
{
"fact": "真账（status=filled，69 笔，末日 2026-11-16）：2026-11-12 → 2026-11-16 权益 107700.8，盈亏 -28.00 元；看板（ui/api/adapt_overview cards[0]）：-28.00 元",
"facts": null,
"probe": "P14",
"repro": "python scripts/probes/p14_board_pnl_vs_filled.py",
"title": "看板今日盈亏与真账一致",
"verdict": "GREEN"
},
{
"fact": "breadth 末行=2026-12-03（当日可得=True）；f_daily 末行=2026-12-03；baostock 可用=True（login ok，当日指数行数=1）",
"facts": null,
"probe": "P15",
"repro": "python scripts/probes/p15_f_failure_attribution.py",
"title": "F 步已产出当日因子",
"verdict": "GREEN"
},
{
"fact": "切分点 2023-12-29（来源 yaml）；研发出目录 2 个行情 csv 全在切分点之内；审计 tape 1225 行 / 693 行越界（原样保留）；越界数据喂 loader 抛 BarsConfigError；三处切分点同为 2023-12-29",
"facts": {
"audit_tape_last": "2026-11-13",
"audit_tape_over": 693,
"audit_tape_rows": 1225,
"cutover": "2023-12-29",
"cutover_source": "yaml",
"cutover_trio": {
"data_root": "2023-12-29",
"engine.panel.TRAIN_END": "2023-12-29",
"engine.pool.OUT_END": "2023-12-29"
},
"loader_raises_on_over": true,
"quote_csv_scanned": 2,
"stray_files": 0
},
"probe": "P16",
"repro": ".venv/Scripts/python.exe scripts/probes/p16_dev_input_isolation.py",
"title": "研发输入的切分点隔离",
"verdict": "GREEN"
},
{
"fact": "通道 本机 CSV（人工下单）（channel=local_csv, live=False, execution=manual）；快照 limits_20261203.json：硬顶 40%、档位 L3、单票上限 0.2125、分析 8 条、档位有效=False",
"facts": null,
"probe": "P17",
"repro": "python scripts/probes/p17_trade_channel.py",
"title": "交易通道与限制/计划/分析快照",
"verdict": "GREEN"
},
{
"fact": "c/work 下 31 份 config.json，其中未校验 0 份；预览默认取 mtime 最新一份 = c/work/d3ac29c4ea8c/config.json；c/drafts 下自由文本产物 5 份",
"facts": {
"configs": 31,
"draft_configs": 5,
"violations": 0
},
"probe": "P18",
"repro": "python scripts/probes/p18_draft_isolation.py",
"title": "未校验产物与正式预览已隔离",
"verdict": "GREEN"
},
{
"fact": "① 区间生效：nav 长度与全期不同 → ok（full=69 / window(2026-09-08~2026-10-16)=23）；② 区间边界：窗口内日期全在 [from,to] → ok（窗口 23 个点；越界 0 个 []）；③ 非法日期显式拒绝（interval_error 非空） → ok（interval_error=\"from='2026-13-99' 不是 YYYY-MM-DD，拒绝静默忽略（区间不会自动退回全期）\"）",
"facts": null,
"probe": "P19",
"repro": "python scripts/probes/p19_interval_params.py",
"title": "区间参数真的生效且非法输入被拒绝",
"verdict": "GREEN"
},
{
"fact": "① title 不含品牌名 → ok（违规 0 页：无）；② 页面内品牌名 ≤1 次 → ok（超限 0 页：无）；③ title 是短名（非空、非纯分隔符） → ok（异常 0 页：无）",
"facts": null,
"probe": "P20",
"repro": "python scripts/probes/p20_title_brand_dup.py",
"title": "页面标题只写短名，品牌名全页最多 1 次",
"verdict": "GREEN"
},
{
"fact": "① 有效档数声明与实测一致 → ok（trim/reject 声明值全部等于重算值）；② 退化档位必须点名 → ok（全部 |Δ|<1pp 的相邻档均已列入 degenerate_pairs）；③ 页面渲染「有效档位」 → ok（risk.html 含 effective_levels=True / 有效档位=True）",
"facts": null,
"probe": "P21",
"repro": "python scripts/probes/p21_exposure_ladder.py",
"title": "敞口档位控件如实声明有效档数并显示退化档",
"verdict": "GREEN"
},
{
"fact": "① 每块都有 data_date/date_src/behind_days/freshness → ok（7 块四个键齐全）；② date_src 只允许 path/mtime/None → ok（全部合法）；③ worst_behind_days == 各块最大值（现算对撞） → ok（声明=8 / 现算=8）；④ 整体落后数不小于最差块，或已暴露 worst_block → ok（参照日 2026-12-03（api/overview.latest_artifact_date）；整体 staleness.behind_days=1；worst=8）；⑤ 今日有数据的块数单独给出且与逐块一致 → ok（today_data_count=4 / 逐块合计=4 / without_today=3）",
"facts": null,
"probe": "P22",
"repro": "python scripts/probes/p22_overview_staleness.py",
"title": "每块落后天数单独可查，整体结论按最差块报",
"verdict": "GREEN"
},
{
"fact": "① 首屏 p50 ≤ 阈值 → ok（p50=94.0 ms（阈值 300）；5 次=94/89/93/101/99）；② 缓存真命中 → ok（连续 3 次调用 hits +3（要求 ≥2））；③ 缓存值 = 现场重算值 → ok（cached=2026-12-03/2026-12-04/stale=1 vs fresh=2026-12-03/2026-12-04/stale=1）",
"facts": null,
"probe": "P23",
"repro": "python scripts/probes/p23_overview_latency.py",
"title": "总览首屏走指纹缓存，且缓存值等于现场重算值",
"verdict": "GREEN"
},
{
"fact": "① 本轮闸门结果已落账（未通过也必须留痕） → ok（账本记本轮 FAIL（gate_last_round=57）；gate_passed_at=2026-12-03T16:34:25+08:00 来自第 ? 轮 → FAIL 已留痕，通过时刻属更早轮次）；② 快照被通过时刻锚住 → ok（本轮 FAIL，无本轮通过时刻可锚；快照 generated_at=2026-12-04T12:40:24+08:00（3 条 regate）→ 不据此声称 PASS 有效，改由判据① 判 FAIL 是否留痕）；③ 有写入必有更晚的 regate → ok（最后写入 2026-12-04T10:33:22+08:00 / 最后 regate 2026-12-04T12:40:24+08:00（写入 82 条 / regate 3 条））；④ 收口工具轮次无关 → ok（close_round_postwrite.py：--round 参数=True；代码里写死的轮次路径=无）",
"facts": null,
"probe": "P24",
"repro": "python scripts/probes/p24_g28_bookkeeping.py",
"title": "G28 的账有轮次无关的工具维护，且通过时刻锚在本轮窗口",
"verdict": "GREEN"
},
{
"fact": "journal 38 次写入，跟踪 {'human_rulings.json': 0, 'issues_53.json': 46, 'recheck_53.json': 46, 'result_53.json': 41, 'evidence_r53.json': 0, 'loop_state.json': 0, 'result_55.json': 13}，无 id 消失",
"facts": {
"lost": 0,
"records": 38
},
"probe": "P25",
"repro": "python scripts/probes/p25_ledger_lost_update.py --selftest",
"title": "账本不许被并发写入抹掉条目",
"verdict": "GREEN"
},
{
"fact": "applied=81（runtime 53 / 其余已声明 decision_only 28），欠账 0 条全在 state\\loop\\ruling_evidence_57.json",
"facts": null,
"probe": "P26",
"repro": "python scripts/probes/p26_ruling_scope_truth.py",
"title": "「已执行」与证据一致，欠账条目全部机读在册",
"verdict": "GREEN"
},
{
"fact": "卡片三个数字位 id 齐全、无裸数字、JS 均有赋值；接口 tu={\"verdict\": \"TU_READY\", \"pkg_dirs\": 24, \"distinct_config_sha\": 20, \"distinct_strategy_type\": 3, \"strategy_counts\": {\"ma_cross\": 14, \"breakout\": 6, \"pool_rotation\": 4}, \"blocked_reasons\": [], \"src\": \"s",
"facts": null,
"probe": "P27",
"repro": "python scripts/probes/p27_page_numbers_live.py",
"title": "供给三数全部由接口注入，页面上没有裸数字",
"verdict": "GREEN"
},
{
"fact": "日历 max=2026-12-04（meta.generated_at=2026-12-04 09:20:15）｜已产出因子 max=2026-12-03（d/out/f_daily.parquet）｜今天 2026-12-04｜日历落后因子 0 天 / 落后今天 0 天",
"facts": {
"cal_lag_days": 0,
"cal_max": "2026-12-04",
"factor_max": "2026-12-03"
},
"probe": "P28",
"repro": "python scripts/probes/p28_calendar_vs_output.py",
"title": "交易日历不落后于已产出因子，且未停更",
"verdict": "GREEN"
},
{
"fact": "正式账 10 份（已核 10 份，单日步数对照 ORDER=9 步）；子集账 1 份 ['2026-12-04.partial.json']；源码分支 out_p is None=在 / subset 计算=在",
"facts": null,
"probe": "P29",
"repro": "python scripts/probes/p29_partial_ledger.py",
"title": "正式账只由全量跑产生，子集运行另落 .partial.json",
"verdict": "GREEN"
},
{
"fact": "round=57；卡片 blocker 里的 PROBE：无；probe_report_57.json 的红集合：空",
"facts": null,
"probe": "P30",
"repro": "python scripts/probes/p30_card_probe_sync.py",
"title": "卡片 PROBE blocker 与探针红集合一致",
"verdict": "GREEN"
},
{
"fact": "scheduler 调 ensure_fresh=在；现场 check_due：is_trade=True can_trigger=False；calendar='skip（日历今天已构建，末日 2026-12-04）'",
"facts": null,
"probe": "P31",
"repro": "python scripts/probes/p31_scheduler_calendar.py",
"title": "调度器先自证日历再判交易日，建不出来时 fail-closed",
"verdict": "GREEN"
},
{
"fact": "端口 49724：200 + 中文命中 + 端口已释放，0.79s",
"facts": null,
"probe": "p32_board_launcher",
"repro": "python scripts/probes/p32_board_launcher.py",
"title": "看板启动器：能拉起 / 返回中文 / 端口释放",
"verdict": "GREEN"
},
{
"fact": "5 套主题 / 75 对比对 / 不达标 0；控制组 9 条全过",
"facts": null,
"probe": "p33_theme_contrast",
"repro": "python scripts/probes/p33_theme_contrast.py",
"title": "五套主题对比度（含组件背景与链接色）每轮真跑",
"verdict": "GREEN"
},
{
"fact": "kh_plan 指纹一致 24/24（漂移 0 / 缺 0）；limits 阶梯自洽",
"facts": null,
"probe": "p34_derived_truth",
"repro": "python scripts/probes/p34_derived_truth.py",
"title": "派生件与真源一致（kh_plan 指纹 / limits 阶梯）",
"verdict": "GREEN"
},
{
"fact": "真账本 exit=1；B 组 closed=int+ids → 0；C 组缺 ids → 2 且定位字段；D 组真失联 → 1 且点名 X-A",
"facts": null,
"probe": "p35_lost_issues_trust",
"repro": "python scripts/probes/p35_lost_issues_trust.py",
"title": "失联检测可信（崩溃/滞后不许伪装成有失联）",
"verdict": "GREEN"
},
{
"fact": "run_trace 共 8 条：真跑件 1 条['RUN-20261204-121039']；手造/非真跑 7 条；callsite 失效 0 条",
"facts": null,
"probe": "P36",
"repro": "python scripts/probes/p36_run_trace_live.py",
"title": "运行追踪",
"verdict": "GREEN"
},
{
"fact": "exposure_throttle.json 内所有行为层均显式声明 enabled；已声明开启 无",
"facts": null,
"probe": "P37",
"repro": "python scripts/probes/p37_switch_declared.py",
"title": "配置开关显式声明",
"verdict": "GREEN"
}
],
"round": 57,
"source": "state\\loop\\probe_report_57.json"
},
"endpoint": "probes/latest",
"job_id": null,
"job_started_at": null,
"method": "GET",
"ok": true,
"source": "real",
"ts": "2026-12-04 15:47:17"
},
"/api/provenance": {
"data": {
"as_of": "2026-12-04T15:47:16+08:00",
"items": [
{
"age_hours": 89.2,
"count": 4,
"count_unit": "行",
"desc": "每条 batch ingest 的幂等账本，缺它就无法追溯公式来源",
"exists": true,
"fresh_hours": 24,
"id": "b.inbox",
"kind": "csv",
"label": "B·指令台账",
"mtime": "2026-11-30T22:35:20+08:00",
"note": "",
"path": "b/_ledger/INBOX.csv",
"state": "stale"
},
{
"age_hours": 79.7,
"count": 1,
"count_unit": "项",
"desc": "通达信转换产物；目录不存在说明还没有包通过 check_pkg",
"exists": true,
"fresh_hours": 168,
"id": "b.packages",
"kind": "glob_dir",
"label": "B·交付包",
"mtime": "2026-12-01T08:07:55+08:00",
"note": "最新: package.json",
"path": "b/packages",
"state": "fresh"
},
{
"age_hours": 24.2,
"count": 31,
"count_unit": "项",
"desc": "盘感转策略的 config 真源，cfg_id = config 内容 sha 前 12 位",
"exists": true,
"fresh_hours": 168,
"id": "c.work",
"kind": "glob_dir",
"label": "C·策略工作区",
"mtime": "2026-12-03T15:32:44+08:00",
"note": "最新: config.json",
"path": "c/work",
"state": "fresh"
},
{
"age_hours": 6.5,
"count": 12,
"count_unit": "项",
"desc": "风控网关输出；文件名带日期，页面显示的持仓/委托来自这里",
"exists": true,
"fresh_hours": 24,
"id": "d.orders",
"kind": "glob_file",
"label": "D·委托单",
"mtime": "2026-12-04T09:16:02+08:00",
"note": "最新: orders_20261203.csv",
"path": "d/out",
"state": "fresh"
},
{
"age_hours": 6.5,
"count": 13.6,
"count_unit": "KB",
"desc": "因子落地文件（只读 mtime，不解析内容）",
"exists": true,
"fresh_hours": 48,
"id": "d.f_daily",
"kind": "opaque",
"label": "D·因子日频",
"mtime": "2026-12-04T09:15:35+08:00",
"note": "",
"path": "d/out/f_daily.parquet",
"state": "fresh"
},
{
"age_hours": 6.4,
"count": 23,
"count_unit": "文件",
"desc": "取目录下最新文件的 mtime 作为快照新鲜度",
"exists": true,
"fresh_hours": 48,
"id": "data.snapshot",
"kind": "newest_under",
"label": "数据快照",
"mtime": "2026-12-04T09:20:44+08:00",
"note": "最新: trade_cal.meta.json",
"path": "data",
"state": "fresh"
}
],
"summary": {
"fresh": 5,
"missing": 0,
"stale": 1,
"total": 6,
"verdict": "1 项过期 · 0 项缺失",
"worst_age_hours": 89.2
}
},
"endpoint": "provenance",
"job_id": null,
"job_started_at": null,
"method": "GET",
"ok": true,
"source": "real",
"ts": "2026-12-04 15:47:16"
},
"/api/runs": {
"data": {
"_adapter": "state/pipeline/*.json + accept/_last_check.json + data/_test/_LOCK.json",
"accept": {
"c_group": [
{
"evidence": "访问日志 49 条，未登记 0 条（不可归因 2 条，口径见 check_test_isolation.classify_access_log）",
"id": "C1",
"status": "PASS"
},
{
"evidence": "上限 2023-12-29（来源 yaml，3623 个交易日）；扫描 75 个文件（已排除 ('d2_injection', '_fixture') 负向夹具）；越界 end_date 0 处；25 处终点经规范化（YYYYMMDD→YYYY-MM-DD / 自然日→交易日）（['runs\\\\RUN-001\\\\pool_stats.json: out_end=2023-12-31→2023-12-29', 'c\\\\packages\\\\P20261130-C-0001\\\\kh_plan.json: end_time=2023-12-29→2023-12-29', 'c\\\\packages\\\\P20261130-C-0002\\\\kh_plan.json: end_time=2023-12-29→2023-12-29']）",
"id": "C2",
"status": "PASS"
},
{
"evidence": "研发输入的行情数据无切分点 2023-12-29（来源 yaml） 之后的日期；主链路代码字面量里另有 26 个文件含该区间日期，逐条核过均为夹具样本/业务截止常量/裁定说明，非写死回测区间（回测终点越界由 C2 机械判定）；夹具/工具脚本另有 133 个文件、413 处已单列；扫描 3866 个文件；待核清单 Top: c/w4/run_kh_c.py×4（如 2024-01-01, 2024-01-02, 2024-01-03）; d/ingest/scheduler.py×4（如 2026-11-26, 2026-11-27, 2026-11-29）; d/tests_r41/nf64_waiver_counterexamples.py×3（如 2026-11-30, 2026-12-01, 2026-12-02）; ui/api/overview_today.py×3（如 2026-11-16）; b/batch.py×2（如 2026-11-16, 2026-11-19）; e/order_contract.py×2（如 2026-11-26, 2026-12-31）; d/sources/s_baostock.py×2（如 2026-11-01, 2026-11-16）; d/sources/s_chinamoney.py×2（如 2026-11-01, 2026-11-16）",
"id": "C3",
"status": "PASS"
},
{
"evidence": "测试集在工作区内，但已建立锁 + 访问登记机制（登记制读保护）；更强方案见 P-Z §3.3 路径 B（移出工作区）",
"id": "C4",
"status": "PASS"
},
{
"evidence": "开锁 0/1；history 1 条",
"id": "C5",
"status": "PASS"
}
],
"generated_at": "2026-12-04T15:19:52",
"not_pass": [],
"not_pass_count": 0,
"source": "accept/_last_check.json",
"source_note": "accept/_last_check.json（标准名）",
"summary": {
"A": {
"BLOCKED": 0,
"FAIL": 0,
"PASS": 11,
"WARN": 0
},
"B": {
"BLOCKED": 0,
"FAIL": 0,
"PASS": 9,
"WARN": 0
},
"C": {
"BLOCKED": 0,
"FAIL": 0,
"PASS": 5,
"WARN": 0
},
"D": {
"BLOCKED": 0,
"FAIL": 0,
"PASS": 6,
"WARN": 0
},
"E": {
"BLOCKED": 0,
"FAIL": 0,
"PASS": 6,
"WARN": 0
},
"F": {
"BLOCKED": 0,
"FAIL": 0,
"PASS": 5,
"WARN": 0
}
}
},
"guard": {
"access_log_lines": null,
"history_count": 1,
"locked": true,
"max_unlock": 1,
"source": "data/_test/_LOCK.json",
"tone": "ok",
"unlock_count": 0,
"verdict": "无访问日志文件 = 从未被读取（C1 口径）"
},
"missing_blocks": [],
"missing_reason": {},
"runs": [
{
"as_of": "2026-12-04",
"bad": 0,
"ok": 1,
"progress": "九步全部完成（1/1）",
"source": "state\\pipeline\\2026-12-04.partial.json",
"steps": [
{
"duration_s": 0.2,
"error": null,
"key": "config",
"name": "配置闸门",
"rows": 57,
"stage": "S1",
"status": "ok",
"status_label": "完成"
}
],
"steps_total": 1,
"tone": "ok",
"updated_at": "2026-12-04T09:21:27"
},
{
"as_of": "2026-12-04",
"bad": 0,
"ok": 6,
"progress": "已完成 6/9，下一步 —",
"source": "state\\pipeline\\2026-12-04.json",
"steps": [
{
"duration_s": 70.6,
"error": null,
"key": "probe",
"name": "数据源连通性",
"rows": 34,
"stage": "S1",
"status": "ok",
"status_label": "完成"
},
{
"duration_s": 0.8,
"error": null,
"key": "flow",
"name": "资金流落盘",
"rows": 305,
"stage": "S2",
"status": "ok",
"status_label": "完成"
},
{
"duration_s": 0.3,
"error": null,
"key": "ingest",
"name": "事件候选采集",
"rows": 20,
"stage": "S3",
"status": "ok",
"status_label": "完成"
},
{
"duration_s": 0.1,
"error": null,
"key": "events",
"name": "事件层 E_score",
"rows": 0,
"stage": "S4",
"status": "ok",
"status_label": "完成"
},
{
"duration_s": 23.1,
"error": null,
"key": "breadth",
"name": "市场广度",
"rows": 331,
"stage": "S5",
"status": "ok",
"status_label": "完成"
},
{
"duration_s": 40.0,
"error": "RuntimeError: rc=4：[guard] 请求 end=2026-12-04（交易日），但产出末日 2026-12-03，缺 1 个交易日：['2026-12-04'] —— 源数据未发布？少一行就是假成功 | [guard] 不写盘、不返回 0：f 步不许在被要求的日子上静默少行",
"key": "factors",
"name": "F 因子",
"rows": null,
"stage": "S6",
"status": "failed",
"status_label": "failed"
},
{
"duration_s": 0.0,
"error": null,
"key": "config",
"name": "配置闸门",
"rows": 57,
"stage": "S7",
"status": "ok",
"status_label": "完成"
},
{
"duration_s": 0.0,
"error": "依赖未完成：factors",
"key": "chain",
"name": "九步传导链",
"rows": null,
"stage": "S8",
"status": "skipped",
"status_label": "跳过"
},
{
"duration_s": 0.0,
"error": "依赖未完成：chain",
"key": "accept",
"name": "验收 D 组",
"rows": null,
"stage": "S9",
"status": "skipped",
"status_label": "跳过"
}
],
"steps_total": 9,
"tone": "ok",
"updated_at": "2026-12-04T12:10:39"
},
{
"as_of": "2026-12-03",
"bad": 0,
"ok": 7,
"progress": "已完成 7/9，下一步 —",
"source": "state\\pipeline\\2026-12-03.json",
"steps": [
{
"duration_s": 40.6,
"error": null,
"key": "probe",
"name": "数据源连通性",
"rows": 34,
"stage": "S1",
"status": "ok",
"status_label": "完成"
},
{
"duration_s": 0.0,
"error": "SkipStep: 采集步只服务当日：as_of=2026-12-03 ≠ 今天 2026-12-04。资金流是实时抓取，没有 2026-12-03 的历史快照；强行跑会把今日数据记到别的日期名下。",
"key": "flow",
"name": "资金流落盘",
"rows": null,
"stage": "S2",
"status": "skipped",
"status_label": "跳过"
},
{
"duration_s": 0.0,
"error": "SkipStep: 采集步只服务当日：as_of=2026-12-03 ≠ 今天 2026-12-04。财联社快讯是实时流，补历史日无从抓取；照跑会让 2026-12-03 的事件混入今日快讯。",
"key": "ingest",
"name": "事件候选采集",
"rows": null,
"stage": "S3",
"status": "skipped",
"status_label": "跳过"
},
{
"duration_s": 0.1,
"error": null,
"key": "events",
"name": "事件层 E_score",
"rows": 0,
"stage": "S4",
"status": "ok",
"status_label": "完成"
},
{
"duration_s": 23.0,
"error": null,
"key": "breadth",
"name": "市场广度",
"rows": 331,
"stage": "S5",
"status": "ok",
"status_label": "完成"
},
{
"duration_s": 41.0,
"error": null,
"key": "factors",
"name": "F 因子",
"rows": 313,
"stage": "S6",
"status": "ok",
"status_label": "完成"
},
{
"duration_s": 0.0,
"error": null,
"key": "config",
"name": "配置闸门",
"rows": 57,
"stage": "S7",
"status": "ok",
"status_label": "完成"
},
{
"duration_s": 27.2,
"error": null,
"key": "chain",
"name": "九步传导链",
"rows": 434,
"stage": "S8",
"status": "ok",
"status_label": "完成"
},
{
"duration_s": 0.8,
"error": null,
"key": "accept",
"name": "验收 D 组",
"rows": 6,
"stage": "S9",
"status": "ok",
"status_label": "完成"
}
],
"steps_total": 9,
"tone": "ok",
"updated_at": "2026-12-04T09:16:03"
},
{
"as_of": "2026-12-02",
"bad": 0,
"ok": 9,
"progress": "九步全部完成（9/9）",
"source": "state\\pipeline\\2026-12-02.json",
"steps": [
{
"duration_s": 66.0,
"error": null,
"key": "probe",
"name": "数据源连通性",
"rows": 34,
"stage": "S1",
"status": "ok",
"status_label": "完成"
},
{
"duration_s": 0.8,
"error": null,
"key": "flow",
"name": "资金流落盘",
"rows": 305,
"stage": "S2",
"status": "ok",
"status_label": "完成"
},
{
"duration_s": 0.4,
"error": null,
"key": "ingest",
"name": "事件候选采集",
"rows": 20,
"stage": "S3",
"status": "ok",
"status_label": "完成"
},
{
"duration_s": 0.1,
"error": null,
"key": "events",
"name": "事件层 E_score",
"rows": 0,
"stage": "S4",
"status": "ok",
"status_label": "完成"
},
{
"duration_s": 65.1,
"error": null,
"key": "breadth",
"name": "市场广度",
"rows": 330,
"stage": "S5",
"status": "ok",
"status_label": "完成"
},
{
"duration_s": 43.8,
"error": null,
"key": "factors",
"name": "F 因子",
"rows": 312,
"stage": "S6",
"status": "ok",
"status_label": "完成"
},
{
"duration_s": 0.0,
"error": null,
"key": "config",
"name": "配置闸门",
"rows": 55,
"stage": "S7",
"status": "ok",
"status_label": "完成"
},
{
"duration_s": 31.7,
"error": null,
"key": "chain",
"name": "九步传导链",
"rows": 435,
"stage": "S8",
"status": "ok",
"status_label": "完成"
},
{
"duration_s": 1.2,
"error": null,
"key": "accept",
"name": "验收 D 组",
"rows": 6,
"stage": "S9",
"status": "ok",
"status_label": "完成"
}
],
"steps_total": 9,
"tone": "ok",
"updated_at": "2026-12-02T18:23:32"
},
{
"as_of": "2026-12-01",
"bad": 0,
"ok": 9,
"progress": "九步全部完成（9/9）",
"source": "state\\pipeline\\2026-12-01.json",
"steps": [
{
"duration_s": 36.3,
"error": null,
"key": "probe",
"name": "数据源连通性",
"rows": 34,
"stage": "S1",
"status": "ok",
"status_label": "完成"
},
{
"duration_s": 0.8,
"error": null,
"key": "flow",
"name": "资金流落盘",
"rows": 305,
"stage": "S2",
"status": "ok",
"status_label": "完成"
},
{
"duration_s": 0.4,
"error": null,
"key": "ingest",
"name": "事件候选采集",
"rows": 20,
"stage": "S3",
"status": "ok",
"status_label": "完成"
},
{
"duration_s": 0.1,
"error": null,
"key": "events",
"name": "事件层 E_score",
"rows": 0,
"stage": "S4",
"status": "ok",
"status_label": "完成"
},
{
"duration_s": 23.0,
"error": null,
"key": "breadth",
"name": "市场广度",
"rows": 329,
"stage": "S5",
"status": "ok",
"status_label": "完成"
},
{
"duration_s": 41.7,
"error": null,
"key": "factors",
"name": "F 因子",
"rows": 311,
"stage": "S6",
"status": "ok",
"status_label": "完成"
},
{
"duration_s": 0.0,
"error": null,
"key": "config",
"name": "配置闸门",
"rows": 54,
"stage": "S7",
"status": "ok",
"status_label": "完成"
},
{
"duration_s": 7.9,
"error": null,
"key": "chain",
"name": "九步传导链",
"rows": 435,
"stage": "S8",
"status": "ok",
"status_label": "完成"
},
{
"duration_s": 1.4,
"error": null,
"key": "accept",
"name": "验收 D 组",
"rows": 6,
"stage": "S9",
"status": "ok",
"status_label": "完成"
}
],
"steps_total": 9,
"tone": "ok",
"updated_at": "2026-12-01T17:26:53"
},
{
"as_of": "2026-11-30",
"bad": 0,
"ok": 9,
"progress": "九步全部完成（9/9）",
"source": "state\\pipeline\\2026-11-30.json",
"steps": [
{
"duration_s": 38.6,
"error": null,
"key": "probe",
"name": "数据源连通性",
"rows": 34,
"stage": "S1",
"status": "ok",
"status_label": "完成"
},
{
"duration_s": 0.9,
"error": null,
"key": "flow",
"name": "资金流落盘",
"rows": 305,
"stage": "S2",
"status": "ok",
"status_label": "完成"
},
{
"duration_s": 0.3,
"error": null,
"key": "ingest",
"name": "事件候选采集",
"rows": 20,
"stage": "S3",
"status": "ok",
"status_label": "完成"
},
{
"duration_s": 0.1,
"error": null,
"key": "events",
"name": "事件层 E_score",
"rows": 0,
"stage": "S4",
"status": "ok",
"status_label": "完成"
},
{
"duration_s": 28.5,
"error": null,
"key": "breadth",
"name": "市场广度",
"rows": 328,
"stage": "S5",
"status": "ok",
"status_label": "完成"
},
{
"duration_s": 38.1,
"error": null,
"key": "factors",
"name": "F 因子",
"rows": 300,
"stage": "S6",
"status": "ok",
"status_label": "完成"
},
{
"duration_s": 0.0,
"error": null,
"key": "config",
"name": "配置闸门",
"rows": 54,
"stage": "S7",
"status": "ok",
"status_label": "完成"
},
{
"duration_s": 21.6,
"error": null,
"key": "chain",
"name": "九步传导链",
"rows": 435,
"stage": "S8",
"status": "ok",
"status_label": "完成"
},
{
"duration_s": 1.3,
"error": null,
"key": "accept",
"name": "验收 D 组",
"rows": 6,
"stage": "S9",
"status": "ok",
"status_label": "完成"
}
],
"steps_total": 9,
"tone": "ok",
"updated_at": "2026-11-30T17:34:14"
},
{
"as_of": "2026-11-28",
"bad": 0,
"ok": 6,
"progress": "已完成 6/9，下一步 —",
"source": "state\\pipeline\\2026-11-28.json",
"steps": [
{
"duration_s": 31.1,
"error": null,
"key": "probe",
"name": "数据源连通性",
"rows": 34,
"stage": "S1",
"status": "ok",
"status_label": "完成"
},
{
"duration_s": 0.5,
"error": "SkipStep: 采集步只服务当日：as_of=2026-11-28 ≠ 今天 2026-12-01。资金流是实时抓取，没有 2026-11-28 的历史快照；强行跑会把今日数据记到别的日期名下。",
"key": "flow",
"name": "资金流落盘",
"rows": null,
"stage": "S2",
"status": "skipped",
"status_label": "跳过"
},
{
"duration_s": 0.0,
"error": "SkipStep: 采集步只服务当日：as_of=2026-11-28 ≠ 今天 2026-12-01。财联社快讯是实时流，补历史日无从抓取；照跑会让 2026-11-28 的事件混入今日快讯。",
"key": "ingest",
"name": "事件候选采集",
"rows": null,
"stage": "S3",
"status": "skipped",
"status_label": "跳过"
},
{
"duration_s": 0.1,
"error": null,
"key": "events",
"name": "事件层 E_score",
"rows": 0,
"stage": "S4",
"status": "ok",
"status_label": "完成"
},
{
"duration_s": 18.5,
"error": null,
"key": "breadth",
"name": "市场广度",
"rows": 328,
"stage": "S5",
"status": "ok",
"status_label": "完成"
},
{
"duration_s": 35.5,
"error": null,
"key": "factors",
"name": "F 因子",
"rows": 300,
"stage": "S6",
"status": "ok",
"status_label": "完成"
},
{
"duration_s": 0.6,
"error": null,
"key": "config",
"name": "配置闸门",
"rows": 54,
"stage": "S7",
"status": "ok",
"status_label": "完成"
},
{
"duration_s": 23.7,
"error": null,
"key": "chain",
"name": "九步传导链",
"rows": 435,
"stage": "S8",
"status": "ok",
"status_label": "完成"
},
{
"duration_s": 1.0,
"error": "RuntimeError: D 组 1 条 FAIL：D1 实际请求间隔小于 min_interval：['szse', 'sina', 'em_push2']。明细 baidu_",
"key": "accept",
"name": "验收 D 组",
"rows": null,
"stage": "S9",
"status": "failed",
"status_label": "failed"
}
],
"steps_total": 9,
"tone": "ok",
"updated_at": "2026-12-01T01:27:33"
},
{
"as_of": "2026-11-27",
"bad": 0,
"ok": 7,
"progress": "已完成 7/9，下一步 —",
"source": "state\\pipeline\\2026-11-27.json",
"steps": [
{
"duration_s": 60.3,
"error": null,
"key": "probe",
"name": "数据源连通性",
"rows": 34,
"stage": "S1",
"status": "ok",
"status_label": "完成"
},
{
"duration_s": 0.4,
"error": "SkipStep: 采集步只服务当日：as_of=2026-11-27 ≠ 今天 2026-11-29。资金流是实时抓取，没有 2026-11-27 的历史快照；强行跑会把今日数据记到别的日期名下。",
"key": "flow",
"name": "资金流落盘",
"rows": null,
"stage": "S2",
"status": "skipped",
"status_label": "跳过"
},
{
"duration_s": 0.0,
"error": "SkipStep: 采集步只服务当日：as_of=2026-11-27 ≠ 今天 2026-11-29。财联社快讯是实时流，补历史日无从抓取；照跑会让 2026-11-27 的事件混入今日快讯。",
"key": "ingest",
"name": "事件候选采集",
"rows": null,
"stage": "S3",
"status": "skipped",
"status_label": "跳过"
},
{
"duration_s": 0.1,
"error": null,
"key": "events",
"name": "事件层 E_score",
"rows": 0,
"stage": "S4",
"status": "ok",
"status_label": "完成"
},
{
"duration_s": 18.9,
"error": null,
"key": "breadth",
"name": "市场广度",
"rows": 327,
"stage": "S5",
"status": "ok",
"status_label": "完成"
},
{
"duration_s": 35.8,
"error": null,
"key": "factors",
"name": "F 因子",
"rows": 300,
"stage": "S6",
"status": "ok",
"status_label": "完成"
},
{
"duration_s": 0.0,
"error": null,
"key": "config",
"name": "配置闸门",
"rows": 54,
"stage": "S7",
"status": "ok",
"status_label": "完成"
},
{
"duration_s": 18.1,
"error": null,
"key": "chain",
"name": "九步传导链",
"rows": 435,
"stage": "S8",
"status": "ok",
"status_label": "完成"
},
{
"duration_s": 0.7,
"error": null,
"key": "accept",
"name": "验收 D 组",
"rows": 6,
"stage": "S9",
"status": "ok",
"status_label": "完成"
}
],
"steps_total": 9,
"tone": "ok",
"updated_at": "2026-11-29T21:27:30"
},
{
"as_of": "2026-11-26",
"bad": 0,
"ok": 6,
"progress": "已完成 6/9，下一步 —",
"source": "state\\pipeline\\2026-11-26.json",
"steps": [
{
"duration_s": 27.8,
"error": null,
"key": "probe",
"name": "数据源连通性",
"rows": 34,
"stage": "S1",
"status": "ok",
"status_label": "完成"
},
{
"duration_s": 0.5,
"error": "SkipStep: 采集步只服务当日：as_of=2026-11-26 ≠ 今天 2026-12-01。资金流是实时抓取，没有 2026-11-26 的历史快照；强行跑会把今日数据记到别的日期名下。",
"key": "flow",
"name": "资金流落盘",
"rows": null,
"stage": "S2",
"status": "skipped",
"status_label": "跳过"
},
{
"duration_s": 0.0,
"error": "SkipStep: 采集步只服务当日：as_of=2026-11-26 ≠ 今天 2026-12-01。财联社快讯是实时流，补历史日无从抓取；照跑会让 2026-11-26 的事件混入今日快讯。",
"key": "ingest",
"name": "事件候选采集",
"rows": null,
"stage": "S3",
"status": "skipped",
"status_label": "跳过"
},
{
"duration_s": 0.1,
"error": null,
"key": "events",
"name": "事件层 E_score",
"rows": 0,
"stage": "S4",
"status": "ok",
"status_label": "完成"
},
{
"duration_s": 18.1,
"error": null,
"key": "breadth",
"name": "市场广度",
"rows": 328,
"stage": "S5",
"status": "ok",
"status_label": "完成"
},
{
"duration_s": 33.3,
"error": null,
"key": "factors",
"name": "F 因子",
"rows": 300,
"stage": "S6",
"status": "ok",
"status_label": "完成"
},
{
"duration_s": 0.0,
"error": null,
"key": "config",
"name": "配置闸门",
"rows": 54,
"stage": "S7",
"status": "ok",
"status_label": "完成"
},
{
"duration_s": 23.1,
"error": null,
"key": "chain",
"name": "九步传导链",
"rows": 435,
"stage": "S8",
"status": "ok",
"status_label": "完成"
},
{
"duration_s": 1.0,
"error": "RuntimeError: D 组 1 条 FAIL：D1 实际请求间隔小于 min_interval：['szse', 'sina', 'em_push2']。明细 baidu_",
"key": "accept",
"name": "验收 D 组",
"rows": null,
"stage": "S9",
"status": "failed",
"status_label": "failed"
}
],
"steps_total": 9,
"tone": "ok",
"updated_at": "2026-12-01T01:27:31"
},
{
"as_of": "2026-11-20",
"bad": 0,
"ok": 6,
"progress": "已完成 6/9，下一步 —",
"source": "state\\pipeline\\2026-11-20.json",
"steps": [
{
"duration_s": 28.8,
"error": null,
"key": "probe",
"name": "数据源连通性",
"rows": 34,
"stage": "S1",
"status": "ok",
"status_label": "完成"
},
{
"duration_s": 0.4,
"error": "SkipStep: 采集步只服务当日：as_of=2026-11-20 ≠ 今天 2026-12-01。资金流是实时抓取，没有 2026-11-20 的历史快照；强行跑会把今日数据记到别的日期名下。",
"key": "flow",
"name": "资金流落盘",
"rows": null,
"stage": "S2",
"status": "skipped",
"status_label": "跳过"
},
{
"duration_s": 0.0,
"error": "SkipStep: 采集步只服务当日：as_of=2026-11-20 ≠ 今天 2026-12-01。财联社快讯是实时流，补历史日无从抓取；照跑会让 2026-11-20 的事件混入今日快讯。",
"key": "ingest",
"name": "事件候选采集",
"rows": null,
"stage": "S3",
"status": "skipped",
"status_label": "跳过"
},
{
"duration_s": 0.0,
"error": null,
"key": "events",
"name": "事件层 E_score",
"rows": 0,
"stage": "S4",
"status": "ok",
"status_label": "完成"
},
{
"duration_s": 18.9,
"error": null,
"key": "breadth",
"name": "市场广度",
"rows": 328,
"stage": "S5",
"status": "ok",
"status_label": "完成"
},
{
"duration_s": 36.2,
"error": null,
"key": "factors",
"name": "F 因子",
"rows": 300,
"stage": "S6",
"status": "ok",
"status_label": "完成"
},
{
"duration_s": 0.0,
"error": null,
"key": "config",
"name": "配置闸门",
"rows": 54,
"stage": "S7",
"status": "ok",
"status_label": "完成"
},
{
"duration_s": 21.9,
"error": null,
"key": "chain",
"name": "九步传导链",
"rows": 435,
"stage": "S8",
"status": "ok",
"status_label": "完成"
},
{
"duration_s": 1.0,
"error": "RuntimeError: D 组 1 条 FAIL：D1 实际请求间隔小于 min_interval：['szse', 'sina', 'em_push2']。明细 baidu_",
"key": "accept",
"name": "验收 D 组",
"rows": null,
"stage": "S9",
"status": "failed",
"status_label": "failed"
}
],
"steps_total": 9,
"tone": "ok",
"updated_at": "2026-12-01T01:27:29"
}
]
},
"endpoint": "runs",
"job_id": null,
"job_started_at": null,
"method": "GET",
"ok": true,
"source": "real",
"ts": "2026-12-04 15:47:17"
},
"/api/theme/list": {
"data": {
"count": 5,
"default": "ink",
"themes": [
{
"desc": "低饱和青柠，长时间看不刺眼",
"id": "ink",
"label": "青柠暗色",
"scheme": "dark"
},
{
"desc": "紫主 / 绿健康 / 青刻度，带网格",
"id": "neon",
"label": "科幻霓虹",
"scheme": "dark"
},
{
"desc": "亮底冷灰，投屏与打印友好",
"id": "tool",
"label": "冷灰日间",
"scheme": "light"
},
{
"desc": "亮底暖纸，文档感",
"id": "paper",
"label": "暖纸文档",
"scheme": "light"
},
{
"desc": "蓝主 / 青健康，低刺激长看",
"id": "ocean",
"label": "深海蓝",
"scheme": "dark"
}
]
},
"endpoint": "theme/list",
"job_id": null,
"job_started_at": null,
"method": "GET",
"ok": true,
"source": "real",
"ts": "2026-12-04 15:47:16"
},
"/api/trace": {
"data": {
"available_runs": [
"PT-R49-C2-legal-asset",
"PT-R49-C1-illegal-asset",
"RUN-20261204-121039",
"PT-R45-002-bad-default-total-asset",
"PT-R45-001-override-total-asset",
"PT-R45-002-illegal-total-asset",
"PT-R34-002-illegal-total-asset",
"PT-R34-001-normal"
],
"error_code": "MISSING_RUN_ID",
"message": "缺 run_id 参数。可用 run_id：PT-R49-C2-legal-asset, PT-R49-C1-illegal-asset, RUN-20261204-121039, PT-R45-002-bad-default-total-asset, PT-R45-001-override-total-asset, PT-R45-002-illegal-total-asset, PT-R34-002-illegal-total-asset, PT-R34-001-normal",
"ok": false,
"recorded": false
},
"endpoint": "trace",
"job_id": null,
"job_started_at": null,
"method": "GET",
"ok": true,
"source": "real",
"ts": "2026-12-04 15:47:17"
},
"/api/trace/runs": {
"data": {
"count": 8,
"dir_exists": true,
"note": null,
"ok": true,
"runs": [
{
"file": "state\\run_trace\\PT-R49-C2-legal-asset.json",
"generated_at": null,
"invalid_reasons": [],
"params_count": 5,
"readable": true,
"run_id": "PT-R49-C2-legal-asset",
"steps_count": 5,
"verdict": "green"
},
{
"file": "state\\run_trace\\PT-R49-C1-illegal-asset.json",
"generated_at": null,
"invalid_reasons": [
"chain.total_asset=5000.0 超出 range [10000, 100000000]（source=override，未回落默认值）"
],
"params_count": 5,
"readable": true,
"run_id": "PT-R49-C1-illegal-asset",
"steps_count": 5,
"verdict": "red"
},
{
"file": "state\\run_trace\\RUN-20261204-121039.json",
"generated_at": null,
"invalid_reasons": [
"factors: RuntimeError: rc=4：[guard] 请求 end=2026-12-04（交易日），但产出末日 2026-12-03，缺 1 个交易日：['2026-12-04'] —— 源数据未发布？少一行就是假成功 | [guard] 不写盘、不返回 0：f 步不许在被要求的日子上静默少行"
],
"params_count": 57,
"readable": true,
"run_id": "RUN-20261204-121039",
"steps_count": 9,
"verdict": "red"
},
{
"file": "state\\run_trace\\PT-R45-002-bad-default-total-asset.json",
"generated_at": null,
"invalid_reasons": [
"chain.total_asset=5000.0 超出 range [10000, 100000000]（source=yaml_default，未回落默认值）"
],
"params_count": 5,
"readable": true,
"run_id": "PT-R45-002-bad-default-total-asset",
"steps_count": 5,
"verdict": "red"
},
{
"file": "state\\run_trace\\PT-R45-001-override-total-asset.json",
"generated_at": null,
"invalid_reasons": [
"chain.total_asset=5000.0 超出 range [10000, 100000000]（source=override，未回落默认值）"
],
"params_count": 5,
"readable": true,
"run_id": "PT-R45-001-override-total-asset",
"steps_count": 5,
"verdict": "red"
},
{
"file": "state\\run_trace\\PT-R45-002-illegal-total-asset.json",
"generated_at": null,
"invalid_reasons": [
"chain.total_asset=5000.0 超出 range [10000, 100000000]（source=yaml_default，未回落默认值）",
"反控制失败：chain.total_asset 未被记为 override（疑似静默回落默认值）"
],
"params_count": 5,
"readable": true,
"run_id": "PT-R45-002-illegal-total-asset",
"steps_count": 5,
"verdict": "red"
},
{
"file": "state\\run_trace\\PT-R34-002-illegal-total-asset.json",
"generated_at": null,
"invalid_reasons": [
"chain.total_asset=-50000.0 超出 range [10000, 100000000]（source=override，未回落默认值）"
],
"params_count": 5,
"readable": true,
"run_id": "PT-R34-002-illegal-total-asset",
"steps_count": 5,
"verdict": "red"
},
{
"file": "state\\run_trace\\PT-R34-001-normal.json",
"generated_at": null,
"invalid_reasons": [],
"params_count": 5,
"readable": true,
"run_id": "PT-R34-001-normal",
"steps_count": 5,
"verdict": "green"
}
],
"trace_dir": "state\\run_trace"
},
"endpoint": "trace/runs",
"job_id": null,
"job_started_at": null,
"method": "GET",
"ok": true,
"source": "real",
"ts": "2026-12-04 15:47:17"
}
};
window.__NJ_SNAP_AT__ = "2026-12-04 15:47:18";
