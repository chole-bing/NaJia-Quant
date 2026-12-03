# 契约 · 统一数据 Schema v1

> 版本：v1（2026-11-15）
> 效力：A/B/C/D/E 五个模块**共用**这一套。任何模块自创字段名，一律打回。
> 三张核心对象：`package`（实例包）→ `signal`（原始信号）→ `order`（交易指令）

---

## 1. 为什么必须先定这个

A/B/C 三个模块如果各写各的字段，D 就得写三套解析器，E 的归因就断链。定死之后：
- A/B/C 只负责**填满 package 与 signal**，不需要知道 D 怎么用
- D 只认 signal 的 9 个字段，不关心它来自哪个模块
- E 只认 order + trades.csv，不关心信号怎么来的

---

## 2. package（实例包）

```json
{
  "package_id": "P20261115-B-0001",
  "package_rank": "official",
  "status": "graduated",
  "producer": "B",
  "signal_type": "timing",
  "pool_snapshot_id": "S20261115_01",
  "config_json": { },
  "params_locked_at": "2026-11-15T12:00:00+08:00",
  "trial_ledger_id": "L20261115-B-0001",
  "backtest_run_id": "strategy_5448e98d_20250601_20250703_20261115_122318",
  "parent_package_id": null,
  "gate_report": { },
  "n_trials": 20,
  "created_at": "2026-11-15T12:00:00+08:00",
  "operator": "u14997"
}
```

| 字段 | 类型 | 必填 | 说明 |
|---|---|---|---|
| `package_id` | str | ✅ | `P<yyyymmdd>-<A/B/C>-<四位序号>`，系统分配，禁止手填 |
| `package_rank` | enum | ✅ | `draft` / `official`，**决定能否进 D** |
| `status` | enum | ✅ | `created` `parsing` `backtesting` `scored` `graduated` `archived` `rolled_back` `failed` |
| `producer` | enum | ✅ | `A` / `B` / `C` |
| `signal_type` | enum | ✅ | `timing`（择时）/ `selection`（选股）/ `rotation`（轮动） |
| `pool_snapshot_id` | str | ✅ | 池快照，指向 `data/snapshot/` |
| `config_json` | object | ✅ | 该包全部参数；A 需含搜索空间上限 |
| `params_locked_at` | ISO8601 | ✅ | 参数锁定时间，锁死后只能新建包 |
| `trial_ledger_id` | str | official 必填 | 试验账本引用 |
| `backtest_run_id` | str | 有回测则必填 | khQuant 结果目录名 |
| `parent_package_id` | str\|null | ✅ | 变异/派生来源 |
| `gate_report` | object | official 必填 | 闸门自检结果（见 §5） |
| `n_trials` | int | official 必填 | 本包累计消耗的试验次数 |
| `created_at` | ISO8601 | ✅ | |
| `operator` | str | ✅ | 操作者 |

---

## 3. signal（原始信号）

```json
{
  "signal_id": "G20261115-B-0001-0001",
  "package_id": "P20261115-B-0001",
  "symbol": "510300.SH",
  "direction": "buy",
  "confidence": 0.72,
  "valid_from": "2026-11-16",
  "valid_to": "2026-11-20",
  "reason_code": "cross_ma",
  "rank_in_pool": 3,
  "created_at": "2026-11-15T15:30:00+08:00"
}
```

| 字段 | 类型 | 必填 | 取值 |
|---|---|---|---|
| `signal_id` | str | ✅ | `G<yyyymmdd>-<producer>-<包序号>-<四位序号>` |
| `package_id` | str | ✅ | 外键 |
| `symbol` | str | ✅ | `510300.SH` 格式，禁止纯数字 |
| `direction` | enum | ✅ | **一期只允许 `buy`**；`sell` 由 D 推导，不由 A/B/C 给 |
| `confidence` | float | ✅ | `0.0–1.0`，越界由 D 截断 |
| `valid_from` | date | ✅ | 信号生效起 |
| `valid_to` | date | ✅ | 过期 → 该信号**落到 `S₀=0`**（不丢弃——丢弃=已有持仓永远不卖，只买不卖；见 `P-D` §七第 1 步，D26 确认） |
| `reason_code` | str | ✅ | 枚举，见下 |
| `rank_in_pool` | int\|null | 选股类必填 | 池内位次，1 为最强 |
| `created_at` | ISO8601 | ✅ | |

