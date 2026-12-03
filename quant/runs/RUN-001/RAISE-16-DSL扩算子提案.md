# RAISE-16 提案：给 DSL 加二元算术算子

> 状态：**提案，未实现**（审计 52 号 §八 明确"不许现在动手改实现"）
> 生成：2026-11-16 · 依据 52 号 §三（22 算子零个二元算术）
> 本文件只回答"改哪儿、改多少、有什么风险、最小先做哪个"

---

## 〇、结论

| 方案 | 内容 | 改动量 | 建议 |
|---|---|---|---|
| **A 最小集** | 加**一个**函数式 `div(a, b)`，不上中缀 | **2 个代码文件 5 处 + 1 个自检 1 处 + 2 处文档** | ✅ **先做这个** |
| B 完整四则 | 中缀 `+ - × ÷`，带优先级与括号 | 2 个代码文件 ~11 处 + 自检 + 文档 | 等 A 验证有效再上 |

**推荐 A 的理由**：`div` 是 22 算子缺口的**唯一瓶颈点**——5 个最经典的 A 股技术因子（距均线 / 跳空 / 日内涨幅 / 量比 / 收益波动比）全部只需要除法。函数式写法不需要改 `tokenize`、不需要优先级爬升、不需要处理负号歧义，风险面比中缀小一个数量级。

**A 能表达什么**（表达式示例）：

```
div(close, ts_mean(close, 20))            距 20 日均线偏离
div(open, preclose)                       隔夜跳空
div(close, open)                          日内涨幅
div(volume, ts_mean(volume, 20))          量比
div(ts_mean(close, 20), ts_std(close, 20)) 收益/波动比
```

**A 不能表达**：振幅 `(high−low)/preclose` 需要减法；量价配合 `Δvolume × Δclose` 需要乘法。这两类留给方案 B。

---

## 一、影响面清单

### 方案 A（函数式 div）

| 文件 | 位置 | 改动 | 处数 |
|---|---|---|---|
| `engine/dsl.py` | `BINARY_POINTWISE = ("div",)` 新常量 | 新增 1 行 | 1 |
| `engine/dsl.py` | `ALL_OPS` 联合 + `assert len == 22` → **23** | 改 2 行 | 2 |
| `engine/dsl.py` | `_check_arity_after` 加分支：`div` 要 2 个数据参数 | 加 2 行 | 3 |
| `engine/dsl.py` | 模块 docstring 的「算子 22 个」 | 改 1 行 | 4 |
| `engine/ops.py` | `def div(a, b)`：`a / b`，分母为 0 或 NaN → **NaN**（不是 inf） | 加 ~6 行 | 5 |
| `engine/_selftest.py` | 新断言：`div(x, 0)` 必须得 NaN 不得 inf；`div` 与 `log` 串联不炸 | 加 ~10 行 | 1 |
| `05-提示词/P-A-因子挖掘.md` | §四 白名单「22 个算子」→ 23，加 `div` | 改 2 处 | 文档 |
| `05-提示词/P-A-因子挖掘.md` | §三 复杂度上限说明（算术算子算 1 个 op） | 改 1 处 | 文档 |

**不需要改的**（这点很关键）：

| 文件 | 为什么不用改 |
|---|---|
| `engine/dsl.py` 的 `tokenize` | `div` 是普通函数名，走现有 IDENT 分支 |
| `engine/dsl.py` 的 `_Parser` | 函数调用语法已支持任意参数个数 |
| `engine/dedupe.py` | `serialize` 按 `args` 顺序输出，**天然保序** → `div(a,b)` 与 `div(b,a)` 骨架不同 ✓ |
| `engine/mutate.py` | 可选增强（见 §四-5），不是必需 |
| `accept/golden_case.json` | **不动**（REVIEWED 状态，见 §三-3） |

### 方案 B（中缀四则）额外要动

| 位置 | 改动 | 为什么 A 不需要而 B 需要 |
|---|---|---|
| `tokenize` | 新增 `OP` token；且必须处理 `+-` 的二元/一元歧义（现在 `+-` 后跟数字直接吃进 NUMBER） | A 没有运算符字符 |
| `_Parser.parse` | 改为优先级爬升：`parse_expr → parse_add → parse_mul → parse_unary → parse_term` | A 只有函数调用一层 |
| AST | 新增 `Binary(op, lhs, rhs)` 节点，且 `count_ops` / `depth_of` / `bind_windows` / `walk` / `__str__` 五处都要加分支 | A 复用 `Call` |
| `dedupe.serialize` | `Binary` 分支必须**保序**（`a/b ≠ b/a`），不能像交换律那样归一 | A 天然满足 |
| 括号处理 | `(high - low) / preclose` 必须支持 | A 靠函数嵌套天然满足 |

