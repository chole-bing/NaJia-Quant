# 第 22 轮 · 审核出题

> 协议 v2.8.1 · 第 22 轮 · 审核出题

**结论：REJECT。M4 未达成（13/13 动作仍 0 接线）。**

## 一、七层覆盖矩阵

| 层 | 状态 | 本轮查了什么 | 结果 |
|---|---|---|---|
| L1 统计正确性 | 触达 | 独立 SQL 重算 e/e.db：235 笔成交、金额恒等式、reason_trace 空值 | 235 笔金额合计 526095.0，235/235 满足 amount=qty×price；空值 0 |
| L2 门是否真在拦 | 触达 | probe_sim_risk（4 类越界+关闸+旁路+现金门）；d.gate.selftest；M3 触发器控制组插入缺字段 | 探针 exit=0 四类全拦；gate selftest PASS；缺字段被拒 `E_ORDER_CONTRACT_VIOLATION` |
| L3 测试集隔离 | 触达（部分） | 主流程日志 grep `_test`（排除 logs/loop）；_LOCK 在位；C 包重跑需人在场 | 仅 logs/t6_split.log 命中（切分脚本写产出，属正常）；C 包重跑 not_reached |
| L4 数据与产物 | 触达 | 报告 vs 检查器 mtime；产物分日目录 | **不同步**：last_report 11-25 22:55 早于 _last_check 11-26 04:21（既有 R15-13，冻结中） |
| L5 流程 | 触达 | b/_ledger/runs.csv 尾部 | 11-20/23/24/25 连续四日 exit=0，产物 e/out/<日期> 分日；HR-02 缺口已补 |
| L6 契约一致性 | 触达 | verify_board 13 动作集 vs adapt_actions post_* 集合；契约缺口/POST 键/插件三页账 | 集合差 0；缺口 0（49/47）、POST 错位 0（26/26）、三页账 9/9/9 |
| L7 看板 | 触达 | verify_board.py --round 22 + 参数血缘独立核对 | 脚本 exit=0；但 13 动作未建，见下 |

## 二、看板验收（必读 B）

`verify_board.py --round 22` → **EXIT=0**，9/9 页可达，9/9 截图落 `state/board_shots/round22`，探活自检**已执行**并通过。

三个数字：
1. **stub 接口数 = 0**（25 个 GET 中 24 real / 1 empty，唯一空是 `/api/overview`，属冻结 R17-03）
2. **未接线按钮数 = 13**（13 个动作 13/13 `NOT_BUILT`，`state/jobs` 不存在，13 处 `return _not_wired(`）
3. **参数可溯源占比 = 69/69 = 100%**（`state/params_lineage.json` 逐条核对：source_locator+basis 全齐，69 个 source_file 实测全部存在；另有 63/69 带中文说明）

backbone 期间不打六维分（M6 后整体打一次），本轮只留档退出码与三个数字。

## 三、dsh 运行时（必读 C）

`verify_dsh_runtime.py` → **EXIT=0，七项全绿**：A 构建标记 / B 同 pid 四路由 / C 工单消费者 / D status 8 字段 / E skills 5 个 / F 心跳 05:34:47 新鲜 / G 积压回执 4/4。

## 四、must_carry 处理

- **R1-15**（T5 blocker，连续 12 轮 open）：原样保留，id 与 queue_item 未变；证据更新为本轮实测（13 处 `_not_wired`、0 条 `/api/job`、目录不存在、横幅 `nav_common.js:106` 仍在）。
- **R21-01**（T2 blocker）：保留 open。M3 改善了部分（place 行 reason_trace 37/37、audit_log 1342 条挂订单号），但 227 笔 kept 成交仍只有 37 笔（16.3%）可反查，190 笔既无关联也无 backfill_unavailable 标记。
- **R18-03**（T2 blocker）：本轮独立复核后判 `closed_by_dev`——23 列齐、空值 0、控制组插入缺字段被触发器拒绝。

## 五、老板裁定核对（必读 A）

`human_rulings.json` 有 25 条 `applied=false`。与 M4 直接相关的是 **HR-18**（13 动作全部真接上：作业模型/单飞锁/白名单/超时/清仓改清单/删横幅）与 **HR-19**（看板验收交给审核方 + verify_board + 六维）。核对结果：HR-19 的验收机制本轮已由审核方执行到位（脚本 exit=0、截图 9/9、六维按 backbone 约定延到 M6）；**HR-18 的 7 条 must_do 一条未落地**，故 M4 不通过。

## 六、里程碑判定：M4 未达成

按清单 M4 验收命令实测（不信注释）：

```
grep -c 'return _not_wired(' ui/api/adapt_actions.py   → 13   (要求 0)
ls -d state/jobs                                      → No such file or directory
grep -rn 'api/job' --include=*.py .                   → 仅 2 处说明文字，0 条真实路由
verify_board --round 22 → stats.actions 13 项全 NOT_BUILT，job_system_built=false
_selftest_all → UI 端点接线 FAIL 6/7（唯一 FAIL 组）
```

**M4 = 0/13。** 附带发现：清单里 `grep -rn "NOT_BUILT" ... | wc -l` 要求 =0 的命令**不可满足**——`.venv/curl_cffi/const.py` 有 `NOT_BUILT_IN` 两处，且 `verify_board.py:319`、`make_round_confirm.py:53` 自身含该词。已按 backbone 规则冻结为 `R22-B01`，并在任务单改为按行为判的等价命令。

## 七、环境与基线

C 盘 36.76GB / E 盘 155.18GB；kh 根与 kh.exe 均 True；SH 3280 / SZ 3706 / BJ 0；TEMP=E:\_NAJIA_TMP；⚠ 正常。

自检 **351/352**，唯一 FAIL 组「UI 端点接线」（总览缺 6 块真数据，根因同 `/api/overview` 空）。分母 343→352（新增 M3 的 e 组 9 条），同时 env_fingerprint 变化（磁盘 159.2→36.76GB、SZ 3686→3706），按 00 §2.2 记 **baseline_shift**，不判 blocker，需人确认一次。

## 八、本轮产出与冻结

issues 3 条（R1-15 / R21-01 / R18-03），新增 backlog 1 条（R22-B01）。新增 major/minor 未进 issues，符合 backbone 约束。

## 九、诚实的边界

khQuant 自身复权与成交是否与通达信一致，本轮仍未人工核对（HR-04 待老板点核验台）；本报告的「一致」只代表本项目两侧代码互相对齐，不能替代那一次人眼比对。
