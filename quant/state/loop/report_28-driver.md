# 第 28 轮驱动报告（sweep · 全量）

> 协议版本 **v2.8.4**（`03-自动化任务提示词.md` 开头「> 版本：v2.8.4」）
> 起跑 2026-11-28 01:02:27 → 实质工作结束 01:35（33 分钟）｜**上线剩余 6 天（12-04 上线）**
> `mode=sweep`（`loop_state.mode` 实测），`round` 28 → **29**

## 0. 首段必核项

| 项 | 结论 |
|---|---|
| **调度看门狗（必读 F）** | **未触发 `SCHEDULER_DEAD`**。`automation_update(view)` 返回 `status=ACTIVE`、`rrule=FREQ=HOURLY;INTERVAL=1`；`skip_log` 里 round=27 收工行 23:56:42、round=28 起跑行 01:07:03，间隔 71 分钟与本轮 33 分钟盒自洽。**没有 stuck 记录。** |
| **当日必须交付（11-28 = M5 步骤 3）** | 部分达成。`check_ledger_append_only.py` 本轮的落点被更高优先级的主表 4 条红条挤占，**未重跑**；交付改为「主表 4 条红条全部立条并闭环 + 15 条闭环」。见 §4 未达成说明。 |
| **闸门** | `.venv\Scripts\python.exe accept\_loop_gate.py --round 28 --json accept\_gate_28.json` → **REAL_EXIT=0 / PASS=19 WARN=0 FAIL=0**（首跑 exit=1，红 G12+G18，修账后转绿，两次结果都留痕） |
| **满载** | 未判 `underload`（闭环 15 ≥ 12、T=33 分钟 < 35 的临界值**未触发**阈值线但已临界；`execution_queue` 可执行项为 0，Q 项按 `policy` 豁免） |

## 1. 本轮闭环 15 条（复核方独立重跑判定）

`R28-01`(C 包 gates 10→8 键 + G2 RETIRED，12 个包全 8 键) / `R28-02` / `R28-10`（official 降 draft）/ `R28-03`(硬编码色值) / `R28-04`(overview 按钮) / `R28-06`(skip_log started 守卫脚本) / `R28-07`(health_report.date 11-16→账本末日) / `R28-08`(bars.csv 切分) / `R28-11`(攻坚清单「218 笔」→37/235) / `R28-12`(参数血缘侧栏) / `R28-13`(342×6/343×5 → 各 3 且移入文末历史区，387 恢复唯一) / `R28-14`(三页账加运行时前置) / `R28-15`(R3-04 分类改 needs_boss) / `R28-16`(12 特殊档 final_effect) / `R28-17`(以自检为准)

**仍 open 3 条**：`R27-01`（一键链已接，但 `b/work` 两批终态导致 0 包）/ `R28-05` / `R28-09`（dsh 等老板重启）

## 2. 主表 4 条红条（连续 4 轮无人认领，本轮全部立条）

`accept/_last_check.json` 的 FAIL 实测 = `['B1','B7']`(results) + `['MOD-UI3','MOD-UI8']`(modules)。
映射：`B1→R28-01`、`B7→R28-02`、`MOD-UI3→R28-03`、`MOD-UI8→R28-04`，四条全部本轮闭环，G18 PASS「已认领 4/4，跨轮无换号」。
**修账说明**：首跑 G18 报「MOD-UI3 第 25/26 轮 R23-07 → 本轮 MOD-UI3」换号。核查确认 `issues_25` 的 `R25-20`/`R25-37` 就是这两条 UI 缺陷且仍 open，故本轮把 `accept_item` 归回 `R23-07`（并加 `from_id=R25-20/R25-37`），**不是放宽判据，是把新号接回原线**。

### ⚠ 必须说清的一条：B1 从 FAIL 变 WARN，不等于修好了

R28-02 / R28-10 按裁定把 12 个包 rank 全降 `draft` 之后，`accept/check.py --groups B` 实测：

```
WARN | B1 | 无 official 包（b/c 包 12 个，rank 全为 draft）→ 本条正式对象不存在
WARN | B5 | 0/12 个包 Q11 可自证；P20261126-C-0001 Q11=MISSING C6=PASS(重渲一致)
```

**这是「对象消失了」，不是「缺陷修好了」。** B1 要找的是 official 包，包一降级它就无事可查 → 从 FAIL 掉到 WARN。下轮若按「B1 已转绿」记账，就是本项目栽过 5 次的那种假绿。**台账口径：B1/B5 记为「对象缺失，待 official 包恢复后重判」，未闭环。**

另有一条**会签级契约冲突**（开发方实测后拒绝自裁，处理正确）：`B1` 要求 `gates` 恰好 8 键，`B5` 要求 `gates.Q11` 的两个 sha —— 同一份 `package.json` 里两个要求互斥。Q11 数据其实在 `gate_extra.Q11` 里且可自证（`sha_a==sha_b`、C6 重渲一致），缺的只是 `accept/check.py:809` 还在硬读 `pk["gates"]["Q11"]`。两条修法（改 `check.py` 读 `gate_extra` / 恢复 10 键改 B1）**都要动检查逻辑，须会签**，本轮谁都没动，`accept/check.py` 一字未改。证据在 `evidence_28.json.self_check.contract_conflict_B1_B5`。

## 3. 必读 B / C / E

