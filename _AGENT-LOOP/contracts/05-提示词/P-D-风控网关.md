# P-D · 风控网关任务卡（可直接执行）

> 前置：先读 `P0-公共宪法.md`（25 项决策）+ `06-契约-D网关-v3.md`（§11–§15，结构与字段）。
> **数值公式的唯一实现在本卡 §七 第 6/6b/7/8/9 步**；`06` 只定义结构与字段，不再写仓位公式。冲突以本卡 §七 为准。
> 工作根：**你自己当前工作空间下的 `quant\` 目录**（不存在就先创建；本提示词中所有相对路径均锚定工作根）。⚠ 所有中间产物、最终产物、数据库、日志**一律写在工作根内**，禁止写到工作根以外的任何路径（包括 WorkBuddy 工作空间、用户主目录或其他外部绝对路径）。
> 本卡做三件事：**接数据源 → 算 F 因子与事件 → 出交易指令**。
> **不做因子挖掘、不做绩效复盘、不下单。**

---

## 一、一句话任务

把 34 个数据源接成「F 因子 + 事件」，按 `S_final = S₀ × E_score × WatchList_coeff × F_total` 算出每只 ETF 的目标仓位，输出一张可人工执行的指令表。

**本卡不做任何真实交易。** 输出是 CSV + 界面数据，下单靠人。

---

## 二、交付物

```
quant/d/
├─ sources/
│   ├─ registry.yaml        34 个源的登记表（三档重要度 + 限流参数）
│   ├─ base.py              统一取数接口 + 限流器 + 重试 + 落盘
│   ├─ s_tencent.py …       每个源一个适配器（按 §三 分档）
│   └─ _probe.py            连通性自检（34 个逐源打一次）
├─ f/
│   ├─ registry.yaml        16 个 F 因子定义（阈值、折减、数据依赖）
│   ├─ compute.py           F 因子计算（含 4 条 M 子判定、3 条 L 子判定）
│   ├─ anomaly.py           三层突变检测 + tracking 状态机
│   └─ f_daily.parquet      每日每因子一行的结果
├─ events/
│   ├─ manual.csv           人工录入（event_id, theme_id, level, w, 生效日）
│   └─ resolve.py           主题簇归并 + 复发递减 + 衰减
├─ gate/
│   ├─ score.py             S_final 计算（九步传导链）
│   └─ orders.py            仓位 → 手数 → 指令表
├─ out/
│   ├─ scores_YYYYMMDD.parquet   每只 ETF 的完整拆解
│   ├─ orders_YYYYMMDD.csv       最终指令（含未发单原因）
│   └─ alerts_YYYYMMDD.json      突变告警与 tracking 状态
└─ config.yaml              全部可调参数（改这个不用改代码）
```

---

## 二·B、接口约定（**为金标准 F2–F5 对拍而定，签名照抄即可直接验收**）

2026-11-16 第二方补：契约此前只说"要有 score.py / orders.py"，没定函数签名，导致 F2–F5 金标准写好了却没有可调入口。以下签名一经确定即为验收契约的一部分。

```python
# quant/d/gate/score.py
def score_chain(S0: float, E_score: float, WatchList_coeff: float, F_total: float,
                H_strategy: float, H_regime: float, t_low: float = 0.26) -> dict:
    """九步链第 5–7 步。返回 {'S_final': float, 'w_target': float, 'w_capped': float}
    硬约束：S_final 不含 H；t_low 只在乘 H 之前判一次。"""

# quant/d/gate/orders.py
def order_layer(w_capped: float, total_asset: float, price: float,
                lot: int = 100, min_order_amount: float = 2000) -> dict:
    """第 8–9 步。返回 {'qty': int, 'amount': float, 'emitted': bool}
    硬约束：只用 w_capped（禁 w_target）；min_order_amount 只过滤碎单，不是仓位地板。"""

# quant/d/gate/__init__.py（对拍统一入口）
def run_case(inp: dict) -> dict:
    """入参 = 金标准 input 原样（含 S0… 或 含 S_final…；F3 直接给 w_capped）；
    出参 = 期望字段的超集，至少含 S_final / w_target / w_capped / qty / amount / emitted。"""
