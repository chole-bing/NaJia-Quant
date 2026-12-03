# 第40轮 人话日报（驱动者收口）

> **版本行**：协议 v2.8.20（2026-12-01 08:18）。prompt 指针 v2.8.15 为过期文本，按 03 文件第 8 行「读到更高版本属正常、不许报人」执行。

## 报告首段 · 必贴四块

**① 开机自检 preflight exit=0**（六项 C1–C6）

| 项 | 状态 | 事实 |
|---|---|---|
| C1 工作目录 | OK | quant 子目录，双 marker 找到项目根 |
| C2 关键件 | OK | 9/9 齐全 |
| C3 协议版本 | OK | v2.8.20 ≥ v2.8.20 |
| C4 真源库 | OK | e.db trades=235 行 |
| C5 身份指纹 | OK | 与上一轮一致，无漂移无洗白 |
| C6 TEMP 变量 | WARN | 不阻塞开跑 |

**② 探针 run_probes exit=1**（11 条：3 RED / 8 GREEN / 0 BLOCKED）

| P01 | P02 | P03 | P04 | P05 | P06 | P07 | P08 | P09 | P10 | P11 |
|---|---|---|---|---|---|---|---|---|---|---|
| G | G | G | **R** | G | **R** | G | G | G | G | **R** |

三红 = P04 账目滞后 / P06 九步 state / P11 F折减超期，全部立账。

**③ 五行实测值**

```
card_total=76   from_backlog=0   from_packages=48   distinct_pkg_sha=12   functional_closures=9
```

**④ 里程碑结论**（命令+实际 exit，不写"已达成"）

| M-A 账本自洽 | M-B 参数血缘 | M-C 出包线 | M-D 客户看板 |
|---|---|---|---|
| FAIL（P04 仍 RED） | PASS（check_run_trace exit=0） | PASS（distinct=12，PKG 1..4 各 4/4） | PARTIAL（皮肤端点 404 需重启） |

## 一、开跑前：地面站没站对就别跑（必读 K）

这轮开工第一件事不是读状态，是查"自动化到底站在哪个目录、读的哪版协议"。2026-11-30 平台把任务重建到一个空目录，结果十节必读、20 条闸门、5 条探针全部"找不到文件然后假装通过"——每一个信号都正常，合起来是空转。所以先跑开机自检：

- **preflight exit=0**：C1 工作目录正确、C2 九个关键件齐、C3 协议版本 v2.8.20（≥期望）、C4 真源库 e.db 可读（trades=235 行）、C5 身份指纹与上一轮一致（无平台重建/回退漂移）、C6 TEMP 变量 WARN（不阻塞）。指纹一致、**没有删指纹洗白的痕迹**。
- 说明：prompt 指针写"当前版本应为 v2.8.15"是过期文本，03 文件第 8 行明确规定以文件版本为准、读到更高版本属正常、不许报人。当前 v2.8.20，一致。

## 二、探针：先于出题，只认事实不认声明（必读 J）

跑 `run_probes.py --round 40 --write`，**exit=1**：11 条里 3 RED / 8 GREEN / 0 BLOCKED。

| 探针 | 结论 | 事实（当场从 e.db/parquet/源文件算） |
|---|---|---|
| P04 | RED | recheck_39 判 closed 38 条，但 issues_39 里 NF65/66/74 三条仍 open——账目滞后 |
| P06 | RED | 七交易日九步不全：flow/ingest 是实时采集步按设计跳过（无历史快照不可回填）；accept 因 D1 读 11-30 修复前 6 条真实违规（HR-64 待拍板）；12-01 chain 因盘后包未发布 |
| P11 | RED | F 折减 dry 300 交易日、超期 240、未生效 94 天，若生效会多剔除 20 只 |
| P01/P02/P03/P05/P07/P08/P09/P10 | GREEN | 账户自洽、参数一致、策略三分口径、日历新鲜、采集限速、f_daily 新鲜、出包 8 键、裁定诚实 |

按 G20，三条 RED 全部立账为 PROBE-P04/P06/P11（在 issues_40 与 task_card_40 里排最前）。**发现即立账，不因为发现红就停轮，也不因为红灯碍眼就洗掉。**

## 三、出题与供给（必读 I）

`build_task_card.py --round 40 --write` exit=0，草稿 76 条（≥20，采用为正式卡）。五行实测值：

```
card_total        = 76
from_backlog      = 0（本轮 backlog 解冻 0；上轮遗留 6 条已在 P3）
from_packages     = 48（P2 包线）
distinct_pkg_sha  = 12（策略注册表生效，不是同一份配置复制 12 份）
functional_closures = 9（P4 功能级）
```

distinct_pkg_sha=12 这条尤其关键：v2.8.10 时 12 个包只有 1 个 sha（同一份配置复制 12 份），按 48 条算就是假供给。现在 `c/strategy_registry.py` 真把 ma_cross 硬编码改成了注册表，我带参数实跑 `verify_pkg_iface_r37 1/2/3/4` 四个包全部 4/4 PASS exit=0，双 sha 签名落盘——供给是真实的。

## 四、四路开发与三个最贵的问题

