# 每日复盘 2026-11-27 · 账户 `sim`

> 生成时间：2026-11-28T00:32:42+00:00　|　数据：paper=0 csv=0 ocr=0，去重后 0 笔（OCR 仅审计，不参与指标与干预）


## 1 今日盈亏

- 已实现盈亏（已平仓、含手续费）：**+1,696.80 元**
- 已平仓 98 笔 / 成交 213 笔；胜率 71%；盈亏比 2.57；手续费合计 1,079.35 元
- 期末权益 101,764.95 元（初始 100,000 元）；与已实现盈亏之差＝未平仓按最近成交价估值的浮盈亏

**各策略贡献**

| 策略 | 平仓笔数 | 盈亏(元) | 胜率 |
|---|---|---|---|
| P20260803-B-0002 | 20 | +640.00 | 90% |
| P20260803-C-0003 | 20 | +480.00 | 80% |
| P20260803-A-0001 | 33 | +440.00 | 67% |
| P20260803-A-0004 | 20 | +240.00 | 65% |
| PKG-B-002 | 3 | -71.40 | 33% |
| PKG-A-001 | 2 | -31.80 | 0% |
| **合计** | 98 | +1,696.80 | — |

- 与基准对比：sh510300 区间收益 **+15.93%**；本账户区间收益 +1.76%

## 2 D 的判断依据（今天为什么买 / 为什么不买）

⚠ D 未提供 `s0 / s_final` 列：本节降级为 F 层摘要（无法逐标的解释传导链）。
- `f_total=1.0` / `f_raw=1.0` / dry=True / 告警=无

| 日期 | 策略 | 标的 | D 给的原因 | 成交结果 |
|---|---|---|---|---|
| 2026-11-26 | D-GATE | sh510050 | — | skip_no_next_day |
| 2026-11-26 | D-GATE | sh510500 | — | skip_no_next_day |
| 2026-11-26 | D-GATE | sh512600 | — | skip_no_next_day |
| 2026-11-26 | D-GATE | sh515550 | — | skip_no_next_day |
| 2026-11-26 | D-GATE | sh515650 | — | skip_no_next_day |
| 2026-11-26 | D-GATE | sh515790 | — | skip_no_next_day |
| 2026-11-26 | D-GATE | sh560860 | — | skip_no_next_day |
| 2026-11-26 | D-GATE | sh560980 | — | skip_no_next_day |
| 2026-11-26 | D-GATE | sz159670 | — | skip_no_next_day |
| 2026-11-26 | D-GATE | sz159672 | — | skip_no_next_day |
| 2026-11-26 | D-GATE | sz159689 | — | skip_no_next_day |
| 2026-11-26 | D-GATE | sz159855 | — | skip_no_next_day |
| 2026-11-26 | D-GATE | sz159918 | — | skip_no_next_day |
| 2026-11-26 | D-GATE | sz159928 | — | skip_no_next_day |

**一句话解释**：
- 买/卖出手 14 张，实际成交 0 张（未成交原因见「成交结果」列）。

## 3 数据变化

- **F 层**（2026-11-27）：`f_total=1.0`，`f_raw=1.0`，dry=True；告警 0 条：`无`
- F 因子变化：F_volume: 0.90→1.00
- **市场宽度**：涨 5384 / 跌 181 / 平 43，涨停 503、炸板 93；下跌家数变化 -3463

- **D 三层突变**（as_of 2026-11-18）：8 条
  - `etf_amount_sum`（tencent）single 2026-07-17 值=586481583833.97 z=3.1799
  - `etf_amount_sum`（tencent）cusum 2026-10-20 值=480042779825.516 cusum=4.4071
  - `etf_amount_sum`（tencent）cusum 2026-10-22 值=529937573747.857 cusum=5.3786
  - `etf_amount_sum`（tencent）single 2026-10-23 值=616864792840.874 z=3.3111
  - `etf_up_down_ratio`（tencent）single 2026-07-27 值=37.69230769230769 z=6.945
  - `etf_up_down_ratio`（tencent）cusum 2026-07-27 值=37.69230769230769 cusum=6.445
  - `etf_up_down_ratio`（tencent）single 2026-09-18 值=20.34246575342466 z=3.1967
  - `etf_median_pct`（tdx）single 2026-07-17 值=-3.789 z=-3.0099
