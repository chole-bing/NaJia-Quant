# P-B · 通达信指标转策略任务卡（可直接执行）

> 前置：必读 `P0-公共宪法.md` + 本卡。函数白名单真源在 `quant/accept/tdx_whitelist.yaml`（三档动态，D26 定夺），§五 是它的 20 个函数完整实现表，**冲突时以真源为准**。
> `08-契约-B模块.md` / `09-契约-统一Schema.md` / `20-B模块转化实测.md` 是设计依据，**不在交付包内，也不需要另找**：§三之二 已合并统一 schema 与 B 模块字段、§五 已合并函数表、§二/§四 已合并实测结论（缺剥离、缺信号指定是两大缺口）。
> 工作根：**你自己当前工作空间下的 `quant\` 目录**（不存在就先创建；本提示词中所有相对路径均锚定工作根）。⚠ 所有中间产物、最终产物、数据库、日志**一律写在工作根内**，禁止写到工作根以外的任何路径（包括 WorkBuddy 工作空间、用户主目录或其他外部绝对路径）。
> 本卡只做一件事：**把通达信公式变成能跑回测、能交 D 网关的策略包。**
> **不碰 A 模块、不碰实盘、不改 khQuant 本体。**

---

## 一、一句话任务

输入一段通达信公式文本，输出一个**经过 kh run 实跑验证、与原公式信号一致率 ≥90%** 的策略实例包。

**验收看一致率和闸门，不看收益率。**

> **多代理触发点见文末 §十四。** 到那两个节点必须换独立上下文，不许在原会话里"扮演红队"。

---

## 二、为什么要"剥离"（这是最容易被跳过的第一步）

真实指标里 **60–70% 的行是画图语句**，不是逻辑：

| 指标 | 总行数 | 剥离后 | 画图类占比 |
|---|---|---|---|
| 布林多轨 | ~120 行 | **28 行** | 约 65%（`STICKLINE`/`DRAWBAND`/`DRAWTEXT_FIX`/`CON2STR`/`RGB`/`DRAWNULL`） |
| KDJ 变体 | ~90 行 | **45 行** | 约 40% |

**不剥离就直接解析，第一个指标第一屏就崩。** 所以 P-B.1 必须先做剥离，且日志要人工可核对。

---

## 三、交付物

> **2026-11-17 重写**：本节原版只列了 parser/translate/verify 三个子包和 `packages/PKG-B-001/`，
> 与工作根里实际落地的实现严重脱节（`batch.py`、`check_pkg.py`、`lib/normalize.py`、`inbox/`、`_ledger/`
> 在原版里**一次都没出现**），且 `PKG-B-001` 与 §三之二 的字段定义冲突。以下按实际实现重写。

```
quant/b/
├─ __init__.py
├─ lib/
│   └─ normalize.py     编码/换行/全半角/BOM 归一（12 项）
│                       —— 同一份公式必须算出同一个 sha256，否则幂等失效
├─ parser/
│   ├─ strip.py         画图与展示语句剥离（7 步，见 §四）
│   ├─ tokenize.py      词法 + 语法 → AST
│   ├─ funcs.py         白名单函数映射 + BASE_COLUMNS（见 §五）
│   └─ _selftest.py     强制自检（18 项）
├─ translate/
│   └─ emit_kh.py       AST → kh 策略 .py 源码（**内联运行时，不依赖 MyTT**）
├─ verify/
│   ├─ run_kh.py        调用 kh.exe 跑回测（三个坑兜底 + kh.lock 独占）
│   └─ compare.py       与原公式逐日对拍（双口径 + 三硬约束，见 §八）
├─ batch.py             **产线 CLI，7 个命令**（见 §三之三）
├─ check_pkg.py         **包校验器 c1–c11**（见 §三之五）
├─ _e2e_w3.py           端到端 22 项。**必须在隔离根内跑**（P0 §4.3-21）
├─ _regress_w3.py       真实公式独立回归 9 项。不并入 `_selftest_all` 基线（P0 §4.3-22）
├─ inbox/               待入库源码：用户把 .txt 丢进来，由 `ingest` 消费
├─ _ledger/             台账，5 个文件（见 §三之四）
├─ work/<item_id>/      一个条目一个目录，`item_id` = 源文件 sha256 前 12 位
│   ├─ 01_strip.md      剥离日志（step1–step7 逐步，含行号）
│   ├─ 02_ast.json      AST 快照
│   ├─ 03_candidates.json  信号候选表（人工闸的输入）
│   └─ state.json       条目状态机（见 §三之三）
└─ packages/
    └─ P<yyyymmdd>-B-<四位序号>/   ← 例 `P20261117-B-0001`（**不是 `PKG-B-001`**）
        ├─ strategy.py      kh 策略代码
        ├─ config.kh        回测配置
        ├─ signal_map.json  变量 → 买卖条件 的映射（人工确认过）
        ├─ backtest.json    kh run 摘要（含 run_id 与结果目录绝对路径）
        ├─ diff_report.md   复权/停牌/涨跌停/序列偏移 四项对比
        ├─ 06_signals.csv   逐日信号（`check_pkg` 的 c5 靠它复算一致率）
        └─ package.json     必填字段见 §三之二，**缺一个即视为伪造包**
