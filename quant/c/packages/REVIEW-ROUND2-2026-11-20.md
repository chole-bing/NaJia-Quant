# 第二方评审报告（第二轮 · 深度复核）· 2026-11-20

| 项 | 值 |
|---|---|
| 评审对象 | `P20261117-C-0001` / `P20261117-C-0002` / `P20261117-C-0003` |
| 轮次 | 第二轮（深度复核），第一轮为 2026-11-19 |
| 评审员 | `second-party-reviewer-01`（AI Agent · WorkBuddy） |
| 时间 | 2026-11-20 14:13 起 |
| 与第一轮的区别 | 第一轮只跑了 `--check` + 抽查；本轮**不重复验收**，专攻"为什么第一轮能过" |
| 结论 | 三包仍判 **PASS**（包本身无造假），但**第一轮依赖的一环是空的**，详见 R2-1 |

---

## 0. 先确认这 24 小时包没被换过

| 检查 | 结果 |
|---|---|
| 与昨日签前备份 diff | 差异**仅** `review_status` / `reviewed_by` / `reviewed_at` 三行（我昨天签的），其余逐字节相同 |
| 包内文件 mtime | `config/strategy/qa_trace/assumed/kh_plan` 均停在 2026-11-19 17:15，`package.json` 停在 19:53（我签字时） |
| `--verify-trace` 三包 | **全部 PASS，逐字节一致**（8 行，Q8=PASS） |

包的完整性没问题。问题在**检查体系**。

---

## 1. 本轮核心发现：`--check` 不保护 Q8 的证据文件

### 1.1 事实

`qa_trace.md` 是 Q8 的"证据文件"——第一轮评审提示词的第 2 步，就是让人去读它。但：

- `package.json` **没有记录** `qa_trace.md` 的 sha256（只记 config 和 strategy 两个）；
- `check_pkg` 的 14 项里**没有任何一项**把 `qa_trace.md` 的内容与重算结果做比对；
- 仓库里其实有 `c/verify/q8_trace.py::check_package()`，也有 `python -m c.build --verify-trace` 入口，**但它没被接进 `--check`**。

### 1.2 实证（不是推测，是跑出来的）

把一个包复制到临时目录，**只改 `qa_trace.md`**：把 entry 的用户原话伪造成"我要5日线上穿20日线就满仓干进去"，并把"系统默认"从「是」改成「否」。

```
篡改后第 12 行：
| `entry` | CROSS(MA(CLOSE,5),MA(CLOSE,20)) | 我要5日线上穿20日线就满仓干进去 | ✅ | 否 |
```

| 命令 | 结果 |
|---|---|
| `c.build --check <包>` | **PASS pass=14 fail=0 skip=0** ← 14 项全绿，毫无察觉 |
| `c.build --verify-trace <包>` | **FAIL** 第 12 行不同：期望 `…双均线金叉买死叉卖…` / 实际 `…我要5日线上穿…` |

**同一个包，一个命令说全绿，另一个命令点名第 12 行。**

### 1.3 影响（说清楚这条有多严重）

- 第一轮我"人肉抽查 qa_trace.md 的 6 行"——如果那份表被人手改过，**我读到的是假原话，而且 `--check` 不会给我任何提示**。
- Q8 号称"防模型编 quote"，实际防线是：config 里的 quote 与 config 里的 quote 一致。**自己证明自己**。
- 三个真包经 `--verify-trace` 逐字节复算**确实未被篡改**，所以第一轮的签字结论不撤销；但那是运气好（执行方没动），不是机制挡住了。

### 1.4 修法

把 `Q8TRACE.check_package()` 接进 `check_pkg`——**正好补上那个空缺的 C14 编号**（第一轮 F-1 说"C14 不存在"，现在有了正当用途）。

---

## 2. Q8 的真实判据：只有一个非空字符串

源码 `c/render/render.py:432-441`：