**`reason_code` 枚举（一期）**：`cross_ma` `cross_rsi` `ma_trend` `factor_score` `pattern` `manual` `other`

---

## 4. order（交易指令）

```json
{
  "order_id": "O20261116-0001",
  "symbol": "510300.SH",
  "side": "buy",
  "target_qty": 26600,
  "target_weight": 0.18,
  "price_ref": 3.754,
  "valid_until": "2026-11-16T09:30:00+08:00",
  "reason_trace": [
    {"package_id": "P20261115-B-0001", "conf": 0.72, "w": 1.0, "contrib": 0.72},
    {"event_id": "E0007", "level": "L2", "level_score": 0.96}
  ],
  "audit_id": "A20261116-0001",
  "created_at": "2026-11-16T08:45:00+08:00"
}
```

| 字段 | 类型 | 必填 | 说明 |
|---|---|---|---|
| `order_id` | str | ✅ | `O<yyyymmdd>-<四位序号>` |
| `symbol` | str | ✅ | |
| `side` | enum | ✅ | `buy` / `sell` |
| `target_qty` | int | ✅ | ETF 100 份/手，向下取整；不足 1 手不发单 |
| `target_weight` | float | ✅ | 0–1 |
| `price_ref` | float | ✅ | 参考价（t 日收盘），仅用于计算金额门槛 |
| `valid_until` | ISO8601 | ✅ | 通常为 t+1 开盘后失效 |
| `reason_trace` | array | ✅ | **必填，缺即非法**。逐条记录贡献 |
| `audit_id` | str | ✅ | 关联审计日志 |
| `created_at` | ISO8601 | ✅ | |

---

## 5. gate_report（闸门自检）

official 包必须**所有有效门**为 `pass`，任一 `fail` 则不允许 `package_rank=official`。
**标了 `status: "RETIRED"` 的门不参与判定**（`passed` 必须为 `null`），但**记录必须保留**——否则历史 `gate_report` 与现行结构对不上，第二方无法逐份复核。

```json
{
  "run_id": "RUN-001",
  "generated_at": "2026-11-16T21:35:29+08:00",
  "window": {"start": "2019-01-01", "end": "2023-12-31", "trading_days": 1214, "universe": 441},
  "gates": {
    "active":  ["G1", "G3", "G4", "G5", "G6", "G7", "G8"],
    "retired": {"G2": "2026-11-16 裁撤（D29）：与 G4 同判一条 RankIC 序列，G4 ⊆ G2，独家拦下 0 条"}
  },
  "g4_rule": {"t_min": 3.5, "n_min": 120, "t_type": "naive（1 日非重叠前瞻收益的截面 RankIC）"},
  "pbo": 0.288,
  "n_trials": 78,
  "items": [
    {
      "trial_id": "T-c970d12f1e16",
      "expr": "min_max(ts_max(close, 60))",
      "round_no": 1,
      "passed_all": false,
      "gates": {
        "G1": {"gate_id": "G1", "status": "ACTIVE", "passed": true, "value": 1.0,
               "threshold": "编译通过 + 回测跑通", "reason": "编译并回测成功", "detail": {}},
        "G2": {"gate_id": "G2", "status": "RETIRED", "passed": null, "value": null, "threshold": null,
               "reason": "与 G4 判同一条 RankIC 序列的 t；独家拦下 0 条（D29）",
               "detail": {"reason": "同上"}},
        "G4": {"gate_id": "G4", "status": "ACTIVE", "passed": false, "value": 2.4739,
               "threshold": "> 3.5 且 T >= 120", "reason": "朴素 t=2.474，T=1024，截面中位 61 只",
               "detail": {"T": 1024, "n_cross_median": 61.0, "t_naive": 2.4739}}
      }
    }
  ]
}
```

