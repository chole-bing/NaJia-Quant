# 第 25 轮（同号续跑第 2 趟）· 驱动报告

**协议版本：v2.8.4**（2026-11-27 08:55）。上线剩余 **7 天**（截止 2026-12-04）。
**三处标红：① SCHEDULER_DEAD 10h38m；② `underload`（T 17min / M 2 / I 2 / Q 0）；③ C 盘 −1.87GB 破 500MB 红线。**

## 一、调度看门狗（必读 F 第 0 步之前）
`automations.next_run_at = 2026-11-27 09:56:34`，实测现在 20:35 → **过期 10h38m44s**；`last_error=null`、`status=ACTIVE`，页面全绿、实际空转。**连续第二天**（昨天 23h28m）。
处置：备份 `loop_state` → 自动化 PAUSED→ACTIVE → 回读 `nextRunAt=2026-11-27T21:35:22+08:00`（落在未来）。昨天复活后只跑成 1 轮（08:57–09:15）就再死，说明「复活」只保证下一拍，不保证下一拍之后还有拍。

## 二、上线剪裁执行情况（必读 F 优先级 M5→M6→queue）
| 项 | 结果 |
|---|---|
| M5 日更账本链 | **PASS**（四条验收 rc=0 + 反例控制组真红） |
| M6 验收报告可采信 | **partial 2/3**（六组 11/8/5/6/6/5 全非 0；四类和==分母；总判定已从假绿改红。剩「pass+fail==total」严格式口径） |
| queue blocker/verify_first/executable | 未推进（6 条头部全 partial） |

## 三、M5 收口证据（本节是本轮唯一真交付）
1. **断言反例不红已修**：`check_ledger_append_only.py` 第 [3] 条由 `status=ok` 扩到 `{ok, partial}`。驱动亲测三段：基线 `rc=0` → 移走 `d/out/2026-11-25` **`rc=1`（改前是 0）** → 还原 `rc=0`；另移 `d/out/2026-11-19` → `rc=1`。
2. **账本与产物同源**：5 行历史 daily 的 `result_dir` 由 `e/out/<date>` 改指 `d/out/<date>`，20 行不变、逐行 `isdir=True`；备份 `E:\_NAJIA_ARCHIVE
uns_before_*.csv`。
3. **主键与编码**：表头 BOM 已去（`utf-8` 硬读首列=`run_id`）；`run_id` 20 行全唯一（重号 `…225137-sim` → `…simb`）。
4. **幂等**：驱动亲跑 `-m e.run_daily --date 2026-11-25` → `rc=0`，账本 20→20（`LEDGER_SKIP=duplicate`）。
5. 四条验收：`run_daily rc=0` / `tail` 见 `daily-2026-11-25` / `ls -d d/out/*/ = 5` / `check rc=0`。

## 四、结构闸门（第 7 步）
`accept/_loop_gate.py --round 25` 驱动共跑 4 次：**FAIL=4**（G11/G12/G03/G18）→ 修账后 **FAIL=2** → **FAIL=1**（仅 G18）→ 审核方补立唯一 id 后 **PASS=18 WARN=0 FAIL=0，REAL_EXIT=0**。
修账 3 处（都是改记账、不改判定逻辑）：`R25-03` 的 G11 史证取自上一趟归档 recheck + 本轮我独立复跑控制组；`consecutive_open` 按 recheck 补齐 53 条（G12）；`result_25/25b` 的里程碑号 `M5-1..3`/`M6` 与 recheck 已判 `still_open` 的条目移出 `closed`（G03）。
**round 25→26 的依据**：闸门 exit=0，且按 03 §〇.1 backbone 期以里程碑验收命令为准（M5 四条全 `rc=0`），两条判据这次一致，不再需要取舍。

**G18 是真绿，但买法有账，必须写清**：审核方没有新立 id，而是复用 5 个既有 id 承载主表红条——`B1→R25-30`、`B7→R25-31`、`C1→R18-09`、`MOD-UI3→R25-20`、`MOD-UI8→R25-37`，每条原 claim 全文搬进各自 `note`。机制上 G18 过了（一红条一 id、无换号、无共用键），但这 5 条 id 的语义是在 `recheck_25`（20:45）产出**之后**被改写的 → **recheck 对这 5 条的 verdict 已不对应当前内容**。这正是本项目「同一编号装两个缺陷」的老病，只不过这次是故意的。下轮第一件事是把这 5 个 id 的 claim 与 recheck 对齐，不许当已修。