```

对拍命令（审计侧可直接跑，不必读 dsh 代码）：

```
python scripts/run_golden_d.py --impl d.gate:run_case --quant <dsh 的 quant 路径>
```

`S_final` 等字段名**必须一字不差**——对拍器按字段名取值，改名即视为未实现。

---

## 三、34 个数据源：三档 + 限流铁律

**全部接入，但按档位排期与采样频率。** 重要度低的不主动看，只做突变监控。

### 3.1 必选档（7 个，每天必取，缺失即告警）

| 源 | 用途 | 限制 |
|---|---|---|
| 腾讯财经 | 实时价、ETF 行情、指数成交额 | 可并发 5 路；K 线单次 ≤640 根 |
| 通达信盘后包 | 全市场日线交叉校验 | 低风险 |
| baostock | 换手率、上市退市日 | **查询 10–15 次后卡死**，必须单会话批量 |
| 上交所 | ETF 份额 | 低风险 |
| 深交所 | 交易日历、ETF 份额 | 低风险 |
| 中证指数 | 指数成分、PE | 低风险 |
| 国证指数 | 深市指数成分 | 低风险 |

### 3.2 建议档（6 个，每天取，但失败不阻塞）

财联社、华尔街见闻、央视网、巨潮公告、东财 datacenter、**同花顺热点**（你已升必选，只留 30 天）。

### 3.3 可选档（21 个，默认低频，只在突变时提升采样）

新浪（复权/期权 IV）、中债、货币网、人民银行、统计局、中金所、上金所、上期所、上期能源、郑商所、广期所、北交所、申万、同花顺 hsgt、东财 push2、百度股市通、iwencai（需 Key）、mootdx、东财 reportapi、同花顺 basic、上证 e 互动。

**可选档的用法**：日 1 次例行采样 → 算突变分 → **只有触发时才进 D**，且 tracking 期提升到日 3 次。平时不参与任何决策。

### 3.4 限流铁律（写进 `base.py`，不可绕过）

```python
# 每个源在 registry.yaml 里配 min_interval / max_concurrency / 退避
baostock:      min_interval=0,  max_concurrency=1,  batch_only=True   # 单会话批量，卡死重启进程
tencent_quote: min_interval=0.25, max_concurrency=5
tencent_kline: min_interval=0.5,  max_concurrency=3   # 三域名轮换，每 500 次换一个
eastmoney:     min_interval=1.5,  max_concurrency=1   # 串行 + 随机抖动 ±0.5s
sina:          min_interval=0.3,  max_concurrency=2
交易所官方:      min_interval=1.0,  max_concurrency=1
```

**东财 403 不重试**（越重试封得越久，封禁可达 20 小时）。403 记录到 `alerts` 并跳过当天该源。

**自证**：`python -m d.sources._probe` 逐源输出 `源名 / 状态码 / 耗时 / 返回字段数 / 是否可用`。34 行全出，不允许"跳过某源"。

---

## 四、F 因子：16 个，默认开 3 个（其余 dry 或关）

### 4.1 默认开启（3 个）

| 因子 | 子判定 | 阈值参数 | 折减 |
|---|---|---|---|
| `F_volume` | M1 水平 | `vol_pct=20%`（两市成交额 250 日分位 <） | 0.90 |
| | M2 变化 | `vol_drop=-30%`（5日均÷20日均−1 <） | 0.85 |
| | M3 背离 | `vol_diverge`：额 +20% **且** 指数 20 日 < 0 | 0.85 |
| | M4 极端 | `vol_panic`：分位 >97% 且 指数 5 日 <−3% | 0.80 |
| `F_breadth` | 宽度 | `breadth_ratio=0.5`（5 日涨跌家数比均值 <） | 0.85 |
| `F_limit` | 涨停数 | `limit_up_cnt=20`（< 家） | 0.90 |
| | 炸板率 | `zhaban_rate=40%`（> ） | 0.90 |

### 4.2 默认关闭（13 个）

`F_oil / F_fx / F_rate / F_credit / F_vix / F_commodity / F_north / F_margin / F_news / F_liquid / F_share / F_valuation / F_basis`——阈值与数据依赖见 `f/registry.yaml`，用户勾选后才参与计算。

**`F_liquid` 三条子判定**：`L1` 自身分位 <10% → 0.70；`L2` 当日/20均 <0.5 → 0.50；`L3` 当日/池内中位 <0.30 → 0.60。

### 4.3 合成（硬规则）

```
F_total = min( 所有启用的 F_i )   # 不连乘 / 不按启用顺序截断 / 不设任何下限
```

**禁止连乘。** 禁把 `F_volume` 的 4 条子判定拆成 4 个因子（M1 地量与 M2 缩量常同时出现，拆开会把一次风险算两遍）。

### 4.4 **dry 模式（前 3 个月强制）**

```yaml
f_dry_run: true      # 前 3 个月默认 true
```

dry 模式下的行为：
- 照常计算、照常记录 `f_daily.parquet`、照常出 `alerts`
- **`F_total` 强制 = 1.0**，不参与 `S_final`
- 界面显示"今日本应触发 N 次，折减本应为 0.XX"
- 满 3 个月后由人决定是否 `f_dry_run: false`

**代码层强制**：`f_dry_run=true` 时 `compute.py` 返回的系数必须在写入 `S_final` 前被覆盖为 1.0，不是靠"记得别用"。

**自证**：dry 模式下随机抽一天，`scores_*.parquet` 里 `f_total` 必须全是 1.0，而 `f_raw` 有非 1.0 值。

---

## 五、突变检测与 tracking

### 5.1 三层（缺一即漏报）

| 类型 | 公式 | 触发 |
|---|---|---|
| 单日 | `z = (x − μ60)/σ60` | `\|z\| ≥ 3` |
| **持续漂移** | `CUSUM_t = max(0, CUSUM_{t−1} + z_t − 0.5)` | `≥ 4` |
| N 日累积 | `(x_t/x_{t−N} − 1)/(σ_daily·√N)` | `≥ 3` |

### 5.2 tracking 分档（写进 `registry.yaml`）

| 档 | 天数 | 采样 | 源 |
|---|---|---|---|
| 快 | **3** | 日 3 次 | 原油/商品期货、北向、涨跌家数、热点情绪、全市场成交额 |
| 中 | 5 | 日 3 次 | VIX/期权 IV、新闻密度、ETF 份额、基差、ETF 成交额 |
| 慢 | **10** | 日 2 次 | 汇率、10Y 国债、DR007、信用利差、指数估值 |
| 极慢 | 20 | 日 1 次 | 社融、PMI、LPR、季报 |

**同 theme 快慢共存取最长。** 双源交叉超差 → 标 `suspect`，**两个源都不入 D**。

**自证**：构造一段"首日 +10%、之后每天 +3%"的假数据，`anomaly.py` 必须同时报出 `single`、`cusum`、`drift` 三类，且 tracking 天数取该源的档位。

---

## 六、事件层

### 6.1 录入（一期人工，AI 只做候选推荐）

`events/manual.csv` 字段：`event_id, theme_id, level(L0/L1/L2/L3), w_base, scope, symbols, effective_date, note`。

**必须带 `theme_id`**（如"中东局势""某公司业绩暴雷"）。同一 theme 只贡献一个折减值。

### 6.2 衰减（第 18 项决策）

```
有效强度 = w_base × 0.8^(n−1) × 0.9^(距最后一次出现的天数)
单主题折减封顶：≤ 本层 W_Lx × 1.2
```

- decay **从最后一次出现起算**，不是首次
- `n` = 该 theme 累计出现次数（第 1 次 1.0，第 2 次 0.8…）
- 同一 `event_id` 转载合并，只计一次

### 6.3 层内合成

```
Sum_w = min( Σ(wᵢ × decayᵢ), 1 )          # 外层限幅，防两条公告清零
Level_Lx = max(1 − Sum_w × W_Lx, 0)
E_score = Π(所有"有事件"的 Level_Lx)        # 无事件的层从乘积中省略，不写 1
```

`W_Lx` 默认 0.80 / 0.40 / 0.20 / 0.10，**必须满足 W_L0 ≥ W_L1 ≥ W_L2 ≥ W_L3**，UI 保存时校验，倒挂拒绝。

**语义定案（D26，2026-11-16）**：层级绝对压制优先——`W_Lx` 是**层级折减上限**（跨层级不可比），`wᵢ` 只在**同层内**区分事件强弱（0–1），二者相乘不属语义重叠。防「低层级反超高层级」由三道既有机制保证：① 各层 `wᵢ` 层内下限（06 §11.2）；② `W_Lx` 单调校验；③ 数学恒等式 `Level_Lx = 1−Sum_w·W_Lx ≥ 1−W_Lx > 1−W_L(x−1)`（Sum_w 已限幅 ≤1，低层折减天然不超过高层上限，恒成立）。**只作加载自检断言 `assert Level_Lx ≥ 1 − W_L(前一层)`，不新增公式**；theme 复发衰减 `0.8^(n−1)` 乘在 `wᵢ` 上参与同层求和（§6.2），不改变层级结构。

---

## 七、九步传导链（每一步都要落字段）

```
1  S₀        = 上游信号置信分（A/B/C 给的，原样用）
2  E_score   = 事件层（§六）
3  WatchList = 观察名单 1.0 / 0.5 / 黑名单 block_buy
4  F_total   = min( 所有启用的 F_i )   # dry 期强制 1.0（见 §二 4.3）
5  S_final   = S₀ × E_score × WatchList_coeff × F_total
6  w_target  = S_final ≥ t_low ? S_final : 0          # t_low = 0.26（= UI 的 26 分）；只在此判一次
6b w_target  = w_target × H_strategy × H_regime       # 健康度在此乘，不进 S_final；折减后【不再】判 t_low
   # 定夺（W-1）：t_low 是准入门槛，H 是连续折减，职责不同。折减后若再判一次，
   # degraded(0.4) 会被二值化成清仓，H 失去连续调节意义。小仓位的地板是第 9 步 2000 元门槛。
