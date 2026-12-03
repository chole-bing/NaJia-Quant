# 第 27 轮 · 审核报告（2026-11-27 · sweep 全量档）

**上线剩余 7 天**（12-04 上线）。今日应交付：sweep 全量缺陷清扫（不再按里程碑排活）。结论 **REJECT**：看板脚本 REAL_EXIT=0、六维无一维 ≤2，但**仍有 3 条 blocker/major 挂在钱与可用性上**——① 对拍输入行情 693/1225 行越过切分点（测试段进研发输入）；② 两把尺子对同一份测试集访问日志一个判 FAIL(15 条)、一个判 PASS；③ 首屏 `/api/overview` 仍空而账本明明有 11-19 数据。**调度器未武装**：`loop_state.next_run_at=null`、`last_run_at=null`，本轮由上层人工触发；不据此说"进度正常"。

> 本轮重跑而非看旧 note：10 条队列可执行项逐条重跑原命令，2 条判 closed（R18-02 / R20-06），8 条判仍开。上一轮 50 条「本轮无判据，按 open 计」这类无验收标准的条目，本轮不再产出；写不出 cmd + 可判真假期望值的，一律不立。

## 看板（L7 · 必读 B）

`scripts/verify_board.py --round 27` → **REAL_EXIT = 0**（无硬失败，脚本自起服务于 8890，未自起 server.py）。

客观三数：① `source=stub` **0** 个，`source=empty` **1** 个 = `/api/overview`（24/25 real）；② 未接线按钮 `_not_wired` **0 处**，13 个动作 12 success/stopped、**`b/package` 连续 3 次 failed（exit 3）**；③ 参数能答「为什么是这个值」：截图 `params.png` 中 65 个参数卡均有「默认/当前/区间/一句解释 + 血缘第 N 档」，但 13 条标「缺单位」、多条标「缺失 1.4 参说明」→ **52/65**。

截图 9 张：`state/board_shots/round27/{overview,mining,convert,pitch,risk,review,params,admin,help}.png`。

| # | 维度 | 分 | 定位到页面的理由 |
|---|---|---|---|
| 1 | 美学风格 | 3 | `overview.png` 暗色克制、绿/琥珀/红三色语义一致，无渐变噪声；但正文字号约 10–11px，1440 宽下首屏 4 张指标卡的数字与说明挤成两层，像监控面板不像交易工具 |
| 2 | 布局合理性 | 3 | `mining.png` 右栏只用了上半屏，下半屏约 60% 纯黑；`overview.png` 与 `risk.png` 页底均有 1/3 留白；`risk.png` 两列栅格对齐、间距一致，这点合格 |
| 3 | 易用性 | 3 | 空态卡片已给出「补齐命令」（`overview.png` 第 4 屏），主要任务 2–3 步可完成；但 `b/package` 失败在页面上与成功同样绿框，失败路径没有下一步 |
| 4 | 信息清晰度 | 3 | `risk.png` 每个参数写「当前值 0.30 / 10万本金 → 单笔上限3万」，单位与口径清楚；`params.png` 出现「缺失 1.4 参说明」「参数 1.4 缺说明」这类半成品文案，读者分不清是缺数据还是缺文档 |
| 5 | 简单易学 | 4 | `help.png`「七页管什么」表 + 术语表（t_low/白名单/dry/embedding/PBO/suspect…）+ 颜色语义 + 数字格式约定，新人可自学；扣 1 分因主页面仍要回 help 才懂术语 |
| 6 | 参数介绍/解析 | 3 | `params.png` 每卡有「默认值/当前值/区间/血缘档位」，`risk.png` 有「口径：(全局)」；但血缘只是静态文字（点不动），特殊档只有切分点一处有 confirm |

**无 ≤2 维 → 不构成 blocker（可推进 round）**，但 3 分项已落成 issue：血缘不可点 → R15-12；半成品文案 → 并入 R17-03 的空态口径。

## L1–L7 覆盖矩阵（七层全触达）

| 层 | 判定 | 结果 |
|---|---|---|
| L1 | pass | 不 import 被测模块，按 Bailey/LdP 公式自算 DSR：`runs/RUN-001/audit/dsr_detail.csv` 前 8 行与 `DSR_N98` 列最大绝对差 **1.98e-14**；N=98 进入 SR0 公式，结论随试验数变化 |
| L2 | pass | 关闸控制组 `probe_sim_risk.py --control-off`：3/3 类越界全部成交且无 TypeError → 拦单确实来自 `check_intent`；A10 缺门 promote 被 ContractGap 拦下（PASS 7/FAIL 0） |
| L3 | fail | `check_test_isolation.py` 判白名单外越界 0、白名单 3 脚本；`accept/check.py --groups C` 对同一日志判 C1 **FAIL「未登记 15 条（共 24）」**；`bars.csv` **693/1225** 行晚于切分点 2023-12-29（最晚 2026-11-13） |
| L4 | fail | 两份 health_report 已不再逐位相同（差异键 4 个：date / strategies 6 vs 7 / mdd / exposure）；但顶层 `date=2026-11-16` 早于 `max(trades.trade_date)=2026-11-19` 三天 |
| L5 | fail | 13 动作：12 success/stopped，`b/package` 3 次 failed、exit_code=3，日志尾「b\packages 缺 package.json，不是包目录」——`--pkg` 传了父目录 |
| L6 | fail | M3 两条验收命令仍查不存在的 `orders` 表（库内真表 `order_trace`，24 列）；「218 笔成交」实测 37 place / 235 trades；M4 的 `NOT_BUILT=0` 命中 3 处且全在 scripts/ 自身文案 |
| L7 | pass | `verify_board.py --round 27` REAL_EXIT=0；9/9 页 200、24/25 real、桩 0、契约缺口 0、POST 键错位 0、插件三页账 9/9/9、探活通过；六维 3/3/3/3/4/3 |

