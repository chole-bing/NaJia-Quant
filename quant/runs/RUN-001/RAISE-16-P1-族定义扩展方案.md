# RAISE-16 第 8 项：L2 族定义扩展方案 v2（按 54 号四条条件修订）

> 状态：**方案 v2，待第二方正式签核**
> v1 → v2 变更：按 54 号 §七 四条条件（P1-a/b/c/d）修订；新增 log 实测与 if_else 实际输出；
> 对 P1-b 提出**技术反驳**（剥 if_else 取主算子会取到条件分支，见 §2.2）。

---

## 一、四条条件逐条落实

### P1-a（致命）：div 不再返回 None，改临时总量上限 40 条 L0

v1 写「`Family.saturated` 对 div 返回 `None`」——你指出这是**停止条件第四次失效**（前三次：D28 语义漂移 / D31 单位错 / D38 前 div 不归族）。接受。

```python
DIV_TRIAL_CAP = 40   # 临时总量上限：2 轮 × 20 条。参数表第 24 位。

@property
def saturated(self) -> bool:
    if self.main_op in BINARY_POINTWISE:      # div 及以后的二元算术
        return self.n_l0 >= DIV_TRIAL_CAP     # 临时刹车，返回 bool，不返回 None
    return self.n_l0 >= 12                    # D33 原口径
```

**为什么 40 不是「拍饱和常数」**：饱和常数（用来判「这个族该停投」）需要第一批族分布才能定；40 是**防止无上限的临时额度**，达到就强制暂停、出族分布表、由用户定常数。二者不是一回事——不许拍的是前者，必须有的是后者。

报告里 div 族饱和列显示 `是(临时上限40)`，与普通族的 `是` 区分开。

### P1-b：if_else —— **不同意「剥外壳取主算子」，理由如下**

你要求「先剥掉 if_else 外壳再取主算子」。我实测了 `ops.if_else` 的签名：

```python
def if_else(cond, a, b):          # 第一个参数是【条件】，不是结果
    truth = cond.fillna(0.0) != 0.0
    return a.where(truth, b)
```

dedupe 对 `if_else(sign(close), ts_max(close,20), ts_min(close,20))` 的**当前实际输出**：

```
strip_outer_cross → if_else(sign(close), ts_max(close, 20), ts_min(close, 20))
main_operator     → if_else
base_key          → if_else@close
skeleton          → if_else(sign(close),ts_max(close,N),ts_min(close,N))
```

**如果按「剥 if_else 再取主算子」**，剥完第一分支是 `sign(close)`（条件），主算子会变成 `sign` ——
**族名变成 `sign@close`，把 `ts_max` 和 `ts_min` 两个真正的结果分支整个丢掉**。这与「避免族名爆炸」的目标相反：它不是简化，是丢失信息。

所以我的方案（**建议你重新裁量**）：

| 项 | v1 | v2 建议 |
|---|---|---|
| 是否剥 if_else | — | **不剥** |
| 族名格式 | — | `if_else@` + 三分支主算子（字母序）+ `@` + 列集合 |
| 例子 | — | `if_else@sign+ts_max+ts_min@close` |

这样：① 仍是一个聚合键，不会按分支组合爆炸；② 三分支结构保留在族名里；③ 列集合仍可唯一还原。
如果你坚持要剥，那至少要剥**取结果分支**（第 2、3 个参数）而不是第 1 个——但那样 `a`/`b` 谁做主算子又要规定，信息损失更大。**我建议不剥。**

### P1-c：log 不剥；abs/sign 不剥；实测数据如下

**先给实测**（3 条表达式，2019–2023，441 只股票型 ETF，池内 min_n=20）：

| f | g | T(f) | T(g) | ΔT | ρ(IC_f, IC_g) |
|---|---|---|---|---|---|
| `close` | `log(close)` | 1024 | 1024 | 0 | **1.000000** |
| `ts_mean(close,20)` | `log(ts_mean(close,20))` | 1024 | 1024 | 0 | **1.000000** |
| `amount` | `log(amount)` | 1024 | 1024 | 0 | **1.000000** |

**结论**：在这批数据上，log 是**纯单调变换**（ρ=1、T 不变），剥与不剥在等价合并上结果相同。

**但处置仍按你的原则：不在 L1 剥。** 两条理由（你的理由我接受）：

1. **L1 剥链是「结构性等价」，log 是「数值性等价」**——两件事不该混一层。rank/zscore/min_max 换了不改变可达值域，log 会改（x≤0 → NaN）。
2. **当前数据恰好没有 x≤0 的字段**（`close` 最小 0.293、`amount` 无 0），所以测不出差异。**一旦上游换源或换字段，`log` 会静默改 NaN 集与 T**——这正是 G2 被裁撤的同一机制（分子随数据完整性变、分母固定）。留在 L2 的话，ρ 会掉下来、T 会分开，**问题会被看见**；在 L1 剥掉就永远看不见。

同理 `abs`（非单调，负值取反）、`sign`（三段常数）都不剥。

**sign 的额外要求**（记进 P-A 卡）：只有 −1/0/+1 三个值，441 只标的压成三堆 → 截面大量并列 → **含 sign 的因子其 IC sd 不可与连续因子直接比**。这是报告标注要求，不是禁令。

### P1-d：族名不含窗口（确认），族表补两列

族名是聚合键，塞窗口等于把 L2 降格成 L1 —— 维持 v1 判断。但族表补两列：

