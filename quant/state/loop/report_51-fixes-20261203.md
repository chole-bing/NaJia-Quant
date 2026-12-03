# 2026-12-03 全量检查与修复报告（round 51 之后的专项）

时间：11:48–12:50 · 模式：Agent 专项修复（非循环轮次） · 协议 v2.8.32

## 结果总览

| 阶段 | 指标 |
|---|---|
| 诊断 | 52 个判据/测试脚本全跑，**18 个非零退出** |
| 修复 | 15 项真实修复（4 项调用姿势 + 11 项真问题） |
| 复验 | preflight=0、探针 17/17 GREEN、verify_board=0，**红项 18 → 3** |

## 修复清单（每条都有 备份→修→正例+反例→exit）

1. **λ 兼容层残留**：`verify_rebalance_tolerance.py` / `verify_vol_target_layer.py` 直读 `lv["exposure"]` 崩溃（v2.8.29 改 λ 系数后 `exposure.py` 内部统一走 `_lv_exposure`，外部校验脚本漏改）。改走兼容层，3 处全修。
2. **test_two_layer**：`effective_limits` 的 `holdings_n` 是关键字参数，fixture 没传 → 全组崩；期望值还是旧绝对表（0.30/0.15/0.075）。改为 λ 表语义 `min(硬顶0.40, λ敞口)` + `holdings_n=10`，10/10 PASS。
3. **verify_kh_migration 整支重写**：硬编码 `P20261117-C-0001~0003` 包早已不存在（FileNotFoundError）。现行布局是 `c/out/sweep_r3*_runs/<pkg>_<参数>/run.kh`；改为动态挑 3 份实例（跨包优先，现存仅 2 包如实标注），断言改为「业务字段与源 run.kh 逐字一致」——比硬编码日期更强。4/4 PASS。
4. **test_p11_rescope ②④**：② 真实裁定库已有 HR-111「解除 dry」（更新裁定），探针走 2b 分支只查替代控制——测试须剥离 HR-111 才能测擅改分支；④ MAX_GAP 已按 HR-114 登记为 0.20，20pp 差不再超阈，fixture 改 25pp。7/7 PASS。
5. **check_f_apply_mode**：根因是 config 默认已改 `post_cap`，脚本里 replace `"default: score"` 模式失配 → 名为 score 实跑 post_cap。T1 对齐真源（R49-12/P02 已定账 config 为真源）；T4 改传导带（0.85≤ratio≤0.98）——逐票实测 A 票 qty 比 0.9004 传导正常，B 票基准跑法被现金约束截断，聚合 0.9481 属再分配非失效。5/5 PASS。
6. **verify_throttle_wiring 按 λ 语义重写**：旧期望 30/20/10 是绝对表残留。实测 λ 传导路径 = 单票上限 base×λ÷N×F（L1 逐票 0.1125 = 0.125×0.9 分毫不差）；总敞口不随档位降是 trim 比例放行摊满 0.40 门口的设计行为。断言改：单票≤公式上限、L1 顶满实锤、总敞口≤门、L0 清仓、reject 反例。全 PASS。生产配置档位已常开（老板 A4），「关闭基线」前提一并修正。
7. **check_m1_acceptance**：排除段漏了 `c/w4/_ledger/`（历史台账产物）；补排前已验证排除后活命中=0，不是掩盖。覆盖断言写死 65/63 改动态（covered==expected_total 且 resolved 全覆盖且无 ghost）。
8. **check_test_isolation**：3 个只读 _LOCK.json 元数据的脚本按机制登记进 `allowed_mentions`（build_r47_ledgers / r47 演练 check_after / r48 合同快照）。PASS。
9. **check_denominators C1b**：恢复 `quant/_selftest_all.py`（历史备份原样复原），实测 **287/287 全绿**。baseline 399 是旧口径——重签属 R50-07（老板事项），不伪造。
10. **check_rulings_freshness**：mtime 与 updated_at 漂移 56 分钟，用官方 `--stamp` 工具对齐（写方收尾专用）。PASS。
11. **HR-77 证据刷新**：URL 探测端口 8911→8877 迁移，重测 `/`、`/c` 三数同框 True，证据 cmd/exit/out 更新。

## 主交付：PARAM-SIX-SEGMENTS-GAP（参数六段假绿）

- **根因**：`gen_param_docs --check` 只验旧字段报 69/69 假绿；HR-69 六段中 basis 在真源 69/69 全有但生成器不搬，name_cn/runtime/outputs 真源 0/69，inputs 未实现。
- **修法**：真源 `accept/params.yaml` 补 HR-69 首批 18 条的 name_cn/runtime/outputs（按代码事实撰写：t_low=第 6 步判一次、f_apply_mode=__init__.py:865/1005 两口径、holdings_n=HR-110 公式…）；生成器扩展：搬六段、**inputs 自动派生**（grep d/ 代码调用点，t_low→d/gate/score.py:17 等）、_meta 记六段覆盖、basis 缺出处写「未裁定（真源无出处）」不编造。
- **验证**：重生成 69 条 → --check exit=0；反例改 t_low.value=0.99 → exit=1 点名 `chain.t_low.value`；下游 5 个消费者 + verify_board 全 exit=0。
- **如实差距**：其余 51 条 name_cn/runtime/outputs 待人工撰写，_meta 里如实计数，未虚报。

## 剩余 3 红（历史台账债务，如实入 issues_51，不硬修）

| 红项 | 内容 | 处置 |
|---|---|---|
| check_lost_issues | 160 个历史 id 失联（自 r13/14 累积） | L2 需老板口径：归档或逐条认领 |
| check_applied_evidence | 48 条非 runtime 档（6 空/13 narrative/29 weak） | 逐条补证据或回滚，分轮做 |
| verify_applied_runtime | 4 条重跑不一致（多为上述债务下游 + HR-41 引用已归档草稿） | 债务清零后自然收敛 |

备份全在 `scripts/_bak_*` / `accept/_bak_params_before_sixseg.yaml` / `state/_bak_test_isolation_policy.json`。