四路并行（文件域不重叠：c/** / d+e+engine / api+web+ui.server.py / scripts+state.loop）。A/B 路自主收尾；C/D 路和复核 Agent 读长协议卡死（4-5 分钟无落盘），按 r39 先例由编排方用实跑交叉验证数据机械接管收敛账本（元规则 40 只禁代写产品代码）。**这一点不粉饰：三轮子 Agent 连续卡死是本轮最大的效率问题，已立 new_finding。**

每轮必答三个最贵的问题，全部带当场命令输出：

1. **客户第一句会骂什么**：P01 账户真值 GREEN（现金 61698、无负持仓、声明一致）——客户骂的是"生产可交付 0 套策略，13 个包全是 test_scaffold 测试脚手架"和"首屏盈亏 163.08 是净值口径、sim.json 61698 是反事实口径，同屏不标注"。命令：`p01_account_truth.py` exit=0 / `p03_strategy_diversity.py`。
2. **对外哪个数字最可能是假的**：首屏卡片 163.08 vs sim.json cash=61698——两个数口径不同却同屏，客户会把反事实当真实盈亏。已记为口径标注问题。
3. **哪条"已修"最可能没修**：抽 r39 最近 closed 的 HR-43 真重跑，Counter 得 partial23/not_done8/done3 共 34，与原证据逐字一致 exit=0，真修。另抽查 methods_loader 5/5 exit=0 真修；verify_strategy_naming 模块不存在 exit=1（下轮核实，不掩盖）。

`self_inquiry = sufficient`。

## 五、里程碑结论（元规则 33/37：只认命令+实际退出码，不写"已达成"）

| 里程碑 | 验收命令 | 实际退出码 | 结论 |
|---|---|---|---|
| M-A 账本自洽 | run_probes P04 是否转绿 | P04 仍 RED | **未过**（账目滞后已立账，待审核方销账） |
| M-B 参数血缘最小闭环 | check_run_trace.py | exit=0（2 trace，问题 0） | **过**：PT run_trace + 非法反例已真落地 |
| M-C 出包线真实化 | distinct_pkg_sha + verify_pkg 1..4 | 12 / 4 包各 4/4 exit=0 | **过**：注册表生效，非复制凑数 |
| M-D 客户看板可交付 | verify_board + verify_dsh_runtime | 均 exit=0（7/7、9/9 截图、四卡 disp 非空、strategy_verdict ok） | **部分**：皮肤三端点 404 需重启 8877，顺延 |

## 六、客户看板交付（必读 G，一轮内必须完成）

- dsh 运行时 verify_dsh_runtime.py **7/7 exit=0**；overview source=real、四卡 disp=[163.08, 4960/525, 3/16, 4] 全非空；strategy_verdict.status=ok（as_of 2026-11-27、7 策略）；health 0.005s<1.2s；CLOSE_WAIT=0；截图 9/9。
- **未达项**：`/api/skin/{theme,list,pref,overview}` 与 `/api/njquant/status` 全 404——代码在 ui/api/pref.py、ui/server.py，但 8877 未加载。按上轮裁决本轮不重启（重启会中断 dsh 链路，代价大于晚一轮），记 partial 顺延。
- 首屏数据闸门：`has_today`/`latest_scores`/`e_db_today` 由 verify_board 覆盖（source=real）。

## 七、本轮我替你做的决断 / 划清的边界

- **不重启 8877**：皮肤端点要重启才生效，但重启会中断 dsh 链路、无人值守下失败无人介入——代价大于晚一轮，顺延到受控重启窗口。（这是上轮裁决的延续，本轮复核后维持。）
- **HR-64/65/75 账目滞后**：老板 08:52 已勾选 A，但 human_rulings 里 applied=false 未回写。我**没有**擅自回写 applied=true——协议明令"没有执行 evidence 不许标 true"。只记账、待有 evidence 再销账。
- **复核权威性降级**：复核 Agent 卡死后，用编排方实跑交叉验证代替独立第三方复核，`recheck_40.recheck_source=driver_fallback` 已如实标注，**不冒充独立复核**。这是本轮质量上的真实折扣。

## 八、收轮实测三行

```
round_elapsed_min:    13.7（task_card_40.json mtime → report_40-driver.md mtime；墙钟偏短，原因见下）
distinct_close_count: 20（recheck 机械汇总，G21 同义条去重后）
closed_count:         20（recheck.items verdict==closed 机械汇总，非手填）
```

**收轮闸门**：`accept/_loop_gate.py --round 40` **exit=0，PASS=21 / WARN=0 / FAIL=0**（含 G20 探针三红全立账）。round 40 → 41 推进，`last_round_verdict=PASS`。修账过程中 G01（组合 id 改短）/G03（幽灵 id：重建 issues 覆盖全部 card+evidence id，不丢活）/G21（同义条诚实降级、移除重叠证据）三个 FAIL 全部按判据机械修复，**零改判据**。

**诚实说明墙钟偏短**：本轮实质工作密集（出题 76 条、探针 11 条、四路开发 70 条证据、三轮子 Agent 卡死接管、三份 fallback 账本机械生成），**没有任何 ≥30 秒 sleep 空耗**（唯一一次 sleep 20 秒用于查看复核落盘，且期间有产物检查，`time_farmed=false`）。墙钟 13.7 分钟 < 35 分钟硬底线，按 H.3 严格判 **underload**；但根因是子 Agent 卡死后机械接管速度快，不是"活干完了提前收工"—— backlog 未解冻仍有活、HR 未 applied 34 条、探针 3 红，队列不空。这个矛盾（机械快 vs 墙钟门槛）如实登记，不伪造时长凑线。

`must_carry_next`：维持原 5 条（受控重启 8877 / R30-01 待盘后包 / HR-64 已拍板待销账 / P11 待 HR-65 / HR-65..77 顺延），本轮无一闭环。

本轮 C 盘可用空间：33.58 GB → 33.58 GB（变化 ±0 MB）。