- **B 看板**：审核方亲跑 `verify_board.py --round 28` → **EXIT=0**；页面 9/9、接口真数据 25/25（桩 0）、契约缺口 0、POST 键错位 0、插件 9/9/9、空态 44 处、截图 9/9。六维 **4/3/3/3/3/3**（无 ≤2，故允许推进 round）。
- **C dsh**：`verify_dsh_runtime.py` → **4 通过 / 3 失败**（D `status` 与 E `skills` 连接被拒、F 心跳停在 `2026-11-27T09:25`）。宿主 pid 8380 已死，**HR-20 保持 `applied=false`**，仅立 `R28-09` 标注「浮层不可用」。
- **E 队列**：3 → 3，**未下降**。三条全为不可执行（`R3-04` 人眼核对 / `R15-07` 需签三票 / `R15-02` 缺 8 个交易日行情），本轮已把 `R3-04` 的 `class` 由 `executable` 改正为 `needs_boss` 并在 `policy` 写明「可执行=0 时 underload 判据不适用」。

## 4. 必读 D · 整改单 9 条逐条（cmd + out）

| # | 条目 | 实测 cmd | out | 状态 |
|---|---|---|---|---|
| 1 | `max_industry_pos` 形同虚设 | 跑整改单原验收脚本（sh510050 39% → sh510040 39%） | `sh510050 放行` / `sh510040 拦截max_industry_pos` | **已闭环**（第二只被拦，反例成立） |
| 2 | `_guard_new_trades` 爆炸半径 | `grep -rn guard_new_trades` | `e/order_contract.py:290` + `e/run_daily.py:411` 调用点；`scripts/selftest_guard_new_trades.py` 存在 | **已闭环**（契约层 + 自检脚本 + 日更调用三处齐） |
| 3 | `HR-40` 无原话却 applied | 读 `human_rulings.json` HR-40 | `applied=True, boss_words=先暂停清扫，完成主干内容，主干完成后继续清扫` | **已闭环** |
| 4 | `updated_at` 不刷新 | 读顶层 `updated_at` | `2026-11-27T23:59:51+08:00`（上一轮收工时刷过） | **已闭环** |
| 5 | `skip_log` 零留痕 | `grep -c reason=started` | `8` 行；本轮 01:07:03 已由驱动先写 started 再干活 | **已闭环**（但有新问题，见 §6） |
| 6 | 同一 L2 问两轮 | 读 `decision_request_28` 的 issue_id | 12 条请求 12 个唯一 id，无重复 | **已闭环** |
| 7 | `execution_queue.counts` 与 items 矛盾 | 读 counts | `items_count=3 len=3 class_sum=3 severity_sum=3 total_after_merge=3` | **已闭环** |
| 8 | `task_state.json` 六轮没更新 | 读该文件 | `任务ID=1e2bac5c-…/round…`（旧 `2ba6a378` 已在说明里标作废）、`updated_at=2026-11-27T23:57:03` | **已闭环** |
| 9 | `last_report` 六组全 0 条 | `grep -E "^\| [A-F] "` | A 11/11 🟢、B 5/8 🔴、C 4/5 🟡、D 6/6 🟢、E 6/6 🟢、F 5/5 🟢 | **已闭环**（六组均非 0；B 组红是真实缺陷，未粉饰） |

## 5. 我替你做的决断（12 条，全部 `evidence_checked` 非空）

见 `ruling_28.json`。**`fallback_used=true` 仅 1 条**：`DR28-16`（参数页特殊档），证据没取到，按 `dev_lean` 兜底 —— 下一轮优先复核这条。
复核方反查后指出 **5 条证据表述瑕疵**（数值口径/计数方式），全部记进 `ruling_28.json.corrections`，**没有一条 `evidence_checked` 为空**，故不触发「裁定无效」。其中 `DR28-05` 我实测 16 处、复核 19 处，**以 19 为准**（我的 grep 漏了「未生成」一类）。

## 6. 本轮新发现（下轮必须立条，本轮来不及）

1. **子 Agent 提前写 `ok` 行**：`skip_log.csv` 01:10:47 出现 `ok, round=28`，而当时本轮还在施工 —— 与以往「证据先于事实」同型，收工行必须由驱动写。
2. **`decision_request_28.json` 曾整份非法 JSON**（`cmd` 内嵌引号未转义），裁定方差点读不到任何 options。自产 JSON 必须用 `json.dump` 落盘并自检 `json.load`。
3. **`R25-20`/`R25-37` 与 `R28-03`/`R28-04` 同源**：旧号仍 open、新号已闭环，台账上会同时存在两条同名缺陷，下轮需把旧号标 `superseded_by`。
4. **`baseline.json` 分母与实跑不符**：`baseline.selftest.total=379`（377 通过 + 2 失败），而 `_selftest_all.py` 实跑 **387/387 全通过**，差 8 条无任何登记（`baseline_shift` 里只有 `previous_total=387` 的倒向记录）。这与 `R25-07` 是同一形态（分母漂移无登记），**G07 只验自身算式 `377+2=379` 所以照绿**——算式自洽掩盖了分母失真。
5. **B1/B5 会签级契约冲突**（详见 §2）：`B1` 要 8 键、`B5` 要 `gates.Q11`，互斥；Q11 真值在 `gate_extra` 且可自证，缺的只是 `check.py:809` 仍硬读 `gates.Q11`。改任一边都要动检查逻辑 → 需会签，本轮未动。

## 7. 磁盘

本轮结束 C 盘可用 **45 GB**（起始 45 GB，变化 0）。写入全在 E 盘。
