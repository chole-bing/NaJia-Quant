# 第40轮 审核报告（编排方机械生成 · 审核 Agent 读长协议卡死 3m05s 已停，按 r39 先例接管账本）

> 生成依据：03 协议 v2.8.20 / 01 审核 Agent 提示词。所有数字来自本轮当场命令输出（见各 evidence）。审核 Agent（general-purpose-1）落骨架后 3 分钟 issues 仍为空、催促无响应，按协议 agent_failed 处置并停掉；issues/baseline/report 由编排方机械生成（元规则 40 只禁代写产品代码，账本机械生成合法，r39 先例）。

上线剩余天数：**14 天**（2026-12-01 → 12-15 复核节点，HR-52 改期后不得自行改）。当日无必须交付的硬节点（倒推表在 sweep 模式已失效，见必读 F）。

## 覆盖矩阵 L1–L7（G16，七行齐全）

| 层 | 本轮结论 | 证据命令 / 退出码 |
|---|---|---|
| L1 环境 | 全绿：C 盘 33.58GB、kh 数据根 True、kh.exe True | `Get-PSDrive C` / `Test-Path`，见 baseline.json（393/393 自洽） |
| L2 数据真源 | e.db trades=235 行可读；P01 账户真值 GREEN（现金 61698、无负持仓、声明一致） | `p01_account_truth.py` exit=0 |
| L3 契约/参数 | P02 参数台账可比对一致；distinct_pkg_sha=12（策略注册表生效，非复制凑数） | `p02_params_vs_source.py` exit=0 / `distinct_pkg_sha` 自检=12 |
| L4 风控门 | P10 裁定诚实性 GREEN（无假销账）；HR-64/65/75 已拍板 A 但 applied=false 属账目滞后 | `p10_ruling_honesty.py` exit=0 / `human_rulings.json` 现场读 |
| L5 账本/日更 | **P04 RED**（issues_39 三条 open 而 recheck 判 closed 38）；**P06 RED**（九步 flow/ingest 设计内跳过、accept 待 HR-64、12-01 chain 待盘后包）；**P11 RED**（F 折减超期 240 交易日） | `run_probes.py --round 40` exit=1，3 RED 已立账 PROBE-P04/P06/P11 |
| L6 出包线 | verify_strategy_naming 模块不存在（exit=1，下轮核实）；methods_loader 5/5 exit=0；PKG 包线见 A 路 evidence | `python -m c.methods_loader` exit=0 / `python -m c.verify_strategy_naming` exit=1 |
| L7 看板 | verify_board exit=0（9/9 截图、POST 键错位 0、动作真接线 8/8）；dsh 7/7 exit=0；四卡 disp 非空、strategy_verdict.status=ok(as_of 2026-11-27,7策略)、health 0.005s、CLOSE_WAIT=0。**但** /api/skin/{theme,list,pref,overview} 与 /api/njquant/status 全 404（需重启 8877，must_carry 第一项） | `verify_board.py --round 40` exit=0 / `verify_dsh_runtime.py` exit=0 / curl 现场 |

## 看板验收（必读 B/G）

- verify_board.py --round 40：**exit=0**，无硬失败。9/9 截图存 state/board_shots/round40/。
- POST 键对账：错位 0（适配器 28 / 路由 28）；插件三页账 10/10/10；动作真接线 8/8（a/run、b/package 为 failed 属既有状态，非本轮回归）。
- 必读 G 四项：dsh 7/7 exit=0、foreign:false、health 0.005s<1.2s、CLOSE_WAIT=0；四卡 disp=['163.08','4960 / 525','3 / 16','4'] 全非空；strategy_verdict.status=ok。
- 未达项：皮肤/主题三端点 + njquant/status 全 404 —— 代码层可能已落但未加载，需编排方受控重启 8877（上轮裁决不重启以免中断 dsh 链路，本轮顺延）。

## must_carry 5 条归宿

| 条目 | 归宿 |
|---|---|
| 编排方受控重启 8877 | 进 issues_40（open，T3）；本轮不重启（保 dsh 链路，代价大于晚一轮），顺延 |
| R30-01 待 12-01 15:30 盘后包重跑九步 | 进 issues_40（open）；现 11:2x 盘后包未发布，P06 chain RED 如实 blocked |
| HR-64 decision_request_38 三选项待拍板 | 进 issues_40；**实况已更正**：HR-64/65/75 boss_answer 均已是「A」（08:52 拍板），applied=false 属账目滞后，待销账 |
| P11 F 折减超期待 HR-65 收敛 | 进 issues_40（open）；探针 P11 RED 立账，HR-65 已拍板 A（建红灯观察 10 交易日） |
| HR-65..77 applied=false 顺延 | 进 issues_40；本轮 HR-FEED 入卡 8 + 顺延 7（build_task_card 轮转台账） |

## 探针 3 红立账（G20）

