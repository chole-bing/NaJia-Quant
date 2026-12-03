# 第 28 轮审核报告（sweep · 全量缺陷清扫）

> 出题轮 · 2026-11-28 01:05 起跑 → 01:40 交付 · 审核方只读
> 上线剩余 **6 天**（12-04 上线，今天 11-28）。当日四项产物已交：`baseline.json` / `issues_28.json` / `task_card_28.json` / 本报告。

## 0. 首段核两件必核项

**① 调度器是否活着**：`state/loop/skip_log.csv` 里 **round=28 一行都没有**（`grep -c "round=28"` → 0），round=27 只有一条 `ok`、**没有 `reason=started`**（round 25/26 都有）。所以本轮只能说「驱动把活干完了」，**不能说「调度器健康」**——它连自己起跑这一行都没落。已立 R28-06。

**② 当日必须交付项**：看板验收已由审核方亲跑（EXIT=0）、dsh 运行时已亲跑（3/7）、六维已按 round28 截图打分、七层全部触达。**没有一项是引用开发方自评。**

## 1. 覆盖矩阵（七层各一行，行首固定）

| 层 | 检查项 | 命令（实测） | 判定 | 说明 |
|---|---|---|---|---|
| L1 | DSR(N=98) 逐值独立重算 | 读 `runs/RUN-001/audit/dsr_detail.csv`，用 `statistics.NormalDist` 自算 | pass | 98 行可读，前 8 行逐值一致，最大绝对差 <2e-14；N=98 进入公式 |
| L2 | 门是否真在拦：C 包 C13 + 关闸控制组 | `python -m c.build --check c/packages/P20261126-C-0001` | fail | C13 FAIL：rank=official 但有 3 个 assumed 未核对（PENDING, by=None），结论 pass=13 fail=1；关闸控制组 3/3 放行正常 |
| L3 | 测试集隔离：访问日志 vs 研发输入 | `python scripts/check_test_isolation.py` | fail | 日志 34 条未登记 0（两把尺子已同源，C1 已 PASS）；但 bars.csv 693/1225 行晚于 2023-12-29 |
| L4 | 数据与产物：报告日期 vs 输入末日 | `python -c "print(health_report.date, max(trades.trade_date))"` | fail | 2026-11-16 vs 2026-11-19（落后 3 天），trades 235 行 |
| L5 | 日更能否自动跑 + 队列记账 | `grep "round=27" state/loop/skip_log.csv` | fail | round 27 仅 1 行 ok、无 started；round 28 0 行；队列 3 条中可执行 0 |
| L6 | 契约一致：验收命令与数字口径 | `grep -n "218" ../_AGENT-LOOP/主干攻坚清单.md` | fail | 表名已从 orders 改对（0 命中）；但「218 笔」仍有 2 处，与同文件 37/235 自相矛盾；accept 报告 342/343/387 三个分母并存 |
| L7 | 看板全量 + 六维评分 | `python scripts/verify_board.py --round 28` | pass | EXIT=0；页面 9/9、接口 real 25/25（桩 0）、契约缺口 0、POST 键错位 0、插件 9/9/9、探活通过、动作 12 success/stopped + 1 failed；空态 44 处；截图 9/9 |

无 `deferred`、无「未触达」层。

## 2. 看板验收硬事实（审核方亲跑）

```
scripts\verify_board.py --round 28   →  EXIT=0
页面可达 9/9 ｜ 接口真数据 25/25（桩 0）｜ 契约缺口 0（后端 50 / 前端 48）
POST 键错位 0（适配器 27 / 路由 27）｜ 插件三页账 9/9/9 ｜ 探活自检 通过
动作作业：b/package failed，其余 12 项 success/stopped ｜ 空态词频 44 处 ｜ 截图 9/9
```

未跑 `verify_board_selftest.py`（C1–C6 控制组）：本轮时间用完，如实记 `not_reached`；不过探活自检已内含反例（旧判据 false 才是绿，8/8 通过），可佐证该检查有区分力。

### 六维度评分（依据 `state/board_shots/round28/*.png`）

| # | 维度 | 分 | 理由（可定位到页面） |
|---|---|---|---|
| 1 | 美学风格 | 4 | 深色底 + 单一强调色，四张指标卡与下方表格同色阶；顶部红色告警条是唯一的强对比块，视觉重心正确 |
| 2 | 布局合理性 | 3 | overview 顶部告警条占掉约 8% 首屏高度；「今日动作」整卡为空仍占中栏，导致首屏下半部信息密度骤降 |
| 3 | 易用性 | 3 | 主任务（看四卡→看持仓→看动作）一条竖线走得通；但 b/package 按钮点下去 failed，失败路径未在按钮旁给补救命令 |
| 4 | 信息清晰度 | 3 | 指标卡有「元」和日期，但日期是 11-19 而报告头写 11-16（L4 缺陷），真假数据边界不清；空态 44 处未分「缺失/未接入」 |
| 5 | 简单易学 | 3 | 参数页 49 个参数按 1–7 分组、右上角有「导出/重置」，新人能上手；但「血缘：第 N 档」点了只到变更页签，仍需口口相传 |
| 6 | 参数介绍/标识/解析 | 3 | 每卡给了当前值/默认值/一句说明，锁定与「只读/可调/特殊」标签清楚；0 处写「改了会怎样」（`grep -c "改了\|影响"` → 0） |

