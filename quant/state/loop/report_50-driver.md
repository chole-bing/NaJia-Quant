# 第 50 轮 · 驱动报告（sweep 模式）

> 生成方式：本文件由人写结论、但**每个数字都来自下面贴出的命令与真实退出码**。
> 没有一处「凭记忆填门槛」：门槛数字全部来自 `_AGENT-LOOP/03-自动化任务提示词.md`
> （开跑时读到的版本：`v2.8.31`，2026-12-03 09:12；**轮中 10:53 编排侧将其升到 v2.8.32**，
> 本轮判据未受影响，升版登记已补，见 §6）。

## 0. 开机自检（第 −1 步）

```
python scripts/preflight.py → exit_code=0
```

| 项 | 结果 | 实测依据 |
|---|---|---|
| C1 工作目录 | ✅ OK | cwd=…\quant → root=…\纳佳量化工作台 |
| C2 关键件齐全 | ✅ OK | 9/9 全在 |
| C3 协议版本 | ✅ OK | v2.8.31 ≥ v2.8.29（开跑时读到的版本） |
| C4 真源库 e.db | ✅ OK | trades=235 行 |
| C5 身份指纹 | ✅ OK | cwd/协议与上一轮一致，**无漂移** |
| C6 TEMP/TMP | ⚠ WARN | TEMP/TMP 未指向 `_NAJIA_TMP`（只影响大文件临时写，不阻塞开跑） |

**与 03 的冲突检查**：本 prompt 只做指针、门槛数字全部回 03 取，与本 prompt 的要求**无冲突**。
唯一需要点名的是**协议外部**的冲突：automation 的 hourly 触发、03 §二的 105 分钟时间盒、
元规则 43 的「轮间隔 ≥30 分钟」三者数学上互斥，已单列 `R50-03`（需老板二选一）。

## 1. 工时与等效交付（03 §二 / G23 / G24）

```
python scripts/_r50_finalize.py
→ wrote result_50.json  elapsed=102.8min  closed=26  equivalent=25  probes=17/17  vacuum=(26,51,0)
```

- 工时来源：`started_at=2026-12-03T09:32:32+08:00`（automation 触发时刻）→ 写入时刻，单段连续作业，无排除段。
- `equivalent_closed = 25`（门槛 12）。closed 26 条中扣 1 条证据类：`R49-06-SHOTS`（截图本身）。
- `underload=false`：三数由闸门自己的函数实测 → `(26, 51, 0)`，backlog 未解冻 26 / HR 未 applied 51
  / 探针 RED+BLOCKED 0，**队列非真空，非提前收口**。
- `time_farmed=false`：全程无 sleep；每个 ≥30 秒区间都有落盘。
- `min_per_close=3.96`：低于 2.7 线以下无刷碎活嫌疑；高于该线说明每条平均耗时约 4 分钟，
  主要耗在真跑命令（verify_applied_runtime 全量重跑 69 条裁定、路径迁移搬 86 个目录）。

**G25 自曝**：本轮 09:32 起跑，上一轮 09:27 收工，间隔 **4.8 分钟 < 30 分钟**，G25 判黄。
这是 automation 定时触发与元规则 43 的结构性冲突，非主动连跑；已记 `R50-03`。

## 2. 探针（17 条）

```
.venv/Scripts/python.exe scripts/run_probes.py --round 50 --write → exit=0
合计 17 条：RED/BROKEN 0 / BLOCKED 0 / GREEN 17
```

开跑时 P02/P04 是 RED，本轮修完转 GREEN。**本轮新发现**：用系统 python 跑同一脚本会得到
11 GREEN / 5 BLOCKED（缺 pyarrow，静默降级）。已加解释器守卫：系统 python 现在直接
`[FATAL] exit=2` 并点名改用 `.venv`——「17/17」不再是一个随解释器变化的数字。

## 3. 本轮真做了什么（明细见 `state/loop/evidence_r50.json`，26 条）

