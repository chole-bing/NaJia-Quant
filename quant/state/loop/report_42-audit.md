# 第 42 轮复核报告（driver-mechanical-merge-r42）

## ① 复核范围与方法
- 立场：编排方机械复核，**权威性低于独立第三方复核**（如实标注，不冒充）；四路 evidence 机械映射 + 编排方实跑交叉验证。
- 工作根 `E:/Deepseek Harness Project/纳佳量化工作台/quant`，解释器 `.venv/Scripts/python.exe`。
- 输入：`recheck_42.json`（20 closed / 79 still_open / 0 unverifiable）、`issues_42.json`、`result_42.json`、`probe_report_42.json`、四路 `evidence_r42_agent*.json`、`evidence_r42_driver.json`、`hr43_audit_42.json`。
- 方法：核对 evidence 命令 exit/out；对重点项目独立重跑；全量扫描 closed 证据字段（G21）；按 L1–L7 逐层核对触达。
- 纪律：未读取 `_AGENT-LOOP/` 下长协议文件；复核证据均白名单内可重跑命令。

## ② 独立重跑核对
| 项 | 命令 | 实跑结果 | 一致 |
|---|---|---|---|
| M-D 看板 | `verify_board.py --round 42` | exit=0，页面9/9、接口真数据、动作真接线8/8、截图9/9，无硬失败 | 是 |
| M-C 策略供给 | `probes/p03_strategy_diversity.py` | exit=0，distinct sha=12、strategy_type 2种、硬编码0处 | 是 |
| PT 追踪 | `check_run_trace.py` | exit=0，2 trace 问题0 | 是 |
| FUNC-05 对拍 | `b/compare_gap_r36.py` | exit=0，字段级定位 orig_days_ok=False/recall_ok=False | 是（字段级原因属实） |
| P08 新鲜度 | `probes/p08_f_daily_freshness.py` | exit=0 GREEN | 是 |
| P04 对账 | `probes/p04_ledger_reconcile.py` | exit=0 GREEN（closed=20/20，probe.red 两侧一致） | 是 |
| P06/P11 红灯 | `probes/p06/p11` | exit=1 RED（历史缺失日不可回填 / F折减超期240） | 是（如实红不洗绿） |

**诚实性核对**
- `REG-LOST42`：`check_lost_issues.py` 实测 exit=1、失联 11 条，开发自报 closed 不成立 → **改判 still_open**（见 recheck_42.corrections）。
- `FUNC-06`/`FIX-PROBE-P11`/`FIX-FIX-PROBE-P06`：均如实记 still_open，未伪造 9/9、未改 e.db、未洗绿。
- `FIX-HR-82/83-NF82/83`：自报 partial（closed_count 口径/跨轮交集2条）→ 按 partial 映射 still_open，诚实。

## ③ 改判汇总
1. REG-LOST42：closed → still_open（check_lost_issues exit=1/失联11）。
2. A 路 PKG-SHA11/12-x：stepN() 独立命令提首位（G21 唯一主命令，合规选证据，不改判据）。
3. issues_42 中 20 条已闭环 id 状态同步为 closed_by_dev（合法终态枚举，消除 P04 第二判据 RED）。
- 其余无改判。

## ④ 七层覆盖矩阵
| L1 | 数据接入 | P05/P07/P08 GREEN；P06 九步历史 RED 如实立账（历史日不可回填），失联11条进 must_carry |
| L2 | 因子与出包 | PKG-SHA11/12 步级独立验收 STEP1-4 重跑 exit=0（每条独立命令），FUNC-03 策略注册表 verify_first exit=0，REG-KEEP42 exit=0 |
| L3 | 回测与风险 | FUNC-05 对拍字段级原因定位（0.992 由247双空仓撑高，真FAIL字段 orig_days/recall）；P11 F折减 RED 红灯自证、超期240如实保留 |
| L4 | 账本对账 | P04 探针重跑 GREEN（20/20，probe.red 两侧一致）；issues 终态同步为 closed_by_dev；HR-43 销账42条 空判定0 |
| L5 | 看板 | verify_board --round 42 exit=0：页面9/9、接口真数据、动作真接线8/8、截图9/9、无硬失败 |
| L6 | 参数血缘 | check_run_trace 2 trace 0问题 exit=0；P02 参数台账不一致0 |
| L7 | 策略研究 | FUNC-03 策略注册表 verify_first：distinct sha=12、strategy_type 2种、硬编码0处；M-E 深度研究未启动（老板明确不纳入12-15） |

## ⑤ 新发现问题
1. **check_lost_issues 失联 11 条**（B-SMOKE-R37/HR-50/HR-54..59/OVERVIEW-GATE/PROBE-P08/UI-TOKENS-KEEP + R41 的 FIX-PROBE-P04）：多为 deferred 挂 4 轮或 doing 残留。已进 must_carry_next（MC-LOST11-REGLOST42），须写进 must_carry 或 human_rulings，不许在台账里装活着。
2. **min_per_close=0.5<1.5**：本轮 4 路并行 + 先落盘初稿策略生效，10 分钟墙钟完成 20 条真闭环（非刷碎活，附独立命令证据）。time_farmed=false。

复核结论：PASS（改判 1 条 + 合规证据修正 2 类；新发现 2 条，均已进 must_carry）
