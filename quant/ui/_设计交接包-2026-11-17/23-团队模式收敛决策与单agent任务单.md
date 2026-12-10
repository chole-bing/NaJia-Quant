# 23 · 团队模式收敛决策 & 单 agent 任务单

> 生成时间：2026-11-18 00:50 ｜ **更新：01:05（T2 已完成，见 §3.2）** ｜ 判据全部来自本机实跑（用 `.venv` 解释器）
> 取代关系：本文件**取代 22 号 §2–§6 的四方阵编排**；22 号的「文件所有权表」与「现状实测」仍然有效
> 用途：给 dsh 一页纸，回答「还要不要开团队」+ 开一个 agent 就该能直接干完的活

---

## 0 结论先行

**剩余工作不值得开团队。建议 dsh 只开 1 个 agent，串行做 T1 → T3；T4 审查组直接砍掉。**

> 📌 **进度更新（2026-11-18 01:05）：T2「/params 入口」已由 AI 侧完成并验收通过，dsh 不需要再做。**
> 剩余只有 **T1（参数锁 + N 口径）** 与 **T3（数据落盘 + QDII）** 两件。

一句话依据：**T1+T3 合计约 150–270 行改动，并行的固定成本（每个 agent 重新载入上下文 + 重新勘察代码）已超过执行成本。**

---

## 1 实测改动面清点（不是估的）

| 任务 | 实测证据 | 实际改动 | 可并行性 |
|---|---|---|---|
| **T1** 参数锁 + N 口径 | `trials` **98 行 / 12 列，无 lock 列**；`gate_report.n_trials=78`；rounds 加总 `20+20+16+10+12+20=98` | 4 文件 / 40–70 行 | ❌ **必须串行**：加列 → 写入 → 改 runner → 补录重算 |
| **T2** `/params` 入口 | `server.py:57` 路由**已存在**；七页全有 `<div data-nav>`；导航由 **`nav_common.js:9-17` 的 `NAV` 数组统一渲染** | **1 文件 / 1 行** | ✅ **已完成（AI 侧）** |
| **T3** 数据落盘 + QDII | 事件/资金无 parquet 落盘；QDII 漏标 10 只 | 3–5 文件 / 100–200 行 | ✅ 唯一真正独立的重活 |
| **T4** 审查组 | `accept/check.py`（38 项）、`_check_repaint.py`（14）、`_check_today.py`（12）、`_check_params.py`（13）已在跑 | **0 行** | ❌ 重复劳动 |

### 1.1 N 差额已精确归因

```
round_01:20  round_02:20  round_03:16  round_04:10  round_05:12  round_06:20
rounds 加总 = 98
gate_report.n_trials = 78   items = 78
差额 = 20  ← 正好是 round_06 整轮
```

**结论：不是「三套 N 互相打架」，是 round_06 的 20 条根本没进 `gate_report.items`。补进去即 98。**

### 1.2 N 的代码根因就 1 行

```python
# engine/ledger.py:222  —— 本来就存在唯一正确入口
def dsr_denominator(self, run_id=None) -> int:
    """DSR 的分母：只数 done 的 trial。"""
    return self.count_trials(run_id, done_only=True)

# engine/runner.py:223 —— 绕开了它，自己数本轮 outcomes
"n_trials": len(outcomes),                                # ❌ 78/27/98 三套 N 的共同源头
"n_trials": self.ledger.dsr_denominator(self.run_id),     # ✅ 改这一行
```

改这一行，`n_trials` 与 DSR 分母同时归一到同一入口。**不需要新建抽象层、不需要改 `gates.py`。**

---

## ⚠ 2 开工前必须知道的环境坑

