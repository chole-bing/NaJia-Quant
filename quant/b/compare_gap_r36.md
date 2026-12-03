# FUNC-05 / R32-B5：对拍 0.992 与 X9（Q9）边界差值定位报告（r36 A2）

- 复跑命令：`.venv/Scripts/python.exe b/compare_gap_r36.py`（窗口断言：`.venv/Scripts/python.exe b/check_compare_window.py` → PASS，first=2022-12-21 last=2023-12-29 n=250 切分点=20231229）
- 对象：`b/work/1d3da57179f7`（KDJ-KDT15V5.txt，唯一走到对拍判定的条目；其余 3 个 work 条目分别 X9/无对拍/consistency=1.0）
- 日期：2026-12-01

## 1. 0.992 的产生处与精确构成

产生处：`b/verify/compare.py::consistency_one`（口径 A，全样本分母），由 `b/batch.py::_do_compare`（batch.py:1209）落盘。

**出处修正（r36 A3 实测核对，2026-12-01）**：0.992 是 **R16-13 窗口修正前**（2026-11-28 运行）的对拍值，现仅存于 `b/work/1d3da57179f7/terminal_reason.json` 的 `numbers.consistency` 字段（实测 = 0.992，`numbers.n_bars` = 250）。该次对拍按 `b/batch.py:1162` 也会同步写入 `06_compare.json`，但该文件已被后续重跑覆盖：当前盘上 `b/work/1d3da57179f7/06_compare.json`（2026-11-30 22:32 落盘）的 `consistency` 字段实测 = **0.982474**（`by_direction.sell.consistency` 同值），`n_bars` = 970（窗口 2020-01-02..2023-12-29，orig_signal_days = 27）——即 0.982474 是 R16-13 窗口修正后的重跑值，**不是** 0.992。两者差异原因：R16-13 窗口修正改变了对拍样本构成（修正前 tail(250) 越过切分点落在测试段、原公式仅 3 个信号日；修正后窗口扩为 2020-01-02..2023-12-29 共 970 根、原公式 27 个信号日），样本不同 → consistency 从 0.992 变为 0.982474。另注：§3 的 A3 现跑复现（`bars_research.csv` tail(250) 研究窗口）得 0.984，为第三个口径，三者均 > 0.90。

0.992 = `(both 1 + neither 247) / 250 = 0.992000`（250 天里 247 天两边都空仓；R16-13 修复前 tail(250) 落在测试段窗口）。3 次原公式信号漏 2 次，贡献 2/250 = 0.008 的扣分；recall = 1/3 = 0.333333。

## 2. 与验收边界的精确差值

验收边界（Q9）：`accept/check.py:815`（`float(rate) < 0.90` 判 B4 FAIL）+ `b/verify/compare.py:27-32`（`THRESH_OFFICIAL=0.90`，硬约束 `MIN_ORIG_DAYS=30 / RECALL_MIN=0.90 / FALSE_POS_MAX=0.10`）。

- consistency 0.992 vs 边界 0.90：**超出 +0.092，该项本身达标**。claim 里「0.992 未达边界」的真实含义是：判 FAIL 的不是 consistency 字段，而是三硬约束里的另外两个字段。
- 0.992 那次运行的 FAIL 字段（terminal_reason.json numbers）：
  - `gates.orig_days_ok=False`：orig_signal_days 3 < 30，**缺 27 天**；
  - `gates.recall_ok=False`：recall 0.333333 < 0.90，**差 0.566667**；
  - `gates.false_pos_ok=True`（0.0 ≤ 0.10）。

## 3. r36 窗口修正后复跑的当前精确值（实测）

窗口 = `b/_ledger/bars_research.csv` tail(250)（2022-12-21..2023-12-29，不越切分点）：

| 侧 | consistency | recall | false_pos | orig_days | verdict |
|----|------------|--------|-----------|-----------|---------|
| buy | 0.984 | 0.571429 | 0.2 | 7 | FAIL |
| sell（门禁侧） | 0.984 | 0.5 | 0.25 | 6 | FAIL |

当前差值：sell 侧 recall 差 0.400000、false_pos 超 0.150000、orig_days 缺 24 天；buy 侧 recall 差 0.328571、false_pos 超 0.100000、orig_days 缺 23 天。consistency 0.984 仍 > 0.90（超 +0.084）。

注：本表是 A3 现跑复现值（`bars_research.csv` tail(250)，n_bars=250）；盘上 `06_compare.json`（2026-11-30 22:32 落盘，n_bars=970）记录的是 buy 0.989691 / sell 0.982474（recall 0.52381/0.37037，fp 0.0/0.0，orig_days 21/27），见 §1 出处修正。两口径窗口不同，数值均为各自实测，均 > 0.90。

## 4. 差值来源定位（字段 / 样本 / 算子）

1. **字段**：`gates.orig_days_ok`（样本量门）是第一判定字段——KDJ 类日线公式在 250 根里只有 3~7 个信号，永远过不了 `MIN_ORIG_DAYS=30`；其次是 `gates.recall_ok`（漏信号）；窗口修正后 `false_pos` 也超（策略侧多触发）。
2. **样本**（当前窗口 sell 侧，来自 `06_compare.json` signals 逐日复算）：
   - missed_by_strategy 3 天：`2023-04-21`、`2023-08-09`、`2023-11-16`（原公式触发、策略漏）；
   - extra_by_strategy 1 天：`2023-02-06`（策略多触发）。
3. **算子**：`signal_map: buy_vars=[B1] sell_vars=[S1] combine=and`；`emit_warnings` 登记了 `STD` 算子的 ddof 口径差（本运行时 ddof=1 vs MyTT ddof=0，差 √(N/(N−1))）——这是两侧信号日错位的已登记算子级嫌疑，但 0.992 案例的 FAIL 主因是样本稀疏，不是 STD。
4. **本质**：consistency 口径 A 被大量「双空仓日」撑高（247/250、243/250），指标在稀疏信号下失效——这不是翻译错误。

## 5. 裁定：属已登记残余，status=closed

- `b/work/1d3da57179f7/terminal_reason.json`（2026-11-28，DR29-1/B 结案）：verdict=`unverifiable`，「触发 < 30 天 → 判 unverifiable（不比一致率）」，next_action=等公式作者补信号密度，**不改对拍算法**。
- `b/out/B组结束报告-20261119.md:110` R29-01 补注：「别把这个 0.992 当成绩读：它来自 250 天里 247 天两个系统都空仓」。
- `b/batch.py::_load_bars` docstring 已登记已知口径问题：「KDJ 这类公式在日线 250 根里只有 3~4 个信号，永远过不了 MIN_ORIG_DAYS=30……多年窗口才是 Q9 原意，改窗口属判定口径变更，须人裁」。

复现命令：
```
cd quant && .venv/Scripts/python.exe b/compare_gap_r36.py
cd quant && .venv/Scripts/python.exe b/check_compare_window.py
```

结论：无需修代码（修 = 改判定口径，按登记须人裁）；未发现新缺陷。
