# R25 开发日报（第 2 趟 · backbone M5 收口）

时间盒：20:41–21:05（硬截止）。本趟只做三件事：M5 两条硬伤 + 顺带 3 条（R25-32/33/34）+ 复跑整改单 6 条。

## 一、M5 三条硬伤：改动前后对比

### M5-1 断言反例不红（R25-38）
- **改前**：`scripts/check_ledger_append_only.py` 第 [3] 条只筛 `status == "ok"`。2026-11-25 全是 partial 行 → 移走 `d/out/2026-11-25` 仍 `LEDGER_CHECK=OK`、`rc=0`。
- **改后**：筛 `status in {"ok","partial"}`。同一命令变红。
- **三段控制组（实测）**：

| 组 | 动作 | 期望 | 实得 |
|---|---|---|---|
| a | 移走 `d/out/2026-11-25` | rc=1 | **rc=1**，FAIL 列出 4 条 daily-2026-11-25 行 |
| b | 还原 | rc=0 | **rc=0** |
| c | 移走 `d/out/2026-11-19`（唯一 ok 行） | rc=1 | **rc=1**，FAIL 列出 DJ-20261125-212815-sim |
| d | 还原 | rc=0 | **rc=0** |

日志：`E:\_NAJIA_TMP\m5_ctrl_25.log`；证据 `evidence_25.json` #14–#17。

### M5-2 账本与产物同源
- 备份：`E:\_NAJIA_ARCHIVE\runs_before_M5_20261127-204021.csv`（不在仓库内留 .bak）。
- 改动：5 行 `result_dir` 由 `e/out/<date>` 改为 `d/out/<date>`（11-19/20/23/24/25），**只改这一列**；行数 20 → 20。
- 同源证明：逐行取 `item_id=daily-*` 的 `result_dir` 做 `os.path.isdir`，10 行（含 2 行 voided 的 `e/out` 顶层镜像）**全部 True**，`ALL_ISDIR_OK = True`。
- 改后 `check_ledger_append_only.py` rc=0。

### M5-3 四条验收（原样跑）
| 命令 | 期望 | 实得 |
|---|---|---|
| `-m e.run_daily --date 2026-11-25 --account sim` | rc=0 | **rc=0** |
| `tail -2 runs.csv` | 见 daily-2026-11-25 | 见到 2 行 daily-2026-11-25 |
| `ls -d d/out/*/ \| wc -l` | ≥1 | **5** |
| `check_ledger_append_only.py` | rc=0 | **rc=0** |

跑前再备份：`E:\_NAJIA_ARCHIVE\runs_before_M5run_20261127-204101.csv`。跑两次行数均为 20（幂等生效，未新增行，无需作废）。

## 二、顺带 3 条
- **R25-32 BOM**：文件头 BOM 已去掉（`BOM_COUNT=0`）；`open(..., encoding='utf-8')` 读表头得到 `['run_id', ...]`，**无 `\ufeff`**。写侧统一 `utf-8`（append 用 `utf-8-sig` 会在追加处再插 BOM），读侧统一 `utf-8-sig`。探针：复制账本到临时目录追加一行，`probe_rows=22`、`BOM_COUNT=0`、`header_no_bom=True`。
- **R25-33 重号**：生成侧新增 `ledger.new_run_id()`，同秒冲突追加 `-2/-3`；`e/run_daily.py`、`b/daily.py` 均改用它。历史重号行（daily-2026-11-24）改为 `DJ-20261125-225137-simb`，note 末尾加 `[重号修正]`。20 行 run_id 全唯一，dups 为空。
- **R25-34 幂等**：新增 `ledger.has_active_daily(date, account)`；`e.run_daily` 发现同 date+account 已有 ok/partial 行时打印 `LEDGER_SKIP=duplicate`，不再追加。`b/daily.py` 只在 rc≠0 时补失败行，消除双写。控制组：连跑两次，`rows_after_run1=20`、`rows_after_run2=20`。

## 三、整改单 6 条（逐条 cmd + out）
1. `max_industry_pos` 真值：`grep -n "max_industry_pos\|industry_used" d/gate/limits.py d/gate/__init__.py` → 17 处命中（limits.py 13 处、`__init__.py:836/840/917`，DR23-01=B 全局累计口径）；`-m d.gate.selftest` → **共 43 项 PASS 43 FAIL 0，rc=0**。
2. `trades.order_id_source`：`pragma table_info(trades)` → **21 列，含该列 True**；`select order_id_source,count(*) group by 1` → `[('backfill_unavailable', 235)]`。
3. `HR-40.boss_words`：`'先暂停清扫，完成主干内容，主干完成后继续清扫'`，**len=22**（非空）。
4. `human_rulings.json.updated_at`：改前 `2026-11-27T09:15:43+08:00` → 回写为 `2026-11-27T20:41:50+08:00`，写后读回一致。
5. `skip_log.csv`：末行 `2026-11-27T20:35:43+08:00,reason=started,round=25,...` 存在。
6. `R21-01` 同决策点跨轮重提：5 组重复 issue_id 全部**跨轮**（11/13、15/16、16/18、21/22、6/8），**同一轮内无重复**；结论记 partial（是否判定违规需裁）。

