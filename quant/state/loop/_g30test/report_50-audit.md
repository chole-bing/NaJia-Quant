# 第 50 轮 · 审核日报（sweep 轮）

结论：**PASS（带 5 条 carry）**。等效交付 25 件（门槛 12）；探针 17/17 GREEN；闸门自测 43/43
（M5 因协议轮中升版 v2.8.32 一度 BLOCKED，已按 03 版本行补登记后转绿）。结构性遗留 5 条
（R50-02/03/04/05/06）+ 新发现 2 条（R50-07 检查器 sha 基线、R50-08 孤儿分母 399）全部原样带回。

## 环境体检
- `python scripts/preflight.py` → exit=0（C1–C5 全绿，C6 仅 TEMP 未指向 `_NAJIA_TMP` 的 WARN）
- `.venv/Scripts/python.exe scripts/run_probes.py --round 50 --write` → 17/17 GREEN，exit=0

## 覆盖矩阵（L1–L7）

| 层 | 检查项 | 方法 | 结论 |
|---|---|---|---|
| L1 | result 数字自算 | 独立复算 closed/equiv/elapsed/vacuum | pass |
| L2 | 证伪用例真在拦 | gate_selftest 43/43 + 各自测控制组 | pass |
| L3 | 测试集隔离 | 沙盒/假数据/finally 恢复 | pass |
| L4 | 证据可重跑 | verify_applied_runtime 真跑 22 条 reproduced | pass（余 23 条无命令 → R50-05） |
| L5 | 非交付条目隔离 | G27 双向 + r41 历史反例 | pass |
| L6 | 协议与基线一致 | 03 版本行 vs changelog；check.py sha vs 基线 | **fail**（R50-07 / R50-08） |
| L7 | 看板 | verify_board 10 页 27 接口 10 截图 | pass |

## 逐层证据（命令 + 实际输出）

**L1 统计正确性**
`python scripts/_r50_finalize.py` → exit=0，`closed=26  equivalent=25  probes=17/17  vacuum=(26,51,0)`。
`python scripts/verify_hr89_ledger.py` → exit=0，still_open 独立复算 93−20=73、95−22=73，幂等。

**L2 门是否真在拦**
`.venv/Scripts/python.exe scripts/gate_selftest.py` → `SELFTEST RESULT: PASS  fail=0 blocked=0 total=43`
（含 G24 工时 10 分钟必红、G22 min_per_close=0.6 必红、G27 非交付塞 closed 必红、G28 旧快照必红、
G26 指向不存在证物的映射不认——C39）。`python scripts/selftest_applied_evidence.py` → exit=0。
`python scripts/_selftest_p04.py` → 7/7（多一条审计镜像仍绿、多一条真交付必红）。

**L3 测试集隔离**
selftest_param_docs_drift 全程 bytes 读写 + finally 断言 sha256 还原；_selftest_p04 / _selftest_p10
拷贝沙盒注入假数据，不碰生产台账（HR-P10-SELFTEST 注入 NAJIA_RULINGS 副本）。

**L4 数据与产物**
`.venv/Scripts/python.exe scripts/verify_applied_runtime.py --timeout 60 --write --backfill` →
回填 22 条 runtime-rerun（cmd+exit+out 实测）；`.venv/Scripts/python.exe scripts/tu_precheck.py` →
`[OK] distinct_pkg_sha=16>1`，exit=0；包池 sha 独立复算 16。
`python scripts/check_applied_evidence.py` → 分档 runtime 24 / narrative 12 / weak 28 / empty 6
（HR-119/120/121 为编排方轮中新增，未计入本轮分母）。

**L5 流程（非交付不许进 closed）**
`python scripts/verify_hr87_r41.py` → exit=0：现盘 closed 无顺延/说明类；r41 历史 10 条 FAIL
（双向：真表绿、历史红，证明判据在拦）。`APPLIED-EVIDENCE-AUDIT`/`AUDIT-C3-UNIFY` 降级
milestones_only，不进 closed。

**L6 契约一致性（本轮 fail，两条已立账）**
- `.venv/Scripts/python.exe accept/render_last_report.py` → last_report.md「🔴 不可采信：1 项检查器
  完整性告警」：check.py 当前 sha 5afbe999 ≠ 人工基线 33c4ca24 → **R50-07（L2 待老板重签或回滚）**。
- `python scripts/check_denominators.py` → exit=1：C1b `_selftest_all.py` 整仓不存在（唯一副本在
  `c/w4/_backup/20261117-115334/`）→ baseline 399/399 不可复现 → **R50-08**。
- 03 版本行 10:53 被编排侧升到 v2.8.32 未登记 changelog（M5 BLOCKED）→ 已补登（见
  protocol_changelog.md 尾段，注明补登与在盘核对项）。

**L7 看板**
`.venv/Scripts/python.exe scripts/verify_board.py --round 50` → 10/10 页可达、27/27 接口真数据、
10/10 截图、无硬失败；`check_theme_contrast.py --all` 40 比对 0 不达标；`check_run_trace.py` 7 run 0 问题。

## 审核趟新增动作（区别于只读复核）
- 补 recheck_50.json：51 条（36 closed / 15 still_open），10 条问题级闭环均映射到在盘证物。
- issues_50 补登 26 条交付 id（G03 口径：result.closed 的 id 必须都在 issues）。
- R50-05 ask 去掉「由开发方定」（G06：不许放弃出题权）。
- consecutive_open 由倒推法重算（15 条，幂等），R50-07/08 已入熔断计数。

## 结构性遗留（carry，全部已立账原样带回）
R50-02（r49 G28 时序遗留）/ R50-03（L2 调度互斥待老板）/ R50-04（HR-66 端到端）/
R50-05（23 条无命令裁定）/ R50-06（调度侧方案）/ R50-07（L2 检查器基线）/ R50-08（孤儿分母）+
跨轮 must_carry 7 条（PARAMS-PAGE-GAP / R49-08 / R49-10 / NF75 / HR103 / NF72 / MC×2）。