```
族名 | L0累计 | L1唯一 | 窗口档集合 | 各档L0计数 | 是否饱和 | 本轮新增 | t最高 | 代表条mean_ic(骨架级/trial级) | sd | T
```

「窗口档集合」+「各档 L0 计数」用来判断某族是真的跑满了窗口，还是 12 条全挤在同一档。D33 的饱和基数「8 档 × 1.5 = 12」需要这个才能落地。

---

## 二、G4 的 `T≥120` 对 div 类是否公平（54 号 §五）

**承诺**：第一批 div 跑完后，单独给 div 类的 T 分布，与现有 98 条（中位 1024、最低 713）并列。

**触发条件**：若 div 类 T 中位 **< 820**（1024 的 80%），**必须提出 T 门槛调整方案供用户裁量**——不默认沿用，不自行放宽。

这条不进 P1 实现，进第一批 div 的验收报告。

---

## 三、实现影响面（v2，等签核后执行）

| 文件 | 改动 | 处数 |
|---|---|---|
| `engine/dedupe.py` | `main_operator` 去掉「时序」限定；`unfiled` 判定只留「裸列/常量」 | 2 |
| `engine/dedupe.py` | 新增 `side_key()`；`base_key()` 加二元分支；`if_else` 三分支格式 | 1（新增函数） |
| `engine/dedupe.py` | `build()` 收集 `unfiled`；`reconcile()` 升级为硬失败 | 2 |
| `engine/dedupe.py` | `Family` 加 `main_op`/`window_set`/`window_counts`；`saturated` 按 P1-a | 1 |
| `engine/dedupe.py` | `selftest` 加 S13–S17 | 1 |
| `05-提示词/P-A-因子挖掘.md` | L2 族定义块：主算子去「时序」、二元族名、if_else 格式、不归族硬失败、div 临时上限 40、log/sign 说明 | 1 块 |
| `accept/params.yaml` + `39-参数主表.md` | 第 24 位 `div_family_trial_cap=40` | 你已加，我只读 |

### 自检新增五条（S13–S17，独立输出，不并入 `_selftest` 8/8）

| # | 断言 | 防的是 |
|---|---|---|
| S13 | `div(close, ts_mean(close,20))` 与 `div(close, ts_mean(close,60))` → **同族**、**不同骨架** | 族 ≠ 骨架 |
| S14 | `div(close, ts_mean(close,20))` 与 `div(ts_mean(close,20), close)` → **不同族** | 除法不可交换，族名必须保序 |
| S15 | `close`（裸列）→ 不归族，且 `reconcile()` 返回非空 | 垃圾桶必须报错 |
| S16 | `if_else(sign(close), ts_max(close,20), ts_min(close,20))` → 族名含全部三分支 `sign+ts_max+ts_min` | 不许丢分支 |
| S17 | div 族 `n_l0=39` → 不饱和；`n_l0=41` → 饱和（临时上限 40 生效） | 临时刹车真的会踩 |

---

## 四、DSR 明细（54 号 §七 最后一项）

`runs/RUN-001/audit/dsr_detail.csv`（98 行），列：
`trial_id / expr / n_obs / SR_daily / gamma3 / gamma4 / var_SR_across_trials / DSR_N27 / DSR_N98`

```
var(SR across trials) = 0.00068787
N=27: median 0.0200  max 0.3309  pass(>0.95) 0/98
N=98: median 0.0067  max 0.1846  pass(>0.95) 0/98
```

公式：`DSR = Φ((SR − SR₀)·√(T−1) / √(1 − γ₃·SR + (γ₄−1)/4·SR²))`，
`SR₀ = √Var(SR)·[(1−γ)·Φ⁻¹(1−1/N) + γ·Φ⁻¹(1−1/(N·e))]`，γ=0.5772。
标「**未第二方复核**」。

---

## 五、`panel.dates` 的 1214 行从哪来（54 号 §七 顺手确认项）

- `engine/panel.py:31` — `TRAIN_END = pd.Timestamp("2023-12-31")`：**测试集硬边界**，2024+ 一行不读
- `engine/panel.py:49` — `dates = pd.DatetimeIndex(sorted(long["date"].unique()))`：加载到数据的全部日期
- `engine/panel.py:74-78` — `subset(start, end)`：按 `start/end` 过滤
- 调用侧：`Runner.__init__` 拿 `load_panel(codes, start="2019-01-01", end="2023-12-31")` 的 `panel.dates`
- **与 pool_snapshot 的 2019 起点关系**：**不同写死源**。pool 用 `engine/pool.py` 的 `OUT_START = 2019-01-01`，panel 用调用方传的 `start`。两者目前都是 2019-01-01，但**是两处独立常量**——若将来只改一处，池子与面板起点会错开一格。建议在 P-A 卡加一句「panel 的 start 必须以池快照 distinct date 的最小值为准」，或让 Runner 从池快照推断 start。

---

## 六、需要你签的三处（v2）

1. **if_else 不剥**（我的反驳：第一参数是 cond，剥它取主算子会丢掉 ts_max/ts_min 两个真结果分支）→ 改用 `if_else@sign+ts_max+ts_min@close` 格式
2. **log/abs/sign 不在 L1 剥**（实测 ρ=1、T 相同，但按「结构性 vs 数值性」原则留 L2）
3. **div 临时上限 40**（`saturated` 返回 bool，`n_l0 >= 40` 触发，报告标「临时上限40」）