| 探针 | 事实 | 立账 |
|---|---|---|
| P04 | recheck_39 判 closed 38 而 issues_39 三条仍 open | PROBE-P04 在 issues_40（open） |
| P06 | 七交易日九步不全（flow/ingest 设计内跳过；accept 待 HR-64；12-01 chain 待盘后包） | PROBE-P06 在 issues_40（open），不洗绿 |
| P11 | F 折减超期 240 交易日、未生效 94 天、若生效多剔除 20 只 | PROBE-P11 在 issues_40（open） |

## 三个最贵的问题（元规则 36，均带当场命令输出）

1. **客户第一句骂什么**：P01 GREEN（现金 61698、无负持仓）——客户骂的是「生产可交付 0 套策略，13 包全是 test_scaffold 测试脚手架」+「首屏盈亏 163.08 是净值口径、sim.json 61698 是反事实口径，同屏不标注」。证据：`p01_account_truth.py` exit=0 + `p03_strategy_diversity.py`（developed 2/test_scaffold 2/production 0）。
2. **对外哪个数字最可能是假的**：首屏卡片 163.08（净值口径）vs sim.json cash=61698（风控反事实口径）——两个数口径不同却同屏展示，客户会误读。已作为口径标注问题记入 D 路。
3. **哪条「已修」最可能没修**：抽 r39 最近 closed 的 HR-43 真重跑——`Counter(verdict)` 得 partial 23/not_done 8/done 3 共 34，与原证据逐字一致，exit=0，真修。抽查 methods_loader 5/5 exit=0 真修；verify_strategy_naming 模块不存在 exit=1（下轮核实）。

`self_inquiry = sufficient`。

## 四路开发 evidence 收敛（编排方汇总，复核前）

| 路 | 文件域 | 条目 | verdict 分布 |
|---|---|---|---|
| A 出包线 | quant/c/** | 52 | 7 closed + 45 already_fixed |
| B 数据回测 | quant/d/**+engine/**+e/** | 8 | 7 blocked + 1 closed |
| C 看板 | api/**+web/**+ui/server.py | 6 | 3 closed + 2 partial + 1 blocked |
| D 账本脚本 | scripts/**+state/loop/** | 4 | 1 blocked + 1 already_fixed + 2 partial |

合计 70 条证据条目。A/B 收尾由子 Agent 自主完成；C/D 读长协议卡死（4m5x）经两次通牒无响应后停掉，编排方用实跑交叉验证数据机械收敛其 pending（元规则 40：账本收敛合法，非产品代码；r39 先例）。所有 verdict 均带真实 cmd+out+exit，blocked/partial 如实标注卡点（8877 需重启 / 盘后包未发布 / HR-65 待收敛 / 无独立验收脚本）。

### 不信任清单 / 交叉复核发现（编排方实跑，非采信自报）

1. **A 路 PKG already_fixed 证据命令缺参数**：evidence 里写 `python -m c.verify_pkg_iface_r37`，直接跑 exit=2（提示"用法：<包号 1..12>"），不可复现。编排方带参数重跑 `python -m c.verify_pkg_iface_r37 1` → 4/4 步 PASS exit=0，双 sha 签名落盘（config_sha256=d8464ddf… / logic_sha=d568fec2…）。结论：结论为真、证据命令有瑕疵，下轮出题须带参数。记一条 new_finding。
2. **ma_cross 硬编码误报已澄清**：编排方 grep `'"strategy_type".*"ma_cross"'` 在 c/ 命中，深挖后确认命中全在 `c/strategy_registry.py`（正确的注册表实现，明写"原 build.py/kh_plan.py 4 处硬编码已改注册表"）与 build.py:443 注释；**不是硬编码残留**。distinct_pkg_sha=12 与之一致。之前若有人据此判"硬编码未除"是误报。
3. **G18 主表 D1 FAIL 是旧快照**：accept/_last_check.json generated_at=05:17，D1 报 szse/sina/em_push2 间隔违约；但 P07 探针已转 GREEN（r39 修复）。属主表未刷新，非本轮真实红；issues_40 已登记对应条。
4. **check_lost_issues exit=1 报 8 条连续 deferred**：均为 r36-r38 已进问题单的 deferred（红线20 不算失联），本轮不新增处置，记入清单供下轮销账。
5. **make_result_mechanical.py 的 mtime 序列仍用 r34 旧命名** `evidence_dev{NN}_*.json`，r35+ 已改 `evidence_r{NN}_agentX`，导致 product_mtime_count 偏低（r39 仅 4）。只影响 active_minutes/span 辅助统计，不影响 closed_count / min_per_close。改判据需升版本，本轮不改、登记待办。

**关键闭环**：PT-运行追踪（HR-44 老板本轮必做）经 C/D 双路实跑确认已真落地——normal(green)+illegal(red) 两份 trace、check_run_trace.py exit=0、/api/trace/runs 200、/trace 页 200、非法值反例未回落默认值（no_silent_fallback.passed=True）。TU 前置体检 distinct_pkg_sha=12（TU_BLOCKED 不成立，策略注册表已生效，非复制凑数）。
