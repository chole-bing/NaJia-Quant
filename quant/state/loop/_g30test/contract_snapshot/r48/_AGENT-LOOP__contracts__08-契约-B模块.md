# 契约 · B 模块（通达信公式 → 策略）v1

> 版本：v1（2026-11-15）
> 依据：v2 架构契约 + 旧工作台实测 + `kh run` 真机实测（2026-11-15 12:23）
> 效力：B 模块实现以此为准；`RAISE-04` 已由实测解决，本文的调用方式不是推测

---

## 1. 定位与边界

| 项 | 规定 |
|---|---|
| 输入 | **通达信公式文本**（粘贴），可选 `.tni` 导入（`RAISE-03` 未决） |
| 一期范围 | 仅 K 线**择时**信号（金叉死叉、均线、自编指标买卖） |
| 不做 | 不做选股类公式、不做全语法解析、不做未来函数自动修复 |
| 输出 | 独立实例包（`package_rank=draft/official`）+ **原始 buy 信号**（不出 sell） |
| 依赖 | 日线即可跑通；分钟级受 `RAISE-05` 限制（khQuant 5m 现已可用到 2026-11-13，**1m 一条没有**——数据链路现状见 `42-外部交接-khQuant数据链路.md`） |

---

## 2. 函数白名单（真源：`accept/tdx_whitelist.yaml`，三档动态）

> **D26 定夺（2026-11-16）**：白名单会随你后续提供的通达信指标动态扩充，本节不再写死总数。
> 唯一真源是 `accept/tdx_whitelist.yaml`（core 12 / extended 8 / provisional 报备），本表列出 core 12 个的实现与坑，extended 8 个见 `P-B §五`。
> **遇到名单外函数不静默拒**：写入 `packages/<id>/unsupported.txt` 并 RAISE 报备，由用户决定是否进 provisional 档；实现 + 对拍通过后升 extended，只改真源文件，本文与 `P-B` 无需再改。
> 「越界即拒」仅指 **既不在名单也未报备** 的函数（尤其 `ZIG/REFX/BACKSET` 类未来函数）。

| 通达信 | 语义 | 我们的实现 | 坑 |
|---|---|---|---|
| `MA(X,N)` | 简单移动平均 | `X.rolling(N).mean()` | 是**简单**均线，不是 EMA |
| `EMA(X,N)` | 指数移动平均 | `X.ewm(span=N, adjust=False).mean()` | `adjust=False` 必须显式给 |
| `SMA(X,N,M)` | **加权**移动平均 | `X.ewm(alpha=M/N, adjust=False).mean()` | ⚠ **最容易错**：不是简单均线。`SMA(C,5,1)` ≠ `MA(C,5)` |
| `REF(X,N)` | 引用 N 周期前 | `X.shift(N)` | N 必须 ≥ 0，负数即拒（未来函数） |
| `CROSS(A,B)` | A 上穿 B | `(A>B) & (A.shift(1)<=B.shift(1))` | 用当日收盘判断即隐含"收盘后决策"，见 §5 |
| `HHV(X,N)` | N 周期最高 | `X.rolling(N).max()` | N=0 表示全部历史，需特殊处理 |
| `LLV(X,N)` | N 周期最低 | `X.rolling(N).min()` | 同上 |
| `STD(X,N)` | 估算标准差 | `X.rolling(N).std(ddof=1)` | ✅ 实测定稿 2026-11-16：`STD/STDP`=1.118（见 40 号），`STD`=估算（`ddof=1`，pandas 默认）、`STDP`=总体（`ddof=0`） |
| `SUM(X,N)` | N 周期求和 | `X.rolling(N).sum()` | 布尔序列需先转 0/1 |
| `COUNT(C,N)` | N 周期内满足次数 | `C.astype(int).rolling(N).sum()` | 同上 |
| `BARSLAST(C)` | 距上次条件成立周期数 | `C.shift().cumsum()` 分组取累计 | 首段无前值时返回 N/A，不许填 0 |
| `IF(C,A,B)` | 条件选择 | `np.where(C, A, B)` | 嵌套 ≤ 2 层（D26），超过拆中间变量 |

**直接拒绝（不做兼容）**：`SIN COS TAN EXP LN LOG SQRT POW`、`DYNAINFO*`、`FINANCE*`、`BACKSET`、`REFX`、`ZIG`、`PEAK`、`TROUGH`、任何 `#` 跨周期引用。

**拒绝理由**：前 8 个是周期/爆炸函数（在量价上只产噪声）；`DYNAINFO/FINANCE` 需要实时/财务数据（你没有）；`ZIG/PEAK/TROUGH/BACKSET` 是**未来函数**（通达信自己也知道）；`#` 跨周期引用实现成本极高且极易泄漏。

---

## 3. 五步链路