**结构硬规则（2026-11-16 对齐实际实现，此前本文误写成数组）**：

> 上面的示例为节省篇幅只列了 G1 / G2 / G4 三门，**实际每条 trial 必须 8 门齐全（G1–G8，其中 G2 为 RETIRED）**。

| 项 | 规定 |
|---|---|
| `items[].gates` | **对象（dict），键 = 门 id**，不是数组。每条 trial 必须恰好 **8 个键** |
| 单个门对象 | 七字段必填：`gate_id` / `status` / `passed` / `value` / `threshold` / `reason` / `detail` |
| `status` | 只能是 `ACTIVE` 或 `RETIRED`；`RETIRED` 的 `passed/value/threshold` 必须为 `null` |
| `passed_all` | 只数 7 道 `ACTIVE` 门，**不把 G2 算进去** |
| 顶层必填 | `run_id` / `generated_at` / `window` / `gates` / `g4_rule` / `n_trials` / `items`；`pbo` 单列一个数 |
| **结构变更** | `gate_report` 的 schema 任何变更，**必须同时改本节 + 在 `03` 决策记录留一条 + 告知第二方**。先改实现、事后补文档 → 视为口径漂移，`P-Z` B1 直接判 FAIL |

**各门判据见 `P-A-因子挖掘.md` §四（G1–G8），本文不重复定义。**

**G4 附加字段（2026-11-16 起必填）**：`detail.T`（有效天数，须 ≥ 120）、`detail.n_cross_median`（每日截面标的中位数）、`detail.t_naive`（与 `value` 同值）。
**G2（已裁撤）**：`status` 必须是 `"RETIRED"`、`passed/value/threshold` 必须为 `null`、`detail.reason` 给一句证据。

**各门的判定粒度（2026-11-16 D32 起写死，消费方必须按粒度解读）**：

| 门 | 粒度 | 字段含义 | **禁止的解读** |
|---|---|---|---|
| G1 / G3 / G4 / G5 / G7 | **因子级** | 每条 trial 独立计算，`value` 各不相同 | 用 `passed_all` 冒充单门通过数（实测 78 条 **G3 = 7 PASS / 71 FAIL**，而 `passed_all` = 0，两者不可互换） |
| **G6** | **批次级** | 同一批内 `items[].gates.G6.value` **全部相同**（实测 78 条 `distinct value = 1`），数值等于顶层 `pbo` 标量 | 「逐条判定过拟合」。正确读法：「**本批没有稳定赢家**」。消费方须同时读顶层 `pbo` 与 `n_trials`，只看单条 `value` 无信息量 |
| **G8** | 判据为因子级，但**首批为空判定** | 因子库为空时代码直接放行（`gates.py:264-265`）：`passed=true / value=0.0 / reason="无已有因子可比对（首个因子）"` | 「G8 全过 ⇒ 相关性已核查」。**必须读 `reason`**：含「无已有因子」= 该条从未执行 |

**校验规则（新增）**：
- 同批 `items[].gates.G6.value` 的 **distinct 值 > 1** ⇒ G6 被改成因子级，与 D32 冲突，需先报备再改，否则 `P-Z` B1 判 FAIL；
- `distinct = 1` 但顶层**缺 `pbo` 字段** ⇒ 结构不合规；
- `items[].gates.G8.reason` 含「无已有因子」而报告里写「G8 通过」⇒ 表述不合规，须改写为「无基准放行」。
2026-11-16 **之前**的历史 `gate_report` 里 G2 仍是有效门（v3 口径：`detail.t_ic` / `T` / `L` 三字段，`value` 等于 `detail.t_ic`），复算历史记录时按旧口径核，不要按新格式判它不合规。
另：2026-11-16 21:35 之前生成的 `gate_report` 用的是 `gates` **数组 + `id` 字段**的旧结构；之后的用 dict + `gate_id`。复算旧记录按数组解析，校验新记录按 dict 解析——**两种都要能读**，这是 `check_g2_ic_t.py` 里做 `isinstance(gates, dict)` 分支的原因。

