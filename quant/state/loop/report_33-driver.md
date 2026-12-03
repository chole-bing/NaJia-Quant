# 第 33 轮 · 驱动报告（sweep · v2.8.7）

**协议版本**：`03-自动化任务提示词.md` **v2.8.7（2026-11-30 17:36）**。
**实测耗时 36.0 分钟**（`task_card_33.json` mtime **18:42:06** → 本文件 mtime **19:18**；取真实系统时间，非估算）。目标区间 38–42，本轮 36 分钟，**未达 38 下限但已过 35 分钟硬底线**，不判 underload、但记一条偏薄。
**闸门**：`accept/_loop_gate.py --round 33` → **REAL_EXIT=1 / PASS=18 WARN=0 FAIL=1**（唯一红项 G18）。
**round**：**保持 33 不推进**（`last_round_verdict=REJECT`）。
**六维**：4/4/3/4/3/**3**（参数说明 **2 → 3**，上轮触 2 分线的根因本轮已修，见下）。

## 一、必读 A–H 八节执行情况

| 节 | 做了什么 | 结果 |
|---|---|---|
| A 老板裁定 21 条 | 21 条逐条实测销账（devB）+ 驱动修 HR-42 | **1 done / 13 partial / 7 not_done**，0 条留空；`--check` exit=0 |
| B 看板验收 | 审核方自跑 `verify_board --round 33` | **exit=0**，9/9 页、25/25 real、缺口 0 |
| C dsh 运行时 | 驱动 + 审核双方各跑 `verify_dsh_runtime.py` | **7/7 exit=0**（pid 39496，`foreign:false reason:ok`） |
| D 整改单 6 条 | ③④已修；①②⑤⑥ 审核方记 not_reached/未复跑 | 见 `report_33-audit.md` |
| E 积压队列 | 3 条（R3-04/R15-07 needs_boss、R15-02 blocked_external） | 队列 4→3，**已近耗尽**，本轮不空转等数据 |
| F 调度看门狗 | 自动化 ACTIVE/每小时；skip_log 末条 17:49 round=32 | **无 SCHEDULER_DEAD**；补写 `next_run_at=20:05:04`/`last_run_at=19:05:04`（R33-03 closed） |
| G 客户看板 | 七项逐项实测（下表） | **全绿** |
| H 实测耗时 | 两个必填字段写进 `result_33.json` | 见文首 |

### 必读 G 七项（驱动亲测，19:03–19:09）

| 判据 | 实测值 |
|---|---|
| dsh 运行时 | `verify_dsh_runtime.py` **7/7 exit=0**（pid 39496，BUILD b20261125-1440） |
| 端口占用误判 | dsh status `foreign=false / running=true / reason=ok` |
| health 不超时 | **0.0044 s**（重启后；阈值 1.2s） |
| 连接泄漏 | `netstat :8877 | grep CLOSE_WAIT` = **0** |
| 数据卡 | 四卡 `163.08` / `4960 / 525` / `3 / 16` / `5`（全非空） |
| 研判卡 | `status=ok` / `as_of=2026-11-27` / `strategies=7` |
| 客户可见 | 截图 `state/board_shots/round33/overview.png`（18:46 驱动截，已肉眼确认渲染）、`params.png`（19:04 复核方截） |

首屏数据口径：`has_today=True`（`scores_20261130.parquet`）、`data_state=today`、`as_of=2026-11-16`、`as_of_range=2026-11-16 ~ 2026-11-30`（`as_of` 取三块最早，符合 HR-14）。

## 二、本轮实质产出（下轮不要重做）

1. **HR-42 auto-ingest 已建（老板点名的设计缺陷）**：新增 `d/ingest/scheduler.py`(32.9KB) + `scripts/auto_ingest.py` + `state/ingest_runs/`。七项硬指标全落：交易日历+≥15:00 触发、按日幂等（二次 sha256 不变）、覆盖率闸门 0.95 硬失败不写盘、429 指数退避 1s/2s、断点续抓（to_fetch=3 原存=30）、后处理编排、台账 14 字段。**自检 20 PASS/0 FAIL**；**11-30 事故回放 exit=3、coverage 33.33%、parquet sha256 `a70e4e54…` 前后一致**（驱动独立复跑，非开发方自述）。
2. **Q11 双哈希门读错字段（B5 真因）修好**：4 处读点统一「先读 `gate_extra.Q11.sha_a/sha_b`，缺失才回退顶层」；主表 **B5 由 FAIL → PASS 12/12**，且删 sha_b 的负例仍 FAIL（门未被放宽）。
3. **参数「为什么是这个值」0/69 → 68/70**：`params_lineage.json` 73 行回填 `decision_ref`/`basis_kind`（11 decision / 19 contract_only / 43 未裁定·默认值），`ui/api/param_docs.py` 补上**从未被调用的** `_decision_of()` 接线 → 参数页渲染「依据：W-1 / 契约·P0 / 未裁定·默认值」。**这是上轮六维 2 分的唯一根因**，复核方据此改判 **2 → 3**。
4. **HR-43 销账 + 通道三缺陷脚本化**：`scripts/audit_human_rulings.py --check`（applied_by 非空 / updated_at 新鲜 / applied=true 必带 cmd+out / 未闭环 status 合法）exit=0，`--selftest` 四种坏数据全 RED 后还原。
5. **MOD-UI3 硬编码色值 64 → 0**（`ui/static` 全域），降级页豁免已在契约登记；**MOD-E0 `e.selftest` 11/11 exit=0**，主表两条红条消失。
6. **HR-42 销账修正**：devB 落盘时 auto-ingest 尚未完工，把 HR-42 记成 `not_done` 与事实相反 → 驱动改 **partial**（附三条 cmd+out），剩余 = D2-6 全链真跑 + junction 登记 + 调度注册。

## 三、唯一红项 G18：诊断已到根，但驱动改不了

`主表红条 ['B1','B4']；同一缺陷换号：B4: 第 32 轮 B4 → 第 33 轮 B7`。
**根因不是「没认领」，是主表自己改名**：同一缺陷在 r30/r31 叫 **B7**、r32 起叫 **B4**；issue 侧无论写 B4（撞 r32）还是写 B7（撞 r30/r31）都必然判换号。**按现行闸门源码，这条在缺陷本身被修掉之前无解**，改判定逻辑属 L4 须会签，驱动不自行改。

**两条干净出口（下一轮二选一）**：
1. **真修 B1/B4**（推荐）：`b/package` 失败的根因已定位 —— `b.batch run --from S3 --to S7` rc=0 但**仍无可升级包**：`1d3da57179f7=X3 对拍不过（一致率 0.992）`、`9260a991b8e4=X9 非交易系统公式（模块边界 2026-11-19 只收有买卖信号的交易系统）`。包一产出，`_fails` 归零，G18 自然消失。
2. 走 signoff 把 G18 跨轮比对改为**按 `successor_of` 链归并**（H.5 已规定链式累加，闸门未实现）。

## 四、三处必须记住

1. **「函数写了」≠「接线了」**：`_decision_of()` 早就写好、`params_lineage` 也有数据，但 `attach()` 从没调用它 → 前端永远显示「未登记」。修完的参数说明立刻从 2 分变 3 分。下次「加字段」类任务，验收必须包含**从页面/接口取到那个值**，不是 grep 到函数名。
2. **同一字段多处读点**：Q11 有 4 个读点，只改 1 个等于没改（B5 就是这么挂了三轮）。改读取口径先 `grep` 全仓读点，逐个改，并带「真缺失仍判红」的负例。
3. **本次驱动自己犯了一个错**：`params_after.png` 文件名写「参数页」，内容是管理页作业表（路由搞错）。复核方抓出来了。**截图必须看一眼再命名**，文件名是证据的一部分。

## 五、下一轮必做

1. **B1/B4**：b.batch 两个工作项的终态要么补对拍证据、要么按模块边界正式登记豁免（X9），产 ≥1 个包 → 同时清 B1/B4/G18。
2. **R30-01**（co=7，已触冻结阈值）：11-26 只 1 步、11-27 有 2 skipped、11-28 是周六（issue 误记交易日），连续三个交易日 9/9 仍是 0 天。
3. **R33-01 收尾**：D2-6 真跑九步全链；`state/loop/ingest_runs` 这个 junction 要么登记为正式入口、要么删掉只留 `state/ingest_runs`。
4. 队列 3 条全卡外部，背压靠主表红条 + 新发现；`updated_at` 21 条同为 18:49:01 的批量回填需下轮逐条刷新。

**C 盘可用空间：42.76 GB → 42.72 GB（−41 MB）**，本循环写入全在 E 盘。
