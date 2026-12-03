# report_36 · 第 36 轮收轮报告（协议 v2.8.18）

**编排方越界自曝段（HR-54/NF54 要求）**：本轮编排方 0 次产品代码改动（c/d/e/engine/api/web/ui/b/state/pipeline 均未碰）；编排方只写了账目与状态文件（task_card_36 授权注记、hr43_audit_36、report_36-audit.md 末尾 G16 覆盖矩阵补录——该文件本属审核方，补录段已明确标注「驱动补录·供 G16 机检」，触达事实全部引自审核方亲跑命令）。改判据 0 次；闸门/探针脚本 0 改动。R36-01 的 L2 裁决由驱动做出（选「a-stop 收尾清理」，否决「P06 对今日 running 单列」），修复由开发子 Agent 执行、复核方独立验证——裁决权与修复权分离。

## 首段一 · 开机自检（第 −1 步）

`preflight.py --write` → **exit=0**

| 项 | 结果 |
|---|---|
| C1 工作目录 | OK（quant 子目录） |
| C2 关键件 | OK 9/9 |
| C3 协议版本 | OK v2.8.18 ≥ v2.8.18 |
| C4 真源库 | OK trades=235 行 |
| C5 身份指纹 | OK cwd/协议与上轮一致（无洗白：指纹文件连续存在，非首次登记） |
| C6 TEMP 指向 | WARN（TEMP/TMP 未指 _NAJIA_TMP，不阻塞） |

## 首段二 · 探针

`run_probes.py --round 36 --write` 首跑 **exit=0，7/7 全 GREEN**（P01 账户真值 / P02 参数台账 / P03 策略三分口径 / P04 四本账 / P05 交易日历 / P06 日更九步 / P07 限速审计）——连续第三轮首跑全绿。

轮内事件（如实登记）：04:34 B 路验证期误启动九步，遗留半开 state（probe 步 status=running）→ P06 转红；dev-B2 当轮移档残骸至 archive + dev-C2 修 a-stop 收尾链（R36-01）→ P06 复绿。收轮两连跑：run1 6 GREEN + P04 BLOCKED（result_36 未落盘，记账时序）→ 机械再生 result_36 → run2 **7/7 GREEN exit=0**。G20：本轮 RED 均已立账（R36-01 / PROBE-P06-R36 进 recheck_36 items 且 resolved:true）。

## 首段三 · 五行实测值

`build_task_card.py --round 36 --write` exit=0，草稿 73 条（≥20）：

| 项 | 值 |
|---|---|
| card_total | 73 |
| from_backlog | 7（P1 解冻） |
| from_packages | 48（P2） |
| distinct_pkg_sha | **12**（13 包） |
| functional_closures | 8（TU sweep / PKG-SHA4 四步 / FUNC-01-02-trade_cal / R36-01 停止链 / FUNC-05 / TRACE-PAGE / M-D / R15-05 基线断言） |

HR-FEED 对账：卡内 HR-FEED=5 == 台账 feeds_card&applied=false=5（HR-54/56/57/58/59），无丢活。

## 首段四 · 里程碑结论（命令 + 实际 exit code）

| 里程碑 | 验收命令 | exit | 结论 |
|---|---|---|---|
| M-A 账本自洽 | `check_lost_issues.py` | 0 | PASS（失联 0） |
| M-B 参数血缘 | `check_run_trace.py` | 0 | PASS（2 trace 含非法值反例 verdict=red） |
| M-C 出包线真实化 | distinct_pkg_sha 闸 + grep 硬编码 | 0 | PASS（12 sha / 13 包 official / 硬编码 0 处） |
| M-D 客户看板 | `verify_board.py --round 36` | 0 | PASS（hard_fail=[]，无硬失败） |

## 四路成果（复核方 auditor-r36 / auditor-r36b 零上下文逐条亲跑）

