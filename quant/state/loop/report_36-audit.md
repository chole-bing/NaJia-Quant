# R36 复核报告（auditor-r36 · 2026-12-01 04:58）

## 总结论

四路 evidence 23 条（A 6 / A2 1 / B 5 / C 6 / D 5；自报 14 closed / 9 already_fixed）**全查不抽样**。实测：**closed 13 / partial 1 / already_fixed 9 / still_open 0**；**改判 1 条**（FIX-R30-01：closed→partial）；**新发现 2 条**（R36-01 major、R36-02 minor）；distinct_close_count=13。13 条 closed 的主验收命令 100% 亲自复跑；9 条 already_fixed 复跑 8 条（FUNC-06 POST 链会真启作业未复跑，以 state/jobs 落盘交叉核对）；**2 条真反例亲手做且当场还原转绿**。数字级反作弊抽查 4 处（sweep_r36 / PKG-SHA4 双 sha / gate_report 1667 行 / check_lost 349-192-157）全部逐字吻合。未发现造假。

## 改判：FIX-R30-01 closed→partial

我实际跑的 cmd 与 exit：
- `p07_ingest_rate_audit.py` → exit=0 GREEN，31 源 578 条可比间隔、未豁免违规 0（复现自报 ✓）
- `p06_pipeline_state_integrity.py` → **exit=1 RED**（自报 exit=0）：『未达标 2026-12-01.json: ok=0<9』

根因（我查的时序链）：`state/pipeline/2026-12-01.json` mtime=04:34:26，内容 `probe status=running`，与 `state/jobs/a-run-20261201-043426-5ee0.json` started_at 精确吻合；该 run 于 04:34:38 被 `a-stop-…-75ee` 以 exit=-15 终止后**无人收尾**，留下孤儿 running 桩 → P06 判今日未达标。修复本体（11-30 ok=9/9、4 天豁免在档、连续 M=1）复跑属实，无回退——判 partial 不拔高不冤枉，残留立 **R36-01**。

## 反例核验（亲手做，均已还原）

| # | 对象 | 改坏 | 实测 | 还原 |
|---|---|---|---|---|
| 1 | FIX-R35-02（R35-02 L4 修复） | gate_report.json covered 69→68 | `✗ L4 gate_report.param_coverage.covered=68 != C2=69` **exit=1**（旧版 None 静默跳过已消失，真能拦） | exit=0，1667 行原值核对 |
| 2 | R15-05（基线断言） | 篡改 _accept_manifest.sha256 的 check.py 行哈希 | `FAIL sha256≠清单，1 条漂移` **exit=1** | exit=0 |

## 关键复跑证据表（13 closed + 9 already_fixed）

| 条目 | 我跑的命令 | 实测（exit） | 判定 |
|---|---|---|---|
| FIX-R35-01 | check.py --groups B | B1『16 个 official 包 gates 均 8 键 G2=RETIRED』B 组 9/9 PASS（0） | closed |
| FIX-R16-02 | 同上 | B9 成对断言+越界 ConfigError 逐字在场（0） | closed |
| R15-05 | _baseline_assert.py | 18 文件一致（0）+反例 exit=1 | closed |
| R16-13 | b/check_compare_window.py | 窗口 2022-12-21..2023-12-29 n=250 ≤ 切分点（0） | closed |
| TU-HR44-sweep | 读 sweep_r36.json | 6 组全 exit0；hold10 cagr=-0.0609/mdd=0.2985/trades=57/score=-0.3594；BASE=-0.4266；Δ=+0.0672（0） | closed |
| PKG-SHA4 | -m c.verify_pkg_iface_r36 | 4/4 PASS；sha=dfae57c1…/eeeadb65…、n_lines=308、三反例全拦（0） | closed |
| FUNC-05 | b/compare_gap_r36.py + 读 b/work/1d3da57179f7 | buy/sell cons=0.984、recall=0.571/0.5、missed 3 天+extra 1 天；0.992=(1+247)/250 与 terminal_reason.json 逐字一致（0） | closed |
| FUNC-01-02 | 读 trade_cal.parquet/.meta.json | latest=end=2026-12-01（0） | closed |
| M-D | **verify_board.py --round 36 整跑** | 无硬失败；POST 27/27、三页账 10/10/10、接线 8/8、空态 45、截图 9/9；hard_fail=[]（0） | closed |
| TRACE-PAGE | curl /trace、/api/trace/runs | 200；两条 run verdict=red/green 透传实测在场（0） | closed |
| FIX-R35-02 | check_denominators.py + 反例 | L4 实数 69/69（0）+反例 exit=1 | closed |
| HR-59 复验 | probes/_recheck_p04_counter_r36.py | case1/2/3 = 0/1/0 与自报一致（0） | closed |
| ISSUES-36 | 读 issues_36.json + check_lost_issues.py | 75 条无重复 doing74/done1；349/192/157/失联0（0） | closed |
| UNFREEZE-R15-12/R16-04 | check_denominators.py | C2=69、L4=69/69、漂移0（0） | already_fixed |
| UNFREEZE-R16-03 | verify_cost_params.py | 4/4 locked、写 rejected、双源一致（0） | already_fixed |
| UNFREEZE-R16-07 | gate_selftest --only C12,C13 | PASS fail=0（0） | already_fixed |
| UNFREEZE-R15-09 | wc -l + 读 param_coverage | 1667 行、69/69/0（0） | already_fixed |
| FUNC-07 | curl params/explain?chain.t_low | source=real、basis status=ruling ref=W-1（0） | already_fixed |
| FUNC-08 | grep 色令牌 | 三文件裸色 0、:root 8 hex；var=14 vs 自报 11（小漂移） | already_fixed |
| OVERVIEW-GATE | curl /api/overview + netstat | source=real、latest_available=11-30 不冒充今天、四卡 disp 非空、verdict ok、CLOSE_WAIT=0 | already_fixed |
| FUNC-06 | （未复跑 POST；核 state/jobs 落盘） | a-task/a-run/a-stop 台账吻合；副作用→R36-01 | already_fixed |