| 坑 | 现象 | 正确做法 |
|---|---|---|
| **解释器版本** | 系统 `python` 是 3.13.14 + duckdb 1.5.5，读 `ledger.duckdb` 直接报 `created with a newer version of DuckDB` | **必须用 `.venv/Scripts/python.exe`**（Python 3.12.10 + duckdb 2.0.0） |
| **账本位置** | `ledger.duckdb` 在**项目根**（`ROOT/"ledger.duckdb"`），**不在 `e/` 下** | `e/e.db` 是成交账本（220 笔），`trials` 在根目录 `ledger.duckdb` |
| **DuckDB 单写锁** | 服务在 8877 跑着时，另一个进程同时写会互相踢 | 改库前先停服务，或确认无并发写 |

```bash
# 所有命令统一用这个前缀
cd "E:/Deepseek Harness Project/纳佳量化工作台/quant"
PY=.venv/Scripts/python.exe
```

---

## 3 收敛后的任务单（dsh 可直接粘贴给单 agent）

> **执行顺序：T1 → T3，不要并行。** 两者文件不重叠，但串行能让同一 agent 复用已建立的代码认知，省掉一次上下文载入。

### T1 · 参数锁 + N 口径归一（最高优先，诚信问题）

**Step 1 — 给 trials 表加列**（`engine/ledger.py`）

现有 12 列：`trial_id, run_id, round_no, expr_hash, expr, params_json, start_date, end_date, snapshot_id, is_dryrun, created_at, status`

```sql
ALTER TABLE trials ADD COLUMN IF NOT EXISTS params_locked_at VARCHAR;
```

**Step 2 — 加写入方法**（`engine/ledger.py`，紧挨 `dsr_denominator` 上方）

`ledger.py` 已在 L19 `from datetime import datetime, timedelta, timezone`，无需新增导入。

```python
def mark_params_locked(self, run_id: str, ts: str | None = None) -> str:
    """锁定参数时间戳。写入后不可变（重复调用直接返回首次值）。"""
    ts = ts or datetime.now().isoformat(timespec="seconds")
    cur = self.conn.execute(
        "SELECT params_locked_at FROM trials WHERE run_id=? LIMIT 1", [run_id]
    ).fetchone()
    if cur and cur[0]:
        return cur[0]                      # 已锁，不可覆盖
    self.conn.execute(
        "UPDATE trials SET params_locked_at=? WHERE run_id=?", [ts, run_id]
    )
    return ts
```

**Step 3 — 出 official 包时调用**（`b/batch.py`，出 official 的分支内）

```python
self.ledger.mark_params_locked(run_id)
```

> ⚠ 时机必须卡在「参数定稿、第一条 trial 开跑之前」。晚于首条 trial 就不满足 A6 的「早于首条 trial」判据。

**Step 4 — 改 runner 的唯一一行**（`engine/runner.py:223`）

```python
- "n_trials": len(outcomes),
+ "n_trials": self.ledger.dsr_denominator(self.run_id),
```

**Step 5 — 补录 round_06 的 20 条进 `gate_report`**

不是重跑回测。`runs/RUN-001/rounds/round_06.json` 里那 20 条结果已存在，追加进 `runs/RUN-001/gate_report.json` 的 `items`，并重算：
- `n_trials`: 78 → **98**
- `items`: 78 条 → **98 条**
- G5 的 DSR 分母同步按 98 重算

**T1 验收（缺一不可）**

```bash
cd "E:/Deepseek Harness Project/纳佳量化工作台/quant"
PY=.venv/Scripts/python.exe
$PY accept/check.py                # A2 / A6 / B2 / B8 四项须由 FAIL/WARN 转 PASS
$PY -c "import json;d=json.load(open('runs/RUN-001/gate_report.json'));print(d['n_trials'],len(d['items']))"
# 期望输出：98 98
$PY -c "import duckdb;print([r[0] for r in duckdb.connect('ledger.duckdb',read_only=True).execute('describe trials').fetchall()])"
# 期望：列里出现 params_locked_at
```

### T2 · `/params` 入口 —— ✅ 已完成，dsh 不用做