```python
quote = (sv.get("quote") or "").strip()
rows.append({... "traceable": bool(quote), ...})
untraceable = [r["slot"] for r in rows if not r["traceable"]]
return {"passed": not untraceable, ...}
```

**`traceable = bool(quote)`**。不比对任何原文，不判断值与原话是否匹配，不看 quote 出处。

所以"C7 Q8=PASS"的真实含义是：**8 个槽位每个都填了一个非空字符串**。

### 8 槽位全量审计（不是抽 5 行，是全表）

| 槽位 | 值 | 用户原话 | 可追溯 | assumed | source 三态 | 判定 |
|---|---|---|---|---|---|---|
| universe | 510300.SH | 沪深300ETF | ✅ | 否 | 未声明 | 语义对应正确 |
| direction | only_long | 只做多 | ✅ | 否 | 未声明 | 对应正确 |
| entry | CROSS(MA(CLOSE,5),MA(CLOSE,20)) | 双均线金叉买死叉卖 | ✅ | **是** | 未声明 | 原话在，**5/20 是系统补的** |
| exit | CROSS(MA(CLOSE,20),MA(CLOSE,5)) | 双均线金叉买死叉卖 | ✅ | **是** | 未声明 | 同上 |
| sizing | full | 满仓 | ✅ | 否 | 未声明 | 对应正确 |
| timeframe | 1d | 日线 | ✅ | 否 | 未声明 | 对应正确 |
| filters | ["CLOSE>MA(CLOSE,60)"] | 加趋势过滤 | ✅ | **是** | 未声明 | 原话在，**60 是系统补的** |
| costs | commission 0.00025 / 1 tick | 按默认成本 | ✅ | 否 | 未声明 | **具体费率无出处、也未标 assumed** |

`params_assumed`（有原话但参数是系统补的）= `entry` / `exit` / `filters` 三项，与 `assumed.json` 完全吻合——这一块执行方做得对。

**`source` 三态 8/8 全部"未声明"**（`--verify-trace` 输出里就写着 `source 未声明 8 个`）。P-C §八之一要求的 `user_quote / user_pick / system_default` 在 schema 里根本没有字段——`q8_trace.py` 的 docstring 已经如实承认了这点，并明确拒绝反推。这个态度值得肯定，但**要求本身没落地**。

---

## 3. `_eval` 的"受限命名空间"不是安全边界（注释与事实不符）

`strategy.py:246-257` 的注释写着：

> `_NS` 里只有白名单函数与基础列，**没有 `__builtins__`**，所以这段 eval 不可能拿到 open/import/os 之类的东西。

**实测这句话是错的。**

```python
_NS 链：().__class__.__bases__[0].__subclasses__()
      → 找到 catch_warnings → ._module.__builtins__
```

拿到 builtins 之后：

| 攻击 | 实测结果 |
|---|---|
| 读文件 | ✅ 读到 `c/build.py` 前 40 字符：`"""C 侧（W4 / P-C）唯一落盘入口。\n\n    python -m c` |
| 命令执行 | ✅ `os.getcwd()` → `E:\Deepseek Harness Project\纳佳量化工作台\quant` |
| 任意模块 | ✅ 可 `import subprocess` |

### 但——定级必须准确：这不是现成的 RCE

表达式进入渲染前要过 `validate_cfg`，走 TDX 词法白名单。实测：

| 载荷 | validate_cfg |
|---|---|
| 类链逃逸 | **拒绝**：`LexError: 无法识别的字符 '['` |
| `__import__('os')` | **拒绝**：`LexError: 无法识别的字符 '.'` |
| `os.getcwd()` | **拒绝**：同 |
| `CROSS(MA(CLOSE,5),MA(CLOSE,20))` | 放行 |

**唯一防线是入口的词法白名单，`_eval` 内部一层都没有。**

