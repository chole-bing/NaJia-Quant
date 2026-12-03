# report_35 · 第 35 轮收轮报告（协议 v2.8.18）

**编排方越界自曝段（HR-54/NF54 要求）**：本轮编排方 0 次产品代码改动（c/d/e/engine/api/web/ui/b 均未碰）；编排方只写了账目与状态文件（issues_35 销账、recheck 补录 still_open 4 条、supersede 登记、loop_state.consecutive_open、report_35-audit.md）。改判据 0 次；闸门 FAIL→PASS 全部靠按判据机械修账达成。

## 首段一 · 开机自检（第 −1 步）

`preflight.py --write` → **exit=0**

| 项 | 结果 |
|---|---|
| C1 工作目录 | OK（quant 子目录，脚本两者都认） |
| C2 关键件 | OK 9/9 |
| C3 协议版本 | OK v2.8.18 ≥ v2.8.18 |
| C4 真源库 | OK trades=235 行 |
| C5 身份指纹 | OK cwd/协议与上轮一致 |
| C6 TEMP 指向 | WARN（TEMP/TMP 未指 _NAJIA_TMP，不阻塞） |

## 首段二 · 探针

`run_probes.py --round 35 --write` 首跑 **exit=1**（P04 RED：recheck_34 判 closed 而 issues 挂 doing，账目滞后）→ 销账+机械再生后收轮**两连跑 exit=0，7/7 全 GREEN**（P01 账户真值 / P02 参数台账 / P03 策略三分口径 / P04 四本账对账 / P05 交易日历 / P06 日更九步 / P07 限速审计）。G20：本轮 RED 均已立账（PROBE-P04 卡条第 0 位 + issues_35 销账），立账即过。

## 首段三 · 五行实测值

`build_task_card.py --round 35 --write` exit=0，草稿 73 条（≥20）：

| 项 | 值 |
|---|---|
| card_total | 73 |
| from_backlog | 3（P1 解冻） |
| from_packages | 48（P2） |
| distinct_pkg_sha | **12**（r34 策略注册表改造生效，不再是 1） |
| functional_closures | 25（PKG×4 + TU sweep + B 组修复等） |

## 首段四 · 里程碑结论（命令 + 实际 exit code）

| 里程碑 | 验收命令 | exit | 结论 |
|---|---|---|---|
| M-A 账本自洽 | `check_lost_issues.py` | 0 | PASS（失联 0） |
| M-B 参数血缘 | `check_run_trace.py` | 0 | PASS（trace 含非法值反例 verdict=red） |
| M-C 出包线真实化 | distinct_pkg_sha 闸 + grep 硬编码 | 0 | PASS（12 sha / 13 包 official） |
| M-D 客户看板 | `verify_board.py --round 35` | 0 | PASS（hard_fail=[]） |

## 四路成果（复核方 auditor-r35 零上下文逐条复跑）

- **A 出包**：9 条全 closed。CHECK-B1（b 包 gates 8 键数据回填，B 组 8/8 PASS）+ CHECK-B7（golden_case_ext 容差修正）；TU 前置体检通过后真 sweep（退出语义+均线类型维度，与 r34 不重复，首跑抓到死叉表达式方向写反并修正）；PKG-SHA1 四步 4/4 PASS。
- **B 数据回测**：R16-03/R16-04/R34-03 closed；R30-01 **partial 如实**（连续 3 日 9/9 未达成，当前连续 1 天，HR-56 豁免在案待老板勾选判据）。
- **C 看板**：M-D/M-B/R32-MOD-UI3/R16-04/TRACE-PAGE 全 closed（verify_board exit=0，/trace 页 200 含 effective_params，tokens 零裸色值）。
- **D 账本**：PROBE-P04 销账、NF59（反例修复+集合一致）、NF57 复核、UNFREEZE-R16-07/R15-09、失联 0 全 closed；R15-05 partial（第 2 轨基线在 accept/ 域外，新基线已备待并入）。

复核：26 条卡条 23 closed / 3 partial，**零改判**；新发现 R35-02（check_denominators.py L4 断言空转）。

## 收轮硬门槛

closed_count=**25**（≥14 ✓）/ round_elapsed_min=**28.6** / min_per_close=**1.14**（v2.8.16 口径，≤2.7 ✓，未低于 1.5）/ time_farmed=**false** / 闸门 **PASS 20/0/0 exit=0**（首轮 FAIL=6 全为账目格式类：G15 枚举、G03 幽灵 id 镜像、G08 补 still_open 4 条、G16 七层矩阵、G18 假换号去 token+supersede R32-B1→R35-01、G12 熔断计数，逐条按判据修账后复跑通过）→ **verdict=PASS，round 35→36**。

## 元规则 36 · 三个最贵的问题（带当场命令输出）

1. **今天交付客户，第一句骂什么**：13 个包 production 仍是 **0 套**（P03 探针 GREEN 行原话「13 个包 = 已开发 2 套策略（用途 test_scaffold）」，可交付生产为 0）。策略研究 M-E 未启动，出包线"可交付"名不副实。
2. **对外哪个数字最可能是假的**：对外 `sim.json` 报 `cash=61698.0 / equity=100650.8`；回溯真源 e.db（214 笔 sim trades，P01 探针当场复算）→ 两连跑 GREEN，本轮该数**是真的**（r34 修复后保持）。真正存疑的是「13 包 official」里 strategy 全部 test_scaffold——包是真的，"可交付"的定性是虚的。
3. **哪条「已修」最可能是没修的**：抽 NF57（限速守卫）重跑 `test_ratelimit_guard.py` → **5 PASS / 0 FAIL，exit=0**（含「声明值调小 50ms 被拒」反例）。这条是真修了。真正的风险条是 R16-02（doing，本轮分工盲区未动）。

## 本轮未修（如实，下轮 P3 自动进卡）

R16-02（blacklist 断言接入主验收，分工盲区）/ R30-01（待老板勾选判据）/ R35-01（b/batch.py 源头修复，b/** 域）/ R35-02（L4 断言空转，minor）/ R15-05 第 2 轨（accept 基线并入）。