---

## 二、工期估算（按"几个文件几处改动"，不用天数）

| 方案 | 代码文件 | 改动处 | 自检 | 文档 | 验证 |
|---|---|---|---|---|---|
| **A** | 2（`dsl.py`, `ops.py`） | 5 | 1 处新断言 | 2 处 | `_selftest` + `dedupe --selftest` + 5 个新因子的一级筛选 |
| **B** | 2（`dsl.py`, `ops.py`） | ~11 | 2 处 | 3 处 | 同上 + 优先级/括号/负号的专项断言 |

---

## 三、风险清单

### 3-1 除零（最高风险，但实测比预期低）

| 场景 | 实测 | 处置 |
|---|---|---|
| `div(open, preclose)` | `preclose` 空值率 **0.0000%**、无 ≤0、最小 0.163，`open/preclose-1` 100% 非空 | 风险≈0 |
| `div(close, ts_mean(close,20))` | 同上，`close` 无 0 | 风险≈0 |
| `div(volume, ts_mean(volume,20))` | **`volume==0` 有 6075 行（0.853%，停牌）**；长期停牌可致 20 日均量为 0 | **真风险**。`div` 必须把分母 0/NaN 统一返回 **NaN**，绝不返回 inf |
| `div(x, ts_std(y,N))` | 常数序列 std=0 | 同上 |

**硬要求**：`ops.div` 里 `b == 0 → np.nan`，且 `_selftest` 加断言。inf 一旦进入面板，`rank` 会把 inf 排到最前、`spearman` 会返回 NaN，整个截面静默污染。

### 3-2 负值进入 `log`

现有 `log` 已存在，但目前几乎用不到（27 条骨架 0 次）。加 `div` 后 `close/open - 1` 之类的差值可能为负，若套 `log` 会全 NaN。**这是组合风险，不是新算子的风险**——提案建议 `log` 保持不变（NaN 是正确行为），但在 P-A 卡里写一句"负值喂 log 一律 NaN，不许 abs 后取 log"。

### 3-3 `golden_case.json` 不能改 —— 与 52 号要求冲突，需你裁

52 号 §八 要求"F1 金标准 golden_case.json 要加哪些断言（分母为 0 / 除零 / 负数开方）"。

但 `golden_case.json` 的状态是 `review_status: "REVIEWED"`，且此前双方共识是"被测代码不得修改金标准"。**我作为被测方不能改它。**

两个合规出路，请你选：
- **甲**：由审计方（第二方）在 F1 里追加 `div` 用例并重新签字 → 我这边只读
- **乙**：新建 `accept/golden_case_div.json`，只覆盖 `div` 的三条断言（分母 0 / NaN 分母 / 负值），由第二方签字，F1 原文件不动

我倾向**乙**：F1 已经 REVIEWED，动它要重新走一轮签字，成本比新建一个独立文件高；而且 `div` 是新增能力，本来就不属于 F1 的验收范围。

三条断言内容（无论甲乙）：
```
div(5, 0)      → NaN（不是 inf、不是 0）
div(5, NaN)    → NaN
div(-3, 2)     → -1.5（负数除法正常，不许 abs）
```

### 3-4 搜索空间爆炸 → N_trials 增长 → DSR 更严

加了 `div` 后，骨架数会从 27 明显增加（每个时序算子内都可以嵌 div）。**DSR 的分母是 trials 行数**，N 越大惩罚越重。

这不是反对理由，但要在提案里说清：**加算子会让"挖到因子"和"过 G5"同时变难**。建议第 7 轮-B 开跑前先定"每族 L0 上限"，避免用搜索量硬砸。

### 3-5 向后兼容

旧表达式（98 条里全部）不含 `div`，`ALL_OPS` 扩成 23 个后仍能解析。**唯一会破裂的是断言 `assert len(ALL_OPS) == 22`** —— 必须同步改成 23，否则 import 就炸。这条最容易漏。

### 3-6 复杂度计数

`div(a, b)` 应计 **1 个 op**（与 `ts_mean` 同权），不按 3 个（div+a+b 各算）计。否则 `depth≤6 / ops≤12` 的实际可用空间会被压缩一半。`count_ops` 对 `Call` 已按节点计数，天然正确。