（原表列的是 `time_split / dsr_config / pbo_config / ledger_complete / test_set_untouched` 五个自造字段，与 `P-A` 的 G1–G8 名字全不同，会造成"JSON 用 gates 数组、判据表找 time_split"的第二套分裂——已整表删除。）

---

## 6. 关系与基数

```
package 1 ──── N signal
package 1 ──── 1 trial_ledger（official 必填）
signal  N ──── N order（经 D 聚合，一个标的多条信号 → 一条指令）
order   1 ──── 1 audit_log
```

---

## 7. 校验规则（代码级，不是提示词级）

1. 字段名不在 schema 内 → 拒收
2. `direction` 出现 `sell` 且 producer ∈ {A,B,C} → 拒收
3. `package_rank=official` 但 `gate_report` 有任一项非 `pass` → 拒收
4. `package_rank=draft` 的 signal 进入 D → 拒收并记 `reject_log`
5. `valid_to < valid_from` → 拒收
6. `confidence` 越界 → 截断但不拒收（记 `warning_log`）
7. `trial_ledger_id` 指向的账本行数 ≠ `n_trials` → 拒收

---

## 8. 版本策略

- schema 变更走 `v1 → v2`，旧包不迁移，只能**重新生成**
- 因为迁移会让"同一个包在不同时间跑出不同结果"，破坏可复现性
- 变更必须写进 `CHANGELOG`，并同步更新本文档

---

## 9. 禁止

1. 禁止模块自创字段名（如把 `confidence` 写成 `score`）
2. 禁止跳过 `package` 直接产 `signal`
3. 禁止 A/B/C 产 `sell`
4. 禁止 draft 包产出的信号进 D
5. 禁止 `reason_trace` 为空
6. 禁止手填 `package_id` / `signal_id` / `order_id`

---

## 10. golden_case.json（金标准）

> **主文件固定 `accept/golden_case.json`**（含 F1–F5）。**扩展算子能力另立 `accept/golden_case_ext_<capability>.json`**，
> schema 与主文件同构，`cases` id 用 `X` 前缀（见 §10.6）。
> **禁止由被测代码生成或修改本文件族**；`check.py` 只读取并按本节字段契约消费。
> 第五轮之前这份文件没有 schema，`expected` 里混着数值、布尔断言和说明字符串，引擎无从知道该比对什么。
>
> ⚠ **2026-11-17 D36 修订**：原文写「唯一合法路径 `accept/golden_case.json`」，
> 该措辞使**任何新增算子能力都无法进金标准**（改 F1 污染其语义、新建文件违反「唯一路径」）。
> 扩算子是已批准的路线（RAISE-16），金标准必须能跟着长，故从「单文件」升级为「主文件 + 扩展文件族」。
> **这不是为 `div` 开特例**：`pow` / `+` / `−` / `×` 后续都会撞同一堵墙，改一次契约后面都不用再改。

### 10.1 顶层字段

| 字段 | 类型 | 必填 | 约束 |
|---|---|---|---|
| `schema_version` | string | 是 | 当前 `2.0` |
| `computed_by` | string | 是 | **必须 `manual`**，其它值一律 FAIL |
| `computed_at` / `structure_revised_at` | ISO 8601 | 是 | 手算与结构修订时间 |
| `reviewed_by` | string \| null | 是 | 第二方标识；未复核填 `null` |
| `review_status` | enum | 是 | `PENDING_SECOND_PARTY` \| `REVIEWED`；**未经第二方复核不得写 `REVIEWED`** |
| `review_note` / `note` | string | 是 | 复核状态说明、消费说明 |
| `arithmetic_audit` | string[] | 是 | 每一步手算算式，供第二方逐条对照 |
| `cases` | object[] | 是 | **主文件**必须且只能含 F1–F5 五个 `id`；**扩展文件**必须且只能含 `X1`…`Xn`（`n` 由该能力边界数决定，见 §10.6） |

### 10.2 case 字段