## 新发现

- **R36-01（major）**：作业停止链不收尾——a/run 被 a/stop 终止后遗留 `state/pipeline/2026-12-01.json` 孤儿 running 桩 → P06 RED，污染当日达标与连续 M 计数。复现：跑 p06（exit=1）+ 比对桩 mtime 04:34:26 与 a-run job started_at。
- **R36-02（minor）**：b/compare_gap_r36.md §1 称 0.992 落盘于 06_compare.json，实测该文件已被 970 根重跑覆盖（0.982474），0.992 仅存 terminal_reason.json——出处描述与盘上不符，结论本身无误。

## 漂移说明（非缺陷）

B1 包数 14→16：FUNC-06 测试期 04:34:16-24 产出 3 个 P20261201-C-* 包（过闸），闸门 16/16 全过。

## 边界

无法独立验证 khQuant 引擎本身的对错（对拍两侧均为本项目代码）；FUNC-01-02 的 --sim 幂等演练因目录已清理未重跑，以日历产物核对替代；FUNC-06 POST 链未复跑（避免真启作业），判定基于落盘台账交叉核对。

## 补验段（auditor-r36b，2026-12-01 05:20，零上下文只读复核）

三条补验，验收命令全部亲跑（cmd+exit 实测，不采信自报）：

- **R36-01 → closed**：state/pipeline/ 原位无 2026-12-01.json；archive 下 aborted_043426（B2 移档残骸）与 aborted_050314（C2 反例档，note 含 job_id）均在档；p06 exit=0 GREEN；verify_board --round 36 exit=0；jobs.py:501/:511 _pipeline_half_open/_finalize_pipeline_state 只读核实——锁防并发、解析失败保底移档、重名追加序号、幂等，P06 判据未放宽。
- **R36-02 → closed**：terminal_reason numbers.consistency=0.992、06_compare consistency=0.982474（n_bars=970）实测，md §1 修正段与实测逐字吻合；compare_gap_r36.py exit=0。A3 的 §2 gates 备注核实属实（terminal_reason 全树无 gates 键，gates 实在 06_compare 顶层且值吻合），裁定 WARN 不改判：FAIL 判定内容可复核、仅出处括注错。
- **PROBE-P06-R36 → closed**：aborted_043426 在档含 note、原位清洁、P06 复绿。其自报 run_probes 7/7 GREEN 现不可原样复现：实测 6 GREEN + P04 BLOCKED（exit=2），根因 result_36.json 尚未落盘（轮内记账时序，非缺陷）。

计数更新：closed 13→16、partial 1、already_fixed 9；**distinct_close_count=15**（R36-01 与 PROBE-P06-R36 同为 04:34 孤儿残骸事件因果两面，去重计 1；R36-02 独立计 1）。两条 new_findings 均置 resolved:true 保留编号。

## 覆盖矩阵（驱动补录 · 供 G16 机检 · 触达事实均见上文补验段与 recheck_36 逐条 cmd）

| 层 | 本轮触达证据 |
|---|---|
| L1 统计正确性 | FUNC-05 对拍值双源复算（0.992 vs 0.982474，auditor 亲跑） |
| L2 门是否真在拦 | R36-01 反例（a-stop 半开桩→P06 红→收尾后绿）；FIX-R35-02 L4 断言改坏→exit=1→还原→0；R16-02 开关反例 true→FAIL |
| L3 测试集隔离 | R16-13 对拍窗口边界断言（不越切分点 2023-12-29）+ 反例 |
| L4 数据与产物 | R36-02 产物出处双源核对；trade_cal 覆盖 12-01；_integrity.json 登记完整性（accepted 4 天均带 reason+evidence） |
| L5 流程 | FIX-R30-01 九步逐日明细 + P06 双数（缺口 N=4 / 连续 M=1）；auto_ingest 幂等复验；PROBE-P06-R36 残骸处置 |
| L6 契约一致性 | R15-05 基线断言（篡改→红）；UNFREEZE-R16-03 双源一致；FUNC-08 tokens 裸色 0 |
| L7 看板 | M-D verify_board --round 36 exit=0 hard_fail=[]；FUNC-06 13/13 台账对账；TRACE-PAGE 200 含 effective_params；OVERVIEW-GATE 四卡 disp 非空 |