```

### 三之二、`package.json` 必填字段（照抄，不许改名）

两层合并：**统一 schema（`09-契约-统一Schema.md` §2，15 项）+ B 模块额外 7 项（`08-契约-B模块.md` §9）**。本表已合并全量，直接照抄本表即可，无需另读那两份契约。

| 字段 | 类型 | 必填 | 取值 / 说明 |
|---|---|---|---|
| `package_id` | str | ✅ | `P<yyyymmdd>-B-<四位序号>`，系统分配，**禁止手填** |
| `package_rank` | enum | ✅ | `draft` / `official`——**决定能否进 D 网关**。注意字段名是 `package_rank`，不是 `rank` |
| `status` | enum | ✅ | `created` `parsing` `backtesting` `scored` `graduated` `archived` `rolled_back` `failed` |
| `producer` | str | ✅ | 固定 `B` |
| `signal_type` | enum | ✅ | `timing`（择时）/ `selection`（选股）/ `rotation`（轮动） |
| `pool_snapshot_id` | str | ✅ | 指向本次回测所用的池快照 |
| `config_json` | object | ✅ | 本包全部参数 |
| `params_locked_at` | ISO8601 | ✅ | 参数锁定时间，锁死后只能新建包 |
| `trial_ledger_id` | str | official 必填 | 试验账本引用 |
| `backtest_run_id` | str | 有回测则必填 | khQuant 结果目录名 |
| `parent_package_id` | str\|null | ✅ | 派生来源，无则 `null` |
| `gate_report` | object | official 必填 | 闸门自检结果 |
| `n_trials` | int | official 必填 | 本包累计消耗的试验次数 |
| `created_at` | ISO8601 | ✅ | |
| `operator` | str | ✅ | 操作者 |
| `source_formula` | str | ✅ | 原始公式文本，**全文不截断** |
| `formula_hash` | str | ✅ | 公式规范化后 SHA256 |
| `func_used` | list | ✅ | 实际用到的白名单函数 |
| `rejected_funcs` | list | ✅ | 被拒函数；**非空则该包 `status` 必须为 `failed`** |
| `param_grid` | object | ✅ | 参数网格定义 + 每组结果引用 |
| `diff_report` | str | ✅ | 口径差异报告路径 |
| `kh_run_id` | str | ✅ | kh 结果目录名 |

**自检硬规则**：`status=official` 时 `trial_ledger_id` / `gate_report` / `n_trials` 三个字段缺一 → 直接判伪造，不要交付。

> **字段冲突提示（2026-11-17 实测）**：`backtest.json` 里的 `run_id` 必须能在 `_ledger/runs.csv` 找到对应行（`check_pkg` 的 c7 会查）。**不要自己造 `kh_run_id`** —— 本包目录名/`run_id` 由 `run_kh` 生成并落 `runs.csv`，自造的会在 c7 直接 FAIL。

---

### 三之三、产线命令（7 个，`python -m b.batch <cmd>`）

**为什么必须有这一节**：本条线不是"转一份公式"就完事，是要能连续吃几十份、每份都可追溯。
手工转单份的做法在第二份就会丢账。

| # | 命令 | 作用 | 退出码含义 |
|---|---|---|---|
| 1 | `ingest` | 扫 `inbox/` 新源码入库，按 sha256 幂等（同文件二次入库只记 skipped） | 0 |
| 2 | `run --to S2` | 剥离开到 S2（剥离 + AST + 候选表） | 0 / 1 / 3（见下） |
| 3 | `apply-map <csv>` | 应用人工勾选（`AWAITING_MAP.csv`），推到 S3 | 0 / 1 |
| 4 | `run --from S3` | 翻译 → kh run → 对拍 → 出包 | 0 / 1 / 2 / 3 |
| 5 | `status [--brief]` | 看每个条目状态、失败原因统计 | 0 |
| 6 | `lock` | `--status` 查锁 / `--release --reason` 放锁 | 0 |
| 7 | `retry <item_id> --reason` | **把终态（X1/X2/X3/X4/X9）退回 S0 重跑**，只退 S0，`history` 记 `retry_reason` + `prev_fail_reason`，原失败原因不抹 | 0 / 1 |

**退出码（4 个，机器可判）**：

| 码 | 名称 | 含义 | 遇到怎么办 |
|---|---|---|---|
| 0 | `EXIT_OK` | 成功 | — |
| 1 | `EXIT_FAIL` | 条目级失败（X1–X4），可 retry | 修源码或 retry |
| 2 | `EXIT_ENV` | 环境问题（kh 不存在、数据缺） | 修环境再跑 |
| **3** | `EXIT_CONTRACT` | **撞到契约没定义的情况** | **必须停下 RAISE，禁止自己变通** |

> 第 7 个命令 `retry` 是 2026-11-17 新增（原实现**没有任何回退入口**，进终态后只能手改 `state.json` = 绕过账本）。
> 原规格只列 6 个命令，此处已补登，后续执行方按本节为准。

**条目状态机（8 正常态 + 5 终态）**：

```
S0 入库 → S1 归一 → S2 剥离+AST → S3 人工闸 → S4 翻译 → S5 kh run → S6 对拍 → S7 出包
终态：X1 解析失败 / X2 剥离失败 / X3 kh 失败 / X4 对拍不达标 / X9 白名单外函数（退出码 3）
```

### 三之四、`_ledger/` 台账（5 个文件）

| 文件 | 内容 | 谁写 |
|---|---|---|
| `INBOX.csv` | `item_id, src_name, src_sha256, ingested_at, orig_lines, note` | `ingest` |
| `AWAITING_MAP.csv` | 等人工勾选的条目 + `decision` 列 | `run --to S2` 写行，**人填 `decision`** |
| `runs.csv` | 每次 kh run 一行：`run_id, item_id, exit_code, ts` | `verify/run_kh.py` |
| `bars.csv` | 标的白名单滚动 250 日 K 线，**`compare` 的硬前置**（见 §八 C5） | 数据层导一次 |
| `kh.lock` | 独占锁，同一时刻只允许一个 kh 进程 | `lock` / `run_kh` |

**`AWAITING_MAP.csv` 的铁律**：`decision` 列**只能用户本人填**。模型 / agent 填这一列 = 伪造人工确认，整批作废。

### 三之五、`check_pkg.py` 的 11 项（c1–c11）

包不是"看起来齐全"就算过，必须逐项复算：

| 项 | 查什么 |
|---|---|
| c1 | `package.json` 必填字段齐全（§三之二） |
| c2 | `status=official` 时 `trial_ledger_id`/`gate_report`/`n_trials` 三个字段缺一即判伪造 |
| c3 | 被拒项（`rejected.txt`）与主表口径一致 |
| c4 | `signal_map.json` 的变量在候选表里真实存在 |
| c5 | **Q9 一致率复算**：从 `06_signals.csv` 重算，与声明值差 >1e-6 即 FAIL |
| c6 | `diff_report.md` 四项口径齐全 |
| c7 | `backtest.json` 的 `run_id` 能在 `runs.csv` 里找到对应行 |
| c8 | 周期与 `config` 声明一致 |
| c9 | 源文件行数 = `INBOX.csv` 的 `orig_lines` |
| c10 | 源文件 sha256 = `INBOX.csv` 的 `src_sha256` |
| c11 | 剥离比例合理（>50% 残留视为未剥） |

**校验器自己也要自检**（K1–K16 共 16 项，含"篡改测试"：故意改一个信号值，c5 必须 FAIL）。
注意：**包校验是 11 项，校验器自检是 16 项**，两个数字不要混用。

---

## 四、P-B.1 画图剥离（7 步，顺序不可变）

| # | 动作 | 匹配 | 处理 |
|---|---|---|---|
| 1 | 删注释 | `{...}` 与 `//` | 整段删 |
| 2 | 删整行画图 | 行首为 `STICKLINE`/`DRAWICON`/`DRAWBAND`/`DRAWTEXT`/`DRAWTEXT_FIX`/`DRAWNUMBER`/`DRAWKLINE`/`DRAWLINE`/`DRAWPOLY`/`PLOYLINE` | 整行删 |
| 3 | 删"赋值但仅用于画图"的变量 | `X:=STICKLINE(...)` | 整行删，并检查 X 是否被别处引用 |
| 4 | `DRAWNULL` 置空 | `IF(cond, X, DRAWNULL)` | 改写为 `IF(cond, X, NaN)`，**保留逻辑** |
| 5 | 删 `NODRAW` 标记 | 行尾 `,NODRAW` 及颜色/线型修饰 | 只删修饰，保留表达式 |
| 6 | 删文字拼接链 | `CON2STR`/`STRCAT`/`RGB`/`COLORxxxx`/`LINETHICKn`/`DOTLINE` | 整段删（只用于显示） |
| 7 | 删无名输出 | 形如 `NOTEXT15:IF(...)`；或"从未被引用"的变量——**但必须先区分真孤儿与 `plot_only`**，见下方红线 | 真孤儿整行删并记日志；`plot_only` **不删、只标注** |