| 字段 | 类型 | 说明 |
|---|---|---|
| `id` | string | `F1`…`F5` |
| `input_layer` | enum | `post_adjustment`（算子层输入，已视为复权后价）/ `score_chain`（分数链参数）/ `order_layer`（指令层参数） |
| `input_layer_note` | string | `post_adjustment` 必填：明写「直接喂算子层，不得再走 `dsl.py` 强制复权」 |
| `input` | object | **常数输入**，不得由引擎生成 |
| `expected_outputs` | object | **只放数值或数值对象**；与引擎输出逐字段比对，差值 ≤ `tolerance` |
| `assertions` | object | 值必须是 **bool**；布尔行为断言单独判定（`emitted` / `t_low_rechecked_after_H` / `leading_nan_preserved` 等） |
| `guards` | string | 说明文字，**不参与比对** |
| `tolerance` | number | 数值比对容差 |

### 10.3 消费规则与硬约束

1. `expected_outputs` **逐字段**比对；缺字段、多字段、类型不是数值 → FAIL。
2. `assertions` 是**期望的布尔观测值**：`check.py` 从引擎可观测行为取同名布尔值，
    **逐字段相等即通过**。值为 `false` 表示「期望该行为**未**发生」，不是断言失败。
    出现非 bool → FAIL（说明文字该进 `guards`）。各断言的观测来源见 §10.5。
3. `guards` 只给人读，`check.py` 不得把它当期望值，也不得从中"现算"一个期望值。
4. **F1 必须是同一份 20 行数据集**：`input.close[*]` 与 `input.turn[*]` 长度都为 20，任一不等 → FAIL（第五轮 🔴 的根因）。
5. `rank` 的输入是同一交易日、跨标的的截面向量；`rank` 收到单标的时序向量 → FAIL。
6. 比对前**先按 §10.5 做字段映射**；映射后的引擎字段缺失 → **直接 FAIL**。
   禁止按 JSON 键名去引擎输出里硬找（如 `S_final` 实际列名是 `s_final`），
   也禁止用引擎自己的计算结果补期望值。

### 10.4 状态

`review_status` 保持 `PENDING_SECOND_PARTY` 直到第二方复核签 `REVIEWED`；
金标准已由复核方于第七轮签 `REVIEWED`（见 36-第七轮核对-签字.md）。此后任何修改（含结构修订）都需重新复核，被审方不得自行改状态。

**扩展文件同规则**：`computed_by` 必须 `manual`；`review_status` 由第二方从 `PENDING_SECOND_PARTY` 转 `REVIEWED`；
**被审方（实现方）不得把扩展文件的 `review_status` 改成 `REVIEWED`**，也不得为了让断言通过而修改 `expected_outputs`。

### 10.5 字段映射（check.py 消费前的唯一依据）

> 比对前**先按本节把 JSON 键映射到引擎字段**，再逐字段比对。
> JSON 键名是数据契约，不随引擎列名改动；第六轮已复核通过 F1–F5 全部数值与结构，**本轮不改 JSON**。

**三个 `input_layer` 各对应哪份输出**

| `input_layer` | 输出来源 | 键的形式 |
|---|---|---|
| `post_adjustment` | `dsl.py` 算子层输出（合成价已视为复权后价，**跳过强制复权链路**） | 表达式名，如 `ts_delta_close_5`；**不来自** `scores_*.parquet` |
| `score_chain` | `scores_*.parquet`（列清单见 `P-D` §七 自证段） | 按下表映射到真实列名 |
| `order_layer` | `orders_*.csv` + `suppressed_log` | `qty` / `amount` 为指令列；`order_count` / `emitted` 为派生字段 |

**`expected_outputs` 键 → 引擎字段**

| case | JSON 键 | 引擎字段 | 说明 |
|---|---|---|---|
| F1 | 5 个表达式名 | `dsl.py` 同名算子输出 | 算子层，不查 parquet |
| F2 | `S_final` | `scores_*.parquet.s_final` | **大小写不同，必须映射**，不得按 JSON 键硬找 |
| F2 | `w_target` | `scores_*.parquet.w_target` | 同名 |
| F2/F4/F5 | `w_capped` | `scores_*.parquet.w_capped` | 第 7 步派生列，已补进 `P-D` 列清单（十列） |
| F3/F4/F5 | `qty` / `amount` | `orders_*.csv` 同名列 | 指令层 |
| F4 | `order_count` | `orders_*.csv` 按 `signal_id` 计数 | 派生字段：该 signal 的指令行数，无指令为 0 |

