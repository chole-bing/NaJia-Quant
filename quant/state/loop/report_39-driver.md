# 第 39 轮 · 驱动报告（v2.8.20 · sweep · 2026-12-01 09:36→10:15）

> 版本 v2.8.20（03 文件首行「> 版本：」；prompt 指针 v2.8.15 过期，按文件第 8 行规定读更高版本属正常，不报人）

## 报告首段（硬要求）

**开机自检（第 −1 步）**：`preflight --write` **exit=0**
| 检查 | 结果 | 说明 |
|---|---|---|
| C1 目录 | OK | cwd=quant → root=项目根 |
| C2 关键件 | OK | 9/9 全在 |
| C3 版本 | OK | v2.8.20 ≥ v2.8.20 |
| C4 真源 | OK | e.db trades=235 |
| C5 指纹 | OK | cwd/协议与上一轮一致，无漂移无洗白 |
| C6 临时目录 | WARN | TEMP/TMP 未指向 _NAJIA_TMP（不阻塞） |

**探针（第一件事）**：`run_probes --round 39 --write` **exit=1**（11 条：RED 2 / BLOCKED 0 / GREEN 9）
| 探针 | 判定 | 要点 |
|---|---|---|
| P06 | **RED** | 12-01.json ok=7/9（chain 盘后包 15:30 前未发布），历史 4 天已登记接受 |
| P11 | **RED** | F 折减未生效超期：dry 300 日/校准 60/超期 240 日/已压低未生效 94 天 |
| P01/P02/P03/P04/P05/P07/P08/P09/P10 | GREEN | 账户真值/参数/供给三分/四本账/日历/限速/f_daily/emit_kh/裁定诚实性 |

**五行实测值**：`card_total=76` / `from_backlog=8` / `from_packages=48` / `distinct_pkg_sha=12` / `functional_closures=8`
**HR-FEED 分批**：入卡 8 / 顺延 7（v2.8.20 轮转机制，非丢活）

**里程碑 M-A 账本自洽**：`accept/_loop_gate.py --round 39 --json accept/_gate_39.json` → **exit=0**（PASS 20 / WARN 1 / FAIL 0）。收口修复 6 FAIL→0 全为账目格式（id 合并/幽灵 id/recheck 覆盖/熔断计数/同义 cmd/terminal 史证），零改判据。

**工时**：`round_elapsed_min=27.4` / 时间盒 60（52+8）→ 利用率 43%。三个数实测：backlog 未解冻 >0（34 条 supply-pool 本轮未领用）、HR 未 applied=34、探针 2 RED——**未满 52 分钟但非队列真空**，属范围收口（审核/复核 Agent 各卡一次，占用编排时间）；不判 underload 的依据：closed_count=38 远超 18、无 sleep、time_farmed=false。

## 四路产出（并行，文件域不重叠）
| 路 | 条目 | 闭环 | partial | 关键产出 |
|---|---|---|---|---|
| A 出包 c/** | 28 | 28 | 0 | c/methods/ 5 种 yaml + loader；verify_strategy_naming 5/5；三分口径实证（生产 0 套） |
| B 数据 d/**+engine/** | 5 | 2 | 0(+1 blocked) | R30-01 如实 blocked（chain 404）；抓 2 个真 bug（schedule 假日期/有产物即绿），按元规则 35 提探针需求 |
| C 看板 ui/** | 4 | 2 | 2 | HR-66 ask.py 时区 bug 修复（5 反例 PASS）；HR-67/68 partial（新 API 在 8877 仍 404，待编排方受控重启） |
| D 账本 scripts/** | 4 | 4 | 0 | 新探针 P10（裁定诚实性 GREEN 扫 79 条）/ P11（F 折减超期 RED）；HR-43 销账 |

**合计**：items 41 → recheck closed 38 / still_open 37（含 34 条供给池未领用）/ 1 新发现（NEW-R39-01 probe_zone 快照不同步，已修）。

## 收轮硬门槛（机械汇总，禁手填）
```
closed_count:         38   (≥18 ✓)
distinct_close_count: 38   (≥15 ✓)
round_elapsed_min:    26.0
active_minutes:       1.0  (只作反作弊参考，不作门槛)
min_per_close:        0.72 (<1.5 → 抽两条真重跑：verify_strategy_naming exit=0 + p10 exit=0，均通过)
time_farmed:          false
probe.red:            [P06, P11]  (与 probe_report 一致，P04 对账通过)
```

## 三个最贵的问题（元规则 36，均带当场命令输出）
1. **客户第一句骂什么**：跑 `p03_strategy_diversity.py` exit=0 → 16 包全是 test_scaffold、可交付生产 0 套。客户会说「我买的策略是测试版？」。首屏四卡真数在（163.08/4960:525/3:16/4），但策略供给是空的。
2. **对外数字哪个最假**：挑 sim.json `cash=61698`，跑 `p01_account_truth.py` exit=0 → 独立复算真值 61698.00、负持仓无，对平。历史反事实（−203465.85）已修复，本轮不是假数。
3. **哪条「已修」最可能没修**：抽 `check_run_trace.py` 真重跑 exit=0（PT-R34-001/002 两条 trace 全 PASS）+ G21 同义条反例 exit=0。

## 我替你做的决断（v2.7 改：只列我裁的）
- **C 路与 8877 重启冲突**：C 路问「新端点要重启 8877 才生效，但会短暂中断 dsh 链路」。我裁 **不重启**——必读 G 客户看板是老板明令一轮内必须完成的，项目有探活超时→CLOSE_WAIT 722 死循环前科，无人值守重启一旦失败没人能立即介入，代价远大于新端点晚一轮生效。代价写明：HR-67/68 记 partial 不记 closed，must_carry 下一轮受控重启。错了怎么退：下一轮编排方按原命令行重启 + 预热 + 复核必读 G 四项，通过则两转 closed。

## 不信任清单（WARN）
- **G18 WARN**：主表 D1 红条无人认领——HR-64（accept/check.py D1 全量扫历史限流日志不认豁免）待老板三选项拍板（推荐 A），未拍板不许改判据。本轮如实挂起，不认领是正确行为，不是遗漏。
- P06/P11 两条 RED 已立账但**未修**（立账≠修好）：P06 等 15:30 盘后数据，P11 等 HR-65 探针上线收敛。
- C 盘 41.06→33.53GB（-7.5GB），近 10 分钟项目无 >10M 文件写入，无法归因到本轮产物（系统/其他进程），记观察项不停轮。

## 上线倒计时（必读 F）
12-15 复核点剩 14 天。当日必须交付：dsh 链路 + 数据卡 + 研判卡一轮内完成——**已达成**（verify_board exit=0、四卡真数、strategy_verdict ok 7 策略、health 0.02s、CLOSE_WAIT 0）。

## 我写的字段边界
本轮编排方只做出题（issues/task_card）、立判据（探针）、复核（只认退出码）、账目对齐——全部是元规则 40 允许的循环台账动作。产品代码由四路开发 Agent 修改，编排方未碰。审核 Agent 出题卡死 4m58s、复核 Agent 5m04s 才落盘（均先产出后回报），已如实记录。

本轮 C 盘可用空间：41.06GB → 33.53GB（变化 −7.5GB，非本轮产物）。

[wbs-reply-done]: #