**变更文件：`ui/static/nav_common.js`（唯一一处），七页同时生效。**

```js
var NAV = [
  ...
  { href: '/e', key: 'e', label: '绩效复盘', tag: 'E' },
+ { href: '/params', key: 'params', label: '参数台', tag: 'P' },
  { href: '/help', key: 'help', label: '说明', tag: '?' }
];
```

`currentKey()` 对 `/params` 返回 `'params'`，与 `key: 'params'` 天然匹配，所以**进入参数台时导航会自动高亮**，无需改 `currentKey()`。

#### 为什么最终放进主导航（而不是原定的「右上角工具区」）

原计划放 `.nav__meta`，**实测否掉了**：1024 宽下 `.nav__meta` 右侧余量仅约 10–15px，塞一个按钮会挤压「桩数据模式 / 版本」文字。
而 `.nav__links` 自带 `overflow-x: auto`，8 项在 1024 下**实测完整放得下、无换行无截断**，降级路径也是设计预留的。

#### 已完成的三档实测（Edge headless，逐张目视）

| 宽度 | 结果 |
|---|---|
| 1440 | 8 项单行，右侧余量充足 ✅ |
| 1280 | 8 项单行 ✅ |
| 1024 | 8 项单行 + 右侧状态文字完整，无挤压 ✅ |

#### 顺带修掉的布局 Bug（**重要，此前全项目没人发现**）

`ui/static/pages/*.html` 的容器写的是 `<div data-nav></div>`，**没有 `class="nav"`**；
而 `ui_common.css` 的导航样式全挂在 `.nav` 上，`[data-nav]` 选择器在 CSS 里 grep **命中 0**（换皮前基线也是这样，不是换皮引入的）。

后果（修复前的真实状态）：
- 导航**不吸顶**（一滚动就没了）
- **没有背景色/底部分隔线/52px 高度**
- `display:flex` 不生效 → 品牌、7 个链接、状态文字**各自占一行，堆成三行裸文字**
- `.banner--sticky { top: calc(var(--nav-h) + 8px) }` 早就在假设「导航是 52px 吸顶条」，所以 sticky 横幅还会被压住

修复（1 行，加在 `buildNav()` 开头）：

```js
// html 里容器只写了 data-nav，没有 class="nav"；而样式全挂在 .nav 上。
if (host.classList) host.classList.add('nav'); else host.className += ' nav';
```

修复后导航变成正常的深色吸顶条，三档全部单行右对齐。

#### T2 回归结果（全部实跑）

| 检查器 | 结果 |
|---|---|
| `_check_repaint.py --url 8877` | **PASS 14 / FAIL 0**（内部编号 八条路由含 `/params=200`） |
| `_check_params.py` | **PASS 13 / FAIL 0** |
| `_check_today.py --demo --url 8877` | **PASS 12 / FAIL 0** |
| `/params` 页面目视 | 参数台自带独立导航（含 ink/neon/tool/paper 主题切换 + 「返回七屏」），双向互通 ✅ |

### T3 · 数据落盘 + QDII 补标（唯一值得单开的活）

1. **事件落盘** → 写 parquet。
   ⚠ **绝对禁止写 `manual.csv`**。理由：`manual.csv` 是人工标注入口，写入会触发全标的静默折价系数 **0.7692**，等于凭空给所有标的打折。
2. **资金落盘** → 写 parquet，字段口径与 `ui/api/overview_today.py` 对齐（那边已定型，改它会破坏首屏）。
3. **QDII 漏标 10 只** → 在标的元数据里补 `is_qdii=true`。

**T3 验收**：落盘后 parquet 行数 > 0 且日期覆盖今日；QDII 标的下 `is_qdii` 全为 true；事件写入路径下 `grep manual.csv` 命中 **0**。

---

## 4 已裁定的三个争议（用户 2026-11-18 00:13 确认，不再讨论）