## dsh 运行时（必读 C · HR-20 七项）

`scripts/verify_dsh_runtime.py` → **4 通过 / 3 失败**（未凭源码判「已验」）：

| 项 | 结果 | 依据 |
|---|---|---|
| A 启动日志带当前构建标记与路径 | 通过 | 日志 pid 8380，标记 `b20261125-1440-identity-probe+ticket-worker+3state`，host.js 路径正确 |
| B 同 pid 注册四条路由 | 通过 | 注册行含 status/start/ask/skills，旧两条字样 0 |
| C 同 pid 启动工单消费者 | 通过 | fs.watch + 兜底 60000ms，目录 state/ask |
| D status 返回 8 字段契约 | **失败** | HTTP=None，ConnectionRefused 10061 → 进程已不在 |
| E skills 返回 5 个技能 | **失败** | 技能数 0，同上 |
| F 工单消费者心跳新鲜 | **失败** | `state/ask_consumer.json` mtime=09:25:09，已过期 |
| G 积压工单全部回执 | 通过 | 4/4 已回复 |

D/E/F 是「进程没起」而不是「代码没写」：日志最后活动 00:46:31，端口 8877/8888/8890/8891/8892 实测全部 closed(10035)。**结论记 not_reached：等老板启动 `eac-cli.js --profile web-desktop` 后重跑本脚本**，未去修插件。

## 本轮新增 issue（2 条）

- **R27-01（major/T5）**：看板「升级正式包」动作 3 次 exit 3，`--pkg` 指向 `b\packages` 父目录。判据：`state/jobs/b-package-*.json` 最新一条 `status/exit_code` 应为 `success/0`，实测 `failed/3`。
- **R27-02（major/T1）**：health_report 顶栏 `date=2026-11-16` 落后账本末日 11-19。判据：两值相等，实测 `2026-11-16 2026-11-19`。

合计 14 条：10 条队列可执行项 + 2 条队列阻塞项（R15-07 / R15-02 只留卡点，本轮不花时间）+ 2 条新发现。判 closed 2 条（R18-02、R20-06，均带重跑 cmd+out）。

## 与上一轮的差异

1. **闭环 2 条**（上轮均 open）：R20-06 桩签名改 `lambda **kw: None`，control-off 3/3 全放行；R18-02 两份健康报告已由输入流水重算（策略 6 vs 7 条、mdd/exposure 均不同）。
2. **翻新 1 条判据**：R15-12 从「T5 连续 5 轮未闭环」改为「`grep -c 血缘 ui/static/pages/params.html` 应 >0，实测 0」——可判真假，不再靠形容词。
3. **升级 1 条证据**：R18-09 从「11 条全 false」变为「两把尺子互斥：C1 FAIL 15/24 vs isolation PASS 0 越界」，问题从"探针被误判"升级为"判据双口径"。
4. **新增 2 条**（L4 产物日期、L5 打包动作），均带 cmd + 期望值。
5. **队列 12 条未下降**（上轮 12→12）：本轮判 closed 的 2 条不在队列内（R18-02、R20-06 属上轮在册但未入队），故 `total_after_merge` 仍 12；这是本轮 underload 风险点，已如实登记，不粉饰。

## 诚实边界（§12）

我无法独立验证 khQuant 算得对不对，只能验「策略信号 vs 公式信号」一致；若两边复权同源，一致也可能是同错。唯一出路是人对一次：`reports/kh_fills_check.csv` 36 行**reviewer 全空**（0/36），本轮仍未发生——这条判 L3（命中 00 §2.6 ②：涉及真实成交/券商口径，系统代判无效），已进问题单，不假装验过。

## 环境与预算

C 盘可用 44.48 GB（≥5GB 全速）；kh 根 `E:\Quant\khQuant\data` 在位（SH 3280 / SZ 3706 / BJ 0，北交所未入池）；`kh.exe` 在位；Python 3.12.10；TEMP/TMP/TMPDIR 内联到 `E:/_NAJIA_TMP`；`_selftest_all` **387/387**，EXIT=0，`pass + len(failed) == total` 成立；`checklist_hash=6e2e70cf8b20/50cc9d06f762` 与上轮一致（分母未变、pass 未降 → 无删断言迹象）。