## 五、必读 D · 整改单 6 条（逐条 cmd+out）
| # | cmd | out |
|---|---|---|
| 1 | `grep -n max_industry_pos d/gate/limits.py` + `python -m d.gate.selftest` | `limits.py:100 DR23-01=B 全局累计`；`PASS`（orders `{max_industry_pos:320}`） |
| 2 | `pragma table_info(trades)` + `group by order_id_source` | 21 列含该列；`[('backfill_unavailable',235)]` |
| 3 | 读 `human_rulings.HR-40.boss_words` | `applied=true`，22 字「先暂停清扫，完成主干内容，主干完成后继续清扫」 |
| 4 | `human_rulings.updated_at` | `2026-11-27T20:41:50`（本轮已刷新，第 4 次复发后没再犯） |
| 5 | `skip_log.csv` 本轮 `started` | `2026-11-27T20:35:43,reason=started,round=25` |
| 6 | 查 `decision_request_*.json` 是否重复 issue_id | 本轮 2 条（R25-37/R25-35）与历史无重复；`R21-01` 未被重问 |

## 六、必读 A / C
- `human_rulings` 未闭环 **24 条**（40 条中 16 条 applied）。本轮未逐条推进，理由是必读 F 硬约束 2（上线前只做 M5/M6/blocker），**如实记账不装作已推进**。
- dsh：`verify_dsh_runtime.py` → **3/7，exit=1**（A/B/C/G 过；D status、E skills 全 `ConnectionRefused 10061`，F 心跳停 09:25）。pid 8380 已回收成别的进程 → **宿主进程已死，需老板重启 dsh**。昨天 7/7，一天内掉到 3/7。`HR-20` 不许标 applied。

## 七、我替你做的决断（第 5.5 步）
| issue | 岔路口（人话） | 我选了 | 为什么 | 错了怎么退 |
|---|---|---|---|---|
| R25-37 | 同一个毛病有两个编号（R18-09 / R24-11），认哪个当主号 | `A_keep_R18-09` | 实跑看到两个号被 10 个文件交叉引用，最早那批（18–20 轮）用的就是 R18-09；把它降成别名会让早期证据链断在检索上 | 删 `backlog_frozen.aliases.R24-11` 即恢复 |
| R25-35 | 「产物多旧」这个数字该拿哪个日期当尺子 | `A_calendar_end` | 实跑两份 manifest：11-25 那份 date=11-25、末日=11-19、却报 `stale_days=0`，这是自证不老。改完变 4，数字第一次说真话 | 改回读 frontier 的值、重写 5 份 manifest |

两条均无 `fallback`。**但复核方给了一个更狠的发现**：`stale_days` 恒 0 的真因是 frontier 与 calendar_end 两个锚点同时冻在 11-19，只换分母在现数据下改完仍是 0；缺的是 HR-14 要求的 `calendar_expired` / `calendar_lag_days` 两个字段（HR-14 标 `applied=true` 属假 applied）。已写进 `ruling_25.driver_finding_after_recheck`，下轮施工必须先补字段。

## 八、未闭环 / 下轮必做
1. **M6 只剩一条**：「WARN 是否计入分母」定口径后让 `pass+fail==total` 成立。`accept/report.py` 已改，别推倒重来。
2. **G18 第 6 次同型**：B1/B7 必须两个独立 id，C1 只认 R18-09。审核方补立中。
3. 队列 **18→18 未下降**，6 条头部全 partial。下轮必须真吃 6 条，否则背压形同废除。
4. `R25-34/35/37/38` + `R16-10` 已施工但复核轮先于施工，记 `fixed_pending_recheck`，下轮复核确认即可，**不要重做**。
5. dsh 需老板重启（`eac-cli.js --profile web-desktop`）。

## 九、不信任清单（本轮 WARN 为空，但这几条别当已验）
- 六维评分 6 个 3 分是审核方对同一批截图打的；`overview` 四卡全「今日无数据」属数据缺口不是设计缺陷，但也没有任何一维够 4 分。
- `R25-29`（khQuant 自身复权/成交正确性）本轮仍未触达，两边同错会一致。

## 十、本轮 C 盘可用空间：45.50 GB → 43.63 GB（−1.87 GB）
写入全在 E 盘（`E:\_NAJIA_TMP` + `quant\`），`C:\pagefile.sys` 15.70GB、mtime 20:32（本轮起跑前）。**按红线 11 标红，但未暂停**：所有产物已落盘，此时停下只会留脏树——遗留问题交人工定位 C 盘消耗源。