**剥离日志** `parser/strip_log.md`：逐条记 `行号 / 原内容 / 动作 / 原因`。

### 四之一、step7 的红线：真孤儿 vs `plot_only`（2026-11-17 补，实测踩中）

**这是本卡最容易被静默做错的一步，做错了不报错、只因少了一个候选变量而让整条线白跑。**

判断"从未被引用"时，**画图行已经先被删掉了**，于是出现这一种情况：

```
BC:=CROSS(K,D) AND D<20;      ← 真信号
BSIG:FILTER(BC,4);            ← 只被下面那行引用
DRAWTEXT(BSIG,'B');           ← step2 已整行删掉
```

清掉画图行后，`BSIG` 失去所有引用 → step7 判"从未被引用" → 删除。
**结果：人工闸的候选表里根本没有 `BSIG`，用户想勾都勾不到，而这个指标唯一的买入信号就是它。**

规则：

| 类型 | 判据 | 处置 |
|---|---|---|
| **真孤儿** | 画图行清掉后无引用，**且**它本身不是信号形态（不含 `CROSS`/比较运算/`AND`/`OR`/`FILTER`） | 整行删，记入 `dropped_unreferenced` |
| **`plot_only`** | 画图行清掉后无引用，**但它符合信号形态**（`CROSS` / 比较 / `AND` 组合 / `FILTER` 包裹） | **不删**，写进 `03_candidates.json` 并标 `"plot_only": true` |