```
① 解析：文本 → AST，识别买入条件 / 卖出条件 / 止损止盈 / 指标计算
      越界函数 → 立即返回「不支持」，不尝试降级
② 校验：AST 静态检查（见 §4）
③ 翻译：AST → 策略 .py（khQuant 策略模板形状）
④ 回测：kh run（见 §6）
⑤ 报告：口径差异报告 + 参数优化报告 + 实例包
```

`③` 产出的策略必须遵守 khQuant 策略形状：

```python
def init(stocks=None, data=None): ...
def khPreMarket(data): ...
def khHandlebar(data) -> List[Dict]: ...   # 返回 signals 列表
def khPostMarket(data): ...
```

---

## 4. AST 静态检查（任一条不过即拒，不进回测）

| 检查 | 判据 |
|---|---|
| 函数白名单 | 名单外且未报备 → 拒；名单外但已 RAISE 报备 → 记 `unsupported.txt` 挂起 |
| `REF` 方向 | `N < 0` → 拒（未来函数） |
| 未来函数 | `BACKSET/REFX/ZIG/PEAK/TROUGH` → 拒 |
| 嵌套深度 | AST 深度 > 8 → 拒 |
| `IF` 层数 | > 1 → 拒 |
| 未定义变量 | 引用未赋值变量 → 拒 |
| 循环引用 | 变量互相引用 → 拒 |
| 参数越界 | 周期参数 > 250（日线）或 < 1 → 拒 |

---

## 5. 信号时点（口径差异的根源）

通达信的信号是**当日收盘后**在图上标记的，而 A 股 T+1，**当日收盘价买入是不可能的**。

| 项 | 规定 |
|---|---|
| 信号生成 | t 日收盘后按公式计算 |
| 成交时点 | **t+1 开盘**（集合竞价） |
| 若 t+1 一字涨停 | 买不进，**放弃不顺延** |
| 若 t+1 停牌 | 顺延到下一个可交易日，超过 3 日放弃 |

这条会与"通达信图上看到的收益"产生系统性差异——**差异是正常的，不是 bug**，必须在报告里写清楚。

---

## 6. `kh run` 调用契约（真机实测，非推测）

### 6.1 调用命令

```bash
kh.exe run <config.kh> --data-root "E:\量化\khQuant\数据" --json --no-open -q
```

| 参数 | 作用 |
|---|---|
| `config` | `.kh` 配置（JSON），可程序生成 |
| `--data-root` | 只覆盖本次的 DuckDB 根，不改全局配置 |
| `--json` | stdout 最后一行输出单行 JSON 摘要 |
| `--no-open` | 不自动打开 HTML 报告 |
| `-q` | 静默（但**仍会输出大量 `[DEBUG]`**，见坑 1） |
| 隐藏参数 | `--run-id` / `--check-only` / `--event-json` / `--control-file`（argparse SUPPRESS，可显式传） |

**实测结果**：exit 0，耗时约 5 秒（1 只 ETF、23 个交易日）。

### 6.2 `.kh` 配置最小结构

```json
{
  "run_mode": "backtest",
  "strategy_file": "绝对路径.py",
  "data_mode": "custom",
  "backtest": {
    "start_time": "20250601", "end_time": "20250703",
    "init_capital": 100000.0, "min_volume": 100,
    "benchmark": "sh.000300",
    "trade_cost": {"commission_rate": 0.0001, "stamp_tax_rate": 0.0005,
                   "min_commission": 5.0, "slippage": {"type": "ratio", "ratio": 0.01}},
    "trigger": {"type": "1d", "start_time": "09:30:00", "end_time": "15:00:00"}
  },
  "data": {
    "kline_period": "1d", "dividend_type": "front",
    "stock_list": ["510300.SH"],
    "fields": ["open","high","low","close","volume","amount","preClose","suspendFlag"]
  }
}
```

### 6.3 结果目录（这就是 `backtest_run_id`）

```
%LOCALAPPDATA%\khQuant\backtest_results\strategy_<hash8>_<start>_<end>_<yyyymmdd_HHMMSS>\
```

实测样本：`strategy_5448e98d_20250601_20250703_20261115_122318`

**目录名直接当 `backtest_run_id`**，不要自己生成。

### 6.4 产物清单（5 个 CSV + 2 个副本）

| 文件 | 字段 |
|---|---|
| `summary.csv` | `init_capital, final_capital, total_return, annual_return, max_drawdown, trade_days, duckdb_lock_skipped_count` |
| `trades.csv` | `datetime, code, action, price, volume, amount, commission, stamp_tax, transfer_fee, flow_fee, total_asset, cash, market_value` |
| `daily_stats.csv` | `date, total_asset, cash, market_value, daily_return, benchmark_close, benchmark_nav, positions` |
| `benchmark.csv` | `date, close` |
| `config.csv` | 运行参数 + `actual_start_time / actual_end_time / total_runtime_seconds` |

### 6.5 三个必踩的坑（实测确认）