**派生字段取数方式**（由 D 写入，不得由 `check.py` 现场推断）：
`w_capped` = 第 7 步 `min(w_target, 0.20, 行业上限, 账户剩余)`；
`amount` = `qty × price`；`order_count` = 该 signal 在 `orders_*.csv` 的行数。

**`assertions` 布尔观测值的来源**

`assertions` 的值是**期望的布尔观测值**（§10.3 第 2 条），`check.py` 从下表取同名布尔值后逐字段比对，**不得自行推断**：

| 断言 | 观测来源 | 典型期望 |
|---|---|---|
| `emitted` | `orders_*.csv` 是否存在该 signal 的指令行 | F4 `false`、F5 `true` |
| `t_low_rechecked_after_H` | 执行轨迹里第 6b 步之后是否存在第二次 `t_low` 比较 | `false` |
| `H_inside_S_final` | `s_final` 计算轨迹是否含 `H_strategy/H_regime` | `false` |
| `t_low_pass_on_S_final` | 第 6 步 `s_final ≥ t_low` 的判定结果 | `true` |
| `leading_nan_preserved` | 因子矩阵前 n / n−1 行是否仍为 NaN | `true` |
| `rank_input_is_cross_section` | `parser.py` 解析期标志：`rank` 入参是否横截面 | `true` |
| `single_20_day_dataset` | 输入 manifest：`close`/`turn` 是否同一份 20 行数据 | `true` |
| `le_max_symbol_pos` | 指令层 `amount ≤ max_symbol_pos × 总资产` 判定 | `true` |

> 值为 `false` 表示「期望该行为未发生」，是**合法期望值**，不是断言失败。
> 观测来源缺省 → FAIL 并写 `UNKNOWN`，严禁用引擎自己的输出反推一个「应该是 false」。

---

## 10.6 扩展文件规格（D36 新增，2026-11-17）

**用途**：主文件 F1–F5 只覆盖既有算子语义（`rank` / `ts_mean` / `ts_delta` 等）。新增能力（`div` 及以后的二元算术）**不得塞进 F1–F5**，另立扩展文件。

| 项 | 规格 |
|---|---|
| 路径 | `accept/golden_case_ext_<capability>.json`，`<capability>` 用小写算子名（如 `div`） |
| schema | 与主文件**同构**（§10.1 顶层字段 + §10.2 case 字段全部适用） |
| `cases` id | `X1`…`Xn`，**必须带 `capability` 字段**（值 = 该扩展能力名） |
| `input_layer` | `post_adjustment`（算子层输入） |
| 边界覆盖 | **必须覆盖该算子的全部退化输入**：除零 / 负分子除零 / 分子 NaN / 分母 NaN / 零分子 / 正负号保号 / **面板级向量输入** / dtype |
| 谁写 | 第二方（审计方）写 `expected_outputs` 与 `assertions`；**实现方不得改写** |
| 谁签 | 第二方复核后转 `REVIEWED`；实现方不得自签 |
| 消费方 | `P-Z` **B7** + `accept/params.yaml` 对应条目；**没有消费方的扩展文件视同不存在** |

**为什么必须「面板级向量输入」这一条**：F1–F5 全是短向量/标量，而算子在真实面板上是 `n_symbol × n_date` 矩阵运算。**标量级断言全过、面板级全错，是这类算子最典型的失败模式**（NaN 位置错位、长度广播错误、dtype 退化），只测标量测不出来。

**硬规则三条**：

1. **扩展文件不覆盖的算子，不得出现在 official 包里**（B7 判 FAIL）。
2. **`expected_outputs` 与实现不符时，改实现不改期望值**；若认为期望值本身错，由第二方重新手算并留 `arithmetic_audit` 记录。
3. **主文件与扩展文件的数值口径必须一致**：同一算子若两边都出现，结果必须相同；不一致 → FAIL 并按「口径漂移」记一笔。