7  w_capped  = min(w_target, 0.20, 行业上限, 账户剩余)  # ← 后面必须只用 w_capped
8  qty       = floor(w_capped × 总资产 / price / 100) × 100
9  门槛      = qty × price ≥ min_order_amount(=2000) ? 发单 : 记 suppressed
               # 原 5000 是为「单标 2 万」设的，与 Top-5 的调仓粒度不匹配：
               # 排名从 2 掉到 5，调仓额只有 2000 元级，5000 会把微调全部吃掉，
               # 结果是「整仓进出」能执行、权重微调全被抑制，CSV 里全是 suppressed
               # 资产涨大后可改 max(2000, 总资产×2%)
```

**第 5 步之前必须做的一件事**：`for sym in (当日池 ∪ 已有持仓): S₀ = 信号存在 ? 合并值 : 0.0`。
**「没有信号」等于 `S₀=0`，不等于「跳过这只」**——跳过会让已有持仓永远不卖（只买不卖）。`09` 的 `valid_to` 过期只是「信号失效」，同样要落到 `S₀=0`。

**禁止**：给 `S_final` 加全局下限（要保底用第 9 步的金额门槛，不要污染分数）；用分数表达布尔开关（黑名单只 `block_buy=true`，**不清仓**，`force_liquidate` 需人工勾选）。

**自证**：拿一天真实数据跑通，输出 `scores_*.parquet`，每行必须含 `s0, e_score, watch, f_total, s_final, w_target, w_capped, qty, amount, suppressed_reason` 十列（`w_capped` 为第 7 步派生列，映射见 `09` §10.5）。抽一行手工验算，四步乘积必须与 `s_final` 完全一致。

---

## 八、禁止清单

1. 不得把环境状态（原油高位、利率上行）建成事件，只能建 F 因子
2. 不得连乘 F 因子
3. 不得让 `M3` 不带方向（只有"额涨+指数跌"才是风险）
4. 不得对 `suspect` 数据照常折减
5. 不得在 dry 期让 `F_total ≠ 1.0`
6. 不得给 `S_final` 加下限
7. 不得用分数表达黑名单（用 `block_buy` 字段）
8. 不得并发调东财（必须串行 + 1.5 秒）
9. 不得反复 login/logout baostock（必须单会话批量）
10. 不得让上游信号绕过 `gate/score.py` 直接算仓位
11. 不得在 `orders_*.csv` 里省略"未发单原因"
12. 不得自动下单（只输出 CSV）

---

## 九、完成定义

- [ ] `_probe.py` 34 源逐条输出，可用/不可用都列明
- [ ] `f_daily.parquet` 每个交易日一行，16 个因子列齐全（关闭的写 NULL 不写 0）
- [ ] dry 模式下 `f_total` 全为 1.0、`f_raw` 有非 1.0
- [ ] 三层突变各构造一组假数据，全部能正确触发
- [ ] `scores_*.parquet` 十列齐全，抽一行手工验算一致
- [ ] `orders_*.csv` 每行含 `suppressed_reason`（空表示已发单）
- [ ] `config.yaml` 里每个参数都有 `default / range / desc` 三字段
- [ ] 任一 `W_Lx` 倒挂时，加载即报错并拒绝启动

---

## 十、汇报格式

```
源接入：✅/❌  可用 NN/34  不可用：xxx（原因）
F 因子：✅/❌  已实现 NN/16  默认开启 3 个  dry=ON  证据：...
突变检测：✅/❌  三层全部命中假数据  证据：...
事件层：✅/❌  衰减与封顶生效  证据：...
传导链：✅/❌  抽行验算一致  证据：...
指令表：✅/❌  NN 行，未发单 NN 行（原因分布：...）