**强制要求（两栏必须分开落盘，不许只写一栏）**：

- `dropped_unreferenced`：真孤儿，删了就是删了
- `plot_only_kept`：被保留的疑似信号，**人工闸必须逐条过一遍**

**验收**：KDJ 变体跑完，`03_candidates.json` 里必须能看到 `BSIG` / `SSIG`（标 `plot_only: true`）。
看不到 = step7 做错了，不许往下走。

**自证**：对两个指标各跑一次，输出「原始行数 → 剥离后行数 → 剩余变量清单」。

判定**不看行数比例**（KDJ 正好 45/90 = 50%，按比例会误判为失败），改看**残留**：

```bash
grep -inE 'STICKLINE|DRAWTEXT|DRAWBAND|DRAWICON|DRAWNUMBER|DRAWKLINE|DRAWLINE|PLOYLINE|COLOR[0-9A-F]{6}|LINETHICK|DOTLINE|NODRAW|CON2STR|STRCAT|RGB\(' 剥离结果.txt
# 必须为空。有命中 = 漏剥，不是"比例不够"
```

行数比例只记录进日志，不作判定条件。

---

## 五、函数白名单（真源：`accept/tdx_whitelist.yaml`，三档动态）

> **D26 定夺（2026-11-16）**：白名单动态扩充，本节不写死总数。core 12（缺失即 FAIL）+ extended（已实现已对拍）+ provisional（报备中）。
> **遇到名单外函数不静默拒**：写入 `packages/<id>/unsupported.txt` 并 RAISE 报备，不得私自实现；用户点头进 provisional → 实现 + 对拍通过 → 升 extended，只改真源文件。
> **2026-11-17 核账**：实际落地 core 12 + extended 9 = **21 条**（原文档写"extended 8"是漏账——`STDP` 只在第 8 项备注里提过，没单列成行，本版补为第 21 项）。
> 本轮按用户裁定新增 `CONST` / `CURRBARSCOUNT`（第 22/23 项），先标 **provisional**，对拍通过后升 extended → 合计 **23 条**。
> 下表 23 个 = core 12 + extended 11；真源（`accept/tdx_whitelist.yaml`）扩充后**以真源为准**。

| # | 通达信 | 实现 | 必须注意 |
|---|---|---|---|
| 1 | `MA(X,N)` | `X.rolling(N).mean()` | 简单均值 |
| 2 | `EMA(X,N)` | `X.ewm(span=N, adjust=False).mean()` | |
| 3 | **`SMA(X,N,M)`** | **`X.ewm(alpha=M/N, adjust=False).mean()`** | **不是简单均线！**`SMA(C,5,1)` ≠ `MA(C,5)` |
| 4 | `REF(X,N)` | `X.shift(N)` | N ≥ 0 允许（`REF(X,0)`=X 本身，D26 定夺）；负数 `shift(-1)` 直接拒（未来函数） |
| 5 | `CROSS(A,B)` | `(A>B) & (A.shift(1)<=B.shift(1))` | 用 `<=` 不是 `<` |
| 6 | `HHV(X,N)` | `X.rolling(N).max()` | |
| 7 | `LLV(X,N)` | `X.rolling(N).min()` | |
| 8 | **`STD(X,N)`** | 通达信 `STD` = 估算标准差（**`ddof=1`，pandas 默认**）；`STDP` 才是总体（`ddof=0`）。实测 2026-11-16：588170 日线，`STD/STDP = 1.118`（见 40 号） | 自检断言写死 `1.0`（我们 `ddof=1` 实现 ≡ 通达信 `STD`）；`STD/STDP = √(N/(N−1))`，N=5 时 1.118 |
| 9 | `SUM(X,N)` | `X.rolling(N).sum()` | `N=0` 表示累计 → `cumsum()` |
| 10 | `COUNT(X,N)` | `X.rolling(N).sum()` | `N=0` → `cumsum()` |
| 11 | `BARSLAST(X)` | 距上次为真的周期数 | 反向扫描，不能用 rolling |
| 12 | `IF(C,A,B)` | `np.where(C,A,B)` | 嵌套 ≤ 2 层 |
| 13 | `MAX(A,B)` | `np.maximum` | 与 `HHV` 区分（逐点 vs 窗口） |
| 14 | `MIN(A,B)` | `np.minimum` | |
| 15 | `ABS(X)` | `np.abs` | |
| 16 | `BARSCOUNT(X)` | `X.notna().cumsum()` | 首根为 1 |
| 17 | `VALUEWHEN(C,X)` | `X.where(C).ffill()` | KDJ 里用来锁 RSV |
| 18 | `FILTER(X,N)` | 信号后 N 根内屏蔽 | 状态机实现，不能用 rolling |
| 19 | `BARSLASTCOUNT(X)` | 连续为真的根数 | 中断即归零 |
| 20 | `INTPART(X)` | `np.trunc` | 用于 `INTPART(VWIN)` 这类 |
| 21 | `STDP(X,N)` | `X.rolling(N).std(ddof=0)` | 总体标准差。`STD/STDP = √(N/(N−1))`，N=5 时 1.118（与第 8 项互为镜像，**别写反**） |
| 22 | `CONST(X)` | 末值填满全序列：`np.full(len(X), X.iloc[-1])` | **provisional**。取**最后一根**的值广播到全序列，不是取首个 |
| 23 | `CURRBARSCOUNT` | 距**最后一根**的周期数 + 1（最后一根 = 1，第一根最大） | **provisional**。方向与 `BARSCOUNT` **相反**，混用会得到镜像序列且不报错 |