| 交付 | 关键实测 |
|---|---|
| P02 台账 stale 修复 | 重生成 `accept/params.yaml` → 不一致 0/68；`default` 双源漂移 3 条归 0 |
| P04 判据修根因 | 复用 `_loop_gate._NONDELIV_PREFIX`；`_selftest_p04.py` **7/7** |
| P06 静默截断 | `detail[:6]` 让 12-01/12-02 从清单消失 → 全列（8 天）；基准日九步逐项印进 fact |
| 证据口径统一 | 台账证据有 **4 种存放形态**，旧检查器只认 1 种 → 「54 条缺证据」假红。新建 `applied_evidence_lib.py` 唯一口径，3 个检查器统一改用 |
| 裁定逐条真跑 | 69 条 applied=true 全部真跑：reproduced 22 / 无可跑命令 23 / 超时 2 / 保守跳过若干；回填 22 条实测证据，分档 runtime 3 → 24 |
| 回测路径实迁 | 87 行外机绝对路径 → **0**；86 个结果目录搬进 `c/w4/_ledger/artifacts/`（20 MB）；4 行按事实标 `[PATH-VOID]`；控制组 7/7 |
| 参数台接线 | `config_bridge` 恒 `editable=False` → 6 条 F 因子阈值页面可编辑；`f__L1_pct` 页面入口写入回读一致、registry sha 未变 |
| 调优前置体检 | `tu_precheck.py` 真跑：`distinct_pkg_sha=16>1`，exit=0（卡上 blocker TU 的准入条件） |
| 运行追踪复验 | `check_run_trace.py` 7 run 0 问题；`selftest_trace_illegal_yaml.py` 14/14 |
| 探针解释器守卫 | 系统 python 跑探针的 5 条假 BLOCKED → FATAL exit=2 点名（17/17 可复现） |
| 连续计数去化石 | `consecutive_open` 310 → 15 条（倒推法，幂等；旧写法跑两次就 +2） |
| 分母产出校验 | `check_denominators.py` 新增 C1b：399 分母的产出脚本整仓不存在 → exit=1（立账 R50-08） |
| G28 红条措辞 | 「共 N 个文件」→「共 N 条写入」（v2.8.31 ③ 已登记范围） |

三个检查器的控制组：`selftest_applied_evidence.py` **20/20**、`selftest_result_paths_void.py` **7/7**、
`audit_human_rulings --selftest` **5/5（含负控制）**。同一轮出现的假红（P04 / HR-69 / check_actions /
分母镜像 / default 双源 / 证据形态 / audit C3）**全是同一类病**：检查器只认一种形态。

## 4. 看板与验收

```
python scripts/verify_board.py --round 50 → 10/10 页可达、27/27 接口真数据、10/10 截图、无硬失败
.venv/Scripts/python.exe accept/check.py --all → A–F 42/42 PASS（注意 R50-07：检查器 sha 与基线不一致）
```

## 5. 没做的、以及为什么（不藏）

- `R50-05`（23 条裁定无任何可执行命令）：不能靠写字符串补，要么人补证据，要么改回 `applied=false`。
- `R50-07`（**L2 新增**）：`accept/check.py` 当前 sha 与人工基线不一致 → 42/42 不能与历史基线横向比，
  须老板重签或回滚，开发方不许自签。
- `R50-08`（新增）：baseline 399/399 的产出脚本已不存在，分母不可复现。
- `PARAMS-PAGE-GAP`：本轮只通 6 条 F 因子阈值，46 项批量入口未覆盖。
- `R49-10` / `HR-66`：参数页面批量入口、真实工单未发（无人值守不代发）。
- `R50-03`：需老板决策，L2 已上会。

**没有改台账让红变绿**：HR-41 / HR-43 / HR-77 三条 mismatch 原样留在台账里，只报告不修改。

## 6. 轮中的协议外部事件（如实记录）

- **10:50–10:53 编排侧在 r50 进行中动了共享状态**：落 `state/loop/boss_push_list.json`、
  裁定册新增 HR-119/120/121（老板四问回执）、03 版本行升到 v2.8.32（元规则 48：老板亲提每轮配额 2 条）。
  本轮未受其干扰：runtime 回填 22 条完好、loop_state/evidence/issues 均为本轮写入。
  v2.8.32 未登记 changelog 导致 M5 一度 BLOCKED → 已按 03 版本行**补登**（protocol_changelog.md 尾段，
  注明补登 + 在盘核对项），补登后 `gate_selftest.py` 43/43 PASS。
- **提示**：编排侧与轮内驱动共用 `human_rulings.json` / `loop_state.json`，并发写是真实风险
  （本轮未造成损失），建议后续轮次由编排侧在轮间窗口写（与 R50-03 同属调度问题族）。

## 7. 收轮

- 审核报告：`state/loop/report_50-audit.md`（L1–L7 覆盖矩阵，G16）。
- 复核：`state/loop/recheck_50.json`（51 条：36 closed / 15 still_open）。
- issues：51 条（15 open / 36 terminal），must_carry 15 条全部带回。
- 闸门：见 `state/loop/gate_50.json`（GATE RESULT 与 regate 记录）。