踩到的坑：...
RAISE：...
```

---

## 十一、可能撞上的 RAISE

| 编号 | 情况 | 问什么 |
|---|---|---|
| RAISE-09 | 阈值未校准 | 已由 dry 模式处理，不用问 |
| RAISE-10 | `M3` 的"指数"用哪个 | 默认沪深 300（000300）。若你想用中证全指，现在说 |
| RAISE-15 | 东财首次调用即 403 | 换 IP 还是当天放弃该源（事件层会缺一块） |
| RAISE-16 | 同花顺热点抓不到题材归因 | 降级为只要热榜代码，还是换源 |
| RAISE-17 | ETF 份额只有深市当前快照 | 规模因子只用沪市，还是两边都只用当日 |

---

## 十二、多代理触发点（D 的两个节点）

> 完整规则见 `P-X-多代理调度.md`。

| 时机 | 档位 | 起几个 | 只给什么 | 禁给什么 |
|---|---|---|---|---|
| **F 阈值首次校准（3 个月 dry 期满）** | **M1** | 1（对手） | 3 个月触发日志 + 每日分布 + 事后 5 日收益 | 你的"想开哪个"倾向 |
| **上线前** | **M2** | 3 | ①S_final 拆解 ②指令表 ③配置合规 | 阈值设计理由 |

**校准子代理的任务只有一个：证明这套阈值在误杀。** 它必须回答：

1. 3 个月里触发了多少次？每月分布是否均匀（还是集中在某一个月）？
2. 每次触发后的 5 日收益：为正的次数占比多少？**若多数为正，说明方向反了——这条应改成加分而非折减**
3. 有多少次触发时，池内其实有标的正处于强势（说明误杀了该买的）？
4. 若要放宽，改哪个参数、改到多少、依据是什么

**严禁**让它回答"要不要开启"——那是人的决定。它只给证据与建议。

**上线前三评委分工**：

| 评委 | 只判 | 典型 blocker |
|---|---|---|
| 分数链 | 抽 5 只标的，从 S₀ 到 S_final 手算一遍 | 手算与 `scores` 不一致 |
| 指令表 | 有没有"未发单原因"缺失、有没有金额算错 | 某标的金额超单只 2 万上限 |
| 配置合规 | W_Lx 是否倒挂、dry 是否真在生效、黑名单是否被当成清仓 | `f_dry_run=true` 但 `f_total≠1.0` |

**注意**：D 的"干预指令"（改权重、启停）不走 agent，走 E 的人工审批。agent 只审"这套配置合不合规"，不审"该不该干预"。
