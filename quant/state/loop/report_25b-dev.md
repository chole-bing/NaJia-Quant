# 第 25 轮 · 第二趟（5.6 步）· 开发日报

> 时间盒：2026-11-27 20:47 起跑 → 21:08 硬截止。本轮只做两件事：执行两张已裁定方案、攻 M6。
> 产出与上一趟的 `evidence_25.json` / `result_25.json` 并存，不覆盖。

## 一、DR25-01（R25-37，裁定 A_keep_R18-09）——✅ 已执行

**做了什么**：`R24-11` 作 `R18-09` 的别名登记，`R18-09` 保留为唯一主键。

**执行偏差（必须说清）**：裁定写的是"在 `backlog_frozen.json` 的 **R24-11 条目**加 `alias_of`"，但该文件 `items` 26 条的 id 全量核对后**没有 R24-11**（只有 R18-09）。该条目从来不存在，无法"在该条目上加字段"。我按同一语义登记在文件顶层：

```json
"aliases": {"R24-11": {"alias_of": "R18-09", "set_at": "2026-11-27T20:47:44+08:00",
                       "set_by": "round25 DR25-01(A_keep_R18-09)", "note": "..."}}
```

- `count` 仍 26，**未新增、未删除任何 backlog 条目**——不伪造第二条历史。
- `recheck_24` 正文未动，任何判定结果未动。
- 回滚：删掉顶层 `aliases` 键即可。

这也解释了为什么 `decision_request_25.json` 里那条 `how` 写错了：上一趟写方案时假定 R24-11 在 backlog 里，实际只在 `issues_24.json` / `execution_queue.json` / `loop_state.json` 里。

## 二、DR25-02（R25-35，裁定 A_calendar_end）——✅ 已执行

**改前**：`stale_days` = 行情前沿与 `calendar_end` 之间的交易日数。行情和日历同时停在 11-19 时它恒为 0，所以 11-25 那份报 0（"自证不老"）。

**改后**：`stale_days` = **目标日与 `calendar_end` 的交易日差**，`target == calendar_end` 才为 0。

| 文件 | 改前 | 改后 |
|---|---|---|
| `d/out/2026-11-19/manifest.json` | 0 | **0** |
| `d/out/2026-11-20/manifest.json` | 0 | **1** |
| `d/out/2026-11-23/manifest.json` | 0 | **2** |
| `d/out/2026-11-24/manifest.json` | 0 | **3** |
| `d/out/2026-11-25/manifest.json` | 0 | **4** |

**代码落点**：
- `d/frontier.py` 新增唯一实现 `trading_day_gap(target, calendar_end)`。`trade_cal` 末日就是 11-19、覆盖不到目标日，此时按**工作日（周一~周五）近似**兜底，不含法定节假日——11-25 落在周三，近似值 4 与真实交易日数一致。
- `e/ledger.py::write_slice` 改为调它；日历读不到才退回旧值，**不静默写 0**。
- 只改 `stale_days` 一个字段，`generated_at` / `status` / 其它字段原样保留（**没有伪造时间戳**）。
- `status` 判定未动（仍由 `run_status` 用 frontier 单独判）。

## 三、M6 · 验收报告可采信 —— ✅ 三条判据达成

### 根因（一句话）

报告读到了 `accept/_last_check_part_20261126-092058.json`——一份 `results=[]` 的局部运行产物，于是六组全 0。`lastcheck.py` 早已排除 `_part_` 文件，但**报告生成后没有重渲染**，所以一直挂着旧结论。

### 改前 → 改后