- **tracking 中**：0 个源（无）
- tracking 最长剩余天数：0
- 覆盖说明：as_of 当日 breadth_daily / f_daily 无覆盖时，只用 etf_daily 的派生序列（真实数据，不编造）

**suspect / 降级源**（不进 D 的折减计算）：
- `chinabond`（可选）降级：页面可达且表头在（颜色/曲线名称/待偿期/收益率），但数据行由 JS 动态渲染、服务端为空壳 → 取不到收益率数值，需换
- `chinamoney`（可选）降级：ShiborHis 返回曲线配置项而非利率数值（data keys=['baseCurveCfgList', 'endD
- `sw`（可选）降级：行业分类 xls 可下载 1167360 字节（需 xlrd 解析，D 落盘后二次处理）
- `baidu_gst`（可选）不可用：HTTP 403 + hit risk（百度 IP 级风控 / captcha，非参数问题）；三种 UA/Accept 
- `iwencai`（可选）不可用：需 API Key / 登录态；按红线不索要凭据、不伪造结果
- `mootdx`（可选）不可用：mootdx 未安装（ModuleNotFoundError）→ 需 pip install mootdx
- `ths_basic`（可选）不可用：HTTP 403：同花顺反爬拒绝（非东财，按铁律不重试）
- `sseinfo`（可选）降级：首页可解析公司入口 10 个；问答正文接口 ajax/feeds.do status=500（500）→ 问答数据取不到

- tracking 状态：F 因子 dry 期内只记录不折减（P0 第 25 项），本日不参与权重调整。

## 4 策略健康度

| 策略 | verdict | 权重 | IR₂₀ | IR₆₀ | MDD₆₀ | 连亏 | 变化 | since | 原因 |
|---|---|---|---|---|---|---|---|---|---|
| D-GATE | healthy | 1.0 | 7.75 | 7.75 | -0.03% | 0 | 新增 | 2026-11-27 | 20日IR +7.75，60日IR +7.75，连亏0笔（<2 阈），60日MDD -0.03%（未破 -6% 阈） |
| P20260803-A-0001 | healthy | 1.0 | 2.13 | 3.61 | -0.04% | 1 | 新增 | 2026-11-27 | 20日IR +2.13，60日IR +3.61，连亏1笔（<2 阈），60日MDD -0.04%（未破 -6% 阈） |
| P20260803-A-0004 | broken | 0.0 | -4.75 | 3.35 | -0.28% | 7 | 新增 | 2026-11-27 | 已于 2026-11-17T06:58:08+00:00 判 broken，需人工恢复（写 operator 执行 resume）后才回升 |
| P20260803-B-0002 | watch | 0.7 | 6.57 | 9.56 | -0.08% | 2 | 新增 | 2026-11-27 | 连亏2笔 |
| P20260803-C-0003 | degraded | 0.4 | 2.13 | 6.84 | -0.16% | 4 | 新增 | 2026-11-27 | 连亏4笔 |
| PKG-A-001 | warmup | 1.0 | — | — | -0.07% | 2 | 新增 | 2026-11-27 | 样本不足 N=12，暂不判定（阈值 20 个交易日） |
| PKG-B-002 | warmup | 1.0 | — | — | -0.09% | 2 | 新增 | 2026-11-27 | 样本不足 N=12，暂不判定（阈值 20 个交易日） |

**冷启动说明**：PKG-A-001（样本不足 N=12，暂不判定（阈值 20 个交易日））、PKG-B-002（样本不足 N=12，暂不判定（阈值 20 个交易日））。冷启动期权重强制 1.0，只记录不降权（P-E §3.1 / T-16）。

**需人工恢复**：P20260803-A-0004（已于 2026-11-17T06:58:08+00:00 判 broken，需人工恢复（写 operator 执行 resume）后才回升）。broken 权重为 0，指标回升也不会自动回升，必须人工 `resume`。

## 5 今日待决

**待审批干预**（E 只建议，人点批准）：

| ID | 策略 | 动作 | 参数 | 状态 | 来源 | 原因 |
|---|---|---|---|---|---|---|
| IV-d48f6a7c4dd2 | P20260803-A-0004 | adjust_weight | {"from": 1.0, "verdict": "broken", "weight_coeff": 0.0} | pending | paper | verdict=broken，连亏7笔 ≥7 |
| IV-28d89c8d24be | P20260803-A-0004 | adjust_weight | {"from": 1.0, "verdict": "broken", "weight_coeff": 0.0} | pending | paper | verdict=broken，已于 2026-11-17T06:58:08+00:00 判 broken，需人工恢复（写 |
| IV-84e6da3040cc | P20260803-B-0002 | adjust_weight | {"from": 1.0, "verdict": "watch", "weight_coeff": 0.7} | pending | paper | verdict=watch，连亏2笔 |
| IV-cbdaf5b49728 | P20260803-C-0003 | adjust_weight | {"from": 1.0, "verdict": "degraded", "weight_coeff": 0.4} | pending | paper | verdict=degraded，连亏4笔 |
| IV-956b8c0a3dbd | P20260803-A-0004 | adjust_weight | {"from": 1.0, "verdict": "broken", "weight_coeff": 0.0} | pending | paper | verdict=broken，已于 2026-11-17T06:58:08+00:00 判 broken，需人工恢复（写 |
| IV-65da98a9d94d | P20260803-B-0002 | adjust_weight | {"from": 1.0, "verdict": "watch", "weight_coeff": 0.7} | pending | paper | verdict=watch，连亏2笔 |
| IV-99a54af3bc67 | P20260803-C-0003 | adjust_weight | {"from": 1.0, "verdict": "degraded", "weight_coeff": 0.4} | pending | paper | verdict=degraded，连亏4笔 |
| IV-940feb534f96 | P20260803-A-0004 | adjust_weight | {"from": 1.0, "verdict": "broken", "weight_coeff": 0.0} | pending | paper | verdict=broken，已于 2026-11-17T06:58:08+00:00 判 broken，需人工恢复（写 |
| IV-11f10452ee47 | P20260803-B-0002 | adjust_weight | {"from": 1.0, "verdict": "watch", "weight_coeff": 0.7} | pending | paper | verdict=watch，连亏2笔 |
| IV-d52dbb196805 | P20260803-C-0003 | adjust_weight | {"from": 1.0, "verdict": "degraded", "weight_coeff": 0.4} | pending | paper | verdict=degraded，连亏4笔 |
- 被护栏拦下：P20260803-A-0004：参数组合 324f2cf624e248a7 在 24h 内已提交过；P20260803-B-0002：参数组合 73b2fb80ba4527f6 在 24h 内已提交过；P20260803-C-0003：参数组合 84ecb08019a0a303 在 24h 内已提交过；D-GATE：healthy 且权重已满 1.0；P20260803-A-0001：healthy 且权重已满 1.0；PKG-A-001：冷启动 warmup：样本不足，不降权；PKG-B-002：冷启动 warmup：样本不足，不降权

- 冲突队列：无（D 未提供冲突/未触发）

**RAISE / 未决项**：
- RAISE-01 PTrade 能否导出交割单 CSV（未验）→ csv 通道当前用夹具/人工导入，paper 仍为主线
- RAISE-25 截图无手续费列时如何补（E：默认费率补 + 标 unknown），且本机无 OCR 引擎（pytesseract/tesseract 未装），ocr 通道只能吃旁路文本
- RAISE-09 F 因子阈值未校准（dry 期只记录不折减，E 不据此降权）
- E-RAISE-A：D 已产出 d/out/orders_*.csv（实测 orders_20231229.csv 437 行），但缺 side / strategy_id / s0 / s_final 列 → 第 2 节降级为 F 层摘要、方向按 buy 推断；D 补齐这几列后自动恢复逐标的解释（无需改 E）

- 全局锁：未开启