**22/23 的补充约束（2026-11-17 裁定，必读）**

用户裁定"扩白名单并实现"，但必须同时守住下面两条，否则等于给漏剥开绿灯：

1. **先证明确实剥不干净**。`CONST`/`CURRBARSCOUNT` 在布林公式里只服务 `DRAWBAND`/`NOTEXT*` 这些画图槽，
   而画图行本该在 step2–6 被剥掉。**实现这两个函数的同时，必须在剥离日志里留下证据**：
   是哪个画图槽没被剥掉、导致它们的赋值残留进了净文本。若证实是 step6 漏剥，**修 step6 优先于加白名单**。
2. **只被画图引用的输出必须标 `plot_only`，不许被 step7 删掉**。
   理由见 §四 step7 与 §六 人工闸：`BSIG/SSIG` 这类真信号只出现在 `DRAWTEXT` 里，
   画图行剥掉后会被 step7 判成"从未被引用"而删除，**人工闸就再也勾不到它**。

**不在表里的一律返回"不支持"并列出函数名与行号，不许猜、不许近似。**

**但不许因此停机**（T-05：无人值守批次会卡死在这里）。处置分三档：

| 情况 | 处置 |
|---|---|
| 白名单外函数**只出现在已剥离的画图/辅助行** | 忽略，不影响 |
| 出现在**非核心**逻辑（如某个辅助变量） | 出 `partial` 包，`unsupported_funcs` 列出函数名+行号+建议改写式，标 `rank=draft` |
| 出现在**买卖条件**里 | 出 `partial` 包 + 停下报 RAISE-18（要不要手工改写），**但先落盘已完成的解析结果**，重启后可续 |

`partial` 包的 `package.json` 必须有 `"status": "partial"` 与 `"unsupported_funcs": [...]`。**没有这两个字段的包一律视为伪造。**

**自证**：`python -m b.parser._selftest` 必须断言 5 件事

1. 白名单全部函数（core + extended，真源见 §五）对固定输入的手算值误差 < 1e-9
2. `SMA(C,5,1)` 与 `MA(C,5)` **不相等**（相等说明写错了）
3. `STD(C,5)` 与 `ddof=1` 的比值断言写死为 **`1.0`**（实测已定：通达信 `STD` 即 `ddof=1`，2026-11-16 见 40 号；仍禁止写成 `√(5/4)`，方向反）
4. `REF(X,-1)` 抛异常
5. 白名单外函数（如 `DMA`）被拒且报出行号

---

## 六、P-B.2 信号映射向导（指标 ≠ 策略）

**指标只提供零件，人才决定买卖点。** 不做这一步，指标类公式转出来是空壳、0 笔交易。

```
1. 从剥离后的 AST 抽出所有"可成为信号"的布尔变量
   （含 CROSS / 比较运算 / AND 组合，**以及 §四之一 保留的 plot_only 变量**）
2. 生成 03_candidates.json：变量名 + 一句话语义 + 近 250 日触发次数 (+ plot_only 标记)
3. 累积进 _ledger/AWAITING_MAP.csv 等人批量勾选
4. 固化到 signal_map.json，之后不再改
```

### 六之一、批量人工闸：`AWAITING_MAP.csv`（不许一份一份问）

批次跑起来后一天可能积压十几份，**逐份弹窗问人必然会漏答或敷衍答**。
所以人工闸是**一张表**，一次填完：

| 列 | 谁写 | 说明 |
|---|---|---|
| `item_id` / `src_name` | 程序 | 条目标识 |
| `var` / `semantic` | 程序 | 候选变量与自动生成的语义描述 |
| `triggers_250d` | 程序 | 近 250 日触发次数（缺 `bars.csv` 时写 `NA`，**不写 0**） |
| `plot_only` | 程序 | `true` = 该变量只被画图引用过，**优先看这几行** |
| **`decision`** | **只能人填** | `BUY` / `SELL` / `FILTER` / `SKIP` |

**三条铁律**：

1. **`decision` 列只能用户本人填。** 模型 / agent 填这一列 = 伪造人工确认，**整批作废**。
2. **填之前必须先看 `plot_only=true` 的行。** 这些是画图行剥掉后才浮出来的疑似真信号（如 KDJ 的 `BSIG`/`SSIG`），
   漏看它们等于把这个指标唯一的买卖点扔掉。
3. **`decision` 为空的行不许自动推断。** 空 = 还没决定，不是"默认跳过"。