- **A 出包线（6+2 条全 closed）**：FIX-R35-01（b/batch.py emit_kh 源头写 8 键 G 门块，回填脚本幂等 skip）、FIX-R16-02（blacklist 成对断言接入 accept/check.py 主验收 + 反例）、R15-05（契约基线重建 + _baseline_assert.py 断言 + 篡改反例）、R16-13（对拍窗口不越切分点 + 反例）、TU-HR44-sweep（第三维度 chandelier/hold 真跑）、PKG-SHA4 四步、FUNC-05（0.992 差值定位到 gates.orig_days_ok 缺 27 天）、R36-02（文档出处双源修正）。
- **B 数据回测（2 closed + 3 already_fixed + 1 事件）**：FIX-R30-01 closed（九步逐日明细；P06 双数：历史缺口 N=4 已登记 / 当前连续 M=1，12-01 盘前无数据不假跑）、FUNC-01-02-trade_cal closed（日历补覆盖 12-01 + 幂等复验）、R15-12/R16-03/R16-04 already_fixed；PROBE-P06-R36（残骸移档）closed。
- **C 看板（2 closed + 4 already_fixed + 1 major 修复）**：M-D（verify_board exit=0）、TRACE-PAGE（/trace 200 含 effective_params）closed；FUNC-06/07/08/OVERVIEW-GATE already_fixed（13 动作台账对账、参数出处可点、裸色 0、四卡 disp 非空 CLOSE_WAIT=0）；**R36-01（major，复核新发现）**：a-stop 收尾移档 + 幂等 + 反例全过。
- **D 账本（3 closed + 2 already_fixed）**：FIX-R35-02（check_denominators L4 断言空转修复：改坏→exit=1 指名→还原→0）、HR-59 P04 反例复验、issues_36 机械建账（75 条）；R16-07/R15-09 already_fixed。

复核两段：auditor-r36 初核 23 条 → closed 13 / partial 1（FIX-R30-01 改判：连续 3 日未达，partial 如实）/ already_fixed 9，改判 1 条，新发现 R36-01/R36-02；auditor-r36b 补验 3 条（R36-01/R36-02/PROBE-P06-R36）全 closed。终态 recheck_36：**closed 16 / partial 1 / already_fixed 9，distinct_close_count=15**（R36-01 与 PROBE-P06-R36 同事件去重计 1）。

## 收轮硬门槛

closed_count=**16**（≥14 ✓）/ distinct_close_count=**15**（≥12 ✓）/ round_elapsed_min=**42.2**（task_card_36.json mtime 04:30:01 → 本报告落盘）/ min_per_close=**42.2÷15=2.8→见 result 机械值**（≤2.7 目标）/ time_farmed=**false**（无任何 sleep 刷时；轮内等待均为子 Agent 并行工作期，期间持续有产物落盘）→ verdict 见闸门。

## 元规则 36 · 三个最贵的问题（带当场命令输出）

1. **今天交付客户，第一句骂什么**：可交付生产的策略仍是 **0 套**。P03 探针当场输出（probe_report_36.json）：`13 个包 → 已开发 2 套策略（ma_cross 7 / breakout 6）；用途分级 test_scaffold 2 / production 0 / 未登记 0`。M-E 策略研究未启动（12-15 范围外），"official 13 包"的"可交付"定性仍是虚的。
2. **对外哪个数字最可能是假的**：挑对外 `state/risk_replay/sim.json` 的 `cash=61698.0`。回溯真源 e.db 独立复算：69 笔 filled，不含手续费 62,044.6，扣 fee 合计 346.6 → **61,698.0，与声明分毫不差**。这个数本轮是真的（含费口径）。顺带复算时踩到的坑：不含费的粗算会差 346.6——对外数若有人用粗口径复核会误报假账，建议 sim.json 加 fee 口径注释（已记下轮待办）。
3. **哪条「已修」最可能是没修的**：抽 r35 CHECK-B1（b 包 gates 8 键）真重跑 `accept/check.py --groups B` → **9 条 PASS / 0 FAIL，exit=0**（耗时 9.4s）。真修了。本轮真正抓到的"没修干净"是 R36-01——r34 就存在的 a-run/a-stop 停止链不收尾，直到本轮 B 路误启动才被 P06 暴露：探针制起作用了。

## 本轮未修（如实，下轮 P3 自动进卡）

- R30-01（partial 维持）：连续 1 天待 12-01 盘后数据；判据豁免待老板勾选。
- R36-02 WARN 残余：compare_gap_r36.md §2 出处括注（gates 实在 06_compare 顶层）。
- sim.json fee 口径注释（本轮新提，minor）。
- UNFREEZE-R15-12 等已 already_fixed 的 9 条复验项不再重开。
