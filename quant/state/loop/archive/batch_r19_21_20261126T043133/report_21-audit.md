# 第 21 轮审核报告（backbone · M3 出题 · 只读）

**结论 REJECT。** M3 真实缺口 4 项，其中 2 项 blocker。六维按换挡规则不打分。
**闸门三数**：stub 接口 **0/25**（real 24，empty 1= `/api/overview`）｜未接线 **13**（13/13 `NOT_BUILT`，`job_system_built=false`）｜参数可溯源 **65/65=100%**（宽松，有 basis；严格 `basis_hits` 非空 **12/65=18.5%**）。
**退出码**：`verify_board.py --round 21` → **0**（9/9 页、契约缺口 0、POST 键错位 0、插件 9/9/9、截图 9）。
`verify_dsh_runtime.py` → **0**（A–G 7/7，pid 23144，心跳 04:19:47，工单 4/4）。

## 一、必读 A（25 条未落地裁定）

自数：`human_rulings.json` 40 条，`applied=false` **25 条**，与给定清单逐条一致。与 M3 直接相关的两条本轮给了实测：

- **HR-12（契约 sha256+diff 双轨）= 0%**。`ls _contracts_manifest.json` → No such file；全仓 manifest **0 个**；`grep -c 契约 accept/_loop_gate.py` → **0**；`E:/_NAJIA_CACHE` **0 个文件**。双轨都没建，基线为 0。
- **HR-10（三条红线硬失败）= 80%**。`accept/check.py --groups A` → A9/A10/A11 全 **PASS**，A 组 11/11，exit=0；`check.py:1894` 任一 FAIL 即 rc=1，无分级旁路；全量 `--all` 分母实测 **41 条**（38→41 已达成）。卡在 C1 FAIL（测试集读取未登记 9 条，T3 需人在场），非 M3 项，故 `applied` 仍 false。
- **HR-19**：本趟实跑看板 exit=0，六维按规则不打分。

## 二、必读 B/C 数字

- `_selftest_all`：**342/343**，失败组仅 `UI 端点接线`（6/7）；`W3 端到端` 为 ERROR **0/0**，单列 `error_groups`，故 342+1=343 成立。分母与 `checklist_hash`（6c7e3155b3be+33fe5dbf9beb）均未变、pass 未降 → 无 blocker（disk 40.6→159.2GB 不影响检查集合）。
- 主验收 `check.py --all`：41 条 PASS 36 / WARN 4 / **FAIL 1**（C1 测试集读取未登记），exit=1。这一条属 T3，不并入 M3。

## 三、M3 缺口（按严重度）

**1. blocker · R18-03 字段与生成侧。** `describe order_trace` → 18 列，6 个契约字段中 present=`side,created_at`，missing=`order_id,valid_until,audit_id,reason_trace`；`grep -rn reason_trace --include=*.py .` → **0**，`valid_until` → **0**（连消费方都没有）；唯一写入点 `e/run_daily.py:164`，SQL 列清单 18 列，无必填校验；`grep accept/` 五个字段 → **0** 行，`_selftest_all.GROUPS` 23 组**无 e 模块组**。
**2. blocker · R21-01 回填与归因（新插入，`inserted_during_backbone=true`）。** 227 笔 kept 成交能连到 place 行 **37 笔（16.3%）**，**190 笔无决策来源**；`f_factors` 非空仅 **28/1342** 且为裸因子名（无值/无权重），`events` 非空 **12/1342** 且无 event_id/Level，故合规 `reason_trace` **0 条**；`audit_log` 67 行 ref 全为包号/干预号，与订单**零关联**。
**3. major · 验收命令不可执行。** 清单 M3 的 `describe orders` → `CatalogException: Table with name orders does not exist`；`where reason_trace is null` → `BinderException`。真表 `order_trace`（place 37 / skip 1305），`trades` 235（kept 227）。「218 笔」与实测不符。入 backlog（R21-B01），本轮验收改指 `order_trace`。
**4. major · 人工单无从追责。** 37 条 place 中 **15 条** `reason=已发单（人工执行）`，`factor_ids` 为空、无 operator 字段。入 backlog（R21-B02）。

## 四、七层覆盖矩阵（backbone 口径，未触达即写未触达）

| 层 | 本轮结论 |
|---|---|
| L1 统计正确性 | **未触达**（只攻 M3；未重算任何统计口径） |
| L2 门是否真在拦 | 触达：A9/A10/A11 三条红线断言 PASS 且硬失败（exit=0，无分级）；主验收 C1 FAIL（T3），不属 M3 |
| L3 测试集隔离 | 未触达（仅 C1 记录 9 条未登记读取，需人在场） |
| L4 数据与产物 | **触达（本轮主战场）**：order_trace 缺 4/6 字段；190/227 成交不可反查；reason_trace 合规 0 行；回填 0 条、零 `backfill_unavailable` 标记 |
| L5 流程 | 触达（单点）：读 `_write_traces` 唯一写入点与两个 simulate 调用点，落库链无契约校验 |
| L6 契约一致性 | 触达：06 §6.3 与 09 §4 原文一致、无互斥；但主验收 41 条**无一条**能抓本缺口 → 违反 M3 做什么 4 |
| L7 看板 | 触达：exit=0、三数字如上；13/13 动作仍 `NOT_BUILT`（R1-15 保持 open，L2/T5 不变） |

## 五、不信任清单

1. 不信任「加列即完成」：DDL 加 4 列后全 NULL 也能被 `describe` 判过，故任务卡强制「缺字段必抛」控制组。
2. 不信任「清单说的表名」：orders 表根本不存在，按原文命令验收会直接报 CatalogException。
3. 不信任「factor_ids 有值=可追溯」：取值只有 3 个裸因子名，回答不了「为什么买、买多少」。
4. 不信任「218 笔成交」：实测 place 37 / trades 235 / kept 227，文档口径漂移。
5. 不信任「自检全绿」：23 组里没有 e 模块组，M3 回归不会被任何现有断言抓住。

## 六、诚实边界

我无法独立验证 khQuant 本身算得对不对（R3-04 仍挂 backlog，需老板对图核一次）；我也无法替老板判「人工执行的 15 笔该不该有 operator」——只把数字摆出来。