**勾选口径**：买入条件可多选 → **AND**（同时满足才买）；卖出条件可多选 → **OR**（任一满足就卖，
即"或"）。这一条不是笔误：买入要严格、卖出要宽松，否则会拿着不卖。

**你给的两个指标的实际结果：**

| 指标 | 可映射变量 | 结论 |
|---|---|---|
| KDJ 变体 | `B1`/`S1` 已有，`BSIG=FILTER(BC,4)`、`SSIG=FILTER(SC,4)` **直接可用** | **能转成完整策略** |
| 布林多轨 | 通篇无买卖条件，只有 `方向码`/`宽变码`/`收盘轨位`/`宽窄位` 这类**状态** | **只能转成 5 个因子** |

**遇到第二种，必须明确说"这公式没有买卖条件，只能做因子"，不许硬编一个买卖规则冒充策略。**

**周期声明**：公式含 `TIME`/`PERIOD` 或注释写"15分钟" → 必须确认回测周期。日线 `1d`、分钟 `15m`。**周期错了回测全废，而且不报错，只静默给出错的数。**

**没声明时的默认（T-08）**：不许停在"等一个没人能回答的问题"上。

```
公式里无 ANY 时间线索 → 默认 1d 继续跑
  config 标 timeframe_assumed = true, timeframe_source = "default"
  汇报第一行必须写：「⚠ 公式未声明周期，已按日线处理」
  包里 gate_report 的 Q10 记 "assumed"（不算通过、也不算失败）
```

禁止把 `assumed` 悄悄写成 `pass`——那等于伪造一个没做过的检查。

---

## 七、P-B.3 翻译与实跑

`strategy.py`（三回调 + `from khQuantImport import *`）与 `config.kh`（JSON、绝对路径、`data_mode: custom`、`dividend_type: front`、`stock_list` 用 `510300.SH`）。

```bash
kh.exe run config.kh --data-root "E:\量化\khQuant\数据" --json --no-open -q
```

**三个坑必须兜住（kh.exe 侧）：**

| 坑 | 兜底写法 |
|---|---|
| `-q` 仍刷几十行 `[DEBUG]` | **只取 stdout 最后一行以 `{` 开头的内容**，不要 `json.loads(整体)` |
| CSV 全带 UTF-8 BOM | `pd.read_csv(..., encoding='utf-8-sig')` |
| `daily_stats.csv` 的 `positions` 含 `np.float64(...)` | **该列一律不读**，持仓从 `trades.csv` 逐笔重建 |

**第 4 个坑在数据侧（khQuant 库本身）**：5m 复权列可能 NULL（上游导入顺序导致，重跑修不回）、日线可能被写成「平盘假数据」——都会污染 `dividend_type: front` 的对拍与口径差异报告。**对拍前先确认数据健康，差异报出来先查 `42-外部交接-khQuant数据链路.md` §二，再怀疑自己的翻译。**

**结果目录名就是 `run_id`**：`%LOCALAPPDATA%\khQuant\backtest_results\strategy_<hash8>_<start>_<end>_<时间戳>\`

**口径差异报告（四项，缺一不可）**：复权（差异样本数 + 首个差异日）、停牌（差异日列表）、涨跌停（被拦笔数与日期）、序列偏移（t 还是 t+1 生效）。

---

## 八、P-B.4 信号对拍与自循环（最多 3 轮）

```
翻译 → kh run → 同段数据算"原公式信号"与"策略信号"
                    ↓ 逐日比对算一致率
   ≥90% → 出包
   <90% → diff 明细（哪一天、哪个变量、原值 vs 译后值）
                    ↓ 定位函数或偏移 → 修 → 重跑（≤3 轮）
```

**对拍比信号，不比收益。** 收益一样可能是巧合（两边都空仓），信号一致才说明翻译对了。

**一致率必须用并集做分母，不能用策略的天数：**

```
signal_days   = 原公式触发的日子 ∪ 策略触发的日子     # 并集，不是策略自己的
match         = 两边都触发 或 两边都没触发 的天数
一致性 = match / len(signal_days)

另加两条硬约束（缺一即 FAIL）：
  recall     = 原公式触发且策略也触发 / 原公式触发总数   ≥ 0.90
  false_pos  = 策略触发但原公式没触发 / 策略触发总数     ≤ 0.10
  原公式触发总天数 < 30 → 直接 FAIL（样本太少，一致率无意义）