## 四、改了哪些文件
- `scripts/check_ledger_append_only.py`：第 [3] 条扩到 `{ok,partial}`，失败文案改「账本说 ok/partial 但 d/out 无目录」。
- `e/ledger.py`：新增 `_rows()` / `new_run_id()` / `has_active_daily()`；写侧 encoding 改 `utf-8`。
- `e/run_daily.py`：run_id 走 `new_run_id`，追加前查幂等。
- `b/daily.py`：run_id 走 `new_run_id`；rc=0 不再重复记账，result_dir 改 `d/out/<date>`。
- `b/verify/run_kh.py`：写侧 encoding 改 `utf-8`。
- `b/_ledger/runs.csv`：5 行 result_dir、1 行 run_id+note、去 BOM；行数仍 20。
- `state/loop/human_rulings.json`：updated_at 回写。
- `state/loop/{evidence_25.json,result_25.json,report_25-dev.md}`。

## 五、本轮未做（队列 18 → 17）
`R15-12` / `R1-07` / `R15-12@backlog` / `R16-03@backlog` / `R16-04@backlog` / `R25-35`(L2 已拆方案) / `R25-37`(L2 已拆方案) 记 partial。原因：本轮 24 分钟全部用于 M5 收口、整改复跑与 R16-10 根因修复；剩余条目要么需要重导数据（R1-07 越切分点 693 行）、要么需要改口径（R16-04 13,588 处）。按 03 §1.2 记 `underload`。

## 七、R16-10（blocker，队列头部）已闭环：386/387 → 387/387
- **先核真实分母**：跑 `_selftest_all.py` 实得 **386/387**（不是 issue 里写的 342/343，那是旧分母），唯一失败组 `UI 端点接线 7/8`，失败项 `/api/runs 给运行进度 + C 组逐条 + 访问日志`，报「C 组逐条不全或乱序：[]」。
- **根因**：`ui/api/adapt_runs.py` 走 `accept/lastcheck.py` 的 `resolve()` 按 mtime 取最新的 `_last_check*.json`；最新的是 `_last_check_part_20261126-092058.json`（`results=[]`）和只跑单组的 `_last_check_part_20261126-091953.json`（5 条），于是 C 组为空。而 `accept/check.py:1892` 起明确写着局部结果必须另存 `_last_check_part_*`、「局部结果覆盖完整验收会让下游误判成全量结论」——`resolve()` 选 part 文件本身就违反契约。
- **修法**（L1）：`candidates()` 排除文件名含 `_part_` 的中间产物与 `results` 为空的文件；解析失败不跳过（仍交给调用方报错，不吞异常）。
- **复验**：`resolve()` → `_last_check.json`（41 条）；`-m accept.endpoints_selftest` → **8/8 PASS**；`_selftest_all.py` → **387/387，rc=0**；`check_ledger_append_only.py` 仍 rc=0。
- **出队**：手工把 R16-10 移出 `execution_queue.json`（未跑 `build_execution_queue.py --write`），`total_after_merge` 18 → 17，`blocker_pending` 2 → 0，并在 `counts.round25b_note` 写明原因。

## 八、本轮新增 L2（只拆方案，未做）
`decision_request_25.json`：
- **DR25-01 / R25-37**：C1 保留 `R18-09`（先出现、被 19/20 轮引用）还是 `R24-11`。两方案都给了 cost/risk/rollback 与实测证据（by_class 合计 27 vs total_after_merge 18）。默认按 A。
- **DR25-02 / R25-35**：`manifest.stale_days` 的分母取 `calendar_end` 还是 `source_frontier`。实测 2026-11-25 的 manifest：`calendar_end=2026-11-19` 却写 `stale_days=0`，且 `source_dir` 一处绝对路径一处相对路径。默认按 A。

## 九、磁盘
C 盘可用 **45G / 299G（86% 已用）**；本轮所有临时文件落 `E:\_NAJIA_TMP`，备份落 `E:\_NAJIA_ARCHIVE`，仓库内无 `.bak`、未新增 C 盘文件。


## 十、闸门与纪律
- 临时文件全部落 `E:\_NAJIA_TMP`；备份落 `E:\_NAJIA_ARCHIVE`；仓库内无 `.bak`。
- `compileall e b/daily.py b/verify/run_kh.py scripts/check_ledger_append_only.py accept/lastcheck.py` → rc=0。
- 未跑 `build_execution_queue.py --write`（R16-10 为手工出队）；未改 `accept/_loop_gate.py`、`scripts/verify_board.py`；未碰 automation。