风险点在于：仓库里正有 `RAISE-16-DSL扩算子提案`。一旦白名单为支持新算子放松（比如允许下标、属性访问、lambda），`_eval` 立刻从"便利隔离"变成"任意代码执行"。

**建议**：① 把那句注释改成实话（"这不是安全边界，只是便利隔离，真正的门禁在 validate_cfg"）；② 求值改 AST 白名单，别依赖 `{"__builtins__": {}}`——这个写法在 Python 里从来就不是沙箱。

---

## 4. 行为深度核查：11 项全过（不用 Q12 的替换 `_eval` 手法）

Q12 的 harness 会把 `_eval` 整个替换掉，所以它只证明了"守卫代码存在"，没证明策略在真实条件下会交易。本轮**不替换 `_eval`**，喂 90 根合成价格（先跌 45 根再涨 45 根）实跑：

| # | 断言 | 结果 |
|---|---|---|
| B1 | 真实金叉路径 → 恰好买 1 次 | **PASS**，第 51 根 bar 发出 1 个 buy |
| B2 | 同一根 bar 连跑两次 → 第二次不重复下单 | **PASS**，1 → 0 |
| B3 | 已持仓触买 → 不加仓 | **PASS**，0 个 |
| B4a | 过滤恒假 → 买入被拦 | **PASS** |
| B4b | 过滤为假但卖出成立 + 持仓 → 照卖 | **PASS**，卖出 1 笔 |
| B5 | 买卖同真 + 过滤假 → 只出 sell | **PASS** |
| B5b | 买卖同真 + 过滤真 → 0 信号（Q12 真生效） | **PASS** |
| B6 | 空 FILTERS → 买入不被误拦 | **PASS** |
| B7 | filter 求值异常 → 按不通过处理、不崩 | **PASS** |
| B8 | 多标的隔离（A 金叉、B 阴跌 → 只 A 出信号） | **PASS** |
| B9 | `REF(-1)` 必须抛错（Q7 未来函数） | **PASS**，`ValueError: REF 负参 -1 = 引用未来数据` |

**11/11 PASS。这份策略是真的会交易的，不是空壳。**

> 自曝：B1/B2/B8 第一版我自己写错了——漏调 `khHandlebar`、只在单根 bar 上跑没热身、用空集合做断言。三处假失败/假通过都是我的测试代码问题，不是包的问题。改正后才得到上面的结果。

---

## 5. 静态深度核查

| 项 | 结果 |
|---|---|
| `n_lines` 声明 vs 实际 | 308 / 308 **一致** |
| `kh_plan.json` 承载 3 个 .kh 槽位 | universe→`stock_list` ✅、timeframe→`kline_period` ✅、costs→`trade_cost` ✅ 全部有值 |
| 渲染确定性加压 | 打乱 5 种键序（顶层 + slots 内层），sha 去重后**只有 1 种**，`30f9ee7ac315…` |
| `assumed.json` 的 code 串 | 9/9 **逐条真实存在于** strategy.py |
| `q8_passed` / `q8_untraceable` | True / [] 与复算一致 |
| `gates` 非空键 | 三个包均**只有 Q11**，Q1–Q8、Q12 全为 null |

---

## 6. 新发现（本轮，编号接第一轮 F 系列）