```

**为什么原写法会被空仓骗过**：2500 天里策略一直空仓，错 5 天，一致率 = 99.8%——但它根本没交易。

---

## 九、闸门（Q1–Q8 + B 专属两条）

| # | 闸门 | 阈值 |
|---|---|---|
| Q1 | 可执行 | `kh run` 退出码 0 且返回 JSON |
| Q2 | 有信号 | **交易 ≥ 30 次** |
| Q3 | 扣成本为正 | 含佣金/滑点后年化 > 0 |
| Q4 | 回撤可控 | MDD < 20% |
| Q5 | 参数稳健 | 关键参数 ±20% 后年化衰减 < 50% |
| Q6 | 时间稳健 | 3/4 年度为正 |
| Q7 | 无未来函数 | AST 检查 + 逐行复核 |
| Q8 | 可解释 | 每个买卖条件能对应回原公式变量名 |
| **Q9** | **信号一致率** | **≥ 90%** 出 official；**80–90% 可出 official 但必须挂 `consistency_override`**；< 80% 只能出 draft |

**为什么要有 80% 这一档**：draft **永久禁入 D**，如果只留 90% 一条线，卡在 89% 的包就是死档——3 轮修不动，又没有出口，整个 B 线停摆。

`consistency_override` 的规则：

```json
{"consistency": 0.89,
 "override_by": "<你>",
 "reason": "差异全部集中在 2021 年除权日附近，已人工逐条核对，确认是复权口径而非逻辑错误",
 "expires": "本包下一次数据快照更新后失效（须重新比对）"}
```

**必须写具体原因**，写"可以接受"不算。挂了 override 的包，在 P-Z 报告里进 WARN 列表，不进 PASS。
| **Q10** | **周期正确** | 回测周期 = 公式声明周期（未过拒绝出包） |

**参数网格：每组参数 = 一条 trial，写进 `ledger.duckdb`。** 网格 ≤ 200 组，每组都要过 Q1–Q8，不许"先跑完再挑最好的"。报告必须写"最优是第几组、次优差多少"；**最优比次优好 2 倍以上 → 标红，大概率过拟合。**

---

## 十、禁止清单

1. 不得跳过剥离直接解析
2. 不得把 `SMA` 实现成简单均线
3. `STD` 的 ddof 已实测定稿为 `1`（2026-11-16，见 40 号），`_selftest` 该条按 `PASS` 执行；如实现改动需重测再回 `SKIP`
4. 不得解析**名单外且未报备**的函数：写 `unsupported.txt` + RAISE 报备（D26 动态白名单，真源 `accept/tdx_whitelist.yaml`），不许近似
5. 不得在公式没有买卖条件时硬编一条
6. 不得用 `json.loads` 解析整个 stdout
7. 不得读 `daily_stats.csv` 的 `positions` 列
8. 不得用收益一致性代替信号一致性
9. 不得跳过 kh run 直接出包
10. 不得让参数网格每组不记账
11. 不得在 `strategy.py` 里出现 `random`
12. 不得把周期猜成日线

---

## 十一、完成定义

**框架层（先过这 5 条，否则不要开始转真实指标）**

- [ ] `python -m _selftest_all` → **以实跑为准**（不写死数字；2026-11-24 实跑 **`quant/state/loop/baseline.json` 的 `selftest.total`**、`baseline.json` 的 `group_count` 组，真值见 `state/loop/baseline.json` 的 `selftest.total`；数字是审计参照，只许加严断言，不许删条目）
- [ ] `python -m b._regress_w3` → **9/9**（真实公式回归，不并入 `_selftest_all` 基线）
- [ ] `python -m b.parser._selftest` 全过（含 `SMA(C,5,1) ≠ MA(C,5)`、`STD` 比值断言为 1.0）
- [ ] **记账本哨兵**：在 `b/_ledger/` 与 `b/work/` 各放一个哨兵文件，跑完上面两项后**哨兵仍在**（P0 §4.3-21）
- [ ] `python -m b.batch --help` 列出 **7 个命令**（含 `retry`）

**批次层**

- [ ] `check_pkg.py` 的 **c1–c11 全过**（差 >1e-6 即 FAIL，不许"差不多"）
- [ ] 校验器自身 16 项自检全过（含篡改测试：改一个信号值，c5 必须 FAIL）
- [ ] `ingest` 幂等：同一份源码二次入库只记 `skipped`，`INBOX.csv` 不新增行
- [ ] `status` 每个条目都有明确状态，**不允许停在中间态不留原因**

**单指标层（对每一份源码）**

- [ ] 剥离残留 grep **为空**（见 §四 的 grep 命令）。**不看行数比例**——KDJ 正好 45/90=50%，
      按比例会误判为失败；旧版本节写"剥离后 < 50%"，与 §四 冲突，已废弃
- [ ] `03_candidates.json` 里能看到 `plot_only: true` 的变量（KDJ 必须能看到 `BSIG`/`SSIG`）
- [ ] `signal_map.json` 经**用户本人**填 `decision` 确认（布林那份写明"无买卖条件，转因子"）
- [ ] `kh run` 成功，`backtest.json` 有 `run_id` 且能在 `_ledger/runs.csv` 找到对应行
- [ ] 一致率 ≥ 90%，不一致日列表已附
- [ ] 四项口径差异报告齐全
- [ ] 参数网格每组一条 trial

---

## 十二、汇报格式

```
P-B.1 剥离：✅/❌  指标1 120→28 行 / 指标2 90→45 行  证据：strip_log.md
P-B.2 函数自检：✅/❌  20/20  证据：SMA≠MA、STD 比值=√1.25
P-B.3 信号映射：✅/❌  KDJ 可转策略 / 布林仅可转因子  证据：signal_map.json
P-B.4 kh run：✅/❌  run_id=...  trades=NN  MDD=NN%
P-B.5 对拍：✅/❌  一致率 NN%  不一致日：...
P-B.6 出包：✅/❌  PKG-B-001（draft / official）