---

## 四、七个必答点

### 1. parser 要改什么

**方案 A：零改动。** 现有 `_Parser.parse_term` 处理 `IDENT(args...)` 已经是任意 arity，`div` 走同一条路径。
**方案 B：** ① `tokenize` 加 `OP` token 且解决 `+-` 一元/二元歧义（当前 `expr[i] in "+-"` 后跟数字会被吃成负数字面量）；② `_Parser` 改为四级优先级爬升（`expr → add → mul → unary → term`）；③ AST 新增 `Binary` 节点。

### 2. ops.py 新增几个

- **方案 A：1 个**（`div`）。
- **方案 B：4 个**（`add` / `sub` / `mul` / `div`），不建议加 `pow`——`pow` 会产生极大值，且 `(x)^0.5` 在负值上又是 NaN 域问题，收益低风险高。

### 3. golden_case 要加哪些断言

见 §3-3。内容：`div(5,0)→NaN`、`div(5,NaN)→NaN`、`div(-3,2)→-1.5`。
**但介质要先定**（改 F1 还是新建 `golden_case_div.json`），这是你的裁量，我不擅自改 REVIEWED 文件。

### 4. dedupe.py 会不会受影响

| 方案 | 影响 |
|---|---|
| **A** | **零影响**。`serialize` 对 `Call` 是 `func(arg1,arg2,...)` 按 args 顺序输出，`div(a,b)` 与 `div(b,a)` 骨架天然不同 ✓ |
| **B** | **必须改**。`Binary` 节点在 `serialize` 里要严格保序（`a/b ≠ b/a`），不能把子节点排序。另外 `strip_outer_cross` 只剥最外层连续截面链，`div(rank(a), rank(b))` 的 rank 在内部 → 不剥 ✓ 逻辑已正确 |

### 5. mutate.py 要不要扩

**建议扩，但放第二批**。新的变异维度：`div(a,b)` → `div(b,a)`（取倒数），这是真正改变信号方向的变异（不是等价变换）。
但要注意：**它不是新骨架**（骨架相同，因为只是参数换位）——所以在 L1 计数上不产生新假设，只在 L0 上增加 trial。这与"变异应扩空间"的目标部分冲突，建议等 A 跑出第一批结果再定。

### 6. 复杂度上限是否调

**建议不调**（维持 `depth≤6 / ops≤12 / 8 档窗口`）。理由：加 `div` 后空间已经从 27 条骨架涨了一个量级，再放宽深度会让搜索空间失控，而 DSR 会因此惩罚更严——两头都不利。
**但要补一句**：`div` 计 1 个 op。

### 7. 数据层要不要补

**不需要补数据，但需要一条验证进 P1 的 QA**：
- `preclose` 空值率 **0.0000%**、无 ≤0（最小 0.163）→ 价格比值安全
- `volume==0` **6075 行（0.853%）** → 量比的除零风险来自这里，由 `ops.div` 的 NaN 兜底，不需要改数据
- 建议在 `data/_qa_report.md` 里加一行断言："`preclose` 空值率 = 0 且 min > 0"，因为一旦上游换源破坏它，`div(open, preclose)` 会静默产出 inf

---

## 五、最小可行集（建议先做这个）

```
1 个算子 + 2 个代码文件 5 处 + 1 处自检 + 2 处文档，不碰 tokenize / parser / dedupe / 金标准

  engine/dsl.py    BINARY_POINTWISE=("div",)；ALL_OPS 22→23（含 assert）；
                   _check_arity_after 加 div 分支；docstring 22→23
  engine/ops.py    def div(a,b): 分母 0/NaN → NaN（绝不 inf）
  engine/_selftest.py  新断言：div(5,0)→NaN、div(5,nan)→NaN、div(-3,2)=-1.5
  P-A 卡           白名单 22→23；补「算术算子计 1 op」

验证口径（不跑门，只验证表达力）：
  用 5 个 `div` 因子跑一级筛选（只算 IC），看 t 是否仍在 2.0–2.5 窄带
  —— 若仍在窄带，说明"形态不是瓶颈"，那问题在别处；
  —— 若首次出现 t > 3.0 的骨架，才值得谈第 7 轮-B。
```

**不做的事**：不加中缀（B）、不加 `pow`、不改复杂度上限、不动 3.5 / 0.95 / 0.40、不跑门、不改 `golden_case.json`。