| 项 | 改前 | 改后 |
|---|---|---|
| A 账本 | `0/8` 🔴 | `11/11` 🟢（实跑 11 条） |
| B 闸门 | `0/8` 🔴 | `8/8` 🔴（5 PASS / 1 WARN / 2 FAIL） |
| C 测试集 | `0/5` 🔴 | `5/5` 🔴（3 PASS / 1 WARN / 1 FAIL） |
| D 数据 | `0/6` 🔴 | `6/6` 🟢 |
| E 流程 | `0/6` 🔴 | `6/6` 🟢 |
| F 金标准 | `0/5` 🔴 | `5/5` 🟢 |
| `grep -c "0/0"` | —（五组 0/8 之类） | **0** |
| 总判定 | 🔴 未执行 | 🔴 **不可信：B/C 组存在 FAIL**（真缺陷，未掩盖） |

数据是**真跑**的：`accept/check.py --all --modules` 全量 41 条、69.9s，结果写入 `accept/_last_check.json`，`generated_at=2026-11-27T20:49:05`。41 条用例 `evidence` 全部非空，没有一条是手写 pass。

### 改了 `accept/report.py` 三处

1. **A 组分母改为实跑数**：`11/11` 而不是 `11/8`；P-Z 表列数只作对照写在备注里（M6 第 3 条）。
2. **分母自洽断言**（M6 第 2 条）：
   - 每组 `PASS+WARN+FAIL+BLOCKED == 该组条数`；
   - 六组条数合计 `== len(results)`；
   - `state/loop/baseline.json` 的 `selftest.pass + len(failed) == total`；
   任一不成立 → 打印原因并 `return 4`，**不渲染报告**（不许把算不平的数写进报告）。
3. **0 条组只写 `0` 不写 `0/0`**，并判 🔴「0 条用例未执行（应 N 条）」。

### 负控演练（证明第 3 条不是纸面话）

用一份只含 A 组 2 条的构造结果跑 `report.py --in`：总判定 **🔴 未执行：B/C/D/E/F 组 0 条用例**，五行全部标「未执行」，没有一行判 🟢。

### 没做的两件事（已写进 `result_25b.json` 的 `partial`）

1. 清单的 M6 验收命令读 `quant/state/baseline.json`，**该文件不存在**（真值在 `state/loop/baseline.json`，386+1==387 已核对通过）。改清单文本属于改判据，需会签或主 Agent 定，我没动。
2. 41 条结果只有 `evidence`、没有逐条 `cmd` 字段。补 `cmd` 要改 `accept/check.py` → 会改基线 sha → 要走"显式更新基线并留痕"，时间不够。**刻意没改 `check.py`**：当前 check.py / 运行记录 / 人工基线三方同 sha `6e2e70cf…`，改它就会重新背上完整性告警。

## 四、改了哪些文件

| 文件 | 改什么 |
|---|---|
| `state/loop/backlog_frozen.json` | 顶层新增 `aliases`（R24-11 → R18-09） |
| `d/frontier.py` | 新增 `trading_day_gap()` |
| `e/ledger.py` | `write_slice` 的 `stale_days` 改走新口径 |
| `d/out/2026-11-19…11-25/manifest.json`（5 份） | `stale_days` 0→0/1/2/3/4 |
| `accept/report.py` | 分母同源、自洽断言、0 条不写 0/0 |
| `accept/last_report.md` | 重渲染（真跑数据） |
| `accept/_last_check.json` | 全量重跑结果（41 条） |
| `state/loop/ruling_25.json` | `executed=true` + 真实时刻 |

**没碰**：`accept/_loop_gate.py`、`b/_ledger/runs.csv`、`scripts/check_ledger_append_only.py`、`scripts/build_execution_queue.py --write`、automation 配置、`quant/data/_test/`、`accept/check.py`。

## 五、备份

`E:\_NAJIA_ARCHIVE\round25b\`：`last_report.md`（改前报告）、`report.py`（改前渲染脚本）、`lastcheck.py`、`manifest_2026-11-25.json`（改前 manifest）。
演练件与重写脚本在 `E:\_NAJIA_TMP\`（不进仓）。

## 六、C 盘

本轮未向 C 盘写任何临时文件；`TEMP/TMP/TMPDIR` 三变量全部指向 `E:\_NAJIA_TMP`。