闸门：Q1✓ Q2✓ Q3✗ ...
踩到的坑：...
RAISE：...
```

---

## 十三、可能撞上的 RAISE

| 编号 | 情况 | 问什么 |
|---|---|---|
| RAISE-03 | 是否支持 `.tni` 导入 | 一期只做粘贴，导入走二期 |
| RAISE-18 | 有 `DMA` 等白名单外函数 | 返回不支持，问"要不要手工改写后再转" |
| RAISE-19 | 一致率卡在 70–90% | 是复权口径（换 `none` 试）还是序列偏移（t vs t+1）？ |
| RAISE-20 | 交易次数 < 30 | 放宽信号条件（需用户同意），还是承认不可用 |

---

## 十三之二、已知卡点（2026-11-17 两份真实公式实测，撞上先查这里，别从零排查）

> 下面 5 条是 **KDJ 变体（130 行）** 与 **布林带宽槽（132 行）** 两份真实公式实跑出来的，
> 不是假设。前三条已给出处置口径，后两条是文档与实现不一致，**以本表为准**。

| # | 现象 | 处置 | 状态 |
|---|---|---|---|
| **C1** | `BASE_COLUMNS` 里没有 `DATE`；KDJ 的 `NEWDT`/`SDAY` 用日历判换日 → `run --to S2` 抛**退出码 3**（行为正确：停下 RAISE） | **把 `DATE` 加进 `BASE_COLUMNS`**，但必须锁 dtype = **整数 `YYYYMMDD`**（如 `20261117`）。若给成 `datetime64`，`SDAY:=DATE-…` 这类算术会**静默算错**，且不报错 | 待实现 |
| **C2** | 布林 `VLO`/`VHI` 依赖 `CONST`，不在白名单 | 按裁定进白名单，见 §五 第 22 项（provisional，须带"先证明剥不干净"的证据） | 已补 |
| **C3** | 布林 `BSHOW` 依赖 `CURRBARSCOUNT` | 同上，见 §五 第 23 项 | 已补 |
| **C4** | KDJ 的 `BSIG`/`SSIG` 只出现在 `DRAWTEXT` 里，画图行剥掉后被 step7 判成孤儿删除 → **候选表里根本看不到它** | 见 §四之一：区分「真孤儿」与「`plot_only`」，后者保留并标注，人工闸必须逐条过 | 已立规则 |
| **C5** | `_ledger/bars.csv` 缺失时 `compare` 是 `RuntimeError` **硬失败**，而旧文档写"只会让 `triggers_250d` 写 `NA`" | **以硬失败为准，改文档不改实现。** 理由：写 `NA` 会让 Q5「250 日内触发 ≥30 次」变成空检查 = 放水。`bars.csv` 是**硬前置** | 已改文档 |

**`bars.csv` 怎么来**：按 `AWAITING_MAP.csv` 里出现过的标的，导最近 **250 个交易日**的
`date,code,open,high,low,close,vol`（一行一根），UTF-8-SIG 存进 `b/_ledger/bars.csv`。
**不许用 `data/etf_daily.parquet` 现场截取**——那是全量宽表，某标的缺数据时会静默返回空段，
而不是报错，最后表现为"触发 0 次"这种假结论。

**C1 的连带影响（很重要）**：`run --to S2` 遇首个 `ContractGap` 即**整批中止**（契约要求停下 RAISE，不许自己变通）。
所以 KDJ 卡在 C1 时，排在它后面的布林那份**不会被执行**，`status` 里也不会有它的失败记录。
要么先修 C1，要么用 `run --to S2` 单条指定。

---

## 十四、多代理触发点（B 的两个节点）

> 完整规则见 `P-X-多代理调度.md`。

| 时机 | 档位 | 起几个 | 只给什么 | 禁给什么 |
|---|---|---|---|---|
| **一致率卡在 70–90%** | **M1** | 1（定位） | `diff` 明细 + 原公式 + 译后代码 | 你的排查思路 |
| **official 出包前** | **M1** | 1（红队） | 包 + 对拍结果 + `kh run` 摘要 | 翻译过程的解释 |

**一致率卡住时最容易犯的错**：在主会话里自己反复猜"是不是复权的问题"。换一个只看 `diff` 明细的独立上下文，它会直接指出"差异全部集中在 2021-06 之后、且都是 t 与 t+1 错位"，比人猜快得多。

**定位子代理必须回答**：

1. 差异是**系统性**的（每天都错）还是**局部**的（集中在某段时间/某些标的）？
2. 若系统性 → 大概率函数实现问题（先查 `SMA`/`STD`）
3. 若局部 → 大概率事件类问题（复权除权日、停牌、涨跌停）
4. 给出"改哪一行"的具体建议，不要只说"可能有偏差"

**红队子代理必须回答**（与 A 相同三问，换成策略语境）：

1. 这个策略在什么行情下会巨亏？
2. 有没有用当天收盘后才知道的信息？
3. 参数改 20% 后还成立吗？

**没有 `evidence` 的问题作废。** 必须指到 `config.kh#L23` 或 `diff_report.md#复权第 3 行`。