全部 ≥3 分（无 ≤2），本轮**可进入下一轮**。第 2/4/6 项各记一条待改（R28-05 / R28-07 / R28-16）。

## 3. L7 三个具体数字（先给数，再给评分）

1. **`source=stub` 接口数：0 个**（`state/board_verify/round28.json` → `stub_count=0, real_count=25`）。上轮唯一 empty 的 `/api/overview` 本轮已 real。
2. **未接线/失败动作数：1 个（b/package）**；`grep -rn "_not_wired|NOT_WIRED" ui/` → 8 处引用，集中在 `ui/api/adapt_actions.py`，其中 `CHANNEL_NOT_WIRED` 说明只有 paper 通道接通，其余通道返回错误码而非真干活。动作作业实测：`b/package=failed`（exit 3），其余 12 项 success/stopped。
3. **参数可溯源占比**：
   - 宽松口径（能点开侧栏即算）：**49/49 = 100%**（`params.html:734` 委托事件 + `data-lineage-id`）
   - 严格口径（侧栏必须给出决策记录 id / 批准记录）：**0/49 = 0%**（侧栏只写「见『变更』页签与 `/api/params/changelog`」，`params.html:716`）

## 4. dsh 对接（只认运行时证据）

```
scripts\verify_dsh_runtime.py  →  不通过 3/7（脚本 exit=0，但内部结论 3/7）
[通过] A 启动日志带构建标记 / B 同 pid 注册四条路由 / C 工单消费者启动 / G 积压工单 4/4 有回执
[失败] D status 8 字段 → HTTP=None URLError(ConnectionRefusedError 10061)
[失败] E skills 5 个技能 → HTTP=None 技能数=0
[失败] F 心跳新鲜 → mtime=2026-11-27T09:25:09（已过期约 16 小时）
```

结论：**HR-20 不得标 applied**。dsh 宿主进程（pid 8380）11-27 已死，需老板重启 `eac-cli.js --profile web-desktop`。已立 R28-09（T0，环境阻塞不计 FAIL）。

## 5. 本轮 issue 清单（18 条，17 open + 1 复核 closed）

| id | 严重度 | T | 一句话 | accept_item |
|---|---|---|---|---|
| R28-01 | major | T2 | 官方 C 包 gates 键 10≠8、G2=None（6 包同中招） | B1 |
| R28-02 | major | T2 | official 包用 F1–F5 未覆盖算子，`golden_case_ext_*.json` 为 0 个 | B7 |
| R28-03 | minor | T5 | pages/ 2 处硬编码 #RRGGBB（overview:31 / params:111） | MOD-UI3 |
| R28-04 | minor | T5 | overview.html 第 342 行仍有 1 个 `<button data-brief-go>` | MOD-UI8 |
| R27-01 | major | T5 | **must_carry**：b/packages 已建但 0 个包，b/package 仍 failed | — |
| R28-05 | major | T5 | 空态 44 处，overview 单页 19 处，接口却已 25/25 real | — |
| R28-06 | minor | T1 | round 27 skip_log 缺 `reason=started`（整改 5 回归） | — |
| R28-07 | major | T1 | health_report.date=11-16 落后 trades 末日 11-19 | — |
| R28-08 | major | T3 | bars.csv 693/1225 行晚于切分点 2023-12-29 | — |
| R28-09 | major | T0 | dsh 运行时 3/7：status/skills 拒连、心跳过期 | — |
| R28-10 | major | T2 | C13 FAIL：official 包 3 个 assumed 未核对 | C13 |
| R28-11 | major | T1 | 攻坚清单仍写「218 笔」，实测 235/37 | — |
| R28-12 | — | T5 | 血缘已可点开侧栏 → **复核判 closed** | — |
| R28-13 | minor | T1 | accept 报告 342/343/387 三个分母并存 | — |
| R28-14 | major | T1 | 插件三页账 9/9/9 全绿 vs dsh 运行时 3/7 | — |
| R28-15 | minor | T1 | 队列 3 条、可执行 0，背压指标无下降空间 | — |
| R28-16 | minor | T5 | 参数 0 处写「改了会怎样」，严格溯源 0/49 | — |
| R28-17 | major | T1 | 自检 377/379（2 组红）vs 看板 EXIT=0，两把尺子相反 | — |