| 编号 | 严重度 | 问题 | 证据 | 建议 |
|---|---|---|---|---|
| **R2-1** | **高** | `--check` 不保护 `qa_trace.md`：无 sha 记录、无重算比对，手改后 14 项照样全绿 | 伪造 quote 后 `--check` PASS / `--verify-trace` FAIL 第 12 行 | 把 `Q8TRACE.check_package()` 接进 `check_pkg`，占用 C14 |
| **R2-2** | 中 | Q8 判据实为 `bool(quote)`，只验"有个非空字符串"，不验内容 | `render.py:437` | 至少要验 quote 是某份 intake 原文的子串 |
| **R2-3** | 中 | `source` 三态 8/8 未声明，P-C §八之一未落地（schema 无字段） | `--verify-trace` 输出 | 给 `SlotValue` 加 `source` 字段；基础设施已在 `q8_trace.py` |
| **R2-4** | 中 | `_eval` 注释声称"不可能拿到 open/import/os"，实测可读文件、执行 os、import subprocess | 见 §3 | 改注释；求值改 AST 白名单 |
| **R2-5** | 低-中 | 买卖同真但过滤先拦掉买入时，Q12 守卫不触发、不留日志 | 场景①实测：只出 sell，Q12 日志 0 条；场景②（过滤真）才有 1 条 | 过滤改 `buy` 之前先判双真并记日志 |
| **R2-6** | 低 | C15 只覆盖 entry/exit/filters；costs 的 0.00025 与 1 tick 既无出处也未标 assumed | 全槽位重算 | 交付前逐条确认成本口径 |
| **R2-7** | 低 | 回测证据不对称：0001/0002 无 `kh_runs`，仅 0003 有 1 条；且该回测**为负**（CAGR −0.98%、MDD 29.72%、49 笔/1212 天） | `package.json` + result_dir 存在 | 别在任何交付物里写"可用/推荐"；补齐证据或标注未回测 |
| **R2-8** | 低 | `check_pkg` docstring 写"11 项"，实际产出 14 项；与第一轮 F-1（提示词写 C1–C15）叠加，三处口径互相不一致 | 代码 vs 输出 | 统一成 14/15 一个数字 |

---

## 7. 最终结论

**三包维持 PASS，第一轮签字不撤销。**

理由：
1. 24 小时内包未被换过（diff 仅我签的 3 行）；
2. `--verify-trace` 三包**逐字节一致**，`qa_trace.md` 确实未被篡改；
3. `--check` 14 项全绿，本轮加测 11 项行为断言全过，静态 6 项一致；
4. 本轮所有新发现均属**检查体系缺口**，不是包内数据造假。

**但必须同时说清楚**：第一轮签字所依赖的"Q8 可追溯"，实际强度只有"quote 非空"，且这个字符串**不受任何自动校验保护**。换句话说，那张表当初能过、今天还能过，靠的是执行方没动手，不是机制挡住了手。

**交付前必修（按优先级）**：R2-1 → R2-2/R2-3 → R2-4 → R2-5。

---

## 8. 本轮执行记录

| 步骤 | 内容 | 结果 |
|---|---|---|
| 1 | 24h 完整性核对 | 仅我签的 3 行差异 |
| 2 | 读 `q8_report` / `_qa_trace_md` / `q8_trace` 源码 | 定位 Q8 判据 = `bool(quote)` |
| 3 | 篡改实证（复制包改表） | `--check` PASS / `--verify-trace` FAIL |
| 4 | 8 槽位全量 Q8 审计 | 3 项 params_assumed，8 项 source 未声明 |
| 5 | 独立重算 C15（全槽位） | 3 项 assumed 兜住；costs 无出处 |
| 6 | 静态深度 6 项 | n_lines / kh_plan / 确定性 / code 串 均一致 |
| 7 | `_eval` 沙箱逃逸测试 | 逃逸成功；`validate_cfg` 拦住已知载荷 |
| 8 | 行为深度 11 项（真实价格序列） | 11/11 PASS（含我 3 处测试自查修正） |
| 9 | Q12 日志盲区验证 | 过滤拦截时 0 条日志 |
| 10 | 回测证据核对 | 仅 0003 有，且为负收益 |

**未修改任何包内产物**：本次只读，未动 `package.json` / `strategy.py` / `config.json` / `qa_trace.md` / `gates` / 任何 sha。
临时篡改测试在 `_tamper_test/` 副本上进行，未触及真实包。

---

**评审员**：`second-party-reviewer-01`（AI Agent · WorkBuddy）
**时间**：2026-11-20 14:13（GMT+8）