| 议题 | 裁定 | 理由 |
|---|---|---|
| 给 T1/T3 开 ledger 写权限？ | **不给** | T3 只写 parquet；T1 独占 ledger 写入，避免 duckdb 单写锁互踢 |
| 「P 参数台」入口范围？ | **全站七页** | 参数是全流程共用，只能从首页进等于每次绕回去 |
| `--t3 #6D7873` 对比度 4.28:1 提亮？ | **暂不动** | 该值是 tokens 定的、参数台一直在用，改它会连带改参数台 |

> 补充：ledger 写权限虽然不对 T3 开放，但 **T1 自己的 `mark_params_locked` 属于 T1 职责内写入**，不算越界。

---

## 5 什么时候才该重新开团队

满足**任意 2 条**再开：

| 判据 | 现在的状态 |
|---|---|
| 单次任务预估改动 **> 800 行** | ❌ T1+T3 合计约 150–270 行 |
| 需同时产出 **≥3 个**互相独立交付物，每个都要读 **>10 个文件** | ❌ T2 已完成，只剩 T3 一项独立 |
| 单 agent **一个 turn 内做不完**（上下文撑爆） | ❌ 远未到 |
| 前后端强耦合但可按接口切分，切分后**不再互相等待** | ❌ T1 内部本身强串行 |

**出现以下信号立刻开团队：**
1. T3 执行中发现要改 >10 个文件（说明数据管道比预估深）；
2. 要做「三屏重构 + 后端同步改造」这类前后端双线（即 20 号换皮那种量级）；
3. 需同时跑「回测重算 × 数据补录 × 前端改版」三条互不依赖的长任务。

---

## 6 成本对比

| 方案 | agent 数 | 相对成本 | 耗时 | 适用 |
|---|---|---|---|---|
| 原四方阵（22 号） | 8+ | 100% | 最快 | ❌ 当前活太小，纯浪费 |
| **收敛方案（本文件）** | **1** | **≈12%（估算）** | 略慢 | ✅ **推荐**（T2 已完成，只剩 T1+T3） |
| 折中方案 | 2（T1 / T3） | ≈30%（估算） | 中等 | 仅当「今天必须上线」 |

> 成本比例为数量级估算，用于方案取舍，非精确账单。

---

## 7 本次修正记录（诚实起见）

本文件在生成过程中修正了**五处**错误判断（前四条是 22 号遗留，第五条是全项目长期未发现的布局 Bug），dsh 若已按旧版开工请注意：

| # | 错误说法 | 实测真相 |
|---|---|---|
| 1 | 「七屏无导航，需 7 个 html 各加 1 行」 | ❌ 错。七页全有 `<div data-nav>`，导航由 `nav_common.js` 统一注入 → **改 1 处即可** |
| 2 | 「`/params` 路由需新建」 | ❌ 错。`server.py:57` 早有 `"/params": "pages/params.html"` |
| 3 | 「参数锁表位置在 `e/ledger.duckdb`」 | ❌ 错。在**项目根** `ledger.duckdb`；且必须用 `.venv/Scripts/python.exe`（系统 python 的 duckdb 1.5.5 读不了 2.0.0 建的库） |
| 4 | 「入口放右上角工具区（`.nav__meta`）」 | ❌ 不可行。1024 宽下 meta 区右侧余量仅 10–15px，塞按钮会挤压状态文字 → 改放 `NAV` 数组 |
| 5 | 「七屏导航外观正常」 | ❌ 错。容器缺 `class="nav"`，导航样式从未生效 → 一直是三行裸文字堆叠、不吸顶、无背景。**已修**（详见 §3 T2） |

> ⚠ 第 5 条此前所有验收（含换皮 R00–内部编号）都没抓到，因为那些判据查的是**颜色与结构完整性**，不查**布局是否按 CSS 意图渲染**。后续验收建议补一条冒烟判据：任取一个元素，比对它的 `getComputedStyle` 与 CSS 声明是否一致。