**坑 1：`-q` 不代表没输出。**
静默模式下 stdout 仍打印几十行 `[DEBUG] ...`。解析必须**取最后一行非空且以 `{` 开头的内容**，不能 `json.loads(整个 stdout)`。

**坑 2：所有 CSV 带 UTF-8 BOM。**
列名首字符是 `\ufeff`。pandas 必须 `pd.read_csv(path, encoding='utf-8-sig')`，否则第一列名匹配不上。

**坑 3：`daily_stats.csv` 的 `positions` 列不是合法 JSON。**
实测内容是 Python repr：

```
"{'510300.SH': {'volume': 26600, 'price': np.float64(3.746), ...}}"
```

含 `np.float64(...)`，`json.loads` 会炸，`ast.literal_eval` 也会炸（`np` 未定义）。
**处理方式**：该列一律**不使用**；持仓从 `trades.csv` 逐笔重建。若要保留，先正则剥掉 `np.float64(` 与配对右括号。

**附带两个小坑**：
- `config.csv` 的 `actual_end_time` 可能为空、`total_runtime_seconds` 为 `0`，不可依赖
- 结果目录会残留 `full__tmp_xxxx.kh`（临时配置副本），清理时不要误删其他文件

---

## 7. 口径差异报告（4 项，每项三行）

| 项 | 通达信侧 | khQuant 侧 | 报告必须给出 |
|---|---|---|---|
| 复权 | 默认前复权，图上价格已调整 | `dividend_type: front/back/none` | 两者在同一除权日的价格差 + 差异样本数 |
| 停牌 | 停牌日不画 K 线（时间轴跳过） | `suspendFlag` 标记，K 线仍在 | 停牌日数量 + 首个样本日期 |
| 涨跌停 | 图上仍给信号 | 撮合是否拦截（T+1、涨停买不进） | 被拦截的信号数 |
| 序列偏移 | `REF(X,1)` = 前一根 | 信号 t 日生成、t+1 开盘成交 | 偏移导致的收益差（年化） |

**报告格式**：4 项 × 3 行，加一行总结"该公式在 kh 口径下年化 X%，通达信图上目测 Y%，差异主要来自 Z"。

---

## 8. 参数网格搜索

| 项 | 规定 |
|---|---|
| 每组参数 | **记一条 trial**（防止变成账本外的后门） |
| 搜索边界 | UI 可配，默认 `≤ 200 组` |
| 过拟合检测 | 搜索完成后必须报"最优参数 vs 参数中位数的收益差"；差 > 50% 视为过拟合征象 |
| 随机 | **禁止**任何 `random` 参数（旧示例策略里用了 `random.randint`，新工作台严禁） |
| 可复现 | 每组参数必须落盘，且回测结果可由 `(策略文件 hash, 参数, 区间, 数据快照)` 唯一确定 |

---

## 9. 输出实例包字段

沿用统一 schema（见 `09-契约-统一Schema.md` §2，package 共 15 项必填），B 模块额外必填 7 项：

| 字段 | 说明 |
|---|---|
| `source_formula` | 原始公式文本（全文，不截断） |
| `formula_hash` | 公式规范化后 SHA256 |
| `func_used` | 实际用到的白名单函数列表 |
| `rejected_funcs` | 被拒的函数列表（若有，则实例包状态必须是 `failed`） |
| `param_grid` | 参数网格定义 + 每组结果引用 |
| `diff_report` | 口径差异报告路径 |
| `kh_run_id` | 结果目录名 |

---

## 10. 禁止清单

1. 禁止解析白名单外的函数（尤其 `ZIG/REFX/BACKSET`）
2. 禁止 `REF(X, 负数)`
3. 禁止声称"通达信能看到这个收益所以我们也能"
4. 禁止 `json.loads` 整个 stdout
5. 禁止用默认编码读结果 CSV（必须 `utf-8-sig`）
6. 禁止解析 `daily_stats.csv` 的 `positions` 列
7. 禁止使用随机参数
8. 禁止把网格搜索的中间结果排除在 trial 之外
9. 禁止把 `sell` 信号塞进实例包（卖出由 D 推导）
10. 禁止在 `RAISE-03/05` 未解决时自行假设 `.tni` 格式或分钟数据深度

---

## 11. 验收标准

1. **函数边界**：输入一条含 `ZIG(3,5)` 的公式，必须返回"不支持"且实例包状态为 `failed`，不得尝试翻译。
2. **口径差异可复现**：同一条公式跑两次（同参数同区间同快照），`trades.csv` 逐行一致（除时间戳）。
3. **解析健壮**：`kh run` 的 stdout 里混入 50 行 `[DEBUG]` 时，仍能正确取到 JSON 摘要。
4. **坑 3 不复发**：跑完一轮后，代码中不存在对 `positions` 列的解析路径。
5. **网格不越账**：跑 20 组参数，`trials_ledger` 必须新增 20 行。