主表 4 条红（B1/B7/MOD-UI3/MOD-UI8）**本轮全部立条**，认领键只写在 `accept_item`，正文未出现红条编号。`R27-01` 原 id、原 `queue_item`（T5）保留。

### 本轮新发现（每条带 cmd + 真实 out）

- **R28-17**：`-m _selftest_all` → `合计 377/379`，`失败组 ['UI 端点接线','E 指令表契约（M3）']`，EXIT=1；`[FAIL] UI 端点接线 :: ActionError: b\packages 下没有任何 */package.json`。同一时刻 `verify_board --round 28` EXIT=0。
- **R28-14**：`verify_board` 插件三页账 9/9/9 绿，`verify_dsh_runtime` 同时 3/7 红——静态清单相等不等于浮层可用。
- **R28-06**：`grep "round=27" skip_log.csv` 只有 ok 行。
- **R28-10**：`c.build --check` 单包独立复跑得 C13 FAIL、pass=13 fail=1。
- **R28-11**：`grep -n "218"` 命中 101/123 两行。

## 6. 必读 D（整改单 1–9）逐条核验

| # | 整改项 | 实测 | 状态 |
|---|---|---|---|
| 1 | max_industry_pos 反例 | `sh510050 放行 / sh510040 拦截max_industry_pos` | **闭环** |
| 2 | _guard_new_trades 爆炸半径 | `selftest_guard_new_trades.py` → A/D 抛错、B 标记、C 全放行 [OK]；dryrun 当前 policy 235 行 hard_blocked=0，控制组 15/15 放行 | **闭环** |
| 3 | HR-40 缺老板原话 | `boss_words="先暂停清扫，完成主干内容，主干完成后继续清扫"`，applied=true | **闭环** |
| 4 | updated_at 不刷新 | updated_at=2026-11-27T23:59:51 / mtime=23:59:51.16 | **闭环** |
| 5 | skip_log 缺 started | round 27 只有 ok；round 28 0 行 | **回归（R28-06）** |
| 6 | 同一 L2 重问 | 第 25 后无新 decision_request（仅 decision_request_25.json） | 未复现 |
| 7 | counts 与 items 矛盾 | items=3, total_after_merge=3, sum(by_class)=3 | **闭环** |
| 8 | task_state 六轮未更新 | 任务ID=…/round27，当前进度写到 round 27 收口 | **闭环** |
| 9 | accept A–F 全 0 条 | last_report：A11 / B8 / C5 / D6 / E6 / F5 全非 0 | **闭环（B 组内容仍红）** |

## 7. 必读 E（积压队列 3 条）最小可判集建议

- **R3-04 / R15-07（needs_boss，同一件事）**：最小可判集 = **3 票**（买/卖/撤各一），在 `reports/kh_fills_check.csv` 只填 `reviewer`、`reviewed_at`、`verdict` 三列即可结案；约 6 分钟。建议本轮直接抽 `2026-11-19` 三笔，老板对着通达信 K 图核日期即可，不必全 36 行。
- **R15-02（blocked_external）**：缺数清单 = 11-20、11-21、11-24、11-25、11-26、11-27 共 **6 个交易日**（周末不计），影响 `trades` 前沿、`health_report.date`、overview「今日」类卡片三项；用现有数据可先做的是把三处日期文案统一改成「数据截止 2026-11-19」。

## 8. 环境体检（baseline 四要素）

```
disk_c=47.68GB（≥5GB 全速）｜kh_root=True｜kh_exe=True｜SH 3280 / SZ 3706 / BJ 0
py=3.12.10｜TEMP/TMP/TMPDIR=E:/_NAJIA_TMP｜PYTHONIOENCODING=utf-8
selftest: 377/379（failed: UI 端点接线、E 指令表契约（M3）），EXIT=1
checklist_hash: 6e2e70cf8b20/50cc9d06f762（与上轮一致）
自洽：377 + 2 = 379 ✓
```

**baseline_shift**：分母 387→379（−8），`checklist_hash` 未变，`env_fingerprint` 只有磁盘数值变了——**不足以解释少 8 条**。按 00 §2.2 记为「需人确认的 baseline_shift」，不自行判 blocker，但要求逐条列出减少的 8 条（已并入 R28-17）。**本轮基线是红基线，不是全绿基线。**

## 9. 诚实边界

我无法独立验证 khQuant 本身算得对不对：只能验「策略信号 vs 公式信号」，两边都是本项目代码，同错会显示一致。这条人工核对仍挂在 R3-04（L3），本轮没有假装验过。

## 10. 结论

`verdict = REJECT`：18 条 issue（17 open / 1 closed），其中 blocker 0、major 12、minor 6。看板机器可判项全绿（EXIT=0），但**自检 377/379 与看板结论相反**，且动作里 b/package 仍 failed——「看板全绿」不能当作可上线证据。建议下一轮优先 T0（dsh 重启）+ T1（两把尺子对齐）+ T2（出包三缺口）。
